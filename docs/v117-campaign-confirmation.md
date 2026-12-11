# Campaign confirmation actions

The host reported A doing nothing on the REVERT TO SAVED and RESTART LEVEL
confirmations while B could cancel. Both production callbacks explicitly
returned FALSE in every network co-op game. This rejected the confirmation;
the old guard prevented a reset of just the local machine.

The host's checkpoint confirmation now checks for a saved checkpoint with the
current player/machine roster, closes the pause stack, and queues the existing
shared revert. The host keeps its simulation clock moving forward and the
clients follow existing co-op synchronization. Explicit confirmations do not
use the automatic mission-failure loop throttle. A missing or incompatible
checkpoint gives a notice pointing to RESTART LEVEL.

RESTART LEVEL queues a reliable session round reload of the same map for the
connected group. Once the machines are ready, its zero-delay countdown starts
the round. It does not call the mission-completion/profile-unlock path. The
lobby may appear briefly while the group transitions. A client confirmation
shows a host-only notice. B/cancel and solo callbacks keep their existing
routing. No new network message or protocol is introduced (72/HLP8).

Production-function fixtures cover 16 cases: host/guest authority, missing and
incompatible checkpoints, queued checkpoint invalidation, clock restoration,
deferred group reload, failure, solo restart/revert and paused handling, and
invalid server/game states. Six negative controls restore the rejection or
remove authority, checkpoint, shared-reset, clock or countdown safeguards.
The fixtures are deterministic client/server stand-ins, not a physical
three-phone campaign session. Source/game and runtime compilation, plus actual
phone confirmation and full-group reload, remain release/acceptance gates.

The v116 spectator/body/control recovery is retained. The separate Blood Gulch
Basement Playtest 6 map addresses teammate marker and zoomed-HUD presentation.
