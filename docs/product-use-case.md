# Product use case

Warehouse fleet software issues routes to many robots. Central connectivity and
schedule logic can fail or issue invalid commands. A local gate can reject
invalid/stale commands and switch to a stopped condition without waiting for a
cloud response. This prototype is a demonstration of that concept using
synthetic orders and numerical motion, not an industrial safety controller.

**Pitch:** A vendor-neutral, local policy and watchdog bridge for autonomous
mobile robots, between fleet orders and an independently validated control
interface. Operators see precisely why a route was rejected, how connectivity
failed, and what verified recovery requires.

**Why investigate QNX:** Microkernel message passing, monotonic timer pulses,
priority scheduling and process isolation offer a concrete architecture for
a deterministic edge component. The Linux prototype proves functional logic
only; it does not prove QNX latency or that QNX is mandatory for the product.
Operational safety requires a certified independent safety path, hazard analysis
and the applicable standards before real robot use.

**Possible paid product:** per-robot/edge license with a site policy editor,
audit export, fleet-vendor adapter packages, deployment support and enterprise
maintenance. Start with a paid integration assessment on a simulated testbed
or permissioned lab, not safety or certification claims. Validate with operators
and integrators before committing to pricing. Commercial QNX licensing must
be addressed before commercial evaluation or deployment.

**MVP evolution:** validated VDA5050 version and MQTT interoperability;
signed/authenticated fleet messages and topic ACLs; persistent anti-replay state;
validated map/position semantics, obstacle and battery telemetry from trusted
sources; separate control and safety functions; QNX-native IPC, watchdog and
target timing/latency budgets; adversarial/fault-injection and hardware-in-loop
tests on authorized test rigs; independent safety engineering and certification.
