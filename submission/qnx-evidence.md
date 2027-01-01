# QNX relationship — source-level preparation, runtime not verified

The delivered project is a Linux simulator; a QNX 8.0 build or run has never been established. The preflight recorded in `../submission-evidence/qnx-preflight.json` checked that qcc, q++, qemu-system-x86_64 and qemu-system-aarch64 were not available on PATH, no standard SDK installation path matched, QNX_HOST/QNX_TARGET/QNX_CONFIGURATION were unset and /dev/kvm was absent. No authorized target image was present in the project. No SDK, cloud trial, licence purchase or download was initiated.

Source-only evidence:
- `../qnx/qnx_main.c`: proposed QNX 8 adapter using ChannelCreate, ConnectAttach, MsgSend, MsgReceive, MsgReply, a CLOCK_MONOTONIC 25ms timer and SIGEV_PULSE.
- `../qnx/Makefile`: conditional qcc gcc_ntox86_64 target.
- `../scripts/qnx-guest-bridge.sh`, `../docs/qnx-integration.md`, `../docs/qnx-design.md`: planned integration and smoke checks.
- Portable policy C exists and compiles for Linux only in the verified run.

**Not available:** QNX 8.0 version/architecture console capture, official SDK version log, QNX-native build output or binary, licensed runtime image, actual QNX boot/IPC/timer/runtime logs, native QNX process supervision test evidence, QNX latency measurements, QNX screenshots.

**Next:** obtain legitimate QNX SDP 8.0 entitlement and an official target image; follow [QNX Everywhere](https://qnx.software/en/developers/get-started/qnx-everywhere) and the official documentation linked in the integration guide. Confirm supported host and QEMU/hardware availability. Build a separate native artifact, hash and run it on the genuine target, record the exact commands and results, and test native timer/IPC/supervision and the scenarios separately. No claim of QNX compliance, hardware safety or real-time deadlines is made here.

**Public video:** not yet available. No demonstration video has been recorded or published; [the recording plan](demo-script-under-3-minutes.md) describes Linux evidence footage, not QNX footage.
