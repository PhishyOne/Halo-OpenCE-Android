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

The new bounded selector checks floor height and slope, center and eight
conservative edge support samples,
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
the host compiler; the Linux CI harness verifies the project's 32-bit ABI.

## Compatibility and acceptance

Native protocol 71; launcher protocol HLP8. Update all participating phones.
Packet layouts are unchanged; versions separate the placement policies and
new campaign plans. Includes v108 planting and v109 guest skip corrections.

## Release verification

Built source: `8a86f674a994c01bb194e2583bc5b4985e76d5fe` on
`halo/session-fixes-v110`.
[CI run 47705196607](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/47705196607).
Android, Linux, Windows and web all passed on that exact source. Linux main
suite: 1,861 passed, 13 skipped, 13 subtests passed (including the new 18-case
32-bit co-op geometry harness). Dedicated-server checks: 2 passed, 18 skipped;
HUD/controller checks: 30 passed. Two-peer/16-bot Royale insertion passed;
the spectator case was skipped. Skipped retail-map cases remain unverified.
Android executed the real scoreboard/return-gate/Activity-detachment tests,
CampaignLobbyTest (26 checks), LobbyPlaylistTest (112 checks, real TCP),
LobbyHandoffTest (33 checks) and lobby map transfer (25 checks), among the
existing launcher and gameplay regressions.

Signed APK: 41,957,373 bytes, versionCode 110,
package `com.halo.decomp.experiment`.
SHA-256: `a522dda7207ff89b95581a60a2467d2f81135cbb9c2ce250604d10e147d71cf2`.
Existing signer SHA-256:
`d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`.
Independently verified the CI archive digest, both ZIP CRCs, APK v2 signature,
package/version, AArch64 guest image with 32-bit address bounds, Bomb
diagnostics, both fonts and all seven Bomb callout names and payloads.
[Halo-v110.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-ad8d935c452c8191b0f6050d439ba8a7_49a60bc323e081919f4425462b9a1be6&account_id=personal).

Phone delivery completed at 2026-12-06 21:51:03 UTC. The destination
`/sdcard/Download/Halo/Halo-v110.apk` was independently rehashed to the size
and digest above; v109 was rehashed and retained as the installer backup.
The verified older v107 installer was retired after delivery, and transfer
staging was cleaned. Receipt: `~/.cache/halo-delivery-v110/receipt.json`.
The delivery process exited zero. This copied the APK; it did not install it.
No game data was removed. RDC command and file access recovered, but the UI
bridge refused connections; no physical gameplay acceptance is claimed.

## Physical group acceptance still required

- Run three different playlist maps through natural completion and Continue;
  verify Current/Finished/Up Next labels, automatic advancement and final stop.
- Join a running match, including a guest missing its map, then verify the
  guest profile and participation in the next playlist match.
- Launch Campaign Co-op from Lobby with a chosen mission and difficulty;
  verify original mission advancement and guest cutscene skip voting.
- Die near tunnel ceilings, cliffs, blocked spots and vehicles; verify a
  supported nearby spawn or waiting, including a player joining mid-mission.
- Retest inherited Bomb behavior: a continuous five-second human hold,
  independent bot carrying/travel/planting at both sites, release/site-exit
  cancellation and death dropping the bomb without a false plant.

Geometry tests use analytic collision fixtures, not retail map assets.
Activity retention tests use Android/resource fakes around the real methods.
Retention covers Activity recreation, not loss of the whole launcher process.
