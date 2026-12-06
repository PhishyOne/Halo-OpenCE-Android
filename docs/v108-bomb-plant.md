# v108 Bomb Run planting correction

The v107 phone report was reproduced in the real native engine using raw
controller X. The first Action tick reached Bomb Run; subsequent held ticks
were removed by player_queues_new.c's one-shot latch. The log changed from
skull-not-selected at tick 91 to released at tick 92, even with X held.
A release/repress produced exactly one tick of progress, then cancelled.

The queue now preserves continuous Action and the keyboard's action-only
companion bit in Bomb Run, in distributed and local dequeue paths. Other
modes retain one-shot Action; reload, equipment and flashlight remain latched.
The host still validates selected skull, unit identity, movement and range.
Release and stale inputs still cancel rather than completing from a timer.

A second production mismatch prevented bots: their normal desired weapon
request NONE means retain the weapon, but Bomb Run treated it as a switch
away. NONE is now accepted for auto-ready and ongoing planting. An explicit
request for another weapon still cancels.

The real-engine bot completed all 150 ticks, exposing existing assertions
against deleting objective weapons during a game. Both deletion checks now
allow the owned skull and an already-marked retiring skull. Deletion marks
the header first; the later weapon callback can complete after ownership is
cleared. An unowned live skull, ordinary Oddball and CTF objectives retain
their protection. A two-phase deletion regression covers the deferred callback. The opening-carrier diagnostic also casts its slot
to long so the large cseries enum cannot misalign its variadic arguments.

Diagnostics record eligibility transitions, start tick, progress each second
and cancellation reason (release, movement input, left site, selection,
carrier/identity/unit change, stale input, death or origin displacement).
No test controls are added to the gameplay UI. StageKit's debug fixture only
arranges starting position/team and sends raw X; it never writes progress,
weapon selection or plant success. The bot case supplies no X.

Protocol 70 requires every participating device to update together. The
snapshot layout remains unchanged. Android retains com.halo.decomp.experiment
and its existing signing key; update in place, never uninstall.

## Validation

- Real Bomb module harness: 14,447 checks, both teams/sites, human/bot,
  release/movement/selection, death at tick 149, recovery and false-callout checks.
- Actual queue helper: 180 held ticks in each mode, release/repress, companion
  bit and unrelated buttons. Restoring the one-shot rule makes this test fail.
- Real-engine raw-X A/B, release/restart, leave-site and autonomous bot scenarios
  are required in CI, including no objective-deletion assertions.
- The initial real-engine run failed all five new scenarios and retained its
  diagnostic logs in Actions run 47666314459. It reproduced the human hold
  failure and the bot's post-plant deletion assertions.
- The final source `45dc2822ee99523a2191893b6410aee63e957224` passes the
  real-engine A/B, release/restart, leave-site and autonomous planting cases,
  without deletion assertions. Start and completion ticks prove 150 counted
  ticks per plant; release discards 90 ticks before a fresh attempt.
- [Passing native logs](evidence/v108-bomb-native-passed.md) and
  [original failure](evidence/v108-bomb-original-failure.md) preserve the evidence
  beyond Actions artifact expiry.
- Final Actions run 47669482784 passed Android, Linux, Windows and web.
  Focused Bomb startup/plant checks: 11 passed. Main Linux suite: 1,842 passed,
  13 skipped, seven subtests; dedicated-server checks: two passed, 18 skipped;
  controller/HUD checks: 30 passed. Two-peer/16-bot insertion passed; the
  separate spectator case was skipped.
- Signed APK: versionCode 108 / test 108, 41,940,797 bytes, SHA-256
  `dbabf89b838db2f699c4b4bf0348efde48988399be6857a7d7e82fa4b494e569`.
  Package/signing identity match the installed experimental line. APK v2
  signature/content integrity, ZIP CRCs, AArch64 guest image, 32-bit guest
  address bounds, expected diagnostics, fonts and all seven resource-mapped
  Bomb WAVs were independently verified. The arm64_32 guest is packaged as
  an ELF64 AArch64 image; its data/pointer ABI remains ILP32.
- Phone touch/rendering, complete autonomous bot travel and physical group
  hotspot acceptance remain pending. The authored fixture proves planting
  behavior, not retail map/asset fidelity.
