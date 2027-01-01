# VDA5050 support and transport scope

Reference: the official [VDA5050 repository](https://github.com/VDA5050/VDA5050), [English specification](https://github.com/VDA5050/VDA5050/blob/main/VDA5050_EN.md) and official order schema: [json_schemas/order.schema](https://github.com/VDA5050/VDA5050/blob/main/json_schemas/order.schema). This is a deliberately bounded, original, VDA5050-style prototype, not an official library or a claim of compliance. The local demonstration configuration references version 2.1.0; it does not implement all fields of that version or current upstream revisions.

## Orders and telemetry

| Field/concept | Scope in this prototype |
|---|---|
| `headerId` | Integer order message sequence, checked for monotonic progression within a run |
| `timestamp` | Strict UTC timestamp YYYY-MM-DDTHH:MM:SS[.mmm]Z, default max age 2,200 ms and tolerated future skew 100 ms. Clock trust is not established cryptographically. |
| `version`, `manufacturer`, `serialNumber` | Checked against configured demonstration identity/version; not an authentication mechanism |
| `orderId`, `orderUpdateId` | IDs of 1–39 ASCII identifier characters; repeated IDs and non-increasing headers rejected; native history is 256 IDs without eviction. Only orderUpdateId=0 is accepted; all nonzero updates, active order replacement and horizon extension are unsupported. |
| `nodes` | At most 8 nodes, with sequence 0,2,... and released=true: bounded ordered route elements: `nodeId`, `sequenceId`, `released`, actions; checked against static local map |
| `edges` | At most 7 edges, sequence 1,3,..., released=true: bounded ordered links: `edgeId`, `sequenceId`, `released`, `startNodeId`, `endNodeId`, `maxSpeed`, actions; topology and local speed policy applied |
| `actions` | At most four actions per node/edge; only noop / NONE blocking, no nonempty parameters, unique action IDs. Unsupported action types, parameters and blocking modes are rejected. |
| Target position | Optional nodePosition is strictly checked against trusted local x, y=0, and mapId; the last route node is the scalar target. No arbitrary coordinate acceptance or coordinate transforms. |
| Requested speed | Edge maxSpeed is m/s input with exact integer millimetre precision; parser accepts 0–100 m/s but policy rejects zero and values above local configured 0.8 m/s. The permission uses the first edge speed; it is not physical motor control. |
| Robot identity and state | Configured synthetic identity, heartbeat freshness, battery, motion/state, obstacle/blocked zone, e-stop and process generation are local telemetry |
| Connection | Fleet/robot connection health is represented as simulator status; this is not tested VDA5050 MQTT Last Will and Testament interoperability |
| Visualization | Simulated position, target, and movement history can be shown locally, not a production visualization topic implementation |
| Instant actions | Exactly one action per JSON message: cancelOrder, startPause, stopPause; HARD/NONE blocking accepted and empty parameters only. Cancel/pause revoke motion permission; stopPause requests explicit health-checked recovery, not automatic motion. Instant action headers strictly increase and action IDs are tracked separately (256 limit). Unsupported input is rejected as INVALID_JSON/INSTANT_UNSUPPORTED. Full action lifecycle is not implemented. |
| Unknown fields | The Python gateway records the received order/instant-action JSON before normalization; strict objects reject unknown fields, with no pass-through. Unknown data cannot grant an additional permission or silently override policy. |
| Safety policy | Local configured maximum speed/age, battery minimum, zones, freshness and state constraints; not a claim of compliance with an industrial safety standard |

A strict parser checks shape, types, integer ranges, identifiers, known topology, duplicate JSON keys, malformed data and command bounds. The normalized native parser remains independently bounded. Native message size is 4 KiB; host JSON has a 16,384-character limit. Native order rate is 20 per fixed one-second window. Local state/connection/visualization are snapshots in GET /api/state under the published object, not MQTT topic publications. Read `configs/` and the source for precise configured values and supported tokens. Time comparisons and in-memory order history are limited to a single development run; durable replay protection is future work.

## Transport modes

- **Local JSON:** synthetic fleet and robot messages, routed by the host supervisor. These messages are the test input/output boundary.
- **stdin/stdout:** bounded normalized native command line and structured JSON events. This transport is usable without a broker; it does not connect to physical devices.
- **Optional MQTT interface:** a future adapter boundary, not a mandatory installed dependency, active broker or verified MQTT implementation. No public network binding or external broker is required or enabled in this prototype.

A future MQTT integration requires an explicitly pinned VDA5050 version and official schemas, topic namespace, authentication and authorization, TLS, topic ACLs, replay/retained-message handling, QoS, connection/Last Will behavior, load testing, and cross-vendor schema/transport verification. Treat future order/instant action/state/connection/visualization support as unverified until confirmed against actual compatible endpoints and the version-specific specification in an isolated simulator environment.
