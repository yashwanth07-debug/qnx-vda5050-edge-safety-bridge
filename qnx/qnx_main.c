/* QNX SDP 8 target adapter. NOT compiled or executed in the Linux lab. */
#define _QNX_SOURCE
#include <sys/neutrino.h>
#include <sys/netmgr.h>
#include <sys/siginfo.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include "bridge.h"
#define TICK_CODE _PULSE_CODE_MINAVAIL
typedef struct { int eof; char line[MAX_LINE]; } Input;
typedef union { struct _pulse pulse; Input input; } Message;
static void *input_thread(void *arg){
 int coid=*(int *)arg;Input m={0};
 while(fgets(m.line,sizeof m.line,stdin)){
  size_t n=strlen(m.line);
  if(n&&m.line[n-1]=='\n')m.line[n-1]=0;
  else {int c;while((c=fgetc(stdin))!=EOF&&c!='\n'){}strcpy(m.line,"INVALID");}
  if(MsgSend(coid,&m,sizeof m,NULL,0)<0)return NULL;
  memset(&m,0,sizeof m);
 }
 m.eof=1;(void)MsgSend(coid,&m,sizeof m,NULL,0);return NULL;
}
int main(int argc,char **argv){
 Policy p;if(!parse_policy(&p,argc,argv)){fputs("invalid policy\n",stderr);return 2;}
 /* Fixed priority channel avoids priority changes caused by the input thread. */
 int chid=ChannelCreate(_NTO_CHF_FIXED_PRIORITY);
 if(chid==-1){perror("ChannelCreate");return 1;}
 int coid=ConnectAttach(ND_LOCAL_NODE,0,chid,_NTO_SIDE_CHANNEL,0);
 if(coid==-1){perror("ConnectAttach");ChannelDestroy(chid);return 1;}
 struct sigevent event;SIGEV_PULSE_INIT(&event,coid,SIGEV_PULSE_PRIO_INHERIT,TICK_CODE,0);
 timer_t timer;
 if(timer_create(CLOCK_MONOTONIC,&event,&timer)==-1){perror("timer_create");return 1;}
 struct itimerspec interval={{0,25000000},{0,25000000}};
 if(timer_settime(timer,0,&interval,NULL)==-1){perror("timer_settime");return 1;}
 /* Opt-in diagnostic only, use a QNX-authorized priority configuration on target. */
 const char *prio=getenv("BRIDGE_RT_PRIORITY");
 if(prio){int value;if(!parse_int(prio,1,63,&value)){fputs("invalid priority\n",stderr);return 2;}
  struct sched_param param={0};param.sched_priority=value;
  int err=pthread_setschedparam(pthread_self(),SCHED_RR,&param);
  if(err)fprintf(stderr,"priority request rejected: %s\n",strerror(err));
 }
 Bridge b;init_bridge(&b,p);
 pthread_t reader;if(pthread_create(&reader,NULL,input_thread,&coid)){fputs("input thread failed\n",stderr);return 1;}
 int status=0;
 for(;;){
  Message msg;memset(&msg,0,sizeof msg);
  int rcvid=MsgReceive(chid,&msg,sizeof msg,NULL);
  if(rcvid==-1){if(errno==EINTR)continue;perror("MsgReceive");status=1;break;}
  bridge_tick(&b);
  if(rcvid==0)continue; /* timer/other pulse, no reply */
  int done=msg.input.eof;
  if(!done){msg.input.line[MAX_LINE-1]=0;bridge_input(&b,msg.input.line);}
  if(MsgReply(rcvid,EOK,NULL,0)==-1){perror("MsgReply");status=1;break;}
  if(done)break;
 }
 (void)timer_delete(timer);(void)ConnectDetach(coid);(void)ChannelDestroy(chid);
 if(!status)pthread_join(reader,NULL);
 return status;
}
