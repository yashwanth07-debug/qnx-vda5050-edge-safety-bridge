"""Only emits bounded permissions to the dummy numeric simulator."""
from .protocol import ROBOT,POLICY
def drive_message(state):
    if state.get("state")!="PASS" or state.get("safety_state") not in (None,"MOVING") or not state.get("fleet_ok") or not state.get("robot_ok") or state.get("estop") or state.get("battery",-1)<POLICY["minimum_battery_percent"]:return "stop"
    speed=state.get("speed_mm_s",0);lease=state.get("lease_remaining_ms",0)
    target=ROBOT["simulation_positions_m"].get(state.get("target_node"))
    order=state.get("order")
    if target is None or not order or not 0<speed<=POLICY["maximum_speed_mm_s"] or lease<=0:return "stop"
    return f'drive {speed} {min(220,lease)} {int(target*1000)} {order}'
