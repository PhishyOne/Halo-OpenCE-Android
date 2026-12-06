# Bomb Run

Select Bomb Run in Offline Match or Match Workshop. Original multiplayer
maps are the target. A map needs CTF starts/bases, two separated walkable
sites on each defending half, and an Oddball skull tag. Full stock-map
acceptance is pending access to the original caches; names alone do not
certify compatibility.

- One life per round. Dead players and mid-round joiners wait for the next
  round. First to four round wins, at most seven rounds; attacks alternate.
- Three seconds of staging, two minutes to plant, forty-second fuse.
- The host randomly chooses one living attacker to carry the opening bomb.
  Humans and bots have the same chance; neither the host nor the first human
  gets priority. The draw happens once when staging ends.
  It is the existing skull in a third inventory slot, preserving both guns.
  Cycle weapons with Y to select it; it can be holstered normally.
- With the skull selected, stand within two world units of A or B and hold
  Action/X without movement for five seconds to plant. Defenders hold
  Action/X near the planted site for five seconds to defuse. Release, movement,
  leaving range, changing weapon, death or disconnect cancels planting.
  Firing, grenades and weapon pickup are suppressed while holding the skull.
- Carrier death/disconnect drops the skull at their last position, clears
  interaction progress, and does not plant or play the planted callout. A
  living attacker within 1.5 world units retrieves it with zero progress.
  One bot recovers it; other attackers take site cover. Bots select the skull
  at the site and perform the same timed plant, including after a human dies.
- Two bot guards remain at A/B when enough defenders are alive; one patrols
  with three to five bot defenders, two with six or more. Roles rotate each
  round. A plant recalls defenders; one defuses and the others cover.
- Before planting, elimination or timeout ends the round. After planting,
  attacker elimination does not stop the fuse. Defenders must defuse or the
  bomb detonates. Eliminating every defender wins for the attackers. A fuse
  expiring on the completion tick wins over a late defuse.
- The host owns round totals, timer, carry/drop state and progress. Ordinary
  kills still count toward career statistics. Competitive group rating and
  killstreak rewards are excluded. Bots versus players and Balanced remain
  explicit team configuration choices.

Android plays the bundled classic start, plant, defuse and victory callouts.
Navigation markers identify both sites and the bomb. There is no money/buy
phase. The skull uses existing map assets; its real-phone appearance and
first-person switching still require acceptance. No temporary gameplay
buttons were added. The stock export remains needed until originals are
retrieved and will be removed after its testing purpose is complete.

Network protocol 70 is required on every phone. The existing Bomb snapshot
layout is unchanged; the new inventory/interaction semantics require matching
clients. Per-round membership binds player identity, team and original salted
unit so a recycled slot or replacement unit cannot gain another life.

## Verification

The native harness compiles the real bomb.c. It checks both teams and sites,
plant/defuse interruption, selected skull versus holstered guns, five-second
completion, death at tick 149, fresh recovery progress, missing skull failure,
one recovery bot versus other site-cover goals, fuse precedence, roster
changes, all seven-round outcome combinations, patrols and malformed packets.
StageKit supplies an authored empty objective weapon for asset-free native
inventory startup checks; this does not certify retail skull rendering.
Android/web builds and stock-map, touch-hold and multi-phone playtests are
required before calling the mode ready.

The v108 queue/input diagnosis and regression evidence are in
[v108-bomb-plant.md](v108-bomb-plant.md).
