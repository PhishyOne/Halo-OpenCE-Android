# Squad radio on Android v124

Install v124 on the host. Before starting a local or LAN team game, enable
**Tools → Bot Radio → Listen for bot names when hosting**. Tell your team
about offline speech recognition and enable voice chat. Push-to-talk and
Open Mic both work. The host processes the existing team voice audio.

## Pick your squad

Use living teammates’ names from the scoreboard. Pause for the answer to
each call. Every human can build a separate squad. Squads start empty.

| Say | What happens |
| --- | --- |
| Jenkins, join my squad | Add Jenkins without giving a movement order. |
| Johnson, join my squad | Add Johnson and keep Jenkins. |
| Jenkins, are you in my squad | Get a yes or no from Jenkins. |
| Squad, form up | Your members on foot follow you. One answers for the group. |
| Squad, spread out | Seek separate positions around your current location for up to 15 seconds. |
| Squad, defend this position | Take closer positions around the place you called from and defend for up to 30 seconds. |
| Squad, hold fire | Stop attacking for up to 20 seconds, including gunners. |
| Squad, engage | Lift the fire restriction and resume normal target selection. |
| Squad, load up | Reserve available gunner and passenger seats in your stopped Warthog. Extra members stay on foot. |
| Squad, get out | Dismount. |
| Squad, as you were | Cancel orders and keep the squad together on the roster. |
| Jenkins, leave my squad | Remove Jenkins and cancel your orders for him. |
| Squad, disband | Release all members, including those waiting to respawn, when a living member receives the order. |

If a call goes unanswered, pause and try “Squad, assemble” to form up
or “Squad, dismount” to get out. “Squad, cease fire” and “Squad, dismissed”
are alternatives for holding fire and disbanding.

**Individual calls still work.** “Jenkins, follow me” alone does not
enroll him. Use “Jenkins, get on the gun” before “Squad, load up” if you
want a particular gunner. Wait for him to board. Seat changes, driver
selection and flipping a Warthog require a name. Leaving a squad does not
make a bot leave a vehicle.

## What persists

A bot can belong to one player at a time. Another player cannot take over
your members. Assignments survive ordinary respawns. Movement orders end
on death, so call “Squad, form up” again when everyone is back. Changing
teams, a player leaving, replacement by another player or loading the next
map clears the affected assignments.

The host checks who could hear the call and rechecks the speaker and members
before acting. Dead bots, changed lives, other squads and enemies are skipped.
An empty squad has nobody to answer. A partial reply means some eligible
members could not accept. Acknowledgment confirms an attempt. A wall, a full
vehicle or objective duty can still prevent it. Bomb Run limits most orders.

## Offline reference and checks

Run `python3 tools/radio_guide.py > Halo-Radio-v124.html` for the searchable
phone guide. Its squad filter shows 28 commands, including several commands
that also work by name. Run `python3 -m unittest tools.test_bot_radio` for
the parser, movement, seat and dispatch tests.

The dispatch test assigns 50 of 127 bot slots, checks the individual order
states and counts calls to the audio clip function. It also tests a change
of speaker, interrupted eligibility, two human owners and seat reservations.
The audio tests use synthetic voices. A live LAN check should include two
human leaders, a doorway, a Warthog, a respawn and a disband.
