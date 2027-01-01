"""Host orchestration. Local owned subprocess pipes only; never a hardware interface."""
import collections,json, os, queue, selectors, signal, subprocess, sys, threading, time
from pathlib import Path
from .protocol import ROOT, POLICY, ROBOT, normalize_order, strict_load, policy_args, normalize_instant_actions
from .event_record import envelope,BUILD
from .supervision import RestartPolicy
from .robot_adapter import drive_message
from .transport import LocalJSONTransport

class Lab:
    def __init__(self, log=None, binary=None):
        self.log_path=Path(log or ROOT/"evidence/events.jsonl")
        self.log_path.parent.mkdir(parents=True,exist_ok=True)
        self.binary=Path(binary or ROOT/"qnx/bridge-linux")
        self.sel=selectors.DefaultSelector();self.procs={};self.buffers={}
        self.commands=queue.Queue(maxsize=64);self.cv=threading.Condition()
        self.events=[];self.scenario_results=None;self.state={};self.robot={};self.generation=0;self.header=0;self.running=True
        self.accept_controls=True;self.last_robot_seen=0.;self.await_restart_verification=False
        self.restart=RestartPolicy(POLICY["restart_limit"],POLICY["restart_backoff_ms"])
        self.last_instant_header=-1;self.instant_ids=set();self.transport=LocalJSONTransport()
        self.robot_dead_reason="PROCESS_EXIT";self.termination_requested=False;self.journal_full=False;self.stuck_since=None;self.scenario_name=None
        self.logs=self.log_path.open("w",encoding="utf-8", buffering=1)
        self.start_proc("bridge",[str(self.binary),*policy_args()])
        self.start_fleet();self.start_robot()
        self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def event(self,source,**data):
        with self.cv:
            if self.journal_full:return {"index":len(self.events)}
            if len(self.events)>=POLICY["event_limit"]-1:
                data={"event":"journal_limit","reason":"JOURNAL_LIMIT_SAFE_STOP","decision":"SAFE_STOP"}
                source="supervisor";self.journal_full=True;self.running=False
                self.write("robot","stop")
                self.state.update(state="SAFE_STOP",safety_state="FAULT",reason="JOURNAL_LIMIT_SAFE_STOP",speed_mm_s=0,latched=True)
            if data.get("event")=="marker":self.scenario_name=data.get("label")
            data.setdefault("scenario_name",self.scenario_name)
            data.setdefault("restart_count",self.restart.count)
            data.setdefault("heartbeat_age_ms",round((time.monotonic()-self.last_robot_seen)*1000) if self.last_robot_seen else None)
            proc=self.procs.get(source)
            item=envelope(len(self.events)+1,source,data,self.state,proc.pid if proc else None)
            self.events.append(item);self.logs.write(json.dumps(item,separators=(",",":"),allow_nan=False)+"\n")
            self.cv.notify_all()
            return item
    def start_proc(self,key,args):
        p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
        os.set_blocking(p.stdout.fileno(),False);os.set_blocking(p.stdin.fileno(),False)
        self.sel.register(p.stdout,selectors.EVENT_READ,key);self.procs[key]=p;self.buffers[key]=b""
        self.event("supervisor",event="spawn",process=key,pid=p.pid)
        return p
    def write(self,key,line):
        p=self.procs.get(key)
        if p is None or p.poll() is not None:return False
        try:
            data=(line+"\n").encode("ascii")
            if len(data)>4096:return False
            return os.write(p.stdin.fileno(),data)==len(data)
        except (BrokenPipeError,OSError,ValueError):return False
    def start_fleet(self):
        self.start_proc("fleet",[sys.executable,str(ROOT/"simulator/fleet_manager_simulator/fleet.py")])
    def start_robot(self):
        self.generation+=1;self.robot_dead_reason="PROCESS_EXIT";self.termination_requested=False;self.last_robot_seen=time.monotonic()
        self.start_proc("robot",[sys.executable,str(ROOT/"simulator/robot_simulator/robot.py"),str(self.generation)])
        self.write("bridge",f"PROC UP {self.generation}")
    def remove(self,key,terminate=False):
        p=self.procs.pop(key,None)
        if p is None:return
        try:self.sel.unregister(p.stdout)
        except (KeyError,ValueError):pass
        self.buffers.pop(key,None)
        if terminate and p.poll() is None:p.terminate()
        try:p.wait(.4)
        except subprocess.TimeoutExpired:p.kill();p.wait()
        p.stdin.close();p.stdout.close()
        self.event("supervisor",event="exit",process=key,pid=p.pid,returncode=p.returncode)
    def on_order(self,order):
        # Record original fields, including unsupported extensions, before strict validation.
        self.event("fleet",event="order_json",order=order)
        try:line=self.transport.decode(order)
        except (ValueError,KeyError,TypeError,RecursionError):
            line="INVALID"
        if not self.write("bridge",line):
            self.write("robot","stop");self.event("supervisor",event="input_delivery_failed",reason="COMMAND_PIPE_UNAVAILABLE")
    def on_line(self,key,line):
        try:m=strict_load(line)
        except (ValueError,TypeError,UnicodeError,RecursionError):
            self.event("supervisor",event="bad_message",process=key,reason="MALFORMED_JSON")
            self.write("bridge","INVALID");return
        if not isinstance(m,dict):self.write("bridge","INVALID");return
        if key=="bridge":
            with self.cv:self.state=m.copy()
            self.event(key,**m)
            if m["state"]=="PASS" and m["event"] in ("decision","heartbeat"):
                self.write("robot",drive_message(m))
            elif m["state"]!="PASS" or not m["fleet_ok"] or not m["robot_ok"] or m["estop"]:
                self.write("robot","stop")
        elif key=="fleet":
            if m.get("kind")=="heartbeat":self.write("bridge","FLEET")
            elif m.get("kind")=="order":self.on_order(m.get("order"))
        elif key=="robot" and m.get("kind")=="heartbeat":
            proc=self.procs.get("robot")
            if proc is None or m.get("pid")!=proc.pid or m.get("generation")!=self.generation:
                self.event("supervisor",event="stale_telemetry",reason="STALE_PROCESS_IDENTITY",process="robot",pid=m.get("pid"));return
            self.last_robot_seen=time.monotonic()
            with self.cv:self.robot=m.copy()
            self.event("robot",event="telemetry",**m)
            # Explicit synthetic stuck mode, no claim of real motion monitoring.
            if m.get("behavior")=="stuck" and self.state.get("state")=="PASS":
                if self.stuck_since is None:self.stuck_since=time.monotonic()
                elif time.monotonic()-self.stuck_since>=.45:self.write("bridge","STALL");self.stuck_since=None
            else:self.stuck_since=None
            self.write("bridge",f'ROBOT {m["generation"]} {m["mode"]} {m["battery"]} {int(m["estop"])} {m["blocked"]}')
            if self.await_restart_verification:
                if m["speed_mm_s"]==0 and m["mode"] in ("READY","IDLE") and not m["estop"] and m["battery"]>=POLICY["minimum_battery_percent"]:
                    self.await_restart_verification=False
                    self.event("supervisor",event="restart_verified",reason="RESTART_HEARTBEAT_VERIFIED",generation=self.generation,process="robot",pid=proc.pid,restart_count=self.restart.count)
                else:
                    self.await_restart_verification=False
                    self.robot_dead_reason="RESTART_VERIFICATION_FAILED";self.termination_requested=True;proc.kill()
    def schedule_restart(self,reason):
        self.write("robot","stop")
        self.write("bridge",f"PROC DOWN {self.generation}")
        self.await_restart_verification=False
        if self.restart.schedule(time.monotonic(),reason):
            self.event("supervisor",event="restart_scheduled",reason=reason,process="robot",generation=self.generation,restart_count=self.restart.count,restart_limit=self.restart.maximum,backoff_ms=int(self.restart.backoff_ms*2**self.restart.count))
        else:
            self.event("supervisor",event="restart_limit_exceeded",reason="RESTART_LIMIT_EXCEEDED",decision="SAFE_STOP",process="robot",generation=self.generation,restart_count=self.restart.count,restart_limit=self.restart.maximum)
    def supervise(self):
        p=self.procs.get("robot")
        if p is not None and not self.termination_requested and p.poll() is None and time.monotonic()-self.last_robot_seen>(POLICY["robot_heartbeat_timeout_ms"]+POLICY["robot_restart_grace_ms"])/1000:
            self.robot_dead_reason="HEARTBEAT_MISSED_OR_FROZEN";self.termination_requested=True
            self.event("supervisor",event="process_unresponsive",reason=self.robot_dead_reason,process="robot",pid=p.pid,generation=self.generation)
            p.kill()
        if self.restart.ready(time.monotonic()) and "robot" not in self.procs:
            self.restart.consume();self.await_restart_verification=True;reason=self.restart.reason
            try:
                self.start_robot()
                self.event("supervisor",event="restart",reason=reason,process="robot",generation=self.generation,pid=self.procs["robot"].pid,restart_count=self.restart.count,restart_limit=self.restart.maximum)
            except OSError:
                self.schedule_restart("SPAWN_FAILED")
    def loop(self):
        try:
            while self.running:
                # Finite commands per cycle, prevent command flood starving supervision.
                for _ in range(16):
                    try:action,args,answer=self.commands.get_nowait()
                    except queue.Empty:break
                    try:answer.put((True,self.handle(action,*args)))
                    except Exception as e:answer.put((False,str(e)))
                for key,p in list(self.procs.items()):
                    if p.poll() is None:continue
                    self.remove(key)
                    if key=="robot":self.schedule_restart(self.robot_dead_reason)
                    if key=="bridge":
                        self.write("robot","stop");previous=self.state.get("safety_state","INIT");self.state.update(state="SAFE_STOP",safety_state="FAULT",speed_mm_s=0,latched=True,reason="BRIDGE_PROCESS_EXIT");self.event("supervisor",event="fatal",reason="BRIDGE_PROCESS_EXIT",decision="SAFE_STOP",previous_state=previous,new_state="FAULT");self.running=False;break
                if not self.running:break
                self.supervise()
                for key,_ in self.sel.select(.025):
                    name=key.data
                    if name not in self.procs:continue
                    try:chunk=os.read(key.fileobj.fileno(),16384)
                    except BlockingIOError:continue
                    if not chunk:continue
                    buf=self.buffers[name]+chunk
                    while b"\n" in buf:
                        one,buf=buf.split(b"\n",1)
                        try:self.on_line(name,one.decode("utf-8","strict"))
                        except UnicodeError:self.write("bridge","INVALID")
                    if len(buf)>65536:
                        self.event("supervisor",event="input_overflow",process=name);self.write("bridge","INVALID");buf=b""
                    self.buffers[name]=buf
        except Exception as e:
            self.event("supervisor",event="fatal",reason=repr(e));self.write("robot","stop");self.running=False
        finally:
            for key in list(self.procs):self.remove(key,True)
            self.sel.close();self.logs.close()
    def handle(self,action,*args):
        if action=="order":
            if len(args)!=1 or args[0] not in ("valid","speed","zone","late","future","sequence"):raise ValueError("unknown scenario order")
            self.header+=1
            if not self.write("fleet",f"order {self.header} {args[0]}"):raise RuntimeError("fleet disconnected")
            return self.header
        if action=="instant":
            o=args[0];self.event("fleet",event="instant_json",order=o)
            try:
                msg=normalize_instant_actions(o);hid=o["headerId"];aid=o["actions"][0]["actionId"]
                if hid<=self.last_instant_header or aid in self.instant_ids or len(self.instant_ids)>=256:raise ValueError("duplicate or out-of-order instant action")
                self.last_instant_header=hid;self.instant_ids.add(aid)
            except (ValueError,KeyError,TypeError,RecursionError):msg="INVALID"
            return self.write("bridge",msg)
        if action=="input_json":
            raw=args[0]
            if not isinstance(raw,str) or len(raw)>16384: self.event("fleet",event="invalid_input",reason="INPUT_SIZE_LIMIT");return self.write("bridge","INVALID")
            try:o=strict_load(raw)
            except (ValueError,TypeError,RecursionError):self.event("fleet",event="invalid_input",reason="INVALID_JSON",raw=raw);return self.write("bridge","INVALID")
            self.on_order(o);return True
        if action=="recover":return self.write("bridge","RECOVER")
        if action=="disconnect":
            self.remove("fleet",True);self.event("scenario",event="fleet_disconnected");return True
        if action=="reconnect":
            if "fleet" not in self.procs:self.start_fleet()
            return True
        if action=="kill_robot":
            p=self.procs["robot"];self.robot_dead_reason="INJECTED_PROCESS_CRASH";self.termination_requested=True;p.kill();return p.pid
        if action=="freeze_robot":
            p=self.procs["robot"];p.send_signal(signal.SIGSTOP);self.event("scenario",event="process_freeze",reason="INJECTED_FREEZE",pid=p.pid,generation=self.generation,process_alive=p.poll() is None,signal="SIGSTOP");return p.pid
        if action=="robot":
            # Internal simulator controls; dashboard can only call explicit allowlisted commands.
            if len(args)!=1 or not isinstance(args[0],str) or len(args[0])>100 or "\n" in args[0]:raise ValueError("invalid simulation command")
            return self.write("robot",args[0])
        if action=="raw":
            # Native parser test hook, not exposed to HTTP.
            return self.write("bridge",args[0])
        if action=="mark":return self.event("scenario",event="marker",label=args[0])
        if action=="reset":
            self.write("robot","stop")
            self.event("scenario",event="reset",reason="OPERATOR_RESET")
            for key in list(self.procs):self.remove(key,True)
            self.state={};self.robot={};self.header=0;self.last_instant_header=-1;self.instant_ids.clear()
            self.restart=RestartPolicy(POLICY["restart_limit"],POLICY["restart_backoff_ms"]);self.await_restart_verification=False
            self.start_proc("bridge",[str(self.binary),*policy_args()]);self.start_fleet();self.start_robot()
            return True
        if action=="shutdown":self.running=False;return True
        raise ValueError(action)
    def call(self,action,*args):
        if not self.running:raise RuntimeError("lab stopped")
        answer=queue.Queue(1)
        try:self.commands.put_nowait((action,args,answer))
        except queue.Full:raise RuntimeError("command queue full")
        good,v=answer.get(timeout=3)
        if not good:raise RuntimeError(v)
        return v
    def wait(self,pred,after=0,timeout=4):
        end=time.monotonic()+timeout
        with self.cv:
            while True:
                for item in self.events[after:]:
                    if pred(item):return item
                if not self.running:raise RuntimeError("lab stopped")
                rem=end-time.monotonic()
                if rem<=0:raise TimeoutError(f"expected event not seen after {after}")
                self.cv.wait(rem)
    def count(self):
        with self.cv:return len(self.events)
    def snapshot(self):
        with self.cv:
            b=self.state.copy();r=self.robot.copy();n=int(time.monotonic()*1000)
            b.update(restart_count=self.restart.count,restart_limit=self.restart.maximum,watchdog_status="LIMIT_REACHED" if self.restart.exhausted else "RESTART_PENDING" if self.restart.due else "MONITORING")
            if self.running and r.get("heartbeat_monotonic_ms") is not None:b["heartbeat_age_ms"]=max(0,n-r["heartbeat_monotonic_ms"])
            r["heartbeat_age_ms"]=b.get("heartbeat_age_ms")
            if not b.get("robot_ok"):
                r["connection"]="OFFLINE";r["last_reported_speed_mm_s"]=r.get("speed_mm_s");r["speed_mm_s"]=None
            counts={"total_commands":sum(e.get("event")=="command_received" for e in self.events),"accepted":sum(e.get("decision")=="ACCEPT" for e in self.events),"rejected":sum(e.get("decision")=="REJECT" for e in self.events),"held":sum(e.get("decision")=="HOLD" for e in self.events),"safe_stops":sum(e.get("decision")=="SAFE_STOP" for e in self.events),"restarts":sum(e.get("event")=="restart" for e in self.events),"recoveries":sum(e.get("event")=="recovery" for e in self.events),"failed_recoveries":sum(e.get("event") in ("recovery_denied","restart_limit_exceeded") for e in self.events)}
            published={"state":{"serialNumber":ROBOT["serialNumber"],"orderId":r.get("current_order"),"driving":bool(r.get("speed_mm_s",0)),"batteryState":{"batteryCharge":r.get("battery")},"safetyState":b.get("safety_state")},"connection":{"connectionState":"ONLINE" if b.get("robot_ok") else "OFFLINE","serialNumber":ROBOT["serialNumber"]},"visualization":{"serialNumber":ROBOT["serialNumber"],"agvPosition":{"x":r.get("position"),"y":0,"mapId":ROBOT["mapId"]},"velocity":{"vx":(r.get("speed_mm_s") or 0)/1000}}}
            return {"bridge":b,"robot":r,"events":list(self.events[-1000:]),"total_events":len(self.events),"summary":counts,"published":published,"simulation_only":True,"running":self.running,"accept_controls":self.accept_controls and self.running,"scenario_results":self.scenario_results,"build_identifier":BUILD}
    def all_events(self):
        with self.cv:return list(self.events)
    def close(self):
        if self.running:
            try:self.call("shutdown")
            except RuntimeError:pass
        self.thread.join(3)
        if self.thread.is_alive():raise RuntimeError("supervisor failed to shut down")
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
