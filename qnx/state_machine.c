#include "bridge.h"
const char *phase_name(Phase p){
 static const char *names[]={"INIT","READY","MOVING","HOLD","SAFE_STOP","FAULT","RECOVERING","OFFLINE"};
 return (unsigned)p<sizeof(names)/sizeof(names[0])?names[p]:"FAULT";
}
int transition_allowed(Phase a,Phase b){
 if(a==b)return 1;
 switch(a){
 case INIT:return b==READY||b==OFFLINE||b==PH_HOLD||b==FAULT||b==PH_SAFE_STOP;
 case READY:return b==MOVING||b==PH_HOLD||b==PH_SAFE_STOP||b==OFFLINE||b==FAULT||b==RECOVERING;
 case MOVING:return b==PH_HOLD||b==PH_SAFE_STOP||b==FAULT;
 case PH_HOLD:return b==RECOVERING||b==PH_SAFE_STOP||b==FAULT||b==OFFLINE;
 case PH_SAFE_STOP:return b==RECOVERING||b==FAULT;
 case FAULT:return b==RECOVERING||b==PH_SAFE_STOP;
 case RECOVERING:return b==READY||b==PH_HOLD||b==PH_SAFE_STOP||b==FAULT;
 case OFFLINE:return b==READY||b==PH_HOLD||b==PH_SAFE_STOP||b==RECOVERING||b==FAULT;
 }
 return 0;
}
int set_phase(Bridge *b,Phase p){
 if(!transition_allowed(b->phase,p)){
  b->state=SAFE_STOP;b->phase=FAULT;b->latch=1;b->speed=0;b->lease_until=0;
  bridge_event(b,"transition_rejected","INVALID_SAFETY_TRANSITION");return 0;
 }
 b->phase=p;return 1;
}
void stop_bridge(Bridge *b,State state,Phase phase){
 b->state=state;b->speed=0;b->lease_until=0;b->latch=1;
 (void)set_phase(b,phase);
}
