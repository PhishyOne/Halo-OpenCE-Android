# Android v128 bot radio

The Android host runs recognition and gives orders. Existing LAN packets and voice clips are unchanged. Use a team game with Bot Radio and team voice enabled. Pause after each reply. Keep a teammate alive, on your team and in radio contact.

1. Say “Jenkins, join my squad” or “Jenkins, get on my squad”. The host sees the name that joined. Try “Johnson, join up” and “Squad, form up”. Joining alone leaves movement unchanged.
2. Stand beside a stopped Warthog or sit in a passenger seat. Try “Squad, drive”. The current driver gets priority, then nearby members on foot, then seated crew in the same vehicle. One bot accepts and one answers. The host sees the selected name. A specific name also works. A repeated drive request resumes driving.
3. Wait for boarding. Aim at visible, reachable ground. Say the driver's name and “go here”. Hold aim through the reply. Use “stop” and “drive” to stop and resume. A marked drive uses normal ground steering and stuck recovery. A walkable route can be too narrow for the vehicle. Approaching the mark triggers a 30-second stop, then normal AI resumes.
4. On foot “go here” uses the crosshair and “come here” or “here” uses the caller's position. The order lasts up to 30 seconds. A bad mark preserves the prior order.

The host sees reasons for blocked orders and can see an unclear-call prompt for an uncertain recognized command or trailing speech. Unmatched speech can still be silent. Guests still hear the existing audio. No recorded voice or transcript is retained. Offline launcher matches with vehicle crews enable driving for that session.

## Verification

Run python3 -m unittest tools.test_bot_radio tools.test_bot_vehicle_driving tools.test_bot_vehicle_crews tools.test_voice_radio tools.test_vip and python3 tools/test_bot_vehicle_flip.py. Run python3 tools/radio_guide.py to print the 360-phrase guide. The dispatcher tests use synthetic game states, including conflicting owners, driver choice, interrupted boarding, refusals, arrival, one group reply and 50 followers.

With the pinned small English model on Linux and four eSpeak voice variants, 79 of 96 positive calls matched on each of the 8- and 64-name rosters. 17 were silent or unclear on each. No wrong commands fired on either roster, including 24 negative controls per roster. This is a development sample. Live phone audio, LAN timing and driving around map obstacles need playtesting.

### Android recognizer comparison

The signed build source is 22764a2f. A separate Termux test compiled its recognizer and v127's recognizer on the same Android device. Both used the installed version's Vosk library and pinned offline English model, a 64-name roster and identical Opus audio. Four synthetic voice variants read 24 orders each. This test bypassed the microphone, speech gate and live game.

| Intended calls | v127 | v128 |
| --- | --- | --- |
| 64 supported by both | 47 | 58 |
| 32 newly supported | 0 | 24 |
| All 96 | 47 | 82 |
| Join commands | 8/16 | 16/16 |
| Driver requests | 8/20 | 13/20 |
| Mark requests | 3/20 | 15/20 |

Both versions rejected all 24 negative controls. On v128 nine positive calls were flagged unclear, five were silent and zero produced an unintended command. The v127 parser returned one unintended command on the newly supported set. “Jenkins, drive” and “Jenkins, take the wheel” each matched four times. “Squad, drive” matched twice. The names and voices varied across phrases, so these results only describe the test sample.
