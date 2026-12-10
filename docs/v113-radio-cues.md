# Radio keying cues (v113)

PTT now plays a short, faded 50 ms blip when a permitted, ready microphone
opens and a faded 90 ms static tail when it closes. Holding or latching PTT
does not repeat the blip. Permission denial, unavailable microphones and host
policy denial do not sound like a successful transmission. Received talk
bursts have independent cues: the receiver waits 250 ms after the last packet
and drains buffered speech before ending the radio. Short transmissions below
the normal jitter prebuffer are flushed instead of left waiting indefinitely.

Cues are synthesized in the output mixer. They are never added to microphone
packets and do not change the voice wire protocol. Every speaker has separate
cue/buffer state, so ending one transmission does not stop another speaker.
The existing host limit remains eight simultaneous talkers, with sixteen
local decoder slots. There was no single-speaker PTT restriction to remove.

Validation: the actual cue generator/mixer passes bounded-energy, finite-tail,
eight-speaker sum, overlapping-tail and short-transmission checks. The real
capture policy passes touch release, open-to-manual change, menus, keyboard
and controller, host denial, chat/console, session loss, tap stretching and
radio keying cases. Voice-route policy also passes seven focused host-ABI
checks. The standard 32-bit harness is unavailable in the local scratch
machine (no clang/32-bit development files); Android's final build remains
required. The radio suite is included in that job's existing launcher checks.

Phone cleanup is a separate outstanding request. The installed custom-map
folder is protected by Android scoped storage; RDC terminal is available but
no ADB device is authorized and the Android UI Bridge is not listening.
Downloaded ZIP copies were left intact. Do not report old Royale maps as
removed from the installed selection until the app-owned files are actually
moved/deleted and selection is checked.

## Signed Android release

[Build 48449206589](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48449206589)
passed the Android-only workflow at source commit
`63a6e867eb21eabe4582c97346e6676e86e8174b`. Existing launcher/objective,
new cue/mixer/capture, native packaging/font/icon and touch-layout gates passed.

[Halo-v113.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-4ad0d17f7a408191882bb331a4b7ae4f_49a60bc323e081919f4425462b9a1be6&account_id=personal)
is 41,957,709 bytes; SHA-256
`e1e93f7525c4db262bc6eb14d738c91e1be4803bcd19022905fc50e2be5614e2`.
Package `com.halo.decomp.experiment`, versionCode 113. Independently checked
artifact digest, ZIP CRCs, valid APK v2 signature and retained signer
`d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`,
manifest/microphone permission, actual Android guest header/ABI and low-address
segments, new cue symbol, byte-exact menu fonts and app icon.

The file is available but was not installed on the phone. Real microphone
audibility, echo and multi-phone sound acceptance still need the next physical
playtest. Each receiver needs v113 to synthesize the new radio effects.


## Phone feedback

Chris reports the microphone worked great in the phone playtest. The map failed
visually after entering the basement; see tools/BASEMENT.md for the separate
map-only correction. Specific overlapping-speaker cue acceptance remains
unconfirmed. No audio change was made in response to the map failure.
