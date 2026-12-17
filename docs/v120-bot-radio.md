# Android v120 voice chat and bot radio

## Set up your phone

In the game, choose **Settings → Audio → Voice Chat → Open Mic** and allow
microphone access. Open Mic keeps listening while the game permits talking.
The phone filters rumble and background noise and looks for speech before
sending audio. It can hear other people in the room, a TV or a speaker playing
voices. Use headphones to reduce feedback. Switch to Push to Talk for privacy
or if quiet words get clipped. Holding PTT selects manual talk and bypasses the
filter. The old MIC ON button is gone from gameplay and the layout editor.

Each sending phone needs the update to filter its own microphone. To make
incoming voices louder, try **Settings → Audio → Voice Volume → 15**.
The new range is 0–20. 10 is the previous default and 20 applies twice the
playback gain. Existing levels are preserved. Reduce it if voices distort.

## Host a team game

Tell the group before enabling recognition. In the Android launcher open
**Tools → Bot Radio → Listen for bot names when hosting** and start the game.
This setting defaults to off and applies at the next launch. The host uses
the bundled English speech model locally. The recognizer does not save audio
or transcripts. No other phone needs to enable the host switch.

Use a local or LAN team match with bots and voice chat enabled. Pick a living
teammate on your voice channel. Say one short phrase, then pause or release
PTT. Use the bot's scoreboard name in place of Jenkins.

| Call | Expected response |
| --- | --- |
| Jenkins | Spoken check-in |
| Jenkins, radio check | Acknowledgment |
| Jenkins, status | Brief situation report |
| Jenkins, where are you | Relative distance or elevation |
| Jenkins, follow me | Follow for up to 15 seconds |
| Jenkins, hold position | Hold for up to 8 seconds |
| Jenkins, as you were | End your order |

The recognizer understands a limited set of phrases. It ignores ambiguous
calls and requests over four seconds. One bot can answer at a time. Other
calls can be dropped during a reply or cooldown. Human speech interrupts the
reply. Orders expire on death and cannot override a VIP escaping danger.
Movement orders are unavailable during Bomb Run and while in a vehicle.

## Check a build

Run `python3 -m unittest -v tools.test_bot_radio` on Linux with a C compiler
and libopus.so.0. The tests check the roster, grammar, reply bank, movement
orders, noise rejection, speech onset and return to silence.

For a live check, put two phones on the same team and keep a fan running.
Confirm that a silent phone stops transmitting, a quiet call reaches the other
player with its first syllable intact, and the addressed bot answers once.
Talk over the reply to check interruption, then try ordinary conversation
without a bot name. Repeat with PTT and check both players' volume controls.
