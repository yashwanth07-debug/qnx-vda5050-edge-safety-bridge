import unittest,time,tempfile,subprocess,json,urllib.request,threading,os
from pathlib import Path
from simulator.protocol import normalize_order,strict_load,ROOT
from simulator.fleet_manager_simulator.fleet import create_order
from simulator.supervisor import Lab
from simulator.scenario_runner.run import run_demo
from dashboard.server import start,TEMPLATE
class ProtocolTests(unittest.TestCase):
    def test_normalization(self):
        s=normalize_order(create_order(1,"valid"))
        self.assertTrue(s.startswith("ORDER 1 "));self.assertIn(" dock 0 1 0 aisle 2 1 0 pack 4 1 0",s)
    def test_bad_json_duplicate_key(self):
        with self.assertRaises(ValueError):strict_load('{"nodes":[],"nodes":[]}')
    def test_bad_json_nan(self):
        with self.assertRaises(ValueError):strict_load('{"speed": NaN}')
    def test_target_mismatch(self):
        o=create_order(1,"valid");o["serialNumber"]="other"
        with self.assertRaises(ValueError):normalize_order(o)
    def test_fractional_speed_unrepresentable(self):
        o=create_order(1,"valid");o["edges"][0]["maxSpeed"]=.1234
        with self.assertRaises(ValueError):normalize_order(o)
    def test_unknown_fields(self):
        o=create_order(1,"valid");o["nodes"][0]["zone"]="allowed"
        with self.assertRaises(ValueError):normalize_order(o)
    def test_non_boolean(self):
        o=create_order(1,"valid");o["nodes"][0]["released"]=1
        with self.assertRaises(ValueError):normalize_order(o)
    def test_non_utc_timestamp(self):
        o=create_order(1,"valid");o["timestamp"]="2026-01-01"
        with self.assertRaises(ValueError):normalize_order(o)
    def test_parameter_action_unsupported(self):
        o=create_order(1,"valid");o["nodes"][0]["actions"]=[{"actionId":"x","actionType":"noop","blockingType":"NONE","actionParameters":[{}]}]
        with self.assertRaises(ValueError):normalize_order(o)
    def test_invalid_policy(self):
        p=subprocess.run([str(ROOT/"qnx/bridge-linux"),"9000","2200","25","900","650","dock"],capture_output=True)
        self.assertEqual(p.returncode,2)
class LiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.lab=Lab(Path(self.tmp.name)/"events.jsonl")
        self.lab.wait(lambda e:e.get("source")=="bridge" and e.get("fleet_ok") and e.get("robot_ok"))
    def tearDown(self):self.lab.close();self.tmp.cleanup()
    def reason(self,r,after=0,state=None):
        return self.lab.wait(lambda e:e.get("source")=="bridge" and e.get("reason")==r and (state is None or e.get("state")==state),after)
    def raw_order(self,o):
        n=self.lab.count();self.lab.call("raw",normalize_order(o));return n
    def accepted(self):
        n=self.lab.count();self.lab.call("order","valid");return self.reason("ORDER_ACCEPTED",n,"PASS")
    def test_seven_scenarios(self):
        results=run_demo(self.lab);self.assertEqual(len(results),7)
    def test_sequence(self):
        n=self.lab.count();self.lab.call("order","sequence");self.reason("INVALID_EDGE_SEQUENCE",n,"REJECT")
    def test_future(self):
        n=self.lab.count();self.lab.call("order","future");self.reason("FUTURE_TIMESTAMP",n,"REJECT")
    def test_replay(self):
        self.accepted();n=self.raw_order(create_order(1,"valid"));e=self.reason("NON_MONOTONIC_HEADER",n,"REJECT");self.assertEqual(e["speed_mm_s"],0)
    def test_no_live_order_replacement(self):
        self.accepted();n=self.raw_order(create_order(2,"valid"));self.reason("ORDER_ALREADY_ACTIVE",n,"REJECT")
    def test_repeated_order_id(self):
        self.accepted();o=create_order(2,"valid");o["orderId"]="order-1";self.reason("REPEATED_ORDER_ID",self.raw_order(o),"REJECT")
    def test_unknown_action(self):
        o=create_order(1,"valid");o["nodes"][0]["actions"]=[{"actionId":"a","actionType":"lift","blockingType":"HARD"}]
        self.reason("UNSUPPORTED_ACTION",self.raw_order(o),"REJECT")
    def test_allowed_noop(self):
        o=create_order(1,"valid");o["nodes"][0]["actions"]=[{"actionId":"a","actionType":"noop","blockingType":"NONE"}]
        self.reason("ORDER_ACCEPTED",self.raw_order(o),"PASS")
    def test_duplicate_action(self):
        o=create_order(1,"valid");a={"actionId":"dup","actionType":"noop","blockingType":"NONE"};o["nodes"][0]["actions"]=[a];o["edges"][0]["actions"]=[a]
        self.reason("DUPLICATE_ACTION",self.raw_order(o),"REJECT")
    def test_edge_topology(self):
        o=create_order(1,"valid");o["edges"][0]["endNodeId"]="pack"
        self.reason("INVALID_EDGE_TOPOLOGY",self.raw_order(o),"REJECT")
    def test_unreleased(self):
        o=create_order(1,"valid");o["nodes"][1]["released"]=False
        self.reason("INVALID_NODE_SEQUENCE",self.raw_order(o),"REJECT")
    def test_order_update_unsupported(self):
        o=create_order(1,"valid");o["orderUpdateId"]=1;self.reason("ORDER_UPDATE_UNSUPPORTED",self.raw_order(o),"REJECT")
    def test_stale_active(self):
        a=self.accepted();self.reason("COMMAND_STALE",a["index"],"SAFE_STOP")
    def test_robot_heartbeat_timeout(self):
        a=self.accepted();self.lab.call("robot","pause 1");self.reason("ROBOT_HEARTBEAT_TIMEOUT",a["index"],"SAFE_STOP")
    def test_emergency_stop(self):
        a=self.accepted();self.lab.call("robot","estop 1");e=self.reason("EMERGENCY_STOP",a["index"],"SAFE_STOP")
        n=self.lab.count();self.lab.call("recover");self.reason("EMERGENCY_STOP",n,"SAFE_STOP")
        self.assertTrue(e["latched"])
    def test_low_battery(self):
        a=self.accepted();self.lab.call("robot","battery 5");self.reason("LOW_BATTERY",a["index"],"SAFE_STOP")
    def test_blocked_zone(self):
        a=self.accepted();self.lab.call("robot","blocked aisle");self.reason("BLOCKED_ZONE",a["index"],"SAFE_STOP")
    def test_invalid_robot_state(self):
        a=self.accepted();self.lab.call("robot","mode FAULT");self.reason("INVALID_ROBOT_STATE",a["index"],"SAFE_STOP")
    def test_malformed_order(self):
        n=self.lab.count();self.lab.call("raw","ORDER nope");self.reason("MALFORMED_ORDER",n,"REJECT")
    def test_bad_robot_generation(self):
        n=self.lab.count();self.lab.call("raw","ROBOT 999 READY 100 0 none");self.reason("STALE_PROCESS_GENERATION",n)
    def test_dashboard_http(self):
        http=start(self.lab,0)
        try:
            url=f"http://127.0.0.1:{http.server_address[1]}"
            local=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with local.open(url+"/",timeout=2) as r:
                self.assertEqual(r.status,200);self.assertIn(b"VDA5050 Safety Bridge",r.read())
            with local.open(url+"/api/state",timeout=2) as r:
                data=json.load(r);self.assertTrue(data["simulation_only"]);self.assertTrue(data["bridge"]["robot_ok"])
            a=self.accepted()
            with local.open(url+"/api/state",timeout=2) as r:self.assertEqual(json.load(r)["bridge"]["state"],"PASS")
        finally:http.shutdown();http.server_close()
if __name__=="__main__":unittest.main()
