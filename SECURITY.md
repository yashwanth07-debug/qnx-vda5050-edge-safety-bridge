# Security and safety notice

**Local simulation only. Not safety-certified. Not suitable for physical motion control.** No functional-safety, SIL/PL, ISO 26262, IEC 61508, real-world collision avoidance or real-time guarantee is claimed. QNX verification is pending; SDK was unavailable and QNX was not compiled or executed.

## Trust and isolation boundary

- The fleet generator, native bridge, watchdog supervisor and numeric robot process communicate using local messages. The gateway validates structural input and the C core validates bounded normalized data against policy. A movement permission is an expiring simulation lease, not a motor command.
- The application assumes the computer and its local process identities are controlled by the operator. Do not allow arbitrary external processes to write the trusted pipes. An attacker who controls the host, executable, clocks, policy or logs can defeat the prototype.
- Dashboard access is loopback-only. Only its fixed simulation controls are intended for use. Do not forward its port or expose it through a reverse proxy, public tunnel or remote host binding. A Host allowlist, same-origin Origin/CSRF checks, strict 512-byte POST body, five-action-per-second limit, fixed named operations, no arbitrary shell and headers restricting cross-origin use are included. No production session authentication, authorization, mutual TLS or multi-tenant isolation is provided.
- No secrets, hardcoded credentials or external API keys are needed. Do not add passwords or proprietary SDK artifacts to evidence or source releases.

## Abuse and fault surfaces

Untrusted JSON, duplicate keys, unknown fields, excessively large messages, non-finite numbers, invalid timestamps, sequence replay, unauthorized state changes, command floods, malformed robot telemetry, pipe backpressure, stale/replaced processes, clock faults, log tampering and hostile local web pages are all relevant. The prototype uses input bounds, strict validation, limited simulator commands, heartbeat expiry, explicit recovery, process ownership checks and a bounded retry policy as engineering safeguards. Native normalized messages are bounded to 4 KiB; the host limits JSON to 16,384 characters and queue capacity to 64. Native orders are limited to 20 attempts per fixed one-second interval; the 256-ID history does not evict entries. The simulation stops at the 10,000-event journal limit. Two restart attempts (150/300 ms backoff) per isolated simulation session prevent an endless restart loop. Restart window is the entire simulation session; there is no automatic time-based restart counter reset. Explicit reset starts a new history/restart budget and is not durable replay mitigation. These safeguards are not substitutes for production threat analysis. A report hash helps detect accidental changes, but without signing or an independent trusted record it cannot prove origin or prevent malicious regeneration.

## Required future hardening

1. Threat model the actual fleet transport, trusted robot interface and operator roles. Introduce authenticated and authorized MQTT/IPC endpoints, TLS, key lifecycle, per-robot ACLs, durable replay protection and bounded queues.
2. Verify schema/version interoperability and produce exhaustive malformed-input and resource-exhaustion evidence. Add independent clock health and timestamp-trust checks, rate-limit testing, fuzzing, and logging backpressure limits.
3. Verify process identity, timer semantics, scheduling, fault latching and watchdog supervision on a licensed QNX system; do not infer native results from Linux.
4. Establish independent emergency stops, hardware safety architecture, tested localization and stopping-distance models; conduct hazard/risk analysis and validation led by qualified independent safety engineers before any real robot use.
5. Establish signed, append-only or externally anchored logs and release signing, controlled configuration changes, hardened build/deployment, vulnerability management and tested disaster recovery.

## Reporting

Report a reproducible issue to the project owner through their authorized private channel. Include version, synthetic input, event IDs and exact reproduction; redact credentials and avoid real fleet data. Stop physical testing if a safety issue is suspected. This repository has no externally published security contact configured.
