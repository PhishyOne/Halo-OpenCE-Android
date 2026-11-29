# Bomb Run audio

The user requested the short classic Counter-Strike radio announcements
for Bomb Run. These seven clips are Valve/Counter-Strike game audio, not
original OpenCE recordings. Retrieved November 28, 2026, from the public
FastDL radio directory at https://luxserv.ge/cstrike/sound/radio/.

- `halo_bomb_go.wav`: `com_go.wav`, “Go go go!”
- `halo_bomb_moveout.wav`: `moveout.wav`, “Move out.”
- `halo_bomb_locknload.wav`: `locknload.wav`, “Lock and load.”
- `halo_bomb_defused.wav`: `bombdef.wav`, “The bomb has been defused.”
- `halo_bomb_planted.wav`: `bombpl.wav`, “The bomb has been planted.”
- `halo_bomb_attackers_win.wav`: `terwin.wav`, “Terrorists win.”
- `halo_bomb_defenders_win.wav`: `ctwin.wav`, “Counter-terrorists win.”

The WAV files are kept unmodified. Android preloads them alongside the
existing callouts. Each phone presents the host's planted and round result
state once per round; round starts cycle the three start clips. A defuse
plays its own clip, then the defenders-win clip after 1.9 seconds, with
backgrounding and subsequent events cancelling stale queued audio; attackers/defenders are roles that alternate, not
fixed red/blue teams. Aborted matches play no victory announcement.

Android Bomb Run suppresses the stock end-game announcement to prevent
voice overlap. Other modes and non-Android builds keep their stock sound.
