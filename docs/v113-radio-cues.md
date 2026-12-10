# Radio keying cues (v113 candidate)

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
