#define _POSIX_C_SOURCE 200809L
#include "bridge.h"
#include <string.h>
#include <stdlib.h>
#include <errno.h>
#include <ctype.h>
#include <limits.h>
static char *next(char **s){return strtok_r(NULL," ",s);}
static int strfield(char **s,char *out){
 char *p=next(s);if(!token_id(p))return 0;strcpy(out,p);return 1;
}
static int number(char **s,int lo,int hi,int *o){return parse_int(next(s),lo,hi,o);}
static int unsigned64(char **s,uint64_t limit,uint64_t *o){
 char *p=next(s);if(!p||!*p)return 0;
 for(char *k=p;*k;k++)if(*k<'0'||*k>'9')return 0;
 errno=0;char *end;unsigned long long v=strtoull(p,&end,10);
 if(errno||*end||v>limit)return 0;
 *o=(uint64_t)v;return 1;
}
static int actions(char **s,Action *a,int *n){
 if(!number(s,0,MAX_ACTIONS,n))return 0;
 for(int i=0;i<*n;i++)if(!strfield(s,a[i].id)||!strfield(s,a[i].type)||!strfield(s,a[i].blocking))return 0;
 return 1;
}
const char *parse_order(char *save,Order *o){
 uint64_t h,t,u;memset(o,0,sizeof *o);
 if(!unsigned64(&save,UINT32_MAX,&h)||!unsigned64(&save,INT64_MAX-1000,&t)||
 !unsigned64(&save,UINT32_MAX,&u)||!strfield(&save,o->id)||!number(&save,1,MAX_NODES,&o->nn))return "MALFORMED_ORDER";
 o->header=(uint32_t)h;o->stamp=(int64_t)t;o->update=(unsigned)u;
 for(int i=0;i<o->nn;i++){
  Node *n=&o->nodes[i];
  if(!strfield(&save,n->id)||!number(&save,0,MAX_NODES*2,&n->seq)||!number(&save,0,1,&n->released)||!actions(&save,n->actions,&n->na))return "MALFORMED_NODE";
 }
 if(!number(&save,0,MAX_NODES-1,&o->ne))return "MALFORMED_EDGE_COUNT";
 for(int i=0;i<o->ne;i++){
  Edge *e=&o->edges[i];
  if(!strfield(&save,e->id)||!number(&save,0,MAX_NODES*2,&e->seq)||!number(&save,0,1,&e->released)||
  !strfield(&save,e->start)||!strfield(&save,e->end)||!number(&save,0,100000,&e->speed)||!actions(&save,e->actions,&e->na))return "MALFORMED_EDGE";
 }
 return next(&save)?"TRAILING_FIELDS":NULL;
}
