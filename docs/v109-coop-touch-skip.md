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

Source: `7365ee9a8d01679c76cae46ea5dd9c8e13faade4`.
[CI run 47677155623](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/47677155623)
passed Android, Linux, Windows and web. The main Linux suite passed 1,843
tests with 13 skipped and 13 subtests passed (including the six guest/vote
cases). Dedicated-server checks passed two tests with 18 skipped;
HUD/controller checks passed 30 tests. The separate two-peer/16-bot LAN
insertion passed, with its spectator case skipped.
Local focused checks passed: five tests and six guest/vote subtests, including
the old-predicate negative control. Native touch source syntax and the recorded
protocol format also passed.

## Verified APK

[Halo-v109.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-b3368628402c8191b440df52abad37bd_49a60bc323e081919f4425462b9a1be6&account_id=personal)

- 41,940,797 bytes; SHA-256
  `101e666c48e79eef1516701d02bf46ddf363a8861bcc8ae80507df0fb510fd64`
- Package `com.halo.decomp.experiment`, versionCode 109.
- APK v2 signature and existing signer verified:
  `d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`.
- Artifact digest and ZIP CRC verified; AArch64 guest image with ILP32 guest
  address bounds, retained Bomb diagnostics, fonts and all seven mapped Bomb
  callouts verified against the source resources.

The APK includes the v108 Bomb Run fixes. Install as an update; never uninstall.
v109 is wire-compatible with v108, but each affected guest needs v109 for
corrected screen taps. Frontier v8 is unchanged.

RDC reconnected before completion. `/sdcard/Download/Halo/Halo-v109.apk`
was copied and independently rehashed on the phone: 41,940,797 bytes with the
SHA-256 above. The valid v107 installer was rehashed and retained as backup;
the known v106 installer was removed only after v109 and v107 verification.
Transfer staging was cleaned. The delivery receipt is
`~/.cache/halo-delivery-v109/receipt.json` in Termux (2026-12-06 17:26:49 UTC).
The APK was not installed.
Real-phone co-op cutscene acceptance remains pending: in the usual three-phone
group verify host-plus-guest and two-guest voting, no early skip from one vote,
and synchronized continuation after the host executes the skip. Physical v108
Bomb Run acceptance also remains pending.
