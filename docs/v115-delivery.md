# Halo v115: first VIP escort movement pass

The VIP no longer always leads the group directly to extraction. Its bot
escorts receive route positions ahead, while the VIP follows short legs behind
reachable living support. Regrouping pauses movement deliberately; cautious
progress remains available after waiting. This is the first movement candidate,
not a claim of finished cover tactics or successful phone acceptance.

## Package

- [Halo-v115.apk](https://chatgpt.com/library?file_id=libfile_fde3_f-9ecea42a97e881919292504226ef99ce_49a60bc323e081919f4425462b9a1be6&account_id=personal)
- Source: `11e1b9bb90271fad2af091b0eb75af28c46efaea`, tree
  `b4109f4eedb80f4a36372ef2f90e9f383c274e45`.
- Package `com.halo.decomp.experiment`, versionCode 115; 41,957,937 bytes.
- SHA256 `64a07ac21d54fabd5f7b12779bc43976d3c36cbe28d3f5c4bb76c93226c57303`.
- APK v2 signature independently verified with retained signer SHA256
  `d99c2232217a9fac88ce484e0ae14e96e5984f5823a7631c0e3451a04c74ec6d`.
- Protocol 72 and HLP8 remain unchanged.

RDC copied `/sdcard/Download/Halo/Halo-v115.apk`, independently read its bytes
back and verified the SHA256; transfer exited zero. Installation was not
observed: the Android UI bridge was unavailable. Updating preserves app data.

Install the APK, open the launcher, then reimport the existing Playtest 3 ZIP
if the older basement map is still installed. The v114 map-replacement and
legacy Royale retirement changes are included. Their physical effects are
still pending installation/launcher verification; no claim that entries have
already disappeared is made. Playtest 3's map bytes are unchanged.

## Verification

- [Shared-platform qualification](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48486950717):
  Linux/Windows/Android/web debug and release builds; Chromium/Firefox tests;
  Linux main suite 1,879 passed, 13 skipped and 13 subtests passed, plus storage
  checks and the dedicated-server subset (2 passed, 18 skipped).
- [Experimental Android package](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48488429478):
  objective/launcher preflight, release, packaged fonts/icon and touch checks.
  Actual VIP engine harness: 108,452 assertions; route sampling: 25 checks.
- Independent manifest, signature, ARM64 guest header/ABI and low-address segment
  checks; new AI and retained radio symbols; map-update/cleanup classes and
  byte-identical retained fonts/icons. The update's guest equals the full-build
  guest except for three bytes in the compile-time clock string.
- [Native match evidence and limits](v115-vip-escort.md): one 100-second,
  seven-bot native LAN-host observation on Playtest 3. No successful extraction,
  phone performance measurement or second connected LAN client was observed.

The full-platform workflow initially produced the upstream identity
`com.halo.decomp`/versionCode 1 because experimental packaging is selected by
the Android-only input. Verification rejected that package for delivery. A
separate packaging branch at the same source produced the correct update;
the qualified game code was retained. The upstream APK was not sent to the phone.

## Next AI work

Infection and the broader all-mode audit remain queued. Code inspection found
that `bots_pick_roam_goal` chooses hunt destinations from live enemy positions,
while `bots_bot_yield` skips combat and stationary neighbors. These likely
contribute to converging crowds. Next: perception-based patrol/approach goals,
shared goal occupancy and safe spacing that preserves objective actions.

Full VIP extraction, small-team behavior, narrow-route deadlocks and Android
hotspot play remain acceptance targets. Playtest 3 phone rendering and the
oversized HUD issue also remain open.
