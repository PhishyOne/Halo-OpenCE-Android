# v112 touch microphone controls

Adds an in-game PTT hold button and a separate MIC latch button to the
existing touch editor. MIC ON is highlighted. A tap acts on release inside
the button; dragging away and back, cancellation and late releases do not
toggle it. Multiple PTT fingers and the latch combine; releasing one never
cancels another held finger. Normal game actions use separate native bits.

The existing Opus capture, audio playback and LAN voice routing are reused.
Touch talk uses local bit 17 through nativeState/host_touch_read, then the
keyboard/controller talk path. It does not use the gamepad minimum tap
duration. An explicit touch talk gesture selects audio.voice_chat
push_to_talk once per new press when needed. Host route/mute policies remain.
Network protocol 72 and launcher HLP8 are unchanged; v111 can receive the
existing voice packets, while v112 supplies the new touch controls.

Microphone permission is requested only by a talk gesture. Grant, denial or
dialog dismissal clears pending touch state; a fresh gesture is needed after
grant. Other permission results delegate to SDL. Background/focus loss,
menu/cutscene, hide/editor and touch cancellation use the existing reset path
to clear held fingers and the unsaved latch. PTT release now closes capture,
rather than merely discarding recorded frames after the first press.

Layout version 5 preserves old kinds 0–17, inserts PTT/MIC originals at
18/19, then shifts existing copies. Full 64-control legacy layouts migrate
to 66 controls with their positions, size, visibility and settings retained.
Version 5 hidden mic buttons stay hidden; reset and duplicate remain bounded.

## Local checks

- Complete 126-file Android Java compile passed against official API 35 and
  the project's pinned SDL Java source, with resource/BuildConfig stubs.
- Real overlay finger, publish and reset methods passed with Android fakes;
  actual Activity permission methods passed grant/deny/dismiss/delegation cases.
- Native touch, keyboard/controller and host-read/capture gating: nine cases,
  including an unsafe old capture-latch mutation that must fail.
- Voice routing, touch gestures and co-op skip checks: 24 passed and six
  subtests passed in the focused host-compiler run.
- Touch layout migration/export/import/limits, 14 talk state checks, and
  gyroscope checks passed under the local JDK compiler.

## Signed build and delivery

Built source `4d7c174d3e455ea4e136d53e785f4e1c7019408b` on
`halo/mic-controls-v112`.
[CI 48137745054](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48137745054):
Android, Windows and web passed; Linux native build and insertion passed.
The main Linux run passed 1,869 existing cases, but Clang rejected the nine
new fixture cases because three speaking-status globals were written without
being asserted. Test-only commit
`12f4fc9c98d958b4883f415497deae7a08290791` adds those assertions.
Comparison against the built source changes only
`tools/harness/tests/voice_input.c`; app/game sources are byte-identical.
[Final qualification 48141576202](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48141576202)
passed on Android, Linux, Windows and web at that test-only head. Android's
actual overlay/permission methods and the 14 touch-talk checks passed in CI
as well. Linux's real 32-bit harness passed all nine new voice-input cases;
the main suite finished with 1,878 passed, 13 skipped and 13 subtests passed.
Dedicated checks finished with two passed and 18 skipped; HUD/controller
checks finished with 30 passed. Two-peer/16-bot insertion passed; the optional
spectator case was skipped. These builds exercise transport with test audio,
not physical microphone audibility on two Android phones.

Signed APK: versionCode 112, package `com.halo.decomp.experiment`,
41,957,509 bytes, SHA-256
`8e32ae3e61ffc132e1f46ef007aeeb166522cd0ad790fd780dd700cd04a37b0e`.
Retained signer SHA-256:
`d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`.
Verified the CI archive hash, both ZIP CRCs, APK v2 signature, package/version,
manifest mic permission, guest architecture/address bounds, new voice UI
strings, fonts and seven retained Bomb callout names/payloads.
[Halo-v112.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-24ef7a36301c81919af5530691c27f09_49a60bc323e081919f4425462b9a1be6&account_id=personal).

RDC delivery completed December 8 at 19:15:34 UTC. The final
`/sdcard/Download/Halo/Halo-v112.apk` was independently rehashed to the
size and digest above; the process exited zero. v111 was rehashed and
retained as backup. The known older v110 installer was retired after new
and backup verification, and staging was cleaned. Receipt:
`~/.cache/halo-delivery-v112/receipt.json`. Nothing was installed and no game
data was changed.

## Use and physical acceptance

Install v112 as an update. Hold PTT to talk while pressed, or tap MIC to
latch it on; MIC ON is highlighted. Tap MIC again to stop. Both controls can
be moved, resized, duplicated or hidden through the existing touch editor.
The first talk gesture asks for Android microphone permission. After allowing
it, press PTT or tap MIC again. Opening menus or backgrounding clears talk;
returning to gameplay requires a fresh gesture.

On two phones in the same LAN match, check audible PTT speech in both
directions and silence after release. Repeat with MIC on/off. Check permission
denial then grant, menu entry, focus loss/background/resume and an incoming
interruption. Verify the MIC ON highlight clears with cancellation and no
unattended speech is sent after returning. Retain the host's route/mute policy
when testing who should hear each speaker.

Physical two-phone microphone audibility, permission UI and mute/resume
behavior still require testing. Fake input tests and native builds do not
establish microphone quality or actual hotspot audio delivery.
