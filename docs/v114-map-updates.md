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
preservation, one-time behavior and symlink refusal. Twenty-three nearby
launcher/campaign/lobby checks and four subtests pass. Android-only exact-head
build and signed artifact verification are pending. No native gameplay,
protocol, microphone or bot behavior changes are included. The Playtest 3 ZIP
is unchanged.

Phone cleanup remains incomplete until the new APK runs on the phone and its
receipt or actual selection is inspected. Do not call the old maps removed
based only on the implementation or a successful build.
