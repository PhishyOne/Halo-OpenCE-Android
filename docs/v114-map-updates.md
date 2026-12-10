# v114: update custom maps and retire old Royale prototypes

The installed importer rejected every already-installed filename, so it could
not apply the Basement Playtest 3 map. The earlier instruction to replace it
was incorrect for v113. Import Maps now validates each local map or preview in
a staged file before updating a matching name. The previous file is retained
as `.previous`; a failed promotion attempts rollback, and an interrupted
update's backup is recovered before the next valid update. Only the explicit
local UnifiedMapImport path enables replacement. The default importer and
network receivers retain their no-overwrite behavior. Stock-map repair is
unchanged. The Tools description and import result state update/backup behavior.

The launcher also performs a one-time retirement of the obsolete Royale files
`halo_royale.map`, `east_millworks.map`, and `east_millworks_v1.map` through
`east_millworks_v8.map`, including their eight-hex-digit LAN filename suffixes.
Their previews move with them. Actual files are moved out of `custom_maps` to
`retired_custom_maps`, so both launcher and native selection stop enumerating
them. Files remain recoverable; this does not erase downloaded ZIP archives,
stock maps, the Basement map, unrelated custom maps, or shared resources.
A durable receipt prevents repeatedly retiring later explicit reimports.
Existing destinations are never overwritten during retirement. Symlinks and
unsafe directories are rejected. Migration is skipped while the game process
is running or its status cannot be established; a failed migration retains
its moved files and retries on a later clean launcher creation.

Local qualification: 32 production-Java file operation assertions passed,
covering ZIP replacement, one-backup rotation, invalid data/CRC preservation,
interrupted update recovery, unsafe backup paths, exact-name retirement,
preview preservation, exclusion from installed directories, unrelated/stock
preservation, one-time behavior and symlink refusal. Twenty-seven nearby
launcher/campaign/lobby/theme checks and 117 subtests pass. Existing importer,
pack and unified-import/real-network fixtures pass 34, 68 and 42 checks; the
separate TCP transfer fixture passes 48 checks. No native gameplay,
protocol, microphone or bot behavior changes are included. The Playtest 3 ZIP
is unchanged.

Phone cleanup remains incomplete until the new APK runs on the phone and its
receipt or actual selection is inspected. Do not call the old maps removed
based only on the implementation or a successful build.


## Signed release and delivery

[Android-only build 48475791546](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48475791546)
passed all Android checks, signing, packaging/font/icon and touch gates at
source `38d89bea6e471e779727e7c2dad7ccb8d8036e31`. Other-platform jobs were
skipped. The initial theme-check failure and obsolete unified-import fixture
expectation were corrected before this final run.

[Halo-v114.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-a4e3220618048191b2ca390344645d7c_49a60bc323e081919f4425462b9a1be6&account_id=personal):
41,957,709 bytes, SHA256
`6709da859fdb02ef6de8c5de19e00d0f623ee2ae80cc9ca7afaa6883311f09d4`.
Valid APK v2 signature with retained signer
`d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`;
package `com.halo.decomp.experiment`, versionCode 114. Verified artifact digest
`3e68ff9a09d9066a15b77274e43d2c71c80a031dc039550e338416b652ebf976`,
ZIP CRCs, manifest/microphone permission, actual low-address AArch64 ILP32 guest
header, unchanged licensed fonts/icon, and the new cleanup/update classes in
the packaged DEX. Native gameplay/voice source remains unchanged from v113.

RDC copied and independently rehashed `/sdcard/Download/Halo/Halo-v114.apk`
to the size/digest above; transfer exited zero. This is delivery, not observed
installation or cleanup. Update the APK in place, open a clean launcher to run
the one-time retirement, then import the existing Playtest 3 ZIP. The map ZIP
hash/bytes are unchanged. The map's physical terrain retest, HUD scaling
compatibility issue, and queued advanced bot AI remain separate work.
