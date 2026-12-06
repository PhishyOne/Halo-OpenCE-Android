# v109 co-op cutscene touch skipping

The user's December 6 clarification identifies the failed Skip action as
multiplayer campaign cutscene skipping: the host can use it, while guest
screen taps do not register. Playlist progression remains a separate issue.

The touch path had checked cinematic_can_be_skipped(), the local script flag.
The host runs campaign scripts; clients receive the host's skip offer through
network_coop_skip_offered(). player_control already accepted either signal,
but touch_game_cinematic_skippable rejected a guest before its tap could
become the normal A/accept input.

The touch predicate now accepts the replicated host offer while retaining
its initialized-game and active-cinematic guards. The existing guest vote
and host decision paths are reused. In the usual three-phone group, the
existing rule requires two votes; the host executes the skip. Menu/chat taps,
unskippable scenes and ordinary solo skipping retain their behavior.

## Verification

The regression compiles the actual touch predicate, tap-to-A conversion,
guest offer/vote functions, packet receiver and host majority function against
small engine/session/menu stubs. Cases cover guest tap and short-press polling,
offer/cinematic lifecycle guards, chat/menu routing, two guest votes without a
host vote, host-plus-guest voting, and checkpoint-save/cooldown gating.
The v108 predicate fails the guest-tap and guest-majority cases. Restoring it
as a negative control must fail after the correction.

No wire format or voting-rule change: protocol 70, compatible with v108.
The affected guest devices need v109 to receive the corrected touch behavior.
Android retains the experimental package and permanent signing identity.

All-platform compilation, signed APK verification and real-phone co-op
cutscene acceptance are pending.
