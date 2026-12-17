# Android

See [Squad radio](../../docs/v124-squads.md) to handpick bots and give
orders with one reply per squad on Android v124.

See [Android voice chat and bot radio](../../docs/v120-bot-radio.md) for
Open Mic and incoming voice volume. See [Field radio](../../docs/v122-radio.md)
for the full command list and Chimera Playtest 5.

### Following more than one bot (host v123)

Call “Jenkins, follow me”. Wait for the reply, then call “Johnson, follow me”.
Each living teammate keeps a separate follow order. They stop close to you
and start again when you move. In a doorway a trailing follower slows behind
a squadmate moving the same way. A temporary gap under your feet makes the
bot wait for ground and retry.

“Jenkins, as you were” releases Jenkins alone. A new movement or seat order
for Jenkins replaces his follow order. “Hold fire” and “weapons free” keep
him following. The 15-second limit on follow from v120 through v122 is gone.
It ends on a life or team change, a disconnect, or conflicting objective duty.
A blocked route can still separate the group. The host decides movement and
the radio still allows one answer at a time.

`ninja android` builds the game for 64-bit ARM Android (arm64-v8a).
`ninja android_apk` makes an app from it:
`port/android/app/build/outputs/apk/debug/app-debug.apk`.

The game shows its graphics with OpenGL ES 3. It plays sound through SDL3
(AAudio). It accepts input from game controllers, for example a PlayStation
5 DualSense on Bluetooth, and from the touchscreen (refer to "Controls").
The app needs Android 9 (API 28) or later. It operates on 64-bit-only
devices, for example the Pixel 9 Pro XL.

The Android build uses the platform layer of the Linux build
(`port/linux/src`). Refer to [port/linux/README.md](../linux/README.md).
Physical mice use the same control bindings. During play, F12 toggles mouse
capture; captured mode hides Android's pointer and uses relative movement for
continuous aiming, while releasing capture restores normal pointer behavior.

## Requirements

You do not need the Xbox SDK. You need the tools of the Linux build (Python,
ninja) and these items:

- A clang with the `arm64_32` target, for example the clang of the system.
  The option `--android-guest-cc` of `configure.py` selects a different
  compiler.
- The Android NDK. `configure.py` looks for it in `ANDROID_NDK_HOME`, then
  in `$ANDROID_HOME/ndk`, `~/Android/Sdk/ndk` and `/opt/android-sdk/ndk`.
  The option `--android-ndk` selects a different NDK.
- CMake, and a JDK 17 or later for Gradle.
- A network connection for the first build. `configure.py` downloads musl
  1.2.5 and SDL 3.4.16 to `build/android/third_party`. Gradle downloads the
  Android Gradle Plugin.

On Windows, build in WSL2 (Ubuntu 24.04). The Android build does not run
on Windows itself. Enter
`wsl -d Ubuntu -- bash tools/wsl_setup_android.sh` one time: it installs
the tools and the Android SDK and NDK in WSL (apt asks for your
password). Then enter
`wsl -d Ubuntu -- bash tools/wsl_build_android.sh` for each build. The
script copies the repository into WSL (`~/halo-build/src`) with LF line
endings (a Windows checkout has CRLF line endings, which the build's text
tools do not accept), builds there, and puts the APK in
`dist/android/app-debug.apk`. Only the changed files are copied, so the
next build is incremental. Install the APK with the adb of Windows.

A build that you make yourself has a different signature from the builds
of GitHub Actions. Android installs it only after you remove the app, and
removing the app deletes its data folder (`maps/`, `save/` and
`config.toml`). Thus a change between the builds of GitHub Actions and your
own builds loses the saved games, unless you copy them first (below).
Your own builds all have the same signature (the debug key of WSL,
`~/.android`), so they install over each other and keep the data
(`adb install -r`).

To keep the saved games before you remove the app, enter
`adb pull /sdcard/Android/data/com.halo.decomp/files/save/u` (the profiles).
After the new install, before the first start of the app, enter
`adb push u /sdcard/Android/data/com.halo.decomp/files/save/u`. The app reads
and overwrites what adb pushes. adb cannot add files to `save/u` or `save/z` once the app made them, or
change files that the app wrote, so push before the first start. adb cannot read
some files that the app writes (the `blam.lst` files of `save/z`), so `adb pull`
of the whole `save` folder stops there.

## Build and install the app

1. Go to the root folder of the repository.
2. Enter `python configure.py`.
3. Enter `ninja android_apk`.
4. Connect the device with adb.
5. Enter `adb install -r port/android/app/build/outputs/apk/debug/app-debug.apk`.

`ninja android` builds only the game image and the native libraries.

## Launcher

The native Android launcher uses a game-style HUD with a fixed Play footer.
Select **OFFLINE BOTS** or **LAN / SYSTEM LINK** using the two checkboxes
above Play. They are mutually exclusive; both unchecked starts normal Halo
without modifying the saved network configuration.

The scrollable panel shows only the selected mode's settings. Offline bot count, skill and team assignment are saved as native settings
under [bots] in config.toml before Halo starts. Vehicle crews and CTF/King
bot objective behaviors are enabled automatically, without checkboxes:
the objective AI is already gated by the CTF or King game engine, so Slayer
and other game types are unaffected. Use Halo's game-type selector to choose
CTF or King, with their existing scoring rules. Normal Halo and LAN launches
disable offline-only bot count and restore balanced teams, while LAN mode
applies its own host settings. Existing network addresses and user game
settings remain unchanged. This also avoids relying on unhandled Android
--offline-bots arguments.
Internet invitations must still be resolved explicitly.
On a small landscape screen the options scroll, but mode selection and Play
stay visible at the bottom. No extra confirmation dialog is used.

The experimental CTF/King gameplay code remains opt-in and not yet
qualified on devices; changing the launcher does not change that status.

### Isolated experimental APKs

Manual Android-only CI builds (workflow_dispatch with android_only=true)
use HALO_ANDROID_EXPERIMENT_PACKAGE=true. This creates a separately
installed app with applicationId com.halo.decomp.experiment, its own
update-provider authority and data directory. Both Android package
variants are labeled Halo (the suffix is not shown in the phone's app
drawer). Keep the experimental applicationId and permanent signing key so
versionCode 9 updates previous experiment versions in place, preserving
installed maps, saved games and preferences. The original
com.halo.decomp app remains untouched if present. Normal builds without
the flag continue to use com.halo.decomp. Do not change the applicationId
to achieve a display-name change: Android would treat it as a new app.

**Campaign saves:** An in-place Android **Update**, with unchanged package
identity and signer, retains the Xbox profiles under \`save/u\` and
checkpoints under \`save/z\`. **Uninstall** and **Clear storage** remove those
app-owned folders. The original \`com.halo.decomp\` and experimental
\`com.halo.decomp.experiment\` have separate saves even though both apps
are displayed as Halo. Do not uninstall just to update.

Starting with experimental v27, the launcher's **CAMPAIGN SAVES** section
can export a portable ZIP of player profiles/checkpoints to Downloads or
a player-chosen location outside Android/data, then restore it after a
forced reinstall. See \`docs/campaign_saves_v27.md\`. Already-deleted
campaign progress cannot be reconstructed without an earlier backup.

### Multiplayer spectating and Highlands v3

Eliminated players automatically follow a living player with the third-person
camera. Jump cycles once per press; a dead or disconnected target is replaced.
Team games show teammates only; free-for-all includes surviving bots. Respawning
returns control to the player's own unit. When no eligible player remains, the
screen waits for respawn or the next round. The Royale minimap follows the
selected survivor.

The distinct `east_millworks_v3` cache adds five populated outposts to the
existing island settlements: 43 enterable buildings, four pillboxes, two trench
systems, a buried depot with three exits, and 240 loot markers. Its sixteen
standard CE visibility clusters preserve the 500 m insertion altitude and
900 m collision ceiling. Every phone needs the v94 APK for spectator controls;
import the v3 ZIP through the normal map importer and retain v2 as a fallback.

### Co-op spectator repair and session diagnostics

If a client receives a live player-unit state from its co-op host but
does not have a usable local copy of that unit, it can become stuck
spectating while the host still sees its Spartan. The client now watches
that condition only for its own co-op player, waits two seconds for the
usual reliable creation message, and then requests the host's full object
snapshot. Further requests are rate-limited to one per twelve seconds
(the host allows a full snapshot every ten seconds). No force-spawn,
suicide, teleport or change to kill/death scoring is involved. This is
a bounded recovery for the missing-object class of mismatch, not proof
that every spectator problem is solved. Test it with two real co-op
phones. The debug log records a short 'co-op: host has local player unit'
line when a recovery begins.

The launcher also offers **SAVE DIAGNOSTIC REPORT**. Android asks where
to save Halo-diagnostics.txt; the app writes a short list of installed
map filenames and selected recent co-op/network error lines, with
obvious IPs and emails redacted. It does not include config.toml,
credentials or map contents, and never sends anything automatically.
Review any report before sharing it.

### Separate 2142 Commander and individual Killstreak switches

Halo's Android launcher now has two independent collapsed sections:
**2142 COMMANDER: OFF / OPTIONS** and
**KILLSTREAK REWARDS: OFF / OPTIONS**. Both master switches default OFF.

Commander Mode controls the team tactical satellite, UAV, spotting,
attack/defend orders and command radio. Killstreak Rewards is NOT nested
inside Commander Mode: it enables individual human rewards in team or
free-for-all multiplayer, including optional orbital and radio settings.

All four combinations (neither, either one, both ON) are independent.
The host controls access; guests cannot locally self-grant features.
Preferences are stored separately in [commander] and [killstreak], without
altering bots, network settings, maps or saved games. Campaign/co-op
remain unaffected.

The 3/5-kill powerups and private recon retain v20 behavior. v21 adds a
source candidate for a ten-kill targeted orbital strike: in first person,
aim at ground, hold Zoom and tap Flashlight. The host checks the request,
warns all players, then applies enemy-only damage after 100 simulation ticks.
Four original 24 kHz WAVs use the existing SoundPool and lifecycle guards;
3/5 audio bytes and the saved touch layout remain unchanged. Commander
laptop/UAV/orders are still future work. No device or native Android build
acceptance is implied by the local source tests. See
[the v21 limitations and LAN version](../../docs/orbital_strike_v21.md).

### Changing the bot count without restarting Halo

In the **multiplayer pregame lobby**, the hosting phone now shows **BOTS -**
and **BOTS +** at the left of the bottom button row, plus its current target
bot count. These work for local offline Slayer, CTF and King, and for a LAN
System Link host, but not for a joining client, Internet host or active
game. The buttons cycle useful presets: offline 0, 4, 8, 12, 16, 24, 32,
48, 64, 96, 127; LAN 0, 2, 4, 6, 8, 12, 16, 24, 32, 48, 64
(starting with experimental v28). Above 16, treat LAN bots as a
high-load option: larger maps are more suitable, and network/gameplay
smoothness depends on the phones and number of players. Since v29 bots
can play **Slayer, CTF, King, Oddball and Race**; Oddball bots pursue
and carry the ball, while Race bots follow actual checkpoints on foot.
They cannot yet drive race vehicles. See
\`docs/bots_all_multiplayer_modes_v29.md\`. The saved
count is changed through the game's native config_write and existing authoritative
pregame network_game_server_port_bots reconciler adds or removes synthetic
players on its next idle tick. No game reload, app restart, player-data
migration is needed. v28 requires network protocol 50 because the reserved
virtual machine-slot range increases to 64..127, so all LAN players
must upgrade together. All normal lobby functions
(Start Now, Add Player, Switch Team, Leave, map vote) remain unchanged.

For 127-bot stress maps like King of the Hill, return to the lobby and
reduce the count before starting the next match. It deliberately does not
try to remove players during active combat, which needs additional
distributed-player object reconciliation to be safe.

### Large offline bot-match corpse and object performance

Large local bot matches (48 or more simulated/real players) use a
bounded cleanup policy. The original engine scaled its garbage allowance
linearly with all players, including bots: 128 players allowed about eight
times the active garbage of a 16-player match. Worse, the collector
mistook bots for potential spectators of dead bodies even though bots
have no rendered cameras, so it could preserve corpses that the human
player could not see.

In these **large offline matches only**, active garbage thresholds are
capped at the equivalent of 32 players, and synthetic bot viewpoints
are ignored when testing whether a garbage object can be removed. The
real player's visibility still protects bodies and normal engine cleanup
still chooses eligible objects. When a sweep cannot collect enough
visible garbage, the next active-GC attempt is delayed by one second
instead of repeatedly scanning and compacting every tick. Memory-critical
and object-pool-critical cleanup still runs immediately.

Campaign, network co-op, real LAN games, and local matches with fewer
than 48 players retain their existing policies. The change does not
delete live players, force cleanup of player-visible corpses, or change
physics, kills, or scoring.

Each bot match logs a bots: perf line with total objects, active objects,
dead_bipeds, contiguous_pool_pressure, target_scans, evaluated,
range_culled, and los once per minute to debug.txt and the platform log.
The Android **SAVE DIAGNOSTIC REPORT** action includes these lines and
rolled debug logs. Candidate scoring now rejects clearly out-of-reach
enemies with a cheap axis-aligned reach check before computing square
roots; candidates near the range boundary still use the original distance
and angle checks. When searching for a visible enemy, a stable min-heap
replaces repeated quadratic find-and-shift scans while preserving all
player-order ties and line-of-sight checks. The old nonfinite-score fallback
is unchanged. Exact production selection passed 4,224 reference comparisons
up to 131 candidates and the reach gate passed 350,000 acceptance checks. To compare high-bot performance, test
the same map with 32, 64 and 127 bots, note performance at one, five and
ten minutes and compare dead_bipeds and object counts. Results on the
user's phone, including whether 127 bots stay smooth, remain unverified.

### Warthog recovery for computer players

With the existing **VEHICLE CREWS** setting enabled, bots now recognise
overturned vehicles instead of trying to enter an inaccessible gunner seat.
Only one bot may approach an overturned vehicle for recovery; other bots
continue their normal combat and movement. That bot waits for the same
**Flip Vehicle** action prompt a human player receives and sends the
regular networked Action control. No vehicle teleport or AI-only physics
call is used, and the bot never takes the driver seat.

An occupied, damaged, moving or already-upending vehicle is skipped.
A failed recovery reservation expires after eight seconds and backs off
for twelve seconds, instead of gathering bots around the wreck. Flip
actions are attempted only with the existing vehicle AI opt-in.
This behavior has source-level tests but still needs an actual Warthog
rollover test in a live offline/LAN match.

### Updating custom maps over a hotspot in v118

Import the new version on the host once. Use the same map filename on each
revision. A new filename installs alongside the existing map.

- **Lobby** checks the selected Quick Match or playlist when the host starts.
- **Tools > Share Maps** on the host and **Receive Maps** on the guest
  also work before a match.

A guest on v118 receives missing files automatically and skips identical
files. When the contents differ, choose **Replace** on the receiving phone
to download and verify the host's copy. Halo keeps one backup per replaced
file in the custom map folder with the suffix `.previous`. Shared resources
can affect other maps and have their own confirmation.

**Keep Mine** or Back stops the transfer. Files already installed stay in
place. Retry when ready to use the same files as the host. Original Xbox
maps still use **Repair From Host**. The launcher does not change the
separate in-game peer downloader.

### Importing Custom Edition maps on Android

Use **CUSTOM MAPS > IMPORT CUSTOM MAP FILES** in Halo Experiment's launcher.
The Android file picker allows selecting multiple standalone .map files.
Long-press a map to select it and select more in the same picker. Choose
the four multiplayer maps and the bitmaps.map, sounds.map and loc.map shared
resource files from Downloads/Halo-Custom-Maps.

Halo imports each selected file into its own custom_maps directory, never
the original Xbox maps folder. Maps require a v609 Custom Edition cache
header, a matching internal scenario name and valid file/tag boundaries.
The three shared resource maps require the expected resource type and
structurally valid resource index bounds. Halo refuses invalid input
before installation and never silently overwrites a file already present.
A failure cleans up the temporary copy; any files successfully installed
earlier in the same selection are retained. Importing needs no root, ADB
or broad Android storage permission.

After import, use **CUSTOM MULTIPLAYER** in Halo's map chooser. The built-in
LAN and Internet map-sharing protocol downloads missing maps and resource
files from the host (and other peers). Both SHARE MAPS and DOWNLOAD MAPS
default to enabled. Sharing uses port 5153, with a 1,024 KB/s host upload
limit by default. Android hotspot transfers and individual map runtime
compatibility still need a physical playtest.

The four maps placed in Downloads on November 10, 2026 are
urban_warfare_beta.map, municipality.map, the_narrows.map, and
h2_zanzibar.map. Along with the three resources they total 327,693,612
bytes and passed the Android Java structural validator. The 2fort map by
Snark is currently confirmed only for the MCC Steam Workshop, not as a
Halo Custom Edition version-609 cache; no compatible file has been found
or installed. A valid future 2fort.map would be accepted by this importer.

#### If Android hides the .map files in its picker

Some Android file providers filter unknown filename extensions despite
the maps existing in Downloads. The launcher offers two alternate
**CUSTOM MAPS** import routes alongside multi-file selection:

- **IMPORT A MAP FOLDER** uses Android's directory-access picker. Select
  the Halo-Custom-Maps *subfolder* inside Downloads; Android 11+ does not
  permit granting access to the Downloads root itself. Halo enumerates
  map entries through DocumentsContract, validates each file, and installs
  it in the app's custom_maps folder. It does not request storage permission
  for any other folder.
- **IMPORT A MAP PACK ZIP** opens one ZIP archive containing up to 32
  map and resource files; the ZIP may optionally have one top-level folder.
  The archive is streamed through the same validator, with strict limits
  on filenames, path depth, per-file and total decompressed bytes, and no
  overwrite of existing files. The unpacked data goes only into Halo's
  custom_maps directory. Do not remove the original Xbox maps.

A failed import never overwrites an existing map. If a multi-file import
partially succeeds, files already imported remain present; subsequent imports
of the same names are refused, not silently replaced. Restart the game
after successful import so CUSTOM MULTIPLAYER re-reads its map list.

### Repairing Sidewinder and The Silent Cartographer

The launcher has a collapsed **MAP REPAIR** panel for Sidewinder
(sidewinder.map) and The Silent Cartographer (b30.map). These are separate
allowlisted maps with independent backups. Halo accesses only its own Android
storage, so no root, ADB, or access to Android/data from Termux is needed.

1. Stop any running Halo game and open **MAP REPAIR**.
2. Select **SELECT SIDEWINDER.MAP** and choose a standalone Xbox
   sidewinder.map file from Android's document picker. It does **not**
   accept a whole XISO/ISO/ZIP, nor a map from another scenario.
3. Halo copies the selected file to its own temporary file, checks the Xbox
   cache header (version, size, name and tag range), verifies the complete
   zlib stream and output length when compressed, and verifies the internal
   tag header signature and count. A damaged map is rejected *without*
   modifying the installed map.
4. After successful verification, the installed map is renamed to
   maps/sidewinder.map.previous (if present) and the verified file becomes
   maps/sidewinder.map. Both renames occur in the same map directory.
5. **RESTORE PREVIOUS SIDEWINDER** reverses the replacement with explicit
   confirmation, saving the newer file as sidewinder.map.replaced. The
   older file might itself be damaged. Existing backups are never silently
   overwritten; attempting a second repair while .previous exists is
   refused.

For The Silent Cartographer, select **SELECT B30.MAP** and choose the
standalone b30.map extracted from a healthy Xbox disc image. It validates
the internal scenario name b30 and decompression stream, then backs up only
maps/b30.map to maps/b30.map.previous before replacing it. **RESTORE PREVIOUS
B30.MAP** reverses that replacement, preserving the newer copy as
maps/b30.map.replaced. Sidewinder remains untouched. An entire ISO/ZIP will
be rejected rather than silently replacing game data.

The Rev 2 b30.map observed on Nov 9, 2026 was 162,877,440 bytes and passed a
real Android Java validator run: expected decompressed size 224,887,296 bytes,
valid zlib EOF, correct internal b30 name and sgat tag header. Its SHA-256
was a6e2ae628f96b666922d6429541068c3e117e8aa5031d00d187b3c853630be0f.
That validates its structure, but not gameplay or compatibility with maps
from another disc revision.

The importer runs off the UI thread and temporarily disables **PLAY**;
it also refuses to start if Halo's game process is running or its state
cannot be confirmed. It cannot guarantee that assets from a different Xbox
disc revision have compatible shared bitmap/sound references. Test the
repaired map before trusting a multiplayer match. The repair modifies only
the app version whose launcher you opened: Halo Experiment does not change
the original Halo app's protected maps folder.

## Game data

The game needs the `maps/` folder from an Xbox disc image (`.xiso` or
`.iso`) of any version of the game. The app extracts `maps/` from the disc
image. The app keeps the data in `/sdcard/Android/data/com.halo.decomp/files`.

To install the data with the app:

1. Copy the disc image to the phone.
2. Start the app.
3. Push the button. The file picker of the system opens.
4. Select the disc image.
5. Wait while the app extracts the data (approximately 1.8 GB). Then the
   game starts.
6. You can delete the disc image.

To install the data from a computer:

1. Start the app one time. The app makes its folders.
2. Enter `adb push <folder>/. /sdcard/Android/data/com.halo.decomp/files/`.

| Item | Location in `/sdcard/Android/data/com.halo.decomp/files` |
| --- | --- |
| Saved games (`z:\` and `u:\`) | `save` |
| Mods (`docs/mods.md`) | `mods`: `adb push <mod folder> /sdcard/Android/data/com.halo.decomp/files/mods/`; the main menu's Mods orders them and turns them off |
| Log | `debug.txt` |
| Settings | `config.toml` |

To make a copy of the saved games, enter
`adb pull /sdcard/Android/data/com.halo.decomp/files/save/u` (the profiles).
An `adb pull` of the whole `save` folder stops at the `blam.lst` files of
`save/z`, which adb cannot read.

## Controls

The game reads controllers through the gamepad functions of SDL3. All the
controllers that Android knows operate. The first controller is player 1.
The other controllers are players 2 to 4 (split screen). The buttons agree
with the positions on the Xbox controller:

| DualSense | Xbox | Function in the game |
| --- | --- | --- |
| left stick, right stick | left stick, right stick | move, look |
| R2 | right trigger | fire |
| L2 | left trigger | throw a grenade |
| Cross | A | jump, accept |
| Circle | B | melee, back |
| Square | X | action, reload |
| Triangle | Y | change the weapon |
| L1 | white | flashlight |
| R1 | black | change the grenade |
| L3, R3 | left and right stick clicks | crouch, zoom |
| D-pad | D-pad | |
| Options | start | pause menu |
| Create | back | |

The controller gets the rumble. The back gesture of Android is the B
button. A Bluetooth or USB keyboard operates as on Linux.

The touchscreen operates the menus: tap an item to select it (on a
setting with values, tap its left or right half), tap a button of the key
at the bottom of a screen (for example "B = Back") to push it, and drag to
scroll a list (down or right steps back, up or left steps forward). A drag
stops at the first and the last item, and it does not change a setting's
value. Touches that start in the edge-gesture zones of Android do not tap
or scroll at the sides, and do not scroll at the top and bottom, because the
first swipe from an edge in full screen only shows the system bars.

A tap during a cinematic that can be skipped skips it, as A does. On the
game's on-screen keyboard (a player profile's name), tap a key to press it,
"B =BACK" to cancel and "A =ENTER" to accept the name.

While a name is typed, on the game's on-screen keyboard or in a menu's text
field (Server Setup's server name and password, a game's password when
joining it), Android's keyboard comes up as well when the touch controls
would show (see "Touch controls"). Its letters, numbers, symbols (those of
ASCII only) and backspace type into the name, and its Enter accepts it, as a
keyboard's Enter does. A name is typed as a visible password to Android's
keyboard, so that it offers no suggestions and does not learn the names
typed. The back gesture closes Android's keyboard first; it comes back with
the next name begun, and the game's own keyboard takes taps meanwhile. A
Bluetooth or USB keyboard types into the names in the same way, with or
without Android's keyboard (`port/linux/src/sdl_platform.c`, "the system's
on-screen keyboard").

After a multiplayer game, the carnage report shows buttons in place of its
prompt at the bottom: the host's CONTINUE goes on to the next game (PICK
GAME), as A does, and LEAVE leaves the game, as B does (the host's LEAVE
ends it for everyone). A client has LEAVE only. The buttons follow the touch
controls (`input.touch_controls`): while a controller is connected, or with
`off`, the report shows the prompt as on the Xbox, and A and B act as before
(`port/linux/game/touch_postgame.c`).

### Touch controls

In a game, the app shows touch controls over the picture. They are a
controller for player 1. With the default buttons of the profile:

| Control | Function in the game |
| --- | --- |
| stick (lower left) | move |
| swipe on the screen away from the buttons | look |
| Fire | right trigger |
| Grenade | left trigger |
| A / Jump, B / Melee, X / Reload, Y / Weapon | A, B, X, Y |
| Crouch, Zoom | left and right stick clicks |
| Light, Gren. type | white, black |
| Pause, Back | start, back |
| Up, Down, Left, Right | D-pad (in a network game, Up opens the text chat's keyboard) |

The names on the buttons follow the profile's "Button layout" (Settings >
Gamepads): with "Swap triggers", the right trigger's button says "Grenade".
The stick moves the player with every "Stick layout", southpaw too.

A finger that holds a button can also swipe to look, so you can fire and
aim with one thumb ("Held buttons don't aim" in General turns this off).
The controls are a finger wide (48 dp) or larger, but
on a small screen of high density they stay apart rather than reach that
size. A short tap reaches the game even when it is shorter than one frame.
Swipes that start in the edge-gesture zones of Android do not turn the
view or place the floating stick, but a control drawn in one still presses
(Android keeps the zones while the system bars are hidden: with 3-button
navigation, all of where the bar was). The swipe aims as the controller's stick does, not as a mouse: the
aim slows over a target and follows a moving one, as with a controller,
and it follows the profile's "invert look" (the gyroscope turns the view
as the phone turns, never inverted). The setting `input.touch_aim_assist`
turns the aim assist off. "Look sensitivity" sets how far a swipe turns;
the mouse settings do not apply.

The touch controls show only in a game. In the menus and during
cinematics they hide, and the touchscreen operates the menus as described
above. They also hide when a controller is connected, for example the
built-in controller of a handheld. A device without a touchscreen (a TV)
never shows them. The setting `input.touch_controls` changes this (refer
to "Settings").

The buttons at the top of the screen:

- "Hide" removes the controls (and stops the gyroscope aiming and the
  vibration) until you push "Touch"; the app remembers it.
- "Options" opens these items:
  - "General": the phone's vibration (on by default; it follows the
    vibration setting of the game's profile), aiming with the gyroscope
    (off by default), a floating move stick (off by default: the stick goes
    where your thumb lands in the lower left of the screen), the opacity of
    the controls, "Held buttons don't aim" (off by default: a finger
    that swipes from a button only holds it),
    "Hide or add buttons" (hide a button, add a copy of a
    button) and "Edit buttons size".
  - "Edit buttons layout": drag the controls, and the "Options" button
    itself, to new positions, then push "Save" in the middle of the
    screen. "Export" and "Import", beside it, write and read a layout
    file with the file picker of the system.
  - "Look sensitivity".

"Hide" and "Options" act when the finger lifts on them: a swipe that
starts on them turns the view instead.

The app keeps the layout in its own preferences, not in `config.toml`.

### Microphone buttons

In a network game, hold **PTT** to talk while pressed, or tap **MIC** to
latch talk on (**MIC ON**, highlighted); tap again to unlatch it. Held PTT
still talks when the latch is off. Using either button selects the local
Audio setting **Push to Talk**, including when it was Off or Open Mic.
The host's voice permissions, team/proximity routing and mutes still apply.

Android asks for microphone permission on the first talk gesture. After
granting it, press PTT or MIC again; denial keeps both muted. Releasing PTT
closes capture when no other talk input is active. Pause/menu, cutscene,
layout editing, hiding controls and leaving/backgrounding the game clear
the touch latch and held fingers. Talk state is never saved with a layout.

Both buttons can be moved, resized, hidden or duplicated in the existing
editor. Layout version 5 imports versions 1–4 without losing their existing
positions, visibility, sizes or duplicates; it inserts the two mic originals
before the old copies and allows 66 controls to preserve a full old layout.
Removing the app's data or the app removes the layout.

## Settings

The settings are in `config.toml` in the data folder of the app. To change
them:

1. Enter `adb pull /sdcard/Android/data/com.halo.decomp/files/config.toml`.
2. Change the file.
3. Enter `adb push config.toml /sdcard/Android/data/com.halo.decomp/files/`.

At the first start, the game writes the file with the default values. To
get the default values again, delete the file.

The settings are the settings of Linux, without the window, the mouse and
the paths. Refer to [port/linux/README.md](../linux/README.md#settings).
Some video settings also apply on Android, with these notes; the first three
have rows of their own in Video Setup:

- `display.resolution_scaling` (`RESOLUTION` in the menus) is `"original"`
  (the default) for the Xbox's 640x480 scaled up, or `"native"` for the
  display's own resolution: sharper, but more work for the GPU, and the
  display must fit in the GPU's largest render target.
- `display.max_fps` (`FRAME RATE LIMIT`) limits the frame rate while
  `display.vsync` is off: `0` (the default) is twice the display's refresh
  rate, `-1` no limit, or the most frames each second.
- `display.show_fps` (`SHOW FRAMES`) draws the frame rate at the bottom right
  of a game, which is the quickest way to see what a device manages; the
  same setting on the other ports (`port/linux/README.md`).

These settings are only for Android:

| Setting | Function |
| --- | --- |
| `input.touch_aim_assist` | `true` (the default): the touch controls' swipe aiming gets the aim assist of a controller (the aim slows over a target and follows a moving one). `false`: none, as with a mouse; the bullets' own autoaim stays. |
| `input.touch_controls` | The touch controls in a game. `"auto"` (the default): shown on a touchscreen while no controller is connected. `"on"`: also shown with a controller. `"off"`: never shown. A device without a touchscreen never shows them. The carnage report's CONTINUE and LEAVE buttons follow the same rule (otherwise it shows its A and B prompt). The menus take taps in any case. |
| `display.screen_width` | The number of columns of the 480-line picture. `0` (the default): the shape of the display (1068 on a 20:9 phone). `640`: the 4:3 shape of the Xbox. |
| `display.stats_log` | `false` (the default): `true` writes a line a second to the log with the frame rate, the mode, the map, the renderer and the size of the 3D view, for a bug report or to compare two builds. |
| `display.resolution_scaling` | Also Linux's, with another default on Android. `"original"` (the default): the game draws the 480 lines of the Xbox, which the display scales up. `"native"`: the game draws at the display's resolution (1080 lines on a 1080p phone). `"75%"`, `"50%"` or `"25%"`: that part of the display's resolution each way, scaled up: less for the GPU to draw, for more frames a second and less heat. Video Setup's Resolution Scaling sets it, from the next frame. |
| `debug.sample_seconds` | Refer to "Find problems". |
| `debug.memory_watch` | `true` (the default): the app notices the game's writes to cached textures by page protection. `false`: it compares page contents once a frame instead, which is slower. Geometry uses the streaming path in either mode. Refer to "Limits". |

## Internet play

Internet play operates as on Linux, but without Discord. When the game
hosts a system link game, it puts the invite link on the clipboard and
shows a notice.

To join a game, do one of these steps:

- Open the link. The app is the handler of `halo://join/...` links. If the
  game does not operate, the app starts it. The app writes the link to
  `files/join_link.txt`, and the game reads it.
- Copy the link and go to the game.

On the local network:

- The game uses the address of the Wi-Fi (or of the hotspot of the
  phone), not the address of the mobile data.
- The app holds a Wi-Fi multicast lock while the game operates. Some
  phones otherwise drop the broadcasts that find system link games.

Keep the game in the front during a network game. When the app goes to the
background, Android stops the game. After 15 seconds the other machines
drop it, and when it hosts, its players leave.

## Updates

The app from GitHub Actions can update itself, as on Linux (refer to
"Updates" in [port/linux/README.md](../linux/README.md#updates)). When you
select "Yes":

1. The app downloads the new version.
2. The package installer of Android opens. At the first update, Android asks
   you to let Halo install apps. Allow it.
3. Select "Update". Android replaces the app.
4. Select "Open" to start the new version.

To install over the previous version, each build must have the same
signature. GitHub Actions signs each build with the key in the
`ANDROID_KEYSTORE_BASE64` and `ANDROID_KEYSTORE_PASSWORD` secrets of the
repository. If you installed a build that has a different signature, remove
that build before you install a new build. Removing the app deletes its data
folder: first make a copy of `maps/` and `save/u`.

### Updating manually built test APKs

The app's package name remains `com.halo.decomp`. To install one test APK
over another without deleting maps, saves and touch layouts, **all builds must
use the same private signing key** and each new APK must have a higher Android
`versionCode`. Use the original keystore every time; a new debug keystore
is not interchangeable.

On a build machine with the Android toolchain installed, set the signing
environment and explicitly number each experimental APK:

```sh
export HALO_ANDROID_KEYSTORE="/private/path/halo-signing.p12"
export HALO_ANDROID_KEYSTORE_PASSWORD="$(cat /private/path/keystore-password)"
export HALO_ANDROID_VERSION_CODE=2  # use 3, 4, ... for later test builds
python configure.py
ninja android_apk
unset HALO_ANDROID_KEYSTORE_PASSWORD
```

The keystore path and password file are placeholders. Keep both files outside
the Git checkout, readable only by the owner. Never put their contents in
source, logs, artifacts or a commit. GitHub Actions instead uses the
`ANDROID_KEYSTORE_BASE64` and `ANDROID_KEYSTORE_PASSWORD` repository secrets
already supported by `.github/workflows/build.yml`.

`HALO_ANDROID_VERSION_CODE` is independent of `HALO_BUILD_NUMBER`. It
sets the Android installation version, but does not enable the public-release
self-updater for a test build. The Gradle configuration rejects invalid
version codes and refuses an explicitly versioned test build without signing
credentials. The normal main-branch CI numbering remains unchanged.

A new permanent key **cannot update an app signed by an old debug key**.
Preserve the old APK, arrange a verified backup of maps and saves, then
uninstall and install the permanent-key build **once**. After that, matching
signatures and increasing version codes allow normal in-place updates.
Do not uninstall an app merely to test the signing setup.

Back up the permanent keystore securely and separately from the password:
losing the private key means future APKs cannot update apps installed with it.
GitHub secrets are not a recoverable keystore backup. Before distributing an
APK, verify its signing certificate fingerprint and version code.

## Widescreen

The game shows 480 lines in the shape of the display, not the 640x480 of
the Xbox:

- The 3D view is wider. The camera keeps the vertical field of view.
- The HUD stays at the edges of the screen.
- The menus, the loading bar and the screens after a game have 640
  columns, at the center of the screen.
- Black bars and fades cover all of the screen, and so do the menus' dims
  and backgrounds (the pause menu's dim, dialogs, the menus' gradient).

All the ports draw this way.

## How the port operates

### ILP32 code

The data of the game contains 32-bit pointers. The cache files have the
layout of the Xbox memory. The saved games are copies of the memory.
Direct3D resources contain 32-bit physical addresses. Current Android
devices cannot execute 32-bit ARM code. 64-bit pointers change the layout of
the structures that the game reads from its files.

Thus the game is ILP32 AArch64 code: 64-bit ARM instructions with 32-bit
`int`, `long` and pointers, in a 64-bit app.

### The guest image

The guest is the game, the platform layer and a small runtime:

1. clang compiles the guest for `arm64_32-apple-watchos`, the only ILP32
   AArch64 target of clang. The options `-U__APPLE__` and
   `-fno-define-target-os-macros` hide the Darwin environment.
2. `tools/android_asm_convert.py` changes the Mach-O assembly to ELF
   assembly. It renames symbols, but keeps string literals (`.ascii`,
   `.asciz`) byte for byte: they hold tables as well as text
   (`tools/test_android_asm_convert.py`).
3. The AArch64 assembler makes the objects.
4. `ld.lld` links the objects with `guest/guest.ld` to a static image,
   `build/android/halo_guest.elf`, at a fixed address above the Xbox memory
   (`include/halo_android_abi.h`).

The APK contains the image as an asset.

The C library of the guest is a part of musl for a new `arm64_32`
architecture (`guest/libc/arch/arm64_32`). It has ILP32 types and a 32-bit
`time_t`, as in the MSVC runtime of the game. Its system calls go to the
host (`syscall_arch.h`). `guest/runtime/guest_thread.c` makes the threads
and supplies the thread pointer and TLS.

### The host library

`libmain.so` is an arm64 NDK library. The activity of SDL3 starts it
(`app/.../HaloActivity.java`). The host library:

- Reserves the address space of the guest below 4 GB: the Xbox memory at
  `0x80000000`, the image, and pools for the memory of the guest
  (`host/host_memory.c`). Refer to "The fixed addresses".
- Loads the image and fills its import table (`host/host_loader.c`).
- Starts the `main` of the game and each guest thread on a stack in guest
  memory, because ILP32 code keeps stack addresses in 32-bit registers
  (`host/host_thread.c`).
- Gives the audio callback of SDL to a thread with a guest stack
  (`host/host_sdl.c`).
- Does the calls of the guest: system calls (`host/host_syscall.c`), SDL
  (`host/host_sdl.c`), OpenGL ES (`host/host_gl.c`), and the file, socket,
  UPnP and DTLS functions of `port/linux/src/posix_*.c` (DTLS with Mbed TLS,
  for internet play with browsers: `posix_dtls.c`).

The guest calls the host through stubs (`tools/android_imports.py`). The
two ABIs use the same registers for 32-bit integers, floats and pointers.
`tools/android_gl_stubs.py` makes the OpenGL ES stubs from
`port/linux/src/gl.h`. `tools/android_posix_stubs.py` makes the stubs of the
`posix_*` functions, which copy the `errno` of the host.

### The fixed addresses

The guest needs the Xbox memory at `0x80000000` to `0x88000000` and the
image above it, to `0x8c000000`. The cache files contain pointers to these
addresses. The Java runtime of Android (ART) also reserves its spaces below
4 GB. On some devices, for example handhelds with a large Java heap (the
AYN Thor, the Retroid Pocket), ART's large object space covers
`0x80000000`. ART fills that space from its bottom, so the part at
`0x80000000` is usually empty.

Thus:

1. The game operates in a process of its own (`:game`), with a fresh Java
   heap. The launcher, the import of a disc image and an earlier game do
   not leave objects there.
2. At the start of that process, `HaloApplication` loads `libmain.so`. Its
   `JNI_OnLoad` reserves the fixed addresses before the Java side
   allocates large objects.
3. If ART's large object space is in the way, the host takes back only the
   part that covers the fixed addresses, and only if no page of it is in
   use (`/proc/self/pagemap`, or `mincore` and the swap of that part if
   the device refuses `pagemap`). The host never takes the other spaces of
   ART.

If the addresses are not available, the game shows a message, and writes
the mappings below 4 GB to `memory_map.txt` in the data folder and to the
log.

To test the reclaim on any device, set a system property before you start
the game. The app then puts a stand-in for ART's large object space over
the fixed addresses:

- `adb shell setprop debug.halo.art_overlap idle`: the stand-in is empty
  at `0x80000000`. The log shows `reclaimed idle ART range`, and the game
  starts.
- `adb shell setprop debug.halo.art_overlap busy`: a page at `0x80100000`
  is in use. The game shows the message and writes `memory_map.txt`.
- Add `-nopagemap` to either value (`idle-nopagemap`) to test as on a
  device that refuses `/proc/self/pagemap`. Add `-swapped`
  (`idle-nopagemap-swapped`) to also move the objects of the stand-in to
  swap; with `busy`, the page in the fixed addresses too.
- `adb shell setprop debug.halo.art_overlap ""`: normal operation.

### OpenGL ES

The renderer (`port/linux/src/d3d8_gl.c`) uses OpenGL ES 3.0, and some
functions of OpenGL ES 3.2 if they are available:

- The vertex shaders flip y and change the depth range from 0..1. The front
  face winding is inverted.
- BGRA textures go to the GPU as RGBA with a swizzle. If the driver has no
  S3TC (Mali GPUs), the CPU decodes the DXT textures.
- The pixel shaders apply the LOD bias of the sampler.
- The upload changes the byte order of `D3DCOLOR` vertex attributes.
- Dynamic vertex and index data goes into a ring of three buffers, one for
  each frame. On Mali, other methods used too much memory.
- On OpenGL ES 3.2, indexed draws use a base vertex. Before 3.2, the CPU
  changes the indices.
- On OpenGL ES 3.1 and later, the visibility tests (lens flares) count
  samples with an atomic counter, as the NV2A did. OpenGL ES 3.0 tells only
  if a sample is visible. The GPU copies the counters at the end of each
  frame, and the CPU reads the copy two frames later, when the frame's fence
  has passed: a result is the latest count the GPU has finished, as with
  the query buffer of desktop OpenGL. A read of the counters themselves
  waits for the GPU, which halved the frame rate on Turnip (Zink).

### Calling conventions

Some files of the game declare a function differently from its definition,
or call a function without a prototype. On 32-bit x86, this has no effect.
The guest ABI passes floating-point arguments in their own registers and
variadic arguments on the stack. Thus such a call gives incorrect values.

`tools/android_abi_check.py` compares each declaration with its definition
in the LLVM IR. The problems are repaired:

- `hs.c` declared the red component of the script fades as `long`.
- Some files call `error`, `console_printf` or `terminal_printf` without a
  prototype. `include/halo_android_variadic_prototypes.h` gives the
  prototypes.

`guest/runtime/guest_misc.c` supplies the Darwin library functions that the
target calls (`__sincos_stret`, `__exp10f`). The guest compiles without
floating-point contraction, as on x86.

### Game source changes

The port's code tells three things apart, each its own macro, which the
Android build defines all of (`tools/android_build.py`):

- `HALO_ARM64_GUEST`: the guest's ABI (ILP32 AArch64 code in a 64-bit
  process);
- `HALO_GLES`: the OpenGL ES renderer;
- `HALO_ANDROID`: the app (its display, input, files and lifecycle).

The x86 inline assembly is replaced by C (refer to
[port/linux/README.md](../linux/README.md#game-source-changes)).
These changes are in `#ifdef HALO_ARM64_GUEST`:

- Seven `#pragma bss_seg(".bss")` lines are removed. The Darwin target does
  not accept them.
- A stack walker follows the AArch64 frame records. Thus the log of an
  assertion (`debug.txt`) shows the call sites.

The musl of the guest uses its C math, not the AArch64 assembly. The only
assembly of the port is necessary:

- The import stubs. A 32-bit guest cannot keep or go to a 64-bit host
  address.
- The symbol aliases in `guest/libc/src_include/features.h`. The Darwin
  target does not accept alias attributes.

## Geometry uploads

Android selects its rendering fixes once at startup from the chip identity:

| Chip | Geometry fixes | Custom Edition texture fixes |
| --- | --- | --- |
| Qualcomm Snapdragon | On | On |
| MediaTek | Off | On |
| Other identified vendors, including Google Tensor and Samsung Exynos | Off | Off |
| Unknown or conflicting identity | On | On |

The host reads `ro.soc.manufacturer` and `ro.soc.model`, falling back to
`ro.hardware` and `ro.board.platform` on older devices. Phone brand is not
used: Samsung phones, for example, can have different chip vendors. Mali
and PowerVR GPU names alone do not identify a chip vendor. Unrecognized
identifiers retain both fixes. The policy is selected before the game
creates resources, stays fixed for the process, and is logged at startup.
No console command, configuration change or device permission is needed.

With geometry fixes enabled, Android bypasses the persistent geometry
mirror and its cached index extents and uses the upload paths below.
Affected players reported that bypassing the cache resolved stretched or
missing geometry, with some also reporting better performance. The exact
cache failure mechanism remains unconfirmed.

With geometry fixes disabled, Android uses the normal persistent mirror
and fixed stream buffers, without registering static-cache entries or
allocating per-draw pooled buffers. Desktop and web retain their existing
geometry cache and upload paths. These geometry
changes preserve shaders, texture caching and CPU write tracking.
Xbox and Custom Edition maps keep their existing loaders and resource
paths. `tools/test_android_mirror_uploads.py` checks the bypass with large
and reused ranges, frame-counter rollover and desktop/web cache controls;
it does not substitute for device gameplay validation. The chip and policy
matrix is covered by `tools/test_android_render_policy.py`.

Streamed vertices and indices go into pooled buffers, a buffer for each
draw that no queued draw reads, written with `glBufferSubData` and reused
only after the ring's frame fence (`web_chunk_get`, as the web build does):
unsynchronized writes into the frame's one stream buffer drew some
geometry as long spikes on Snapdragon. Geometry the game writes once (the
models and BSPs of Xbox, Custom Edition and mod maps) gets GL buffers of
its own, filled at its first draw and released when it unloads; a range
whose storage GL cannot allocate is streamed instead.
`tools/test_android_static_geometry.py` checks both with fake GL: no upload
writes a buffer a queued draw reads, and the static ranges' reuse, unload
and reload, address reuse and allocation failure.

## Find problems

- Enter `adb logcat -s halo` to see the log of the port and the errors of
  the game. `files/debug.txt` is the log of the game.
- If the guest code stops, the log shows the registers and the frame chain.
  To find the functions, enter
  `llvm-symbolizer --obj=build/android/halo_guest.elf <address>`.
- Set `sample_seconds = <seconds>` in `[debug]` of `config.toml`. The log
  then shows the program counter and the frame chain of each guest thread
  at this interval. This finds hangs on devices without root access.
- Set `gl_debug = true` in `[debug]` of `config.toml`. The log then shows
  the OpenGL ES errors.
- The log says which write tracking the app uses: "page protection"
  (devices) or "page hashes" (the emulator, or `debug.memory_watch = false`).

## Limits

- Bink video is not available. The game skips the movies.
- The device must let the app reserve the fixed guest addresses, from
  `0x80000000` to `0x8c000000`. If ART uses them, the app shows a message
  (refer to "The fixed addresses").
- Touch operates the menus and skips cinematics. In the game, the touch
  controls appear when no controller is connected; their size follows the
  height of the screen (larger on a tablet than on a phone), never smaller
  than a finger.
- Kernels with 16 KB pages (a developer option of Android 15) do not
  operate. The Xbox memory uses 4 KB pages.
- The x86 Android emulator runs the app through its ARM translation. The
  translation cannot deliver the page faults that the renderer uses to
  notice changed textures. On the emulator the app compares
  page contents once a frame instead ("write tracking: page hashes" in the
  log). This is slower, and texture changes may appear one frame later.
  `debug.memory_watch = false` does the same on a device. The translation
  also has no scalar conversion from floating
  point to an integer in a SIMD register (`fcvtzs s0, s1`, an illegal
  instruction there), so `tools/android_asm_convert.py` writes each as the
  vector form, which leaves the register and the exception flags the same.

## Custom Edition texture storage

When the chip policy enables texture fixes, cached Custom Edition textures
on Android use stable individual allocations,
created on demand with a 128 MiB pixel limit and 8,192-entry limit, outside the
fixed Xbox memory window. This avoids exhausting the old arena with textures
needed in the same frame and avoids re-uploading surviving textures after
compaction. Current-frame entries cannot be evicted. Normal GPU caching,
texture conversion and HUD replacements remain. With texture fixes disabled,
Custom Edition uses the established Xbox texture arena and normal GPU cache.
The blanket GL shadow-state refresh before every draw is disabled on all
Android devices; resource deletion and context changes still invalidate state
where necessary. Desktop, web and other map storage paths retain their
established behavior. Fullscreen behavior is unchanged.

Cleanup releases bindings and GPU copies before pixel/header reuse. Map unload,
cache flush and mod reload release the stored pixels. Diagnostics are limited to
an unload summary and the first allocation failure per cache lifetime in the
normal platform log. No test log files, per-frame reports, texture fingerprints
or uniform readbacks run in the permanent build. The cache can still exhaust
its limit or system memory; normal fallback handling remains available.

### Play-night launcher corrections

Radar is translated as a single panel to the upper left, including its blips.
Joining players see map pictures in their lobby playlist. Offline Match defaults
to an installed map and exposes Custom Game Modes (the shared Match Workshop).
Lobby name changes also update the career/leaderboard name while keeping the
permanent identity. A default Spartan career name falls back to a saved lobby name.
Share Maps lists original multiplayer maps individually, including Wizard; the
receiving phone uses Repair From Host for these original Xbox files.
Bomb Run displays its instructions and interaction progress during play. Holding
X at a site readies the carrier’s physical skull before the five-second plant;
release, movement, death or a deliberate weapon switch still cancels progress.
