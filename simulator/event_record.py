"""Host envelope for native and simulator events. All fields stable and bounded."""
import hashlib,datetime,time
from .protocol import ROOT,POLICY,ROBOT
def build_identifier():
    h=hashlib.sha256()
    for path in sorted([*ROOT.glob("qnx/*.c"),*ROOT.glob("qnx/*.h"),*ROOT.glob("configs/*.json"),*ROOT.glob("simulator/*.py")]):
        h.update(path.relative_to(ROOT).as_posix().encode());h.update(path.read_bytes())
    return "prototype-v2-"+h.hexdigest()[:12]
BUILD=build_identifier()
def envelope(index,source,data,state,pid=None):
    d=dict(data);prev=d.get("previous_state") or state.get("safety_state") or "INIT"
    new=d.get("new_state") or state.get("safety_state") or prev
    candidate=d.get("order_id") or d.get("order")
    if isinstance(candidate,dict):candidate=candidate.get("orderId")
    if not isinstance(candidate,str) or candidate in ("none",""):candidate=None
    pid=d.get("pid",pid)
    if type(pid) is not int or pid<=0:pid=None
    t=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00","Z")
    event_type=d.get("event","unknown")
    reason=d.get("reason_code") or d.get("reason")
    return {**d,"index":index,"elapsed_ms":int(time.monotonic()*1000),"source":source,"event_id":f"EV-{index:06d}","timestamp":t,"monotonic_sequence":index,"event_type":event_type,"robot_id":ROBOT["serialNumber"],"order_id":candidate,"previous_state":prev,"new_state":new,"decision":d.get("decision") if d.get("decision")!="NONE" else None,"reason_code":reason,"policy_version":POLICY["policy_version"],"pid":pid,"build_identifier":BUILD,"source_component":source,"command_age_ms":d.get("command_age_ms") if d.get("command_age_ms",-1)!=-1 else None}
