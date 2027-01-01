# QNX target design (source-only)

Status: the complete portable C core was compiled and executed on Linux. The QNX
adapter is present but **not compiled or executed on QNX**. No QNX SDP, qcc, QNX
target image, QEMU executable or /dev/kvm was available in the development
environment used for this release. No licensed package was fetched. No QNX
runtime timing claims.

## Target-side files

| File | Role | Evidence |
|---|---|---|
| bridge.h | bounded structures and APIs | Linux compile |
| safety_bridge.c | serial native state/decision loop; JSON events | Linux tests |
| command_validator.c | strict normalized parser | Linux tests |
| safety_policy.c | route topology, limits, timestamps, actions | Linux tests |
| heartbeat.c | real-time and monotonic clocks, watchdog predicates | Linux tests |
| watchdog.c | heartbeat deadline and process-generation transitions | Linux tests |
| state_machine.c | eight lifecycle states, transition allowlist, stop latch | Linux tests |
| event_codes.c | stable native reason codes and policy explanations | Linux tests |
| linux_main.c | poll/read adapter | Linux compile/run |
| qnx_main.c | QNX native IPC/timer adapter | reviewed against official APIs; uncompiled |
| Makefile | Linux and separate qcc targets | Linux target tested |

QNX-specific code is isolated in qnx_main.c; portable clock access is in heartbeat.c, while Linux process supervision lives in simulator/supervisor.py and supervision.py. The QNX adapter creates a fixed-priority channel with ChannelCreate,
ConnectAttach and a side channel, and uses a reader thread to hand off bounded
messages via MsgSend. The safety loop uses MsgReceive to receive messages and
timer pulses; replies with MsgReply. A CLOCK_MONOTONIC timer creates periodic 25 ms
SIGEV_PULSE notifications through timer_create/timer_settime. Pulse deadline
checks and input deadline checks invoke the same portable engine. A priority
request via BRIDGE_RT_PRIORITY is optional and reports scheduling failure.
None of the native API paths are verified by execution yet. The actual
supervision of the separate simulated fleet and robot processes is currently
on the Linux host. A production QNX deployment would need separate trusted
process identities, a nonblocking audit sink, measured priority/latency,
QNX-native process monitoring and an explicitly designed resource-manager or
named IPC interface. No resource manager or physical device interface is
implemented in this prototype.

## Official foundations consulted (not bundled)

- VDA5050 official spec and JSON order schema:
  https://github.com/VDA5050/VDA5050/blob/main/VDA5050_EN.md
  https://github.com/VDA5050/VDA5050/blob/main/json_schemas/order.schema
  The original bounded subset models orderId, orderUpdateId, headerId,
  timestamp, nodes, edges, sequenceId, actions and maxSpeed. It is not schema
  conformant for all order messages or a full interoperable VDA5050 client.
- QNX QSC and entitlement: https://www.qnx.com/getqnx
  https://www.qnx.com/developers/docs/qnxeverywhere/introduction.html
  https://www.qnx.com/products/evaluation/
- QNX ChannelCreate and timers:
  https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/c/channelcreate.html
  https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/t/timer_create.html
  https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.getting_started/topic/s1_msg_MsgReceivePulse.html
- QNX target image guide:
  https://qnx.com/developers/docs/qnxeverywhere/com.qnx.doc.target_images/topic/cti/about.html
- QNX official ports: https://github.com/qnx-ports/build-files
  ROS 2 Jazzy port: https://github.com/qnx-ports/build-files/tree/main/ports/ros2/ros2-jazzy
  (optional for a ROS-backed test environment; not installed; official build
  instructions recommend Docker).
- https://github.com/qnx/socketcan (future CAN integration, not used)
- https://github.com/eclipse-zenoh/zenoh (future distributed transport, not used)
- https://github.com/qnx/QNX-AI-workshop (optional workshop examples, not used)

QNX licensing and third-party libraries are separate from this original source's
license. No borrowed hackathon sources. No third-party dependency is bundled.

## Next smallest step: licensed target test

1. Sign in to or create a myQNX account at https://www.qnx.com/getqnx.
   Request and accept the appropriate license. The free license is for
   non-commercial use only; for a commercial product evaluation use QNX's
   official commercial evaluation/licensing route. Do not reuse or share
   proprietary SDK or target images outside the license.
2. Install QNX Software Center and authorized SDP 8.0 on an officially supported
   Linux development host and check that the host distribution is supported.
   Use the official QNX CTI instructions for the
   selected QEMU image and confirm software emulation viability. KVM is not
   exposed here; no guest currently booted.
3. On the licensed host, source the actual installed SDK environment and build:

```sh
# Example path; replace with actual installed SDK directory.
. "$HOME/qnx800/qnxsdp-env.sh"
qcc -V
make -C qnx bridge-qnx QNX_VARIANT=gcc_ntox86_64
file qnx/bridge-qnx
```

4. Boot the licensed QNX OS/target image using the supported QNX CTI guide.
   Verify `uname -a`, OS version, available RAM and the installed target
   utilities in QNX. Configure an authorized SSH host alias such as
   `qnx-demo` pointing only to that guest (use local QEMU port forwarding if
   supported). Copy and smoke-test the built binary:

```sh
ssh qnx-demo uname -a
scp qnx/bridge-qnx qnx-demo:/tmp/bridge-qnx
ssh qnx-demo chmod +x /tmp/bridge-qnx
printf 'FLEET\nPROC UP 1\nROBOT 1 READY 85 0 none\n' | ssh -T qnx-demo /tmp/bridge-qnx
```

A future end-to-end test can keep the host fleet/robot simulators and put the
native decision process in the guest via the optional SSH wrapper:

```sh
QNX_GUEST=qnx-demo ./scripts/demo.sh --once --bridge-binary "$PWD/scripts/qnx-guest-bridge.sh" --evidence-dir evidence-qnx
```

This wrapper is **not QNX-tested** and does not attest QNX execution alone.
Capture console output from actual `uname`, build logs, deployment hash,
native events and measured watchdog timing separately. On real target,
evaluate IPC/logging backpressure and scheduler configuration. No QNX claim
before successful build, boot and scenario execution.
