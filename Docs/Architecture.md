# Code organization

The repository root contains the mod entry point, project/build metadata and contributor guides. In-game implementation is grouped by responsibility:

| Directory | Responsibility |
| --- | --- |
| `Runtime/` | Scenario parsing, execution context, update loop, result lifecycle and synthetic player input |
| `Steps/` | Shared scenario operations built on the runtime |
| `Capture/` | Back-buffer capture, frame metadata and recording schedules |
| `Diagnostics/` | Optional observation and measurement, without consumer gameplay interpretation |
| `Fixtures/` | Controlled game entities used by scenarios |
| `Networking/` | Test-server mutation commands and client acknowledgements |
| `Extensibility/` | Public, namespaced registrations for independently maintained test adapters |
| `scripts/` | Build/process orchestration, artifact generation, generic verification and Python tests |
| `examples/` | Independently built adapter examples; excluded from the core mod |

The public `TerrariumCore` namespace and type names remain stable across this file reorganization. Folder ownership does not require consumers to change imports or reflection paths. The root `TerrariumCore.cs` only delegates network packets to `Networking/TestCommandHandler.cs`.

## Diagnostic files

| File | Observes | Activation |
| --- | --- | --- |
| `Diagnostics/ControlTrace.cs` | Synthetic controls, focus, selected item, animation and optional registered item probes | `TERRARIUM_CONTROL_TRACE` output path; client scenario only |
| `Diagnostics/DrawAllocationTrace.cs` | Managed allocation delta between projectile drawing hooks | `TERRARIUM_DRAW_ALLOCATION_TRACE` output path; client only |
| `Diagnostics/ProjectileSyncTrace.cs` | Projectile `SendExtraAI` hook calls, raw AI and registered probes | `TERRARIUM_PROJECTILE_SYNC_TRACE` output path |
| `Diagnostics/ServerProjectileTrace.cs` | Server or observer snapshots of projectiles, tracked NPC health and player positions; optional observer captures | `TERRARIUM_SERVER_TRACE` or `TERRARIUM_OBSERVER_TRACE` output path |
| `Diagnostics/TraceFilter.cs` | Shared short-name or qualified `Mod/Name` selection | `TERRARIUM_TRACE_TYPES`; no writer of its own |

These are diagnostics, not gameplay systems. Writers are inactive without their activation settings. Allocation samples cover only the measured hook interval, excluding subsequent serialization and probe collection. Serialization hook records do not prove delivery or measure packet sizes. World snapshots and probes allocate while collecting and serializing data, so do not use them to infer allocation-free gameplay. Consumer-specific expectations belong in external adapters and validators.

## Test NPC fixture

`Fixtures/TestNpcHits.cs` is a `GlobalNPC` component. `spawn_test_npc` uses its setup helper to create a stationary, harmless, knockback-resistant target with a known health baseline. It synchronizes the `Tracked` marker, current health and maximum health so joining clients configure the same target. Without explicit current-health synchronization, a full-health vanilla NPC could arrive with its vanilla health while the fixture's maximum was enlarged. It records projectile type, game update and damage only when that marker is set; `npc_projectile_hits` uses those records to check hit counts and intervals.

It also suppresses natural NPC spawns in the explicitly enabled test server (`TERRARIUM_TEST_SERVER`). It is reusable test infrastructure, independent of any consumer's weapons or AI layout. It does not define a released gameplay NPC.

## Changes and verification

Keep shared behavior in these directories. Add consumer-specific steps and probes through the API described in [Extending.md](Extending.md). After relevant changes, run the Python tests and serialize real-game Smoke, ExtensionSmoke and MultiplayerSmoke checks. Inspect reports and captures; do not modify the pristine `assets/` fixtures.

The 2026-12-06 reorganization was verified on Windows with tML 2026.10.3.1: all 28 Python tests passed, Smoke (`20261206-004113`) passed, ExtensionSmoke (`20261206-004155`) passed five assertions, and MultiplayerSmoke (`20261206-004218`) passed four scenario assertions and seven server/observer checks. Captures were inspected. MultiplayerSmoke exercises the moved command handler, NPC fixture and world recorder using vanilla content only.


The generic client reconnect runner was verified on Windows / tML 2026.10.3.1 on 2026-12-06: all 32 Python tests passed; Smoke (`20261206-051031`) passed one assertion, ExtensionSmoke (`20261206-051049`) passed five, and MultiplayerSmoke with the same client rejoining (`20261206-051111`) passed four assertions in each phase and six continuous server/observer checks. Captures from both multiplayer phases and both single-player checks were inspected. Reconnect uses a completed scenario's process exit; no consumer content or packed state assumptions are part of the runner.


Checkpoint-gated transport faults and FIFO stream delay were verified on 2026-12-06: all 36 Python checks passed, including byte-for-byte/order preservation through delay/jitter, a measured delayed probe round trip, disconnect/reaccept, invalid delay values and checkpoint validation. Smoke (`20261206-053212`) and ExtensionSmoke (`053230`) passed. Vanilla MultiplayerDisconnectSmoke (`multiplayer/20261206-053248`) passed four pre-fault assertions in an explicitly incomplete checkpoint, four assertions after reconnect and nine aggregate checks, with actual traffic through 60 +/- 25 ms directional stream delay and one forced transport close. Captures were inspected. This does not emulate IP packet loss or drive the in-process reconnect UI.

Observer process exit/rejoin was verified on the same platform on 2026-12-06: 37 Python checks passed, including persistent/missing/changed observer identities. Vanilla ObserverReconnectSmoke (`multiplayer/20261206-075656`) passed two assertions per actor phase and 11 aggregate checks; all three sides retained the existing NPC at 10000/10000 health. The initial runs `071053` and `071523` exposed the health synchronization defect and remain failed evidence. Smoke (`runs/20261206-075010`, one assertion), ExampleTestAdapter ExtensionSmoke (`075241`, five) and MultiplayerSmoke (`multiplayer/073216`, four assertions and ten checks) passed after the C# fix. Captures were inspected. Reconnected observations have their own trace file and clock; the server and main actor remain online. No consumer state interpretation is included.
