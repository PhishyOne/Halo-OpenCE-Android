# VIP escort movement candidate (v115)

The old VIP bot always headed to extraction. Its escorts followed its current
position, so the unarmed VIP was effectively leading the group.

The host now shares one escort plan per second. Two bot point men receive
positions six and four route units ahead; other escort bots support the next
two-unit leg. Human teammates can provide support, but their controls are
unchanged. A VIP bot normally waits until a living escort has moved ahead,
then follows a short leg with room behind that escort. Support must be close
along a complete walkable route, not merely close through a wall or floor.

When no usable support arrives, the VIP permits one short leg after each
four-second regroup interval and then reassesses. Losing or replacing the
selected escort invalidates that advance immediately. Deliberate waiting
clears movement, pending unstick motion and escape movement; it does not
trigger random roaming or vehicle detours. Escorts continue fighting while
advancing closer to their assigned objective.

The shared plan requires at most two surface searches per refresh, independent
of the number of bots. A route prefix toward extraction is sufficient to lead
the group around corners; proving the entire distant route first stranded the
VIP on a base roof in the first native observation. Only the nearby support
check requires a complete route. Sampling never clamps an incomplete prefix
to the distant destination. Bomb Run and existing objective placement retain
their complete-route checks. No network or playlist format changed.

## Checked locally

- Actual VIP C engine, equipment, scoring and network-state harness, with
  additional escort decisions: waiting, leading roles, human support,
  killed/disconnected/replaced support, wrong floors, inaccessible support,
  delayed solo progress, corners, near-extraction arrival and map reset.
- Actual path traversal and sampling in C: corners, 3D ramps, long/truncated
  route prefixes, failed routes and invalid requests.
- VIP/Bomb/objective integration: 12 Python tests passed. Existing bot skill
  and lobby cases: 57 passed with their 32-bit executables run under QEMU.
- Full portable Linux release compiled locally using Clang 19, PGO/LTO off.
- One 100-second native LAN-host match on Playtest 3 with seven normal bots
  and a stationary human fixture exited cleanly. Both selected VIPs were
  bots. The planner recorded 37 regroup, 35 supported and four cautious
  decisions; the longest cautious goal was 1.90 units away. The first VIP
  advanced from its base behind escorts and was killed; the second attempt
  progressed. See [native report](verification/v115-vip-native.json).

## Remaining acceptance

This is the first movement pass. The bounded match did not produce a successful
extraction. It used the null renderer, not a phone or a second connected LAN
client. Full extraction/round-transition endurance, narrow-route deadlocks,
small/large-team performance and Android hotspot play still require observation.
No claim of enemy-aware cover selection or guaranteed protection is made.

Infection spacing/route variation and the wider all-mode AI audit remain queued.
The Playtest 3 phone rendering/HUD acceptance also remains open. This change
updates neither the map package nor the HUD.

## Android delivery

The signed experimental update is available as
[Halo-v115.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-9ecea42a97e881919292504226ef99ce_49a60bc323e081919f4425462b9a1be6&account_id=personal).
See [release verification and installation](v115-delivery.md). Source and
phone acceptance limits above still apply.
