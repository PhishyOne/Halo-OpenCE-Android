# Warthog radio and Chimera Playtest 4

## Playing on Android

Install v121 on the host. Before launching, tell the group and turn on
**Tools → Bot Radio → Listen for bot names when hosting**. The host recognizes
team voice offline. Use PTT or Open Mic from [Audio settings](v120-bot-radio.md).
Play a team match with bots and voice chat. Start with a stopped Warthog.
Sit in it or stand close to it. Use a living teammate's scoreboard name.
Say one line, then wait for a reply.

| Example | What the teammate attempts |
| --- | --- |
| Jenkins, get in the Warthog | Take an open gun first, then a passenger seat. Leave the wheel for you. |
| Jenkins, get on the gun | Take only the turret. A passenger will dismount before walking to the gun. |
| Jenkins, ride shotgun | Take only a passenger seat. |
| Jenkins, take the wheel | Take the driver seat when bot driving is enabled and the driver limit allows. |
| Jenkins, stop | Driver releases the controls for up to 30 seconds. Allow room to coast. |
| Jenkins, move out | Driver resumes normal driving. |
| Jenkins, get out | Dismount and avoid automatically boarding again for 12 seconds. |
| Jenkins, regroup | Go to where you called from and wait briefly. |
| Jenkins, move up | Go six world units ahead of your position in the direction you aim. |
| Jenkins, cover me | Follow and engage visible threats using regular combat AI. |
| Jenkins, hold position | Stop walking for eight seconds. |
| Jenkins, as you were | Cancel your active order. Use “get out” to leave a seat. |

Once the bot is aboard, orders to change seats stay with that Warthog. Otherwise
the target is your vehicle or, on foot, the closest Warthog within six world
units. A nearby wreck or an occupied seat can prevent boarding. The bot has
20 seconds to reach the exact seat and use its normal action prompt. A reply
acknowledges the request. A blocked route, a moving Warthog or a player taking
the seat can still prevent entry. The driver follows the game's normal goals.

For short calls in a noisy room try “Jenkins, hop in”, “Jenkins, gunner”,
“Jenkins, stop” or “Jenkins, dismount”. The host allows one bot reply at a time.
Wait a couple of seconds before calling the next bot.

## Highline

In Import Maps, select Halo-Chimera-Playtest-4.zip and choose Chimera. Guests
on v118 or later can accept Replace. The three color-coded entrances are 5.5
to 5.75 units wide with 4.5 units of headroom. The amber entrance now connects
directly to the hill at quarry level. Red and blue lead to the ridge.

The previous amber crest at local y=37 failed a static fit check in both
directions. The new route passed on the center and offset lines. The checker
uses the Warthog's 15 mass points, including the four tire radii, from the
owner's cache. It fits a plane to the four road contacts and estimates minimum
hull clearance. This does not model speed, suspension travel or other players.

Run `python3 -m unittest tools.test_bot_radio` and
`python3 tools/test_bot_vehicle_flip.py` for the radio and crew checks.
Run `python3 tools/chimera_vehicle.py path/to/chimera.map` against the
unpacked Playtest 4 map. A two-phone drive with a bot gunner, both directions
at each entrance and a seat switch after parking is still needed.


## All recognized phrases

Say the name first. The name alone requests a check-in.

**Radio check**

“radio check”, “do you copy”, “are you there”, “sound off”, “report in”, “check in”, “you there”, “come in”

**Status**

“status”, “report”, “status report”, “what is your status”

**Position**

“where are you”, “where you”, “position”, “location”, “where you at”

**Follow**

“follow me”, “with me”, “come with me”, “follow”, “stick with me”, “stay with me”, “on me”, “cover me”, “watch my back”, “form up”

**Hold**

“hold here”, “hold position”, “wait here”, “stay here”, “hold”, “stay put”, “hold your ground”, “guard this spot”, “defend here”, “stay put here”

**Cancel**

“as you were”, “carry on”, “never mind”, “resume”, “cancel”, “cancel order”, “stand down”, “return to duty”, “disregard”, “break off”

**Board**

“get in”, “hop in”, “mount up”, “load up”, “jump in”, “all aboard”, “board”, “climb in”, “ride with me”, “get in the warthog”, “get in my warthog”, “get in the war hog”, “get in my war hog”, “get in the hog”, “get in my hog”, “get in the vehicle”, “get in my vehicle”, “get in the jeep”, “get in my jeep”, “get in the truck”, “get in my truck”, “get in the warthog with me”, “get into the warthog”, “board the warthog”

**Gunner**

“get on the gun”, “man the gun”, “take the gun”, “get on the turret”, “take the turret”, “man the turret”, “gunner”, “take gunner”, “get on the machine gun”, “use the gun”, “take the gunner seat”, “be my gunner”, “cover the rear”, “get on the warthog gun”, “get in the gunner seat”, “get on the back”

**Passenger**

“ride shotgun”, “shotgun”, “passenger”, “take the passenger seat”, “get in the passenger seat”, “ride passenger”, “get in the front”

**Driver**

“drive”, “you drive”, “take the wheel”, “take the driver seat”, “get in the driver seat”, “get in the drivers seat”, “drive the vehicle”, “drive the warthog”, “drive the war hog”, “drive the hog”, “drive the jeep”, “drive the truck”

**Dismount**

“get out”, “hop out”, “jump out”, “dismount”, “bail out”, “exit”, “unload”, “get off the gun”, “get off the turret”, “leave the vehicle”, “get out of the warthog”, “get out of my warthog”, “get out of the war hog”, “get out of my war hog”, “get out of the hog”, “get out of my hog”, “get out of the vehicle”, “get out of my vehicle”, “get out of the jeep”, “get out of my jeep”, “get out of the truck”, “get out of my truck”, “exit the warthog”

**Stop driving**

“stop the vehicle”, “stop driving”, “pull over”, “hit the brakes”, “halt”, “stop”

**Resume driving**

“move out”, “roll out”, “go go go”, “start driving”, “keep driving”, “drive on”, “keep going”

**Regroup**

“come here”, “get over here”, “come to me”, “rally on me”, “regroup”, “regroup on me”, “fall back to me”, “return to me”

**Advance**

“move up”, “advance”, “push forward”, “go forward”, “move forward”, “push up”, “go ahead”
