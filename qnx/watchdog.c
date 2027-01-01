#include "bridge.h"
#include <string.h>
void supervisor_event(Bridge *b,int up,int generation){
 b->robot=0;b->robot_ms=0;b->speed=0;b->lease_until=0;
 if(up){
  if(b->generation>0)stop_bridge(b,SAFE_STOP,FAULT);
  b->generation=generation;strcpy(b->mode,"UNKNOWN");bridge_event(b,"process_started","ROBOT_PROCESS_STARTED");
 }else{stop_bridge(b,SAFE_STOP,FAULT);bridge_event(b,"process_failed","ROBOT_PROCESS_EXIT");}
}
void bridge_tick(Bridge *b){
 int64_t now=mono_ms();
 int fo=b->fleet&&now>=0&&now-b->fleet_ms<b->policy.fleet_timeout;
 int ro=b->robot&&now>=0&&now-b->robot_ms<b->policy.robot_timeout;
 const char *r=runtime_fault(b,now);
 if(b->state==PASS&&r){stop_bridge(b,SAFE_STOP,PH_SAFE_STOP);bridge_event(b,"watchdog",r);}
 else if(!b->latch&&b->state==HOLD){
  if(fo&&ro&&!r&&(b->phase==INIT||b->phase==OFFLINE)){(void)set_phase(b,READY);bridge_event(b,"lifecycle","ROBOT_READY");}
  else if((b->phase==READY)&&(!fo||!ro)){stop_bridge(b,SAFE_STOP,PH_SAFE_STOP);bridge_event(b,"watchdog",r?r:"HEARTBEAT_TIMEOUT");}
  else if(b->phase==READY&&r){stop_bridge(b,SAFE_STOP,PH_SAFE_STOP);bridge_event(b,"watchdog",r);}
  else if(b->phase==INIT&&(b->fleet||b->robot)&&(!fo||!ro)){(void)set_phase(b,OFFLINE);bridge_event(b,"lifecycle","AWAITING_CONNECTION");}
 }
 if(fo!=b->fleet_was_ok){b->fleet_was_ok=fo;bridge_event(b,"health",fo?"FLEET_ONLINE":"FLEET_OFFLINE");}
 if(ro!=b->robot_was_ok){b->robot_was_ok=ro;bridge_event(b,"health",ro?"ROBOT_ONLINE":"ROBOT_OFFLINE");}
}
