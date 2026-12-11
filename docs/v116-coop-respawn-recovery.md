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
presentation packets, cinematics, joining, silence and host exclusion.
Seven director cases also cover that stale callback, vehicle perspective,
active cinematics, legitimate death spectating, ordinary respawn, healthy
first-person and debug views. Six negative controls restore each old fault or remove cinematic protection;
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

## Signed package

[Halo-v116.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-384cb3a021648191b330d728c6cc70db_49a60bc323e081919f4425462b9a1be6&account_id=personal)
was built from `0e4eb3f1d017fc2098323f2f789d57c25e5f3047` by
[Android qualification](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48894917426).
Package: `com.halo.decomp.experiment`, versionCode 116, 41,957,941 bytes.
SHA-256: `65e593a7e568513d233f0cd821b758b7b22fd03aa97995962664bb22c15f1215`.
The independently verified APK v2 signer remains
`d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`.
APK/artifact CRCs, artifact digest, manifest, AArch64 guest ABI 2 and low
address segments, three retained font assets and selected helmet icon passed.
The update guest matches the separate shared-platform Android release except
for four compile-clock bytes. Full verification metadata is in
[verification/v116-release.json](verification/v116-release.json).

Install as an update on all group phones. Protocol 72 is compatible with
v115, but an older joining phone does not receive these local recovery fixes.
No map import or playlist replacement is needed. Phone copy to
`Download/Halo/Halo-v116.apk` is unconfirmed: RDC timed out without a device
response, and no receipt was observed. Inspect the target before repeating
that transfer. Nothing was installed, and no old installer was removed.

## Completed qualification

All platform debug/release builds passed on the packaged source in
[shared-platform qualification](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48894921502).
Its first Linux main suite recorded 1,886 passed, 13 skipped and 13 subtests;
16 new recovery cases could not compile because strict Clang rejected
write-only bookkeeping globals in the fake world. The fixture now checks
those authoritative allocation/deletion guards and the detachment count.
Production game sources and packaged build scripts were unchanged.

[Focused qualification](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48898557172)
then passed all 74 recovery/adjacent checks and 35 subtests under the real
32-bit harness, including all 23 new production recovery cases. It also
finished the Linux gates after the earlier failed step: dedicated-server
checks 2 passed/18 skipped, ordinary/full-LTO ELF light storage checks passed,
and controller/HUD checks 30 passed. The source comparison with the packaged
commit passed in that run. Intermediate focused attempts were blocked by
container Git setup, before running these checks; the successful run is the
qualification receipt. The temporary focused-workflow option was then removed,
retaining the existing build/release gates and the new Android recovery test.

Physical campaign acceptance remains pending. The later direct phone download
returned HTTP 403. The SCP attempt through the existing Forge SSH connection
also timed out without a receipt; a subsequent directory listing still showed
v115 and no v116 installer. Use the saved APK link, or inspect the phone before
another transfer. No installation was performed.
