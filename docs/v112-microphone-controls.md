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

The local C harness uses the host ABI. Independent exact-head native Android,
Linux 32-bit, Windows/web and full checks, signed APK verification and phone
delivery remain pending. Physical two-phone microphone audibility, permission
UI and mute/resume behavior must still be tested; fake input tests and native
builds do not establish real microphone quality or hotspot audio delivery.
