# QNX VDA5050 Edge Safety Bridge — submission material

**Linux simulation verified · QNX target verification pending.** No physical
robot, no full VDA5050 or MQTT interoperability, no safety certification.

Start here:
- [Project description draft](devpost-description.md) and [project links](project-links.md)
- [Architecture](technical-architecture.md) and [build and run](build-and-run.md)
- [Testing evidence](testing-evidence.md) and [QNX relationship](qnx-evidence.md)
- [Sub-three-minute recording plan](demo-script-under-3-minutes.md)
- [Requirement mapping](requirements-checklist.md)

This folder contains description text, timing plans and a requirement mapping
kept alongside the working project. The Linux source, native safety core and
recorded evidence in the rest of the repository are the authoritative technical
material; see the root [README](../README.md).

The proof today is a simulation on Linux. Reviewers can rebuild and reproduce it
without credentials, an Internet connection or a proprietary SDK. Do not expose
the dashboard or connect physical hardware. For genuine QNX verification use the
authorized target workflow in [QNX integration](../docs/qnx-integration.md).
