"""Execute real subprocess scenarios; emits evidence of observed native decisions."""
import argparse,json,sys,time,threading,tempfile,os,urllib.request
from pathlib import Path
from simulator.supervisor import Lab
from simulator.protocol import ROOT
def run_demo(lab, pause=0, short=False, supplemental_freeze=False):
    results=[]
    def mark(name):lab.call("mark",name);return lab.count()
    def seen(reason,after,state=None):
        return lab.wait(lambda e:e.get("source")=="bridge" and e.get("reason")==reason and (state is None or e.get("state")==state),after)
    def telemetry(after=0, speed=None,gen=None):
        return lab.wait(lambda e:e.get("source")=="robot" and e.get("event")=="telemetry" and (speed is None or (e.get("speed_mm_s",0)>0)==speed) and (gen is None or e.get("generation")==gen),after)
    def ready(after=0):
        return lab.wait(lambda e:e.get("source")=="bridge" and e.get("fleet_ok") and e.get("robot_ok") and not e.get("estop") and e.get("battery",0)>=25,after)
    def recover():
        telemetry(speed=False,after=max(0,lab.count()-1))
        start=lab.count();lab.call("recover");seen("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",start,"HOLD")
    def order(kind,state,reason):
        start=lab.count();header=lab.call("order",kind);e=seen(reason,start,state)
        assert e["header"]==header,(header,e)
        return e
    def note(name,*evidence):
        results.append({"scenario":name,"passed":True,"evidence_event_indices":[e["index"] for e in evidence]})
        print(f"PASS {name}: "+", ".join(e.get("reason",e.get("event","")) for e in evidence),flush=True)
        if pause:time.sleep(pause)
    ready()
    a=mark("A — valid command")
    accepted=order("valid","PASS","ORDER_ACCEPTED")
    moving=telemetry(a,True)
    later=lab.wait(lambda e:e.get("source")=="robot" and e.get("distance_m",0)>moving["distance_m"] and e.get("speed_mm_s",0)>0,moving["index"])
    note("A",accepted,later)
    b=mark("B — unsafe speed")
    e=order("speed","REJECT","UNSAFE_SPEED");stop=telemetry(b,False);note("B",e,stop);recover()
    if not short:
        c=mark("C — restricted zone")
        e=order("zone","REJECT","RESTRICTED_ZONE");note("C",e);recover()
        d=mark("D — late command")
        e=order("late","REJECT","LATE_COMMAND");note("D",e);recover()
    e0=mark("E — fleet manager disconnect")
    order("valid","PASS","ORDER_ACCEPTED");telemetry(e0,True);lab.call("disconnect")
    e=seen("FLEET_TIMEOUT",e0,"SAFE_STOP");st=telemetry(e["index"],False);note("E",e,st)
    f=mark("F — reconnect and validated recovery" if not short else "Reconnect for process-failure demonstration")
    lab.call("reconnect");ready(f)
    # Fresh connection must not start movement while latched.
    deny=order("valid","SAFE_STOP","RECOVERY_REQUIRED")
    recover()
    checking=seen("RECOVERY_CHECKING",f,"SAFE_STOP")
    rec=seen("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",f,"HOLD")
    fresh=order("valid","PASS","ORDER_ACCEPTED");mv=telemetry(fresh["index"],True)
    if not short:note("F",deny,checking,rec,fresh,mv)
    g=mark("G — robot process failure")
    old=lab.generation;lab.call("kill_robot")
    fault=seen("ROBOT_PROCESS_EXIT",g,"SAFE_STOP")
    restarted=lab.wait(lambda x:x.get("source")=="supervisor" and x.get("event")=="restart" and x.get("generation")==old+1,g)
    info=telemetry(g,False,old+1);ready(g)
    verified=lab.wait(lambda x:x.get("event")=="restart_verified" and x.get("generation")==old+1,g)
    # Restart must remain stopped until separately checked and given a fresh order.
    assert lab.snapshot()["bridge"]["state"]=="SAFE_STOP"
    note("G",fault,restarted,info,verified)
    if supplemental_freeze and not short:
        h=mark("H — supplemental robot freeze")
        recover();fresh_h=order("valid","PASS","ORDER_ACCEPTED");telemetry(fresh_h["index"],True)
        old=lab.generation;pid=lab.call("freeze_robot")
        frozen=lab.wait(lambda x:x.get("event")=="process_freeze" and x.get("pid")==pid and x.get("process_alive") is True,h)
        timeout=seen("ROBOT_HEARTBEAT_TIMEOUT",frozen["index"],"SAFE_STOP")
        unresponsive=lab.wait(lambda x:x.get("event")=="process_unresponsive" and x.get("pid")==pid,timeout["index"])
        restarted=lab.wait(lambda x:x.get("event")=="restart" and x.get("generation")==old+1,unresponsive["index"])
        stopped=telemetry(restarted["index"],False,old+1)
        verified=lab.wait(lambda x:x.get("event")=="restart_verified" and x.get("generation")==old+1,h)
        assert lab.snapshot()["bridge"]["state"]=="SAFE_STOP"
        results.append({"scenario":"H","supplemental":True,"passed":True,"evidence_event_indices":[frozen["index"],timeout["index"],unresponsive["index"],restarted["index"],stopped["index"],verified["index"]]})
        print("PASS H (supplemental): actual process freeze, heartbeat timeout, bounded verified restart",flush=True)
    lab.call("mark","Demo complete — robot remains safely stopped")
    return results
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--serve",action="store_true");p.add_argument("--interactive",action="store_true");p.add_argument("--once",action="store_true")
    p.add_argument("--short",action="store_true");p.add_argument("--port",type=int,default=8080)
    p.add_argument("--pause",type=float,default=0);p.add_argument("--start-delay",type=float,default=0)
    p.add_argument("--log",default=None);p.add_argument("--evidence-dir",default=str(ROOT/"evidence"));p.add_argument("--bridge-binary",default=None)
    args=p.parse_args()
    if args.once and args.interactive:p.error("--once and --interactive are mutually exclusive")
    evidence=Path(args.evidence_dir).resolve();evidence.mkdir(parents=True,exist_ok=True)
    # Running journal isolated from immutable completed-run report.
    with tempfile.TemporaryDirectory(prefix="bridge-run-") as tmp:
        live=Path(args.log) if args.log else Path(tmp)/"live-events.jsonl"
        if live.resolve()==(evidence/"events.jsonl").resolve():p.error("--log must not overwrite canonical events.jsonl")
        with Lab(live,args.bridge_binary) as lab:
            lab.accept_controls=False;srv=None
            try:
                if args.serve or args.interactive or args.once:
                    from dashboard.server import start
                    srv=start(lab,0 if args.once and args.port==8080 else args.port)
                    url=f"http://127.0.0.1:{srv.server_address[1]}"
                    print(f"Dashboard: {url}",flush=True)
                    local=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    with local.open(url+"/api/state",timeout=2) as req:
                        assert json.load(req)["simulation_only"]
                if args.start_delay:time.sleep(max(0,min(args.start_delay,30)))
                results=run_demo(lab,max(0,min(args.pause,.50)),short=args.short,supplemental_freeze=not args.short)
                with lab.cv:lab.scenario_results=results
                if not args.interactive:lab.close()
                with lab.cv:
                    snapshot=lab.snapshot();snapshot["events"]=lab.all_events()
                    captured=lab.all_events()
                (evidence/"events.jsonl").write_text("".join(json.dumps(e,separators=(",",":"),allow_nan=False)+"\n" for e in captured))
                (evidence/"scenario-results.json").write_text(json.dumps(results,indent=2)+"\n")
                from dashboard.server import write_offline
                write_offline(snapshot,evidence)
                from simulator.evidence import generate_report
                generate_report(evidence,require_all=not args.short)
                total=4 if args.short else 7
                required=[r for r in results if not r.get("supplemental")]
                if len(required)!=total or not all(r["passed"] for r in results):raise RuntimeError("required scenario failed")
                print(f"SCENARIOS {len(required)}/{total} PASSED",flush=True)
                print(f"Evidence and SHA-256 manifest: {evidence.name}/report.html",flush=True)
                if srv and not args.once:
                    lab.accept_controls=bool(args.interactive)
                    print("Dashboard remains available on localhost; Ctrl+C stops it.",flush=True)
                    try:
                        while True:time.sleep(1)
                    except KeyboardInterrupt:pass
            finally:
                if srv:srv.shutdown();srv.server_close()
if __name__=="__main__": main()
