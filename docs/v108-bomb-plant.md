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
allow only the skull owned by Bomb Run. Ordinary Oddball and CTF objectives
retain their protection. The opening-carrier diagnostic also casts its slot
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

- Real Bomb module harness: 14,435 checks, both teams/sites, human/bot,
  release/movement/selection, death at tick 149, recovery and false-callout checks.
- Actual queue helper: 180 held ticks in each mode, release/repress, companion
  bit and unrelated buttons. Restoring the one-shot rule makes this test fail.
- Real-engine raw-X A/B, release/restart, leave-site and autonomous bot scenarios
  are required in CI, including no objective-deletion assertions.
- The initial real-engine run failed all five new scenarios and retained its
  diagnostic logs in Actions run 47666314459. It reproduced the human hold
  failure and the bot's post-plant deletion assertions.
- Final platform/package checks and phone/LAN acceptance are pending.
