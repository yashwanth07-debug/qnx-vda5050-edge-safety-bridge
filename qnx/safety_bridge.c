#define _POSIX_C_SOURCE 200809L
#include "bridge.h"
#include <string.h>
#include <stdlib.h>
#include <limits.h>
#include <inttypes.h>
const char *state_name(State s){switch(s){case HOLD:return "HOLD";case PASS:return "PASS";case REJECT:return "REJECT";case SAFE_STOP:return "SAFE_STOP";default:return "SAFE_STOP";}}
void bridge_event(Bridge *b,const char *event,const char *reason){
 int64_t n=mono_ms();int fleet_ok=b->fleet&&n>=0&&n-b->fleet_ms<b->policy.fleet_timeout;
 int robot_ok=b->robot&&n>=0&&n-b->robot_ms<b->policy.robot_timeout;
 const char *decision=!strcmp(event,"decision")?(!strcmp(reason,"ORDER_ACCEPTED")?"ACCEPT":"REJECT"):(!strcmp(event,"watchdog")||!strcmp(event,"process_failed")?"SAFE_STOP":(!strcmp(event,"recovery")||!strcmp(event,"instant_action")?"HOLD":"NONE"));
 const char *target=b->active.nn>0?b->active.nodes[b->active.nn-1].id:"none";
 printf("{\"seq\":%lu,\"event\":\"%s\",\"reason\":\"%s\",\"reason_code\":\"%s\",\"human_reason\":\"%s\",\"policy_rule\":\"%s\",\"policy_version\":\"%s\",\"state\":\"%s\",\"safety_state\":\"%s\",\"previous_state\":\"%s\",\"new_state\":\"%s\",\"decision\":\"%s\",\"robot_id\":\"sim-001\",\"speed_mm_s\":%d,\"header\":%" PRIu32 ",\"order\":\"%s\",\"order_id\":\"%s\",\"target_node\":\"%s\",\"fleet_ok\":%s,\"robot_ok\":%s,\"fleet_age_ms\":%" PRId64 ",\"heartbeat_age_ms\":%" PRId64 ",\"battery\":%d,\"estop\":%s,\"blocked\":\"%s\",\"generation\":%d,\"latched\":%s,\"command_age_ms\":%" PRId64 ",\"lease_remaining_ms\":%" PRId64 ",\"time_ms\":%" PRId64 "}\n",
 ++b->events,event,reason,reason,reason_text(reason),reason_rule(reason),POLICY_VERSION,state_name(b->state),phase_name(b->phase),phase_name(b->last_phase),phase_name(b->phase),decision,b->speed,b->last_header,b->order_id,b->candidate[0]?b->candidate:b->order_id,target,fleet_ok?"true":"false",robot_ok?"true":"false",b->fleet?n-b->fleet_ms:-1,b->robot?n-b->robot_ms:-1,b->battery,b->estop?"true":"false",b->blocked,b->generation,b->latch?"true":"false",b->command_age_ms,b->state==PASS&&b->lease_until>n?b->lease_until-n:0,wall_ms());
 b->last_phase=b->phase;fflush(stdout);
}
void init_bridge(Bridge *b,Policy p){
 memset(b,0,sizeof *b);b->policy=p;b->state=HOLD;b->phase=INIT;b->last_phase=INIT;b->command_age_ms=-1;strcpy(b->mode,"UNKNOWN");strcpy(b->blocked,"none");strcpy(b->order_id,"none");
 bridge_event(b,"startup","AWAITING_HEARTBEATS");
}
static void reject(Bridge *b,const char *r){
 if(b->state==SAFE_STOP)stop_bridge(b,SAFE_STOP,b->phase==FAULT?FAULT:PH_SAFE_STOP);
 else stop_bridge(b,REJECT,PH_HOLD);
 bridge_event(b,"decision",r);
}
static char *next(char **s){return strtok_r(NULL," ",s);}
static int rate_allowed(Bridge *b){
 int64_t now=mono_ms();
 if(now<0)return 0;
 if(now-b->rate_start>=1000){b->rate_start=now;b->rate_count=0;}
 if(b->rate_count>=20)return 0;
 b->rate_count++;return 1;
}
static void recover(Bridge *b){
 const char *r=runtime_fault(b,mono_ms());
 if(r||!strcmp(b->mode,"MOVING")){bridge_event(b,"recovery_denied",r?r:"ROBOT_NOT_STOPPED");return;}
 if(b->phase==INIT||b->phase==MOVING){bridge_event(b,"recovery_denied","INVALID_SAFETY_TRANSITION");return;}
 if(!set_phase(b,RECOVERING))return;
 bridge_event(b,"lifecycle","RECOVERY_CHECKING");
 b->latch=0;b->state=HOLD;b->speed=0;b->lease_until=0;(void)set_phase(b,READY);
 bridge_event(b,"recovery","RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED");
}
void bridge_input(Bridge *b,char *line){
 bridge_tick(b);b->candidate[0]=0;b->command_age_ms=-1;
 char *save=NULL; char *op=strtok_r(line," ",&save);if(!op)return;
 if(!strcmp(op,"ORDER")){
  Order o;const char *r=parse_order(save,&o);
  if(o.id[0]&&token_id(o.id))strcpy(b->candidate,o.id);
  if(!r)b->command_age_ms=wall_ms()-o.stamp;
  bridge_event(b,"command_received",r?r:"ORDER_RECEIVED");
  if(!rate_allowed(b)){reject(b,"RATE_LIMIT");return;}
  if(r){reject(b,r);return;}
  if(b->have_header&&o.header<=b->last_header){reject(b,"NON_MONOTONIC_HEADER");return;}
  b->have_header=1;b->last_header=o.header;
  for(unsigned i=0;i<b->used_orders;i++)if(!strcmp(o.id,b->seen_orders[i])){reject(b,"REPEATED_ORDER_ID");return;}
  if(b->used_orders==ORDER_HISTORY){reject(b,"ORDER_HISTORY_FULL");return;}
  strcpy(b->seen_orders[b->used_orders++],o.id);strcpy(b->order_id,o.id);
  r=validate_order(b,&o,wall_ms());if(r){reject(b,r);return;}
  if(b->latch){reject(b,"RECOVERY_REQUIRED");return;}
  r=runtime_fault(b,mono_ms());if(r){reject(b,r);return;}
  if(b->state==PASS||!strcmp(b->mode,"MOVING")){reject(b,"ORDER_ALREADY_ACTIVE");return;}
  int64_t remain=b->policy.max_age-(wall_ms()-o.stamp);
  if(remain<=0){reject(b,"LATE_COMMAND");return;}
  if(remain>b->policy.max_age)remain=b->policy.max_age;
  if(!set_phase(b,MOVING))return;
  b->active=o;b->lease_until=mono_ms()+remain;b->speed=o.edges[0].speed;b->state=PASS;bridge_event(b,"decision","ORDER_ACCEPTED");return;
 }
 if(!strcmp(op,"FLEET")){
  if(next(&save)){reject(b,"MALFORMED_FLEET");return;}
  b->fleet=1;b->fleet_ms=mono_ms();bridge_tick(b);bridge_event(b,"heartbeat","FLEET_HEARTBEAT");return;
 }
 if(!strcmp(op,"ROBOT")){
  int gen,bat,e;char *g=next(&save),*m=next(&save),*ba=next(&save),*es=next(&save),*bl=next(&save);
  if(!parse_int(g,1,INT_MAX,&gen)||!token_id(m)||!parse_int(ba,0,100,&bat)||!parse_int(es,0,1,&e)||(!token_id(bl)||(strcmp(bl,"none")&&strcmp(bl,"dock")&&strcmp(bl,"aisle")&&strcmp(bl,"pack")&&strcmp(bl,"restricted")))||next(&save)){reject(b,"MALFORMED_ROBOT_STATE");return;}
  if(gen!=b->generation){bridge_event(b,"heartbeat","STALE_PROCESS_GENERATION");return;}
  b->robot=1;b->robot_ms=mono_ms();b->battery=bat;b->estop=e;strcpy(b->mode,m);strcpy(b->blocked,bl);
  if(!strcmp(m,"MOVING")&&b->state!=PASS&&!b->latch){stop_bridge(b,SAFE_STOP,PH_SAFE_STOP);bridge_event(b,"watchdog","INVALID_ROBOT_TRANSITION");}
  bridge_tick(b);bridge_event(b,"heartbeat","ROBOT_HEARTBEAT");return;
 }
 if(!strcmp(op,"PROC")){
  int gen;char *v=next(&save),*g=next(&save);
  if(!v||!parse_int(g,1,INT_MAX,&gen)||next(&save)){reject(b,"MALFORMED_PROCESS_EVENT");return;}
  if(!strcmp(v,"UP")&&gen>b->generation){supervisor_event(b,1,gen);return;}
  if(!strcmp(v,"DOWN")&&gen==b->generation){supervisor_event(b,0,gen);return;}
  reject(b,"INVALID_PROCESS_EVENT");return;
 }
 if(!strcmp(op,"STALL")&&!next(&save)){
  if(b->state==PASS){stop_bridge(b,SAFE_STOP,PH_SAFE_STOP);bridge_event(b,"watchdog","MOTION_STALLED");}
  return;
 }
 if(!strcmp(op,"RECOVER")){
  if(next(&save)){reject(b,"MALFORMED_RECOVERY");return;}
  recover(b);return;
 }
 if(!strcmp(op,"INSTANT")){
  char *act=next(&save);
  if(!act||next(&save)){reject(b,"INSTANT_UNSUPPORTED");return;}
  if(!strcmp(act,"cancelOrder")||!strcmp(act,"startPause")){
   if(b->state==SAFE_STOP)stop_bridge(b,SAFE_STOP,b->phase==FAULT?FAULT:PH_SAFE_STOP);
   else stop_bridge(b,HOLD,PH_HOLD);
   bridge_event(b,"instant_action",!strcmp(act,"cancelOrder")?"INSTANT_STOP":"INSTANT_PAUSE");return;
  }
  if(!strcmp(act,"stopPause")){recover(b);return;}
  reject(b,"INSTANT_UNSUPPORTED");return;
 }
 if(!strcmp(op,"INVALID")&&!next(&save)){bridge_event(b,"command_received","INVALID_JSON");reject(b,"INVALID_JSON");return;}
 reject(b,"INVALID_MESSAGE");
}
