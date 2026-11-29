# VIP escort targets and recording diagnostics

Source changes following the November 28 v88 playtest. No signed APK has
been built from this checkpoint.

## VIP

Only successful extractions score. The prior five-attempt limit is removed;
failed escorts, timeout and defender departure do not advance either score.
Attempts alternate until a team reaches the selected target. Match Workshop's
Score to win now sets the number of successful escorts, default three, with
the existing one-to-five-hundred range. The HUD shows the current attempt
and escort target. There is no fixed number of attempts or scoreless draw.

The existing score_to_win variant field carries the target. The VIP snapshot
remains 44 bytes; its validator uses the agreed target and accepts later
attempts. Network protocol 61 prevents older phones from rejecting them.
Every participant must install the new build when it is ready.

## Recording

RecordingLog keeps at most two 24 KiB files in Halo app storage. Logs survive
normal app restarts and record the phone model, Android/app version, consent,
service/projection/display startup, encoder setup and fallback, numeric Android
encoder errors, visibility/state gates, ten-second byte-count heartbeats,
storage limits, finalization, video duration and highlight processing.
Exception classes and causes are recorded without exception messages or
consent data. No recording frames, consent identifiers or account data enter
the log. Log rotation and unavailable storage do not block gameplay.

The existing Tools diagnostic export includes both files and existing process
exit history. Export native log tails are bounded separately so adding video
history does not crowd a normal report beyond its size limit. A new failed
match on the affected phone is still required to identify its recording bug;
adding diagnostics does not establish the cause or fix it.

## Automatic map downloads

Still feasible over the same hotspot, directly from the host. Native custom
map sharing already supports hashes, partial downloads, required resource
maps and joining after a download. Its implementation remains in map_share.c.
The newer Android shared lobby checks the guest's map before launching the
native game. NativeLobbyMatch.checkMap currently reports a missing map as a
start failure, so the native downloader cannot handle that path. The native
launcher_lan_match.h path independently checks map playability before
creating a client; restoring downloads must account for both checks.

No map-transfer behavior was changed in this checkpoint. Restoring it needs
a download phase integrated with lobby preparation and roster readiness,
visible progress/cancel/resume, and checksum validation before release. A
large download must not be squeezed into the current start-ack timeout.
The map-only Java transfer also has a narrower original-map repair catalog;
custom-map transfer and original-map repair should keep their existing scope.
No internet download server is required for host-to-guest LAN delivery.

## Verified

- Actual native VIP module: 108,144 checks, including 30 scoreless attempts,
  targets 1/3/5/500, both starting teams, five-attempt combinations, custom
  target in the real engine wrapper, stale/conflicting/malformed snapshots.
- Existing Bomb Run module: 6,476 checks; actual presets: 50 checks.
- Actual native rule bridge accepts the VIP escort target.
- Java RecordingLog: 14 checks, including rotation, restart-readable history,
  symlinks, redaction, event injection, failures and unavailable storage.
- Java HaloDiagnostics: 27 checks, including exported recorder errors.
- Java Workshop/rule/launcher and TCP lobby/playlist regressions passed.
- Existing video source-contract checks passed.

Full Android/native/web builds and physical capture/controls/network testing
remain pending. The tested changes are preserved in source checkpoints.

## Playlist return

The launcher waits for the dedicated :game process to exit before reporting
its result and starting the next match. Android can cache that process after
HaloActivity finishes, leaving that gate closed indefinitely. On finishing a
lobby match, HaloActivity now completes its existing cleanup and SDL teardown,
then terminates only its own :game process. Configuration changes and the
launcher process are excluded. Return/result/next-entry diagnostic events
show where any remaining transition stalls. The native return receipt and
host-confirmed playlist rules remain intact. Ordered/shuffled/looping and
host/guest return regressions passed; physical sequential matches still need
a playtest.
