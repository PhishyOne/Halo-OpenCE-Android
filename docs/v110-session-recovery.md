# v110 session recovery, campaign entry and supported respawns

The December 6 request covers the remaining playlist, active-match joining,
campaign entry and co-op respawn reports. The respawn clarification is
placement on tunnel roofs or beyond the map edge, not combat timing.

## Playlist and live lobby

The real native scoreboard Continue function reset the host's native pregame
into the old map, bypassing the launcher playlist cursor. It also ignored a
guest's Continue. In a launcher playlist it now returns a completed receipt
to the launcher; Classic and Quick Match keep their existing behavior.
The compiled old function fails both host and guest Continue cases; the
correction passes, including the Classic control case. Natural completion
still returns after eight seconds, and only a matching host completion
receipt advances the playlist. Guests cannot falsely confirm the outcome.

The launcher previously required an Activity-result callback even after the
game process had exited and the launcher regained focus. It now also accepts
a verified foreground handoff and stopped process. A live or unknown game
process still blocks another launch, and the round receipt decides success.
The old gate fails the missing-callback regression; the correction passes.

Destroying the stopped launcher Activity also unconditionally closed the
live TCP lobby, map listener and updater. The bound service now retains the
session resources without retaining the old Activity or its views, and the
replacement UI adopts them once. Worker queues and the old UI are retired.
An intentional close still closes the session. The real destruction and
detach methods pass the retention test; restoring the unconditional close
fails. This handles Activity recreation, not loss of the entire launcher
process. Additional late-seat and failed-open events use the existing local
diagnostic log. The lobby labels distinguish Current, Finished and Up Next.

## Campaign co-op

Lobby > Quick Match has Multiplayer and Campaign Co-op choices. Campaign
offers the ten installed original missions and four original difficulties.
It uses the existing native co-op setup function and original mission
sequence, with no multiplayer bots, custom competitive rules or killstreaks.
A host can begin alone and accept friends later. Original saves are not
removed; Classic remains available. Campaign chapters are not mixed into a
competitive playlist. The existing bounded map protocol can prepare the
selected campaign cache with its original filename and header validation.

The native adapter now recognizes co-op gameplay even without a competitive
game engine, publishes active-seat authorization, and permits the campaign's
own later mission countdowns. Tests cover host/guest setup, mission, difficulty,
no synthetic bots, invalid plans, retained selection and real wire framing.

## Respawn geometry

The original spawn selector accepts an air point inside a BSP cluster even
when there is no floor under it. Running that actual source against the cliff
fixture fails its safety assertion. The later generic teleport can search
upward; a valid clear volume can be on a tunnel roof or above a void.

The new bounded selector checks floor height and slope, the full footprint,
standing capsule clearance, same-room line of sight and BSP/loading-zone
eligibility before creating a co-op unit. It tries the anchor, then eligible
teammates in the same group. No supported spot means waiting. It does not
follow creation with a generic upward teleport. Initial late joins use the
same safe path; a late join during a team wipe waits for checkpoint recovery.
The first host still uses the mission start.

Analytic geometry cases cover cliffs, footprint overhangs, tunnel ceilings,
walkable tunnels, walls, absent/deep/high floors, slopes, BSP/load zones,
vehicles, elevators and occupied spots with player collisions on/off. An
unsafe fallback mutation is rejected. Local geometry development runs use
the host compiler; CI's harness must also pass the project's 32-bit ABI.

## Compatibility and acceptance

Native protocol 71; launcher protocol HLP8. Update all participating phones.
Packet layouts are unchanged; versions separate the placement policies and
new campaign plans. Includes v108 planting and v109 guest skip corrections.

Cross-platform compilation and full regression are pending. Physical Android
playlist progression, active-match joining, campaign entry and tunnel/cliff
respawns remain pending. RDC's diagnostic request timed out without a device
response; do not claim phone testing or delivery based on its Online label.
