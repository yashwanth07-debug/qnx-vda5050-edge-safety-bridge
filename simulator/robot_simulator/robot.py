"""Isolated synthetic robot. Position and speed are numerical demo values only."""
import sys,time,select,json,os
gen=int(sys.argv[1]);speed=0;deadline=0.;battery=85;estop=False;blocked="none";mode="READY";distance=0.;position=0.;target=0.;order=None;action="idle";next_h=0.;paused=False;behavior="normal";last=time.monotonic();last_cmd=0
def emit(**x): print(json.dumps(x),flush=True)
while True:
    now=time.monotonic();dt=max(0,min(now-last,.1));last=now
    if now>=deadline or estop or battery<25 or blocked!="none" or mode not in ("READY","IDLE"):speed=0
    # Short leased permission, bounded scalar motion, no physical navigation.
    actual=speed if behavior=="normal" else speed//2 if behavior=="slow" else 0 if behavior=="stuck" else speed
    remaining=target-position
    step=min(abs(remaining),actual*dt/1000)
    if remaining<0:position-=step
    else:position+=step
    distance+=step
    if abs(remaining)<1e-6:actual=0;speed=0
    action="move" if actual else "stuck" if speed and behavior=="stuck" else "idle"
    if now>=next_h and not paused:
        emit(kind="heartbeat",generation=gen,pid=os.getpid(),mode="MOVING" if actual and mode in ("READY","IDLE") else mode,battery=battery,estop=estop,blocked=blocked,obstacle=blocked!="none",distance_m=round(distance,3),position=round(position,4),position_m=round(position,4),target_position=target,current_order=order,current_action=action,behavior=behavior,speed_mm_s=actual,connection="ONLINE",heartbeat_monotonic_ms=int(now*1000))
        next_h=now+.15
    if select.select([sys.stdin],[],[],.025)[0]:
        raw=sys.stdin.readline()
        if not raw: break
        p=raw.strip().split()
        try:
            if p[0]=="drive" and len(p)==5:
                speed=max(0,min(800,int(p[1])));deadline=time.monotonic()+max(0,min(220,int(p[2])))/1000;target=int(p[3])/1000;order=p[4]
            elif p[0]=="stop":speed=0;deadline=0
            elif p[0]=="battery": battery=int(p[1])
            elif p[0]=="estop": estop=bool(int(p[1]))
            elif p[0]=="blocked": blocked=p[1]
            elif p[0]=="mode": mode=p[1]
            elif p[0]=="pause": paused=bool(int(p[1]))
            elif p[0]=="behavior": behavior=p[1] if p[1] in ("normal","slow","stuck") else "stuck"
        except (ValueError,IndexError): speed=0;deadline=0
