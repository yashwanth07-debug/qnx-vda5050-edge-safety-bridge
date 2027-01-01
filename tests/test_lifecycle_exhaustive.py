"""Native transition matrix and additional restart/freeze lifecycle tests."""
import unittest,tempfile,subprocess,time
from pathlib import Path
from simulator.protocol import ROOT
from simulator.supervisor import Lab
from simulator.scenario_runner.run import run_demo
class MatrixTests(unittest.TestCase):
    def test_all_64_native_transitions_and_fail_closed_behavior(self):
        # Assert the complete specified transition matrix independently of C.
        names=["INIT","READY","MOVING","HOLD","SAFE_STOP","FAULT","RECOVERING","OFFLINE"]
        allowed={
            "INIT":{"INIT","READY","OFFLINE","HOLD","FAULT","SAFE_STOP"},
            "READY":{"READY","MOVING","HOLD","SAFE_STOP","OFFLINE","FAULT","RECOVERING"},
            "MOVING":{"MOVING","HOLD","SAFE_STOP","FAULT"},
            "HOLD":{"HOLD","RECOVERING","SAFE_STOP","FAULT","OFFLINE"},
            "SAFE_STOP":{"SAFE_STOP","RECOVERING","FAULT"},
            "FAULT":{"FAULT","RECOVERING","SAFE_STOP"},
            "RECOVERING":{"RECOVERING","READY","HOLD","SAFE_STOP","FAULT"},
            "OFFLINE":{"OFFLINE","READY","HOLD","SAFE_STOP","RECOVERING","FAULT"}}
        code=r'''
#include "bridge.h"
#include <stdio.h>
#include <string.h>
static int failures;
void bridge_event(Bridge *b,const char *event,const char *reason){
 if(!strcmp(event,"transition_rejected")&&!strcmp(reason,"INVALID_SAFETY_TRANSITION")&&b->state==SAFE_STOP&&b->phase==FAULT)failures++;
}
int main(void){
 for(int a=0;a<8;a++)for(int c=0;c<8;c++){
  Bridge b={0};b.phase=(Phase)a;b.state=PASS;b.speed=500;b.lease_until=100;b.latch=0;
  failures=0;int permitted=set_phase(&b,(Phase)c);
  printf("%d %d %d %d %d %d %d\n",a,c,permitted,b.phase,b.state,b.speed,failures);
 }
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"matrix.c";f.write_text(code);out=Path(tmp)/"matrix"
            subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-I",str(ROOT/"qnx"),str(f),str(ROOT/"qnx/state_machine.c"),"-o",str(out)],check=True,capture_output=True)
            rows=subprocess.check_output([str(out)],text=True).splitlines()
        self.assertEqual(len(rows),64)
        for row in rows:
            a,c,permitted,phase,state,speed,failures=map(int,row.split())
            with self.subTest(old=names[a],new=names[c]):
                valid=names[c] in allowed[names[a]]
                self.assertEqual(bool(permitted),valid)
                if valid:self.assertEqual(phase,c);self.assertEqual(failures,0)
                else:self.assertEqual((phase,state,speed,failures),(5,3,0,1))
class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.lab=Lab(Path(self.tmp.name)/"events.jsonl")
        self.lab.wait(lambda e:e.get("source")=="bridge" and e.get("safety_state")=="READY")
    def tearDown(self):self.lab.close();self.tmp.cleanup()
    def find(self,pred,n=0):return self.lab.wait(pred,n)
    def test_all_eight_lifecycle_states_observed(self):
        res=run_demo(self.lab,supplemental_freeze=True)
        self.assertEqual(len([x for x in res if not x.get("supplemental")]),7)
        self.assertTrue(res[-1]["scenario"]=="H" and res[-1]["passed"])
        states={e.get("safety_state") for e in self.lab.events if e["source"]=="bridge"}
        self.assertTrue({"INIT","READY","MOVING","HOLD","SAFE_STOP","FAULT","RECOVERING","OFFLINE"}<=states,states)
        for e in self.lab.events:
            if e["source"]=="bridge":
                self.assertIsNotNone(e["previous_state"]);self.assertEqual(e["new_state"],e["safety_state"])
    def test_repeated_freezes_and_backoff_limit(self):
        for i in range(2):
            n=self.lab.count();pid=self.lab.call("freeze_robot")
            f=self.find(lambda e:e.get("event")=="process_freeze" and e.get("pid")==pid,n);self.assertTrue(f["process_alive"])
            missed=self.find(lambda e:e.get("event")=="process_unresponsive" and e.get("pid")==pid,n)
            sched=self.find(lambda e:e.get("event")=="restart_scheduled",missed["index"])
            retry=self.find(lambda e:e.get("event")=="restart",sched["index"])
            verified=self.find(lambda e:e.get("event")=="restart_verified",retry["index"])
            self.assertGreaterEqual(retry["elapsed_ms"]-sched["elapsed_ms"],sched["backoff_ms"]-3)
            self.assertEqual(sched["backoff_ms"],150*(2**i));self.assertEqual(verified["restart_count"],i+1)
            self.assertEqual(self.lab.snapshot()["bridge"]["state"],"SAFE_STOP")
        n=self.lab.count();self.lab.call("freeze_robot")
        self.find(lambda e:e.get("event")=="restart_limit_exceeded",n);time.sleep(.35)
        self.assertNotIn("robot",self.lab.procs)
        self.assertEqual(self.lab.restart.count,2)
    def test_operator_reset_restarts_session_budget(self):
        n=self.lab.count();self.lab.call("kill_robot");self.find(lambda e:e.get("event")=="restart_verified",n)
        self.assertEqual(self.lab.restart.count,1)
        n=self.lab.count();self.lab.call("reset")
        self.find(lambda e:e.get("safety_state")=="READY",n)
        self.assertEqual(self.lab.restart.count,0);self.assertEqual(self.lab.snapshot()["bridge"]["state"],"HOLD")
    def test_recovery_denied_after_emergency_stop(self):
        n=self.lab.count();self.lab.call("order","valid");self.find(lambda e:e.get("reason")=="ORDER_ACCEPTED",n)
        self.lab.call("robot","estop 1");e=self.find(lambda e:e.get("reason")=="EMERGENCY_STOP" and e.get("event")=="watchdog",n)
        self.lab.call("recover")
        denied=self.find(lambda e:e.get("event")=="recovery_denied" and e.get("reason")=="EMERGENCY_STOP",e["index"])
        self.assertEqual(denied["new_state"],"SAFE_STOP")
        self.assertEqual(self.lab.snapshot()["bridge"]["safety_state"],"SAFE_STOP")
