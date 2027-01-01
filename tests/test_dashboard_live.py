"""End-to-end local HTTP controls with native C bridge and owned robot subprocesses."""
from pathlib import Path
import csv
import hashlib
import io
import json
import zipfile
import re
import tempfile
import time
import unittest
import urllib.request

from dashboard.server import start
from simulator.supervisor import Lab

class NativeDashboardControlsTest(unittest.TestCase):
    def test_interactive_control_and_freeze_reset(self):
        """POSTs actuate only the isolated simulation, with native decisions and a safe verified restart."""
        with tempfile.TemporaryDirectory() as tmp, Lab(Path(tmp)/"events.jsonl") as lab:
            lab.accept_controls=True
            server=start(lab,0)
            try:
                url=f"http://127.0.0.1:{server.server_address[1]}"
                client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                page=client.open(url,timeout=3).read().decode("utf-8")
                token=re.search(r'id="bridgeCsrf" content="([^"]+)"',page).group(1)
                def command(name):
                    req=urllib.request.Request(url+"/api/action",data=json.dumps({"action":name}).encode(),
                          headers={"Content-Type":"application/json","Origin":url,"X-Bridge-CSRF":token})
                    with client.open(req,timeout=4) as response:
                        self.assertEqual(response.status,202,name)
                        result=json.load(response)
                        self.assertEqual(result["status"],"submitted")
                    return result
                def native(reason,after):
                    return lab.wait(lambda e:e.get("source")=="bridge" and e.get("reason")==reason,after,timeout=4)
                def ready(after):
                    return lab.wait(lambda e:e.get("source")=="bridge" and e.get("fleet_ok") and e.get("robot_ok") and e.get("safety_state")=="READY",after,timeout=4)
                ready(0)
                a=lab.count();command("valid_order");accepted=native("ORDER_ACCEPTED",a)
                self.assertEqual(accepted.get("decision"),"ACCEPT")
                lab.wait(lambda e:e.get("source")=="robot" and e.get("speed_mm_s",0)>0,a,timeout=3)
                b=lab.count();command("unsafe_speed");rejected=native("UNSAFE_SPEED",b)
                self.assertEqual(rejected.get("decision"),"REJECT")
                self.assertEqual(rejected.get("state"),"REJECT")
                lab.wait(lambda e:e.get("source")=="robot" and e.get("speed_mm_s")==0,b,timeout=3)
                c=lab.count();command("recover");native("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",c);ready(c)
                # Clear the local dashboard rate window while stopped, not during a motion lease.
                for action,reason in [("restricted_zone","RESTRICTED_ZONE"),("late_order","LATE_COMMAND")]:
                    time.sleep(1.02)
                    start_index=lab.count();command(action);answer=native(reason,start_index)
                    self.assertEqual(answer["decision"],"REJECT")
                    self.assertTrue(answer["human_reason"])
                    self.assertTrue(answer["policy_rule"])
                    if action=="late_order":self.assertGreater(answer["command_age_ms"],2200)
                    lab.wait(lambda e:e.get("source")=="robot" and e.get("speed_mm_s")==0,start_index,timeout=3)
                    recover_index=lab.count();command("recover");native("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",recover_index);ready(recover_index)
                time.sleep(1.02)
                d=lab.count();command("valid_order");native("ORDER_ACCEPTED",d)
                lab.wait(lambda e:e.get("source")=="robot" and e.get("speed_mm_s",0)>0,d,timeout=3)
                e0=lab.count();command("disconnect_fleet");stop=native("FLEET_TIMEOUT",e0)
                self.assertEqual(stop.get("state"),"SAFE_STOP")
                lab.wait(lambda e:e.get("source")=="robot" and e.get("speed_mm_s")==0,e0,timeout=3)
                f=lab.count();command("reconnect_fleet")
                lab.wait(lambda e:e.get("source")=="bridge" and e.get("fleet_ok") and e.get("robot_ok"),f,timeout=4)
                r0=lab.count();command("recover");native("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",r0);ready(r0)
                # Crash while moving, observe native fail-safe and verified replacement.
                time.sleep(1.02)
                a=lab.count();command("valid_order");native("ORDER_ACCEPTED",a)
                lab.wait(lambda e:e.get("source")=="robot" and e.get("speed_mm_s",0)>0,a,timeout=3)
                crash=lab.count();prior=lab.generation;command("crash_robot")
                fault=native("ROBOT_PROCESS_EXIT",crash)
                self.assertEqual(fault["state"],"SAFE_STOP")
                lab.wait(lambda e:e.get("event")=="restart" and e.get("reason")=="INJECTED_PROCESS_CRASH",crash,timeout=4)
                lab.wait(lambda e:e.get("event")=="restart_verified" and e.get("generation")==prior+1,crash,timeout=5)
                lab.wait(lambda e:e.get("source")=="bridge" and e.get("robot_ok") and e.get("generation")==prior+1,crash,timeout=4)
                lab.wait(lambda e:e.get("source")=="robot" and e.get("generation")==prior+1 and e.get("speed_mm_s")==0,crash,timeout=4)
                self.assertEqual(lab.snapshot()["robot"]["speed_mm_s"],0)
                recover_at=lab.count();command("recover");native("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",recover_at);ready(recover_at)
                # Freeze the actual simulator subprocess. Restart must verify fresh identity and heartbeat.
                g=lab.count();prior=lab.generation
                command("freeze_robot")
                unresponsive=lab.wait(lambda e:e.get("event")=="process_unresponsive",g,timeout=4)
                self.assertEqual(unresponsive["reason"],"HEARTBEAT_MISSED_OR_FROZEN")
                lab.wait(lambda e:e.get("event")=="process_freeze" and e.get("reason")=="INJECTED_FREEZE",g,timeout=4)
                restarted=lab.wait(lambda e:e.get("event")=="restart_verified" and e.get("generation")==prior+1,g,timeout=5)
                self.assertEqual(restarted.get("reason"),"RESTART_HEARTBEAT_VERIFIED")
                lab.wait(lambda e:e.get("source")=="bridge" and e.get("robot_ok") and e.get("generation")==prior+1,g,timeout=4)
                lab.wait(lambda e:e.get("source")=="robot" and e.get("generation")==prior+1 and e.get("speed_mm_s")==0,g,timeout=4)
                status=lab.snapshot()
                self.assertEqual(status["bridge"]["state"],"SAFE_STOP")
                self.assertEqual(status["robot"]["speed_mm_s"],0)
                z=lab.count();command("reset_simulation")
                lab.wait(lambda e:e.get("event")=="reset" and e.get("reason")=="OPERATOR_RESET",z,timeout=4)
                ready(z)
                with client.open(url+"/api/state",timeout=3) as response: data=json.load(response)
                self.assertTrue(data["simulation_only"])
                self.assertTrue(data["accept_controls"])
                self.assertEqual(data["bridge"]["safety_state"],"READY")
                self.assertGreater(data["total_events"],z)
                self.assertGreaterEqual(data["summary"]["restarts"],1)
                self.assertGreaterEqual(data["summary"]["rejected"],3)
                # One ZIP transaction is the consistent version of all exported artifacts.
                with client.open(url+"/exports/evidence.zip",timeout=3) as response: bundle=response.read()
                with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
                    snap=json.loads(archive.read("snapshot.json"))
                    rows=list(csv.DictReader(io.StringIO(archive.read("events.csv").decode())))
                    html=archive.read("report.html").decode()
                    embedded=json.loads(re.search(r'<script id="offline-data" type="application/json">([\s\S]*?)</script>',html).group(1))
                    self.assertEqual(embedded,snap)
                    self.assertEqual(len(rows),snap["total_events"])
                    self.assertEqual([json.loads(row["payload_json"]) for row in rows],snap["events"])
                    for line in archive.read("manifest.sha256").decode().splitlines():
                        digest,name=line.split("  ")
                        self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(),digest,name)
                events=snap["events"]
                for reason in ["ORDER_ACCEPTED","UNSAFE_SPEED","RESTRICTED_ZONE","LATE_COMMAND","FLEET_TIMEOUT","RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED","INJECTED_PROCESS_CRASH","HEARTBEAT_MISSED_OR_FROZEN","OPERATOR_RESET"]:
                    self.assertTrue(any(e.get("reason_code")==reason for e in events),reason)
                count=lambda field,value: sum(e.get(field)==value for e in events)
                expect=dict(total_commands=count("event","command_received"),accepted=count("decision","ACCEPT"),rejected=count("decision","REJECT"),held=count("decision","HOLD"),safe_stops=count("decision","SAFE_STOP"),restarts=count("event","restart"),recoveries=count("event","recovery"),failed_recoveries=count("event","recovery_denied")+count("event","restart_limit_exceeded"))
                self.assertEqual(snap["summary"],expect)
                for endpoint in ["snapshot.json","report.html","events.csv"]:
                    with client.open(url+"/exports/"+endpoint,timeout=3) as response:self.assertTrue(response.read(),endpoint)
            finally:
                server.shutdown();server.server_close()

if __name__=="__main__":
    unittest.main()
