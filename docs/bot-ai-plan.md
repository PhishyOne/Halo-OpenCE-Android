# Bot AI improvement backlog

Requested by Chris on December 9, 2026, after the basement phone playtest.
The Playtest 3 visibility correction and v114 importer update are delivered;
phone rendering acceptance remains open. The first VIP movement candidate is
implemented and locally checked; see [v115 evidence and limits](v115-vip-escort.md).
Infection and the remaining all-mode work below are still queued.

Priority symptoms from live play:

- VIP bots repeatedly run ahead of their escorts.
- Infection bots move in large groups with little movement variety.
- Improve behavior across all game modes, not only these two.

## First behavior pass

VIP: escort bots lead and cover while the VIP stays within a protected group.
The VIP waits for support before entering exposed ground, uses cover when
threatened, regroups after escorts die, and still advances toward extraction.
Avoid creating a permanent wait/deadlock when too few escorts survive.

Infection: distribute patrols and approach routes, reserve space around allies,
and use flanking/interception roles. Survivors reposition and cover different
approaches. Infected may converge on a discovered target, then spread out
again rather than remain one stationary crowd. Use controlled variation with
a purpose; aimless random walking is not the acceptance target.

Shared behavior: role assignments, local spacing, varied navigable routes,
short-lived target/position memory, threat/cover decisions, stuck recovery,
and reactions to nearby allies. Audit the existing helpers before adding new
systems; preserve useful objective commitment and avoid oscillating targets.

Mode audit: Slayer, CTF, KOTH, Oddball, VIP, Infection, Bomb Run, Gun Game,
Sticks & Stones and Royale. Give carriers, escorts, defenders, attackers and
support bots distinct jobs where relevant. Preserve planting/defusing and
scoring correctness while improving tactics. Verify the actual supported
mode roster and current implementation before making code changes.

## Acceptance and constraints

Use actual autonomous match observations alongside focused decision tests.
Record VIP separation/unsupported advances, group crowding, route variety,
objective progress and stuck time. Check small teams, lost teammates, narrow
corridors, fights at objectives and mode transitions. Retain competent
objective completion rather than merely making paths look different.

Keep AI host-authoritative, bounded in CPU/memory and suitable for the usual
three-human Android hotspot group. Measure the Propel 3's performance before
raising the cost of searches or decision frequency. Do not give bots hidden
information about enemies they could not perceive.
