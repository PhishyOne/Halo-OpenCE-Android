# Android v118 custom map updates over LAN

[Android build](https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/48905736037) from [54e991a5](https://github.com/PhishyOne/Halo-OpenCE-Android/commit/54e991a52b7a2ec7506a598b2f4223cfaf72dfd0). Launcher changes only. The native game and network message layouts are unchanged.

## For the group

Update the receiving phones to v118. The host imports the new custom map once. Keep the original map filename. A different name identifies a separate map.

Start Quick Match or a playlist in Lobby. Guests who already have different contents under that name can choose **Replace** to receive the host's copy. The same option appears when using Tools → Share Maps and Receive Maps before a match. A matching file needs no download. A missing one needs no replacement prompt. The comparison uses contents, so a host with an older revision can also offer it.

**Keep Mine** or Back stops the transfer. A guest with mismatched files cannot launch through this check. Confirmation applies to one file at a time, including shared resources. Earlier completed files stay installed if a later one is declined. The host cannot silently replace original Xbox maps. Use Repair From Host for those.

## How replacement works

The transfer worker waits for the guest's answer while the UI and lobby continue to run. Stopping preparation dismisses a pending question. A downloaded file stays in staging through checksum and format validation. Before moving it into place the client rechecks the destination and original digest to avoid overwriting a more recent local edit. The importer rotates one `.previous` backup per file. This is a per-file update, with no rollback of an entire playlist.

## Verification

The [signed APK verification record](verification/v118-release.json) includes the package, certificate, build, archive and APK digests. The Android build, signature, fonts and icon passed verification.

Four Java suites passed 175 checks in total. Seven Python launcher checks passed. The tests include decline, same-size differences, interrupted ranges and resume, bad data, local changes during receipt, mixed-case aliases, backup rotation and canceled rounds. An additional loopback test covered separate shared-resource and preview changes.

The optional test below uses two real revisions of one self-contained custom map. Only the test harness goes in the repository. Use a JDK 21 shell with Bash and set OLD_MAP and NEW_MAP to the two local files. The new filename must match the scenario.

```bash
classes=$(mktemp -d)
javac -d "$classes" -sourcepath port/android/app/src/main/java \
  tools/lan/{UnifiedMapToolsTest,LobbyMapTransferTest,CustomMapImporterTest,LanMapTransferTest,CustomMapUpgradeSmoke}.java
java -cp "$classes" com.halo.decomp.CustomMapUpgradeSmoke "$OLD_MAP" "$NEW_MAP"
```

Blood Gulch Basement Playtest 5 to 6 passed on both TCP loopback paths. Each asked once, retained Playtest 5 in the backup, passed the launcher's map check and skipped the payload on a second connection.

| File | SHA-256 |
| --- | --- |
| Playtest 5 backup | `af148409e61f813ba130afa74ab73c09496a241c0962f4906bebae2a33c23cbc` |
| Playtest 6 installed | `d1d1c22e7bcb41cc80b4ce603be17ef8eb30c2c52a3aedf337c0e3cace80e758` |

## Phone acceptance still needed

With two phones on the hotspot, keep an earlier copy on the guest. Confirm that Keep Mine leaves it playable, then restart preparation and choose Replace. Check the map in a live match and reconnect without a second prompt. Check cancellation while the question is open and interrupted transfer recovery. Physical Android dialog input, network performance and gameplay remain unverified.
