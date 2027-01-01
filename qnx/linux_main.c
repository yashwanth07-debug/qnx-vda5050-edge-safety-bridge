#define _POSIX_C_SOURCE 200809L
#include "bridge.h"
#include <poll.h>
#include <unistd.h>
#include <errno.h>
#include <stdlib.h>
int main(int argc,char **argv){
 Policy p;if(!parse_policy(&p,argc,argv)){fprintf(stderr,"invalid policy\n");return 2;}
 Bridge b;init_bridge(&b,p);
 char line[MAX_LINE];size_t n=0;int overflow=0;
 for(;;){
  struct pollfd f={STDIN_FILENO,POLLIN,0};
  int r=poll(&f,1,25);bridge_tick(&b);
  if(r<0){if(errno==EINTR)continue;return 1;}
  if(r==0)continue;
  char chunk[512];ssize_t rd=read(STDIN_FILENO,chunk,sizeof chunk);
  if(rd<=0){if(rd<0&&errno==EINTR)continue;return rd==0?0:1;}
  for(ssize_t i=0;i<rd;i++){
   if(chunk[i]=='\n'){
    if(overflow){char invalid[]="INVALID";bridge_input(&b,invalid);}
    else {line[n]=0;bridge_input(&b,line);}
    n=0;overflow=0;
   }else if(chunk[i]=='\r'||chunk[i]=='\0')overflow=1;
   else if(n+1<sizeof line&&!overflow)line[n++]=chunk[i];else overflow=1;
  }
 }
}
