# Co-op respawn recovery, v116

Reported December 11: the host sees a guest respawn, but that guest keeps
watching the host. Jump can still affect the guest's body. Killing that
body and allowing another respawn clears it. The physical incident has not
been reproduced or captured in guest logs; these are verified source defects
and recovery paths, not a claim of physical acceptance.

The prior two-second/12-second bounded object resync detects an unusable
local unit. However, a reliable living-object snapshot reused a same-handle,
same-definition corpse without undoing its death. Repeated snapshots therefore
could not repair that replica. For local co-op players only, a reliable live
snapshot now replaces a dead replica using the existing reference-cleaning
object delete/create path. The host's unit, death count, spawn point and
inventory authority are unchanged. Failed allocation follows the existing
bounded retry mechanism. Host corpses, unowned AI, remote units, ordinary
multiplayer and healthy replicas retain their previous behavior.

A host-confirmed usable unit now repairs a mismatched local control binding
when the player datum already names that same unit. Healthy updates do not
reset input or look direction. Camera ownership compares its actual scripted
state with its cached network state. Outside a cinematic, an available view
releases the host camera each client tick, including ticks without a new
presentation packet. Scripted cinematics and the no-survivor joining camera
remain protected; the existing silence fallback remains. The camera director
also restores the live player perspective if scripted ownership has ended
but the selected callback still renders the old scripted host view. This
preserves vehicle perspectives and deliberate debug cameras.

Protocol 72 and HLP8 are unchanged: this corrects local application of existing
host messages, with no packet or shared simulation-rule change. All group
phones should use v116 to receive these client fixes.

## Development verification

`python3 tools/test_coop_respawn_recovery.py -v` compiles production functions,
including the full object-create/reuse function, against a deterministic fake
client world. Sixteen cases cover corpse replacement then attachment, stable
healthy updates, host corpse, remote/unowned/non-unit objects, multiplayer,
failed allocation, stale controls, camera-cache disagreement, respawn between
presentation packets, cinematics, joining, silence and host exclusion. Seven director cases also cover that stale callback, vehicle perspective,
active cinematics, legitimate death spectating, ordinary respawn, healthy
first-person and debug views. Six
negative controls restore each old fault or remove cinematic protection;
each must fail its corresponding behavior assertion. The original reuse
branch fails the corpse recovery case.

`tools/harness/tests/test_coop_respawn_binding.py` runs the same production
paths under the project's 32-bit harness. The standalone test also runs in
Android preflight. These fixtures model object lifetime and camera ownership;
they are not a complete physics simulation or a two-phone campaign session.

Physical acceptance: repeatedly kill/respawn both guests in a three-phone
campaign; verify each sees and controls their own unit on the first respawn,
including after a checkpoint reload and cutscene. Verify legitimate death
spectating, jump-to-next, no-survivor/team-wipe behavior and vehicle respawns.
Record a guest diagnostic export if the issue recurs. Do not use host killing
of an already living guest as the intended recovery.
