# v111 co-op respawn clearance

The December 8 playtest rejected v110's campaign respawn change: players
intermittently launch upward and can die on impact. Other respawns work.
The exact reported launch/death has not been reproduced on a physical phone.

## Confirmed source faults

v110 supplied object-type flags to collision_test_pill, but the real engine
function calls only collision_bsp_test_pill. It never checks players,
vehicles or other live objects. The analytic fixture incorrectly gave that
stub object collision behavior, so its old occupancy check was misleading.

The master _collision_test_objects_bit was also absent from v110's floor,
path and body masks. Type flags alone do not enable object tests. Its
elevator support test therefore did not reflect the real vector contract.

A centered biped's position was raised by its radius in the selector, then
again by object_new's biped_adjust_placement. This checked a different
capsule from the one actually created.

## Correction

Enable object queries explicitly. Use the existing collision_fix_pill with
distance zero to check the supported capsule against structure and objects.
Reject any result that changes its position. There is no upward relocation
or alternate high spawn. Keep the bounded floor, slope, edge-support,
same-level path and BSP checks; no clear supported capsule means waiting.
Respect the existing co-op player-collision setting and always check vehicles.

Return a floor-based placement, leaving the centered-radius adjustment to
object_new exactly once. New objects already have zero linear/angular
velocity through object_placement_data_new; no new launch impulse is added.
No fall-damage immunity or forced flying state is used.

Protocol 72 separates the new host placement/collision policy from v110.
Gameplay packet layouts and launcher HLP8 plans are unchanged. Every phone
must update to v111 for the same native protocol.

## Verification

The selector harness now compiles the real collision_test_pill,
collision_fix_pill and biped_adjust_placement functions from the sources.
It proves the BSP-only query misses an occupied capsule while the real
zero-distance query rejects it. The fake collision-feature world models
object overlap; this is not a full physics simulation or retail-map replay.

22 cases cover existing ground/tunnel/cliff checks plus occupied bodies,
player collisions off, vehicle/scenery edges, a blocked moving lift, centered
placement and the two APIs' different behavior. Four negative controls restore
an unsupported fallback, the BSP-only body check, missing object master flag,
or duplicate height offset; each fails its safety assertion.

All 26 checks passed using Forge's host compiler and strict host GCC. These
are development checks, not the project's 32-bit ABI. Nine package/capacity
checks passed. Android, Linux, Windows and web CI all passed on source
`302cd28a8ced52fcb1709212098d1afadfd5b722`. Linux's main suite finished
with 1,869 passed, 13 skipped and 13 subtests passed, including all 26
respawn cases under the real 32-bit harness. Dedicated-server checks:
2 passed, 18 skipped; HUD/controller checks: 30 passed. Two-peer/16-bot
insertion passed; the optional spectator case was skipped.

Signed APK: versionCode 111, package `com.halo.decomp.experiment`,
41,957,373 bytes, SHA-256
`5b072ea57bd9a3631f97a0a793628e8e2e149603b56c2de6d224574d38f4b3ba`.
The APK v2 signature retains the existing signer
`d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`.
Independently verified the CI archive digest, archive/APK CRCs, signature,
package/version, guest architecture and 32-bit address bounds, retained Bomb
diagnostics, two fonts and all seven Bomb callout resource names/payloads.
[Halo-v111.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-c1082588c4b88191b077384e3757774c_49a60bc323e081919f4425462b9a1be6&account_id=personal).

[CI run 48004135751](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48004135751).
Phone copy was not performed: the RDC command timed out and the fallback
file interface reported the phone offline. Nothing was installed or deleted.
The saved APK is available for manual download and installation as an update.

Physical acceptance still requires repeated respawns on the affected mission:
on foot and beside vehicles/other players, inside tunnels, near cliffs and
on/near lifts. Verify no launch, no fall death, support under the final body,
and waiting when blocked. Full reproduction of the reported launch remains
open until those live checks or an equivalent real-engine replay establish it.
