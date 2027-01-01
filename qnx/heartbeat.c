#define _POSIX_C_SOURCE 200809L
#include "bridge.h"
#include <time.h>
#include <string.h>
static int64_t now(clockid_t c){struct timespec t;if(clock_gettime(c,&t))return -1;return (int64_t)t.tv_sec*1000+t.tv_nsec/1000000;}
int64_t mono_ms(void){return now(CLOCK_MONOTONIC);}
int64_t wall_ms(void){return now(CLOCK_REALTIME);}
const char *runtime_fault(const Bridge *b,int64_t n){
 if(n<0)return "CLOCK_FAILURE";
 if(!b->fleet||n-b->fleet_ms>=b->policy.fleet_timeout)return "FLEET_TIMEOUT";
 if(!b->robot||n-b->robot_ms>=b->policy.robot_timeout)return "ROBOT_HEARTBEAT_TIMEOUT";
 if(b->estop)return "EMERGENCY_STOP";
 if(b->battery<b->policy.min_battery)return "LOW_BATTERY";
 if(strcmp(b->mode,"READY")&&strcmp(b->mode,"IDLE")&&strcmp(b->mode,"MOVING"))return "INVALID_ROBOT_STATE";
 if(b->state==PASS){
  if(n>=b->lease_until)return "COMMAND_STALE";
  for(int i=0;i<b->active.nn;i++)if(!strcmp(b->active.nodes[i].id,b->blocked))return "BLOCKED_ZONE";
 }
 return NULL;
}
