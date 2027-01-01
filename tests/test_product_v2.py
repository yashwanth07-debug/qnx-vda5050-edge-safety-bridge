import unittest,json,time,tempfile,datetime,subprocess
from pathlib import Path
from simulator.protocol import ROOT,normalize_order,normalize_instant_actions,ROBOT
from simulator.supervisor import Lab
from simulator.fleet_manager_simulator.fleet import create_order
from simulator.transport import LocalJSONTransport,StdioTransport,MQTTTransport
from simulator.scenario_runner.run import run_demo
from simulator.supervision import RestartPolicy
class ModelTests(unittest.TestCase):
    def test_valid_target_position(self):
        o=create_order(1,"valid");o["nodes"][-1]["nodePosition"]={"x":2,"y":0,"mapId":"warehouse-demo"}
        self.assertIn("pack",normalize_order(o))
    def test_untrusted_target_position(self):
        o=create_order(1,"valid");o["nodes"][-1]["nodePosition"]={"x":200,"y":0,"mapId":"warehouse-demo"}
        with self.assertRaisesRegex(ValueError,"map"):normalize_order(o)
    def test_local_json_transport(self):
        o=create_order(1,"valid");self.assertEqual(LocalJSONTransport().decode(json.dumps(o)),normalize_order(o))
    def test_stdio_transport(self):
        o=create_order(1,"valid");self.assertEqual(StdioTransport().decode(json.dumps(o).encode()),normalize_order(o))
    def test_mqtt_explicit_unavailable(self):
        with self.assertRaises(NotImplementedError):MQTTTransport().decode("{}")
    def test_restart_policy_exponential_and_exhaustion(self):
        p=RestartPolicy(2,150)
        self.assertTrue(p.schedule(1,"crash"));self.assertAlmostEqual(p.due,1.15);self.assertFalse(p.ready(1.1));p.consume()
        self.assertTrue(p.schedule(2,"crash"));self.assertAlmostEqual(p.due,2.3);p.consume()
        self.assertFalse(p.schedule(3,"crash"));self.assertTrue(p.exhausted)
class ProductLiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.lab=Lab(Path(self.tmp.name)/"events.jsonl")
        self.lab.wait(lambda e:e.get("source")=="bridge" and e.get("safety_state")=="READY" and e.get("fleet_ok") and e.get("robot_ok"))
    def tearDown(self):self.lab.close();self.tmp.cleanup()
    def find(self,reason,after=0,source="bridge"):
        return self.lab.wait(lambda e:e.get("source")==source and e.get("reason_code")==reason,after)
    def accepted(self):
        n=self.lab.count();self.lab.call("order","valid");return self.find("ORDER_ACCEPTED",n)
    def stopped(self,after):
        return self.lab.wait(lambda e:e.get("source")=="robot" and e.get("speed_mm_s")==0,after)
    def restart_once(self):
        n=self.lab.count();old=self.lab.generation;self.lab.call("kill_robot")
        self.find("ROBOT_PROCESS_EXIT",n)
        e=self.lab.wait(lambda x:x.get("event")=="restart_verified" and x.get("generation")==old+1,n)
        self.assertEqual(self.lab.snapshot()["bridge"]["state"],"SAFE_STOP")
        return e
    def test_transition_lifecycle(self):
        e=self.accepted();self.assertEqual((e["previous_state"],e["new_state"]),("READY","MOVING"))
        n=self.lab.count();self.lab.call("order","speed");e=self.find("UNSAFE_SPEED",n)
        self.assertEqual((e["previous_state"],e["new_state"]),("MOVING","HOLD"));self.assertEqual(e["decision"],"REJECT")
        self.stopped(n);n=self.lab.count();self.lab.call("recover")
        self.find("RECOVERY_CHECKING",n);r=self.find("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",n);self.assertEqual(r["new_state"],"READY")
    def test_rejection_metadata(self):
        n=self.lab.count();self.lab.call("order","late");r=self.find("LATE_COMMAND",n)
        for field in ("event_id","timestamp","robot_id","order_id","policy_rule","human_reason","previous_state","new_state","policy_version","build_identifier","source_component"):self.assertTrue(r[field],field)
        self.assertGreater(r["command_age_ms"],2200);self.assertEqual(r["robot_id"],"sim-001")
    def test_duplicate_not_only_previous(self):
        for h in (1,2):
            o=create_order(h,"zone");n=self.lab.count();self.lab.call("raw",normalize_order(o));self.find("RESTRICTED_ZONE",n)
        o=create_order(3,"valid");o["orderId"]="order-1";n=self.lab.count();self.lab.call("raw",normalize_order(o));self.find("REPEATED_ORDER_ID",n)
    def test_out_of_order_header(self):
        n=self.lab.count();self.lab.call("raw",normalize_order(create_order(9,"zone")));self.find("RESTRICTED_ZONE",n)
        n=self.lab.count();self.lab.call("raw",normalize_order(create_order(8,"valid")));self.find("NON_MONOTONIC_HEADER",n)
    def test_rate_limited_order_stream(self):
        n=self.lab.count()
        for _ in range(25):self.lab.call("raw","ORDER malformed")
        self.find("RATE_LIMIT",n)
    def test_malformed_json_preserved(self):
        n=self.lab.count();self.lab.call("input_json",'{"nodes":[],"nodes":[]}')
        self.find("INVALID_JSON",n)
        e=self.lab.wait(lambda x:x.get("event")=="invalid_input",n);self.assertIn("nodes",e["raw"])
    def test_large_input_rejected(self):
        n=self.lab.count();self.lab.call("input_json","x"*17000);self.find("INPUT_SIZE_LIMIT",n,"fleet")
        self.find("INVALID_JSON",n)
    def test_malformed_order_fields_preserved(self):
        n=self.lab.count();o=create_order(1,"valid");o["nodes"][0]["extraUnknown"]="kept"
        self.lab.call("input_json",json.dumps(o));self.find("INVALID_JSON",n)
        e=self.lab.wait(lambda x:x.get("event")=="order_json",n);self.assertEqual(e["order"]["nodes"][0]["extraUnknown"],"kept")
    def test_healthy_no_restart(self):
        time.sleep(.35);self.assertEqual(self.lab.restart.count,0);self.assertTrue(self.lab.snapshot()["bridge"]["robot_ok"])
    def test_freeze_restarts_only_owned_process(self):
        a=self.accepted();old=self.lab.generation
        self.lab.call("freeze_robot");self.find("ROBOT_HEARTBEAT_TIMEOUT",a["index"])
        self.find("HEARTBEAT_MISSED_OR_FROZEN",a["index"],"supervisor")
        e=self.lab.wait(lambda x:x.get("event")=="restart_verified" and x.get("generation")==old+1,a["index"]);self.assertEqual(e["restart_count"],1)
        self.assertEqual(self.lab.snapshot()["bridge"]["state"],"SAFE_STOP")
    def test_repeat_crashes_exhaust_budget(self):
        self.restart_once();self.restart_once();n=self.lab.count();self.lab.call("kill_robot")
        self.find("RESTART_LIMIT_EXCEEDED",n,"supervisor");time.sleep(.4)
        snap=self.lab.snapshot();self.assertEqual(snap["bridge"]["restart_count"],2);self.assertEqual(snap["bridge"]["watchdog_status"],"LIMIT_REACHED")
        self.assertNotIn("robot",self.lab.procs)
        n=self.lab.count();self.lab.call("recover");self.find("ROBOT_HEARTBEAT_TIMEOUT",n)
        self.assertEqual(self.lab.snapshot()["bridge"]["state"],"SAFE_STOP")
    def test_recovery_after_restart_needs_fresh_order(self):
        e=self.restart_once();n=self.lab.count();self.lab.call("recover")
        r=self.find("RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED",n);self.assertEqual(r["new_state"],"READY")
        self.accepted()
    def test_slow_mode(self):
        self.lab.call("robot","behavior slow");n=self.lab.count();self.accepted()
        r=self.lab.wait(lambda e:e.get("source")=="robot" and e.get("behavior")=="slow" and e.get("speed_mm_s")==250,n)
        self.assertEqual(r["target_position"],2)
    def test_stuck_mode_causes_stop(self):
        self.lab.call("robot","behavior stuck");a=self.accepted()
        e=self.find("MOTION_STALLED",a["index"]);self.assertEqual(e["state"],"SAFE_STOP")
    def test_simulated_position_and_publish(self):
        a=self.accepted();self.lab.wait(lambda e:e.get("source")=="robot" and e.get("position",0)>0,a["index"])
        s=self.lab.snapshot();self.assertGreater(s["robot"]["position"],0);self.assertEqual(s["robot"]["target_position"],2);self.assertEqual(s["published"]["state"]["serialNumber"],"sim-001")
    def test_instant_pause_does_not_resume(self):
        a=self.accepted();o={"headerId":1,"timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z"),"version":"2.1.0","manufacturer":"demo","serialNumber":"sim-001","actions":[{"actionId":"pause-1","actionType":"startPause","blockingType":"HARD"}]}
        self.lab.call("instant",o);r=self.find("INSTANT_PAUSE",a["index"]);self.assertEqual(r["decision"],"HOLD")
        self.stopped(r["index"]);n=self.lab.count();self.lab.call("instant",o);self.find("INVALID_JSON",n)
    def test_invalid_instant_action(self):
        o={"headerId":1,"timestamp":datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z"),"version":"2.1.0","manufacturer":"demo","serialNumber":"sim-001","actions":[{"actionId":"x","actionType":"lift","blockingType":"HARD"}]}
        with self.assertRaises(ValueError):normalize_instant_actions(o)
    def test_reset_is_logged_and_stopped(self):
        a=self.accepted();n=self.lab.count();self.lab.call("reset")
        self.find("OPERATOR_RESET",n,"scenario")
        self.lab.wait(lambda e:e.get("safety_state")=="READY",n)
        self.stopped(n);self.assertNotEqual(self.lab.snapshot()["bridge"]["state"],"PASS")
    def test_repeat_demo_deterministic_decision_codes(self):
        # Compare actual reason signatures, excluding wall-clock and process IDs.
        def signature(lab):
            result=run_demo(lab);return [(r["scenario"],tuple(lab.events[i-1].get("reason") or lab.events[i-1].get("event") for i in r["evidence_event_indices"])) for r in result]
        x=signature(self.lab)
        with Lab(Path(self.tmp.name)/"repeat.jsonl") as other:self.assertEqual(x,signature(other))
if __name__=="__main__":unittest.main()
