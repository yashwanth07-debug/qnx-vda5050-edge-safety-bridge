# Product roadmap

This is a simulation-only prototype, not a certified or deployed product. The following are gates, not promises of delivery dates or claims of existing capabilities.

| Gate | Work | Exit criterion |
|---|---|---|
| Linux engineering release | Bounded inputs and deterministic decisions; fault injection; report exports; portable release | Actual scenario, test and extraction logs |
| Protocol interoperability | Pin chosen VDA5050 version; implement/test complete relevant schema and transport adapters; explicit command/state semantics | Isolated integration across compatible simulated endpoints with repeatable logs |
| Licensed QNX port | Obtain proper entitlement; cross-build; boot authorized guest; run native IPC, timer and process supervision tests | Actual QNX build and runtime evidence, not Linux substitutes |
| Security engineering | Authenticated transport, ACLs, anti-replay state, independent clock health, process identities, signed evidence and deployment | Threat-model review, negative tests/fuzzing and controlled release |
| Industrial testbed | Integrate only in approved non-production lab; working safety boundary, independent interlocks, validated localization/braking | Documented risk analysis and independent verification by qualified engineers |
| Commercial readiness | Select license, support scope, integration SLAs and applicable safety/regulatory requirements | Qualified legal, licensing, safety and customer validation; no physical deployments before required approvals |

Prioritize the first missing dependency: correct licensed QNX SDP and a supported host/official target image. Without them no QNX run can be claimed. Continue independent engineering in Linux meanwhile. Avoid heavy middleware until an actual adapter requires it; retain local JSON and reproducible evidence for diagnosis.
