#ifndef BRIDGE_H
#define BRIDGE_H
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#define MAX_NODES 8
#define MAX_ACTIONS 4
#define MAX_TOKEN 40
#define MAX_LINE 4096
#define ORDER_HISTORY 256
#define POLICY_VERSION "warehouse-demo-2"
#define BUILD_IDENTIFIER "linux-prototype-v2"
typedef enum { HOLD, PASS, REJECT, SAFE_STOP } State;
typedef enum { INIT, READY, MOVING, PH_HOLD, PH_SAFE_STOP, FAULT, RECOVERING, OFFLINE } Phase;
typedef struct { char id[MAX_TOKEN], type[MAX_TOKEN], blocking[MAX_TOKEN]; } Action;
typedef struct { char id[MAX_TOKEN]; int seq, released, na; Action actions[MAX_ACTIONS]; } Node;
typedef struct { char id[MAX_TOKEN], start[MAX_TOKEN], end[MAX_TOKEN]; int seq,released,speed,na; Action actions[MAX_ACTIONS]; } Edge;
typedef struct { uint32_t header; int64_t stamp; unsigned update; char id[MAX_TOKEN]; int nn,ne; Node nodes[MAX_NODES]; Edge edges[MAX_NODES-1]; } Order;
typedef struct { int max_speed, max_age, min_battery, fleet_timeout, robot_timeout; char allowed[160]; } Policy;
typedef struct {
 Policy policy; State state; Phase phase, last_phase; int latch, fleet, robot, fleet_was_ok, robot_was_ok, generation, battery, estop, speed, have_header;
 int64_t fleet_ms, robot_ms, lease_until, command_age_ms, rate_start;
 unsigned rate_count, used_orders; char seen_orders[ORDER_HISTORY][MAX_TOKEN]; char candidate[MAX_TOKEN];
 uint32_t last_header; char mode[MAX_TOKEN], blocked[MAX_TOKEN], order_id[MAX_TOKEN]; Order active;
 unsigned long events;
} Bridge;
int64_t mono_ms(void);
int64_t wall_ms(void);
int token_id(const char *s);
int parse_int(const char *s,int lo,int hi,int *out);
int parse_policy(Policy *p,int argc,char **argv);
const char *validate_order(const Bridge *b,const Order *o,int64_t wall);
const char *runtime_fault(const Bridge *b,int64_t now);
const char *parse_order(char *save,Order *o);
void init_bridge(Bridge *b,Policy p);
void bridge_input(Bridge *b,char *line);
void bridge_tick(Bridge *b);
void bridge_event(Bridge *b,const char *event,const char *reason);
void supervisor_event(Bridge *b,int up,int generation);
const char *state_name(State s);
const char *phase_name(Phase p);
int transition_allowed(Phase from,Phase to);
int set_phase(Bridge *b,Phase p);
const char *reason_text(const char *reason);
const char *reason_rule(const char *reason);
void stop_bridge(Bridge *b,State state,Phase phase);
#endif
