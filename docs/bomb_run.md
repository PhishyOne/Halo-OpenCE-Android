# Bomb Run

Development branch from the signed v88 source, not yet an Android release.

Select Bomb Run in Offline Match or Match Workshop. The Classic Halo game
list and OpenCE mode settings also expose it. Maps need two distinct CTF
bases and starting locations for both teams. The defending team's CTF base
is the single bomb site; the site changes with alternating attack duty.

- One life per round. Dead players and mid-round joiners wait for the next
  round. First to four round wins, at most seven rounds.
- Three seconds of staging, two minutes to plant, forty-second fuse.
- The first available human attacker carries the bomb; bots are the fallback.
  A dead or disconnected carrier drops it at their last tracked position.
  A living attacker within 1.5 world units automatically retrieves it.
- Within two world units of the site, hold Action without movement for three
  seconds to plant. A defender holds Action for five seconds to defuse.
  Release, movement, leaving range, dying or disconnecting resets progress.
  Weapon actions are suppressed during planting and defusing.
- Before planting, elimination or timeout ends the round. After planting,
  attacker elimination does not stop the fuse. The defenders must defuse or
  the bomb detonates. Eliminating every defender wins for the attackers.
  A fuse expiring on the completion tick wins over a late defuse.
- Round totals, timer, carry/drop position and interaction progress come from
  the host. Ordinary kills still count toward career statistics. Competitive
  group rating and killstreak rewards are excluded for this mode.

Navigation markers represent the bomb and site. A bespoke physical bomb
model, blast effect, audible ticking and advanced bot tactics are not in this
first implementation. Bots approach the same objective and perform the same
timed interactions; successful navigation on each retail map is unverified.
There is no money/buy phase and no second site.

Network protocol 60 is required on every phone. The 64-byte state validates
sizes, indices, finite coordinates, scores, phase and revision. Per-round
membership binds player identity, team and original salted unit so a reused
slot or replacement unit cannot gain an extra life. No changes to saved
presets or existing playlists are necessary.

## Verification

The native harness compiles the actual bomb.c into a small fake world and
checks plant/defuse interruption, fuse precedence, both attacking sides,
roster changes, dropped pickup, bots, all seven-round outcome combinations,
map failure, host-only outcomes, duplicate ticks and malformed packets.
The actual preset and launcher rule adapters are also compiled and tested.
Java tests cover Workshop persistence, rule restrictions, native arguments
and loopback lobby/playlist behavior. VIP scoring remains covered separately.

Full Android/web builds, real-engine play, rendering, physical Action-button
holds and multi-phone acceptance remain required before a release.
