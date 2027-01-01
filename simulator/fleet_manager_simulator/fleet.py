"""Separate synthetic fleet process, no MQTT or external networking."""
import sys,time,json,select,datetime

def emit(kind, **data): print(json.dumps({"kind":kind,**data}),flush=True)
def create_order(header,kind):
    now=datetime.datetime.now(datetime.timezone.utc)
    if kind=="late": now-=datetime.timedelta(seconds=15)
    if kind=="future": now+=datetime.timedelta(seconds=15)
    nodes=["dock","aisle","restricted" if kind=="zone" else "pack"]
    speed=1.4 if kind=="speed" else 0.5
    return {"headerId":header,"timestamp":now.isoformat(timespec="milliseconds").replace("+00:00","Z"),"version":"2.1.0","manufacturer":"demo","serialNumber":"sim-001","orderId":f"order-{header}","orderUpdateId":0,
            "nodes":[{"nodeId":v,"sequenceId":i*2,"released":True,"actions":[]} for i,v in enumerate(nodes)],
            "edges":[{"edgeId":f"edge-{i}","sequenceId":i*2+1+(2 if kind=="sequence" else 0),"released":True,"startNodeId":nodes[i],"endNodeId":nodes[i+1],"maxSpeed":speed,"actions":[]} for i in range(2)]}
def main():
    next_h=0
    while True:
        t=time.monotonic()
        if t>=next_h: emit("heartbeat");next_h=t+.15
        if select.select([sys.stdin],[],[],.025)[0]:
            s=sys.stdin.readline()
            if not s: return
            p=s.strip().split()
            if len(p)==3 and p[0]=="order": emit("order",order=create_order(int(p[1]),p[2]))
if __name__=="__main__": main()
