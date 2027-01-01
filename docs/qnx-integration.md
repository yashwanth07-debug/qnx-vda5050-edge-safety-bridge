# QNX integration preparation

> **QNX verification pending. QNX SDP was not available in this environment. No QNX compilation or execution result is claimed.** No licensed SDK or QNX image was downloaded for this project. No QEMU guest or physical robot was used. Linux test results are not QNX results.

The detailed design and official reference links are in [QNX target design](qnx-design.md). Keep the portable C product core and QNX entry point separate. `qnx/Makefile` provides a Linux target and conditional qcc target; Linux requires no QNX headers or libraries. The QNX-specific source models synchronous message passing, timer/pulse delivery, and the same bounded policy core. Process supervision is currently an observed Linux host feature, not proof of native QNX restart behavior. Native IPC, timers, scheduler and supervision remain unverified target integration work. A production resource manager or named IPC boundary is not included.

## Future licensed-host workflow (not executed)

1. Use [QNX Everywhere](https://www.qnx.com/getqnx) or the official [QNX commercial evaluation route](https://www.qnx.com/products/evaluation/) for the correct entitlement. Sign in/create the account and accept licensing terms yourself; a non-commercial entitlement may not cover a commercial product evaluation. This project deliberately does not request credentials or download the SDK. QNX account login is necessary only for licensed package acquisition/access, not for running this Linux prototype.
2. Obtain the correct authorized SDP 8.0 installation and target image on a supported development host, verify the actual package sizes and compatibility first, then follow the official [QNX Everywhere guide](https://www.qnx.com/developers/docs/qnxeverywhere/introduction.html) and [custom target image guide](https://qnx.com/developers/docs/qnxeverywhere/com.qnx.doc.target_images/topic/cti/about.html). QNX Software Center, proprietary target images and QEMU do not form part of this release.
3. Source the actual installed SDK environment and select the target architecture. Example (adjust the path):

```sh
. "$HOME/qnx800/qnxsdp-env.sh"
qcc -V
make -C qnx bridge-qnx QCC=qcc QNX_VARIANT=gcc_ntox86_64
file qnx/bridge-qnx
```

`QNX_VARIANT` is architecture-specific. Review the officially installed qcc variants and change this value only for the permitted target. Build output must be logged. A successful compile alone is not proof of execution.

4. Prepare an official licensed QNX QEMU image following the target guide. Use its documented QEMU launch parameters and guest networking instead of guessed image/boot command combinations. Check host virtualization capability and resource requirements; if KVM is unavailable, use software emulation only where supported. A booted guest must provide actual `uname`, OS/version and network/console evidence.
5. On an authorized disposable test guest, deploy the source-built target executable. Example of an SSH alias `qnx-demo` that you configured only for that guest:

```sh
ssh qnx-demo uname -a
scp qnx/bridge-qnx qnx-demo:/tmp/bridge-qnx
ssh qnx-demo chmod +x /tmp/bridge-qnx
printf 'FLEET\nPROC UP 1\nROBOT 1 READY 85 0 none\n' | ssh -T qnx-demo /tmp/bridge-qnx
```

This base normalized-message smoke command exercises the input path, not a complete motion/heartbeat/restart test. The existing optional guest wrapper allows a host-side simulation to point its native engine at an authorized guest; see `scripts/qnx-guest-bridge.sh` and the corresponding example in `qnx-design.md`. That path has **not** been verified on QNX. Do not place proprietary target artifacts or credentials in the Linux release or evidence.

6. Verify API compatibility and native timer deadlines, IPC backpressure, process failure supervision, and scheduler priority behavior in QNX. Repeat the synthetic seven scenarios, with build/runtime evidence separated from Linux. Record QNX version and architecture, licensed image identity, build hash, target logs, actual timings and limitations. Before considering production, add a hardened QNX-native process identity/supervision/resource-manager boundary, separate nonblocking audit sink, and qualified independent industrial safety review. Do not connect this prototype to a real robot.
