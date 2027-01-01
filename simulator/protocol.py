"""Strict, documented VDA5050-style subset. Never consumes live robots or brokers."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
ROBOT = json.loads((ROOT/'configs/robot-config.json').read_text())
POLICY = json.loads((ROOT/'configs/safety-policy.json').read_text())
ID = re.compile(r'[A-Za-z0-9_.-]{1,39}\Z')
def ident(v):
    if not isinstance(v,str) or not ID.fullmatch(v): raise ValueError("invalid identifier")
    return v
def integer(v, lo=0, hi=4294967295):
    if type(v) is not int or not lo<=v<=hi: raise ValueError("invalid integer")
    return str(v)
def boolean(v):
    if type(v) is not bool: raise ValueError("invalid boolean")
    return str(int(v))
def strict_obj(v, required, optional=()):
    if type(v) is not dict or not set(required)<=v.keys() or not v.keys()<=set(required)|set(optional): raise ValueError("unsupported object fields")
def listed(v, high):
    if type(v) is not list or len(v)>high: raise ValueError("invalid list")
    return v
def acts(v):
    out=[]
    for a in listed(v,4):
        strict_obj(a,("actionId","actionType","blockingType"),("actionParameters",))
        if a.get("actionParameters") not in (None,[]): raise ValueError("action parameters unsupported")
        out += [ident(a["actionId"]),ident(a["actionType"]),ident(a["blockingType"])]
    return [str(len(v))]+out
def speed(v):
    if type(v) not in (int,float): raise ValueError("invalid speed")
    try:
        n=Decimal(str(v))*1000
        if not n.is_finite() or n != n.to_integral_value() or not 0<=n<=100000: raise ValueError("non millimetre precision/out of range")
        return str(int(n))
    except (InvalidOperation,OverflowError): raise ValueError("invalid speed")
def timestamp(v):
    if not isinstance(v,str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,3})?Z',v): raise ValueError("invalid UTC timestamp")
    d=datetime.fromisoformat(v.replace('Z','+00:00'))
    delta=d-datetime(1970,1,1,tzinfo=timezone.utc)
    ms=delta.days*86400000+delta.seconds*1000+delta.microseconds//1000
    return integer(ms,0,2**63-1001)
def normalize_order(o):
    strict_obj(o,("headerId","timestamp","version","manufacturer","serialNumber","orderId","orderUpdateId","nodes","edges"))
    for k in ("version","manufacturer","serialNumber"):
        if o[k]!=ROBOT[k]: raise ValueError("wrong target or version")
    out=["ORDER",integer(o["headerId"]),timestamp(o["timestamp"]),integer(o["orderUpdateId"]),ident(o["orderId"])]
    nodes=listed(o["nodes"],8);edges=listed(o["edges"],7)
    out += [str(len(nodes))]
    for n in nodes:
        strict_obj(n,("nodeId","sequenceId","released","actions"),("nodePosition",))
        if "nodePosition" in n:
            pos=n["nodePosition"];strict_obj(pos,("x","y","mapId"))
            expected=ROBOT["simulation_positions_m"].get(n["nodeId"])
            if type(pos["x"]) not in (int,float) or type(pos["y"]) not in (int,float) or expected is None or pos["x"]!=expected or pos["y"]!=0 or pos["mapId"]!=ROBOT["mapId"]:raise ValueError("nodePosition mismatches trusted simulated map")
        out += [ident(n["nodeId"]),integer(n["sequenceId"],0,16),boolean(n["released"])]+acts(n["actions"])
    out += [str(len(edges))]
    for e in edges:
        strict_obj(e,("edgeId","sequenceId","released","startNodeId","endNodeId","maxSpeed","actions"))
        out += [ident(e["edgeId"]),integer(e["sequenceId"],0,16),boolean(e["released"]),ident(e["startNodeId"]),ident(e["endNodeId"]),speed(e["maxSpeed"])]+acts(e["actions"])
    line=" ".join(out)
    if len(line)>=4095: raise ValueError("message too long")
    return line
def strict_load(s):
    def pairs(items):
        obj={}
        for k,v in items:
            if k in obj: raise ValueError("duplicate JSON key")
            obj[k]=v
        return obj
    def bad(s): raise ValueError("non-finite JSON number")
    if len(s)>16384: raise ValueError("message too large")
    return json.loads(s,object_pairs_hook=pairs,parse_constant=bad)
def policy_args():
    if POLICY["simulation_only"] is not True: raise ValueError("simulation-only")
    return [str(POLICY[k]) for k in ("maximum_speed_mm_s","maximum_command_age_ms","minimum_battery_percent","fleet_timeout_ms","robot_heartbeat_timeout_ms")]+[",".join(POLICY["allowed_zones"])]

def normalize_instant_actions(o):
    """One VDA5050-style instant action, local stopped/recovery semantics."""
    strict_obj(o,("headerId","timestamp","version","manufacturer","serialNumber","actions"))
    for k in ("version","manufacturer","serialNumber"):
        if o[k]!=ROBOT[k]:raise ValueError("wrong target or version")
    integer(o["headerId"])
    ms=int(timestamp(o["timestamp"]))
    now=datetime.now(timezone.utc).timestamp()*1000
    if ms>now+100 or now-ms>POLICY["maximum_command_age_ms"]:raise ValueError("stale instant action")
    a=listed(o["actions"],1)
    if len(a)!=1:raise ValueError("one instant action required")
    item=a[0];strict_obj(item,("actionId","actionType","blockingType"),("actionParameters",))
    ident(item["actionId"])
    if item["actionType"] not in ("cancelOrder","startPause","stopPause") or item["blockingType"] not in ("HARD","NONE") or item.get("actionParameters") not in (None,[]):raise ValueError("unsupported instant action")
    return "INSTANT "+item["actionType"]

def target_node(o):
    """Validated node ID maps to a trusted local position, never a supplied coordinate."""
    return o["nodes"][-1]["nodeId"]
