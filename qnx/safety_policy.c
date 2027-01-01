#define _POSIX_C_SOURCE 200809L
#include "bridge.h"
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include <ctype.h>
#include <limits.h>
int token_id(const char *s) {
 if(!s || !*s || strlen(s)>=MAX_TOKEN) return 0;
 for(;*s;s++) if(!isalnum((unsigned char)*s)&&*s!='_'&&*s!='-'&&*s!='.')return 0;
 return 1;
}
int parse_int(const char *s,int lo,int hi,int *out) {
 if(!s || !*s) return 0;
 for(const char *p=s;*p;p++)if(*p<'0'||*p>'9')return 0;
 errno=0; char *e; long v=strtol(s,&e,10);
 if(errno||*e||v<lo||v>hi)return 0;
 *out=(int)v; return 1;
}
static int contains(const char *list,const char *id){
 char a[160]; snprintf(a,sizeof a,"%s",list); char *save=NULL;
 for(char *p=strtok_r(a,",",&save);p;p=strtok_r(NULL,",",&save))if(!strcmp(p,id))return 1;
 return 0;
}
int parse_policy(Policy *p,int argc,char **argv){
 *p=(Policy){800,2200,25,900,650,"dock,aisle,pack"};
 if(argc==1)return 1;
 if(argc!=7)return 0;
 if(!parse_int(argv[1],1,2000,&p->max_speed)||!parse_int(argv[2],100,10000,&p->max_age)||
 !parse_int(argv[3],1,100,&p->min_battery)||!parse_int(argv[4],100,5000,&p->fleet_timeout)||
 !parse_int(argv[5],100,5000,&p->robot_timeout)||strlen(argv[6])>=sizeof p->allowed)return 0;
 char copy[160];strcpy(copy,argv[6]);char *save=NULL;int count=0;
 for(char *v=strtok_r(copy,",",&save);v;v=strtok_r(NULL,",",&save)){
 if(strcmp(v,"dock")&&strcmp(v,"aisle")&&strcmp(v,"pack"))return 0;
 count++;
 }
 if(!count) return 0;
 strcpy(p->allowed,argv[6]);return 1;
}
static int known(const char *n){return !strcmp(n,"dock")||!strcmp(n,"aisle")||!strcmp(n,"pack")||!strcmp(n,"restricted");}
static int connected(const char *a,const char *b){
 return (!strcmp(a,"dock")&&!strcmp(b,"aisle"))||(!strcmp(a,"aisle")&&!strcmp(b,"pack"))||
 (!strcmp(a,"pack")&&!strcmp(b,"aisle"))||(!strcmp(a,"aisle")&&!strcmp(b,"dock"))||
 (!strcmp(a,"aisle")&&!strcmp(b,"restricted"));
}
static const char *actions(const Action *a,int n,char ids[][MAX_TOKEN],int *count){
 for(int i=0;i<n;i++){
  if(strcmp(a[i].type,"noop")||strcmp(a[i].blocking,"NONE"))return "UNSUPPORTED_ACTION";
  for(int j=0;j<*count;j++)if(!strcmp(ids[j],a[i].id))return "DUPLICATE_ACTION";
  strcpy(ids[(*count)++],a[i].id);
 }
 return NULL;
}
const char *validate_order(const Bridge *b,const Order *o,int64_t wall){
 if(o->stamp>wall+100)return "FUTURE_TIMESTAMP";
 if(wall-o->stamp>b->policy.max_age)return "LATE_COMMAND";
 if(o->update!=0)return "ORDER_UPDATE_UNSUPPORTED";
 if(o->nn<2||o->ne!=o->nn-1)return "INVALID_ROUTE_LENGTH";
 char ids[(MAX_NODES*2-1)*MAX_ACTIONS][MAX_TOKEN];int count=0;
 for(int i=0;i<o->nn;i++){
  const Node *n=&o->nodes[i];
  if(n->seq!=2*i||!n->released)return "INVALID_NODE_SEQUENCE";
  if(!known(n->id)||!contains(b->policy.allowed,n->id))return "RESTRICTED_ZONE";
  if(!strcmp(n->id,b->blocked))return "BLOCKED_ZONE";
  for(int j=0;j<i;j++)if(!strcmp(n->id,o->nodes[j].id))return "ROUTE_LOOP_UNSUPPORTED";
  const char *r=actions(n->actions,n->na,ids,&count);if(r)return r;
 }
 for(int i=0;i<o->ne;i++){
  const Edge *e=&o->edges[i];
  if(e->seq!=2*i+1||!e->released)return "INVALID_EDGE_SEQUENCE";
  if(strcmp(e->start,o->nodes[i].id)||strcmp(e->end,o->nodes[i+1].id)||!connected(e->start,e->end))return "INVALID_EDGE_TOPOLOGY";
  for(int j=0;j<i;j++)if(!strcmp(e->id,o->edges[j].id))return "DUPLICATE_EDGE";
  if(e->speed<1||e->speed>b->policy.max_speed)return "UNSAFE_SPEED";
  const char *r=actions(e->actions,e->na,ids,&count);if(r)return r;
 }
 return NULL;
}
