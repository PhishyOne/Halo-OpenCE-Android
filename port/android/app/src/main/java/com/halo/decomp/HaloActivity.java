package com.halo.decomp;

import android.content.Context;
import android.content.Intent;
import android.graphics.Insets;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.media.AudioAttributes;
import android.media.SoundPool;
import android.util.Log;
import android.os.Build;
import android.os.Bundle;
import android.view.Display;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.view.Gravity;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

import org.libsdl.app.SDLActivity;

/**
 * The game: SDL3's activity, running libmain.so (port/android/host), which
 * loads the game image from the APK's assets.
 */
public class HaloActivity extends SDLActivity {
    static final String TITLE_CAPTURE = "com.halo.decomp.TITLE_CAPTURE";
    static final String TITLE_RESULT = "com.halo.decomp.TITLE_RESULT";
    private final android.content.ServiceConnection lobbyConnection = new android.content.ServiceConnection() {
        public void onServiceConnected(android.content.ComponentName name, android.os.IBinder binder) { }
        public void onServiceDisconnected(android.content.ComponentName name) { }
    };
    private boolean lobbyBound;
    private boolean titleCaptureMode, titleReturning, titleForeground;
    private TitleBackdropCapture titleCapture;
    native int finishTitleAudio(boolean keep);
    native int copyTitleFrame(int[] pixels, int width, int height);
    native int titleAudioDuration();


    static final String LOBBY_MATCH = "com.halo.decomp.LOBBY_MATCH";
    static final String NETWORK_SESSION = "com.halo.decomp.NETWORK_SESSION";
    static final String OFFLINE_BOT_ARGUMENTS = "com.halo.decomp.OFFLINE_BOT_ARGUMENTS";
    static final String LAN_UPDATE_HOST = "com.halo.decomp.LAN_UPDATE_HOST";
    static final String LAN_DISCOVERY_HOST = "com.halo.decomp.LAN_DISCOVERY_HOST";
    static final String LAN_BOARD_HOST = "com.halo.decomp.LAN_BOARD_HOST";
    private LanUpdateServer lanUpdateServer;
    private LanDiscoveryServer lanDiscoveryServer;
    private LanBoardServer lanBoardServer;
    /** lets system link's broadcasts in over Wi-Fi while the game runs */
    private WifiManager.MulticastLock multicastLock;
    /**
     * the latest system gesture insets {left, top, right, bottom}, in pixels;
     * written on the UI thread, read by the game's thread: replaced as a
     * whole, never changed in place
     */
    private volatile int[] gestureInsets = new int[] { 0, 0, 0, 0 };
    /** the on-screen touch controls, over SDL's surface */
    private TouchControls touchControls;
    /** Host-only pregame buttons, drawn above both SDL and touch gamepad. */
    private LobbyBotControls lobbyBotControls;
    private static final int EXPORT_LAYOUT = 401, IMPORT_LAYOUT = 402;
    private String pendingLayoutExport;
    private static final int VOICE_PERMISSION = 403;
    private boolean voicePermissionPending;

    /** A talk gesture asks permission; opening the game never does. */
    boolean ensureVoicePermission() {
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) ==
                android.content.pm.PackageManager.PERMISSION_GRANTED) return true;
        if (!voicePermissionPending) {
            voicePermissionPending = true;
            requestPermissions(new String[] {android.Manifest.permission.RECORD_AUDIO}, VOICE_PERMISSION);
        }
        return false;
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] permissions, int[] grants) {
        if (code != VOICE_PERMISSION) {
            super.onRequestPermissionsResult(code, permissions, grants);
            return;
        }
        voicePermissionPending = false;
        if (touchControls != null) touchControls.reset();
        boolean allowed = grants.length > 0 &&
            grants[0] == android.content.pm.PackageManager.PERMISSION_GRANTED;
        HaloNotice.makeText(this, allowed ? "Microphone ready. Hold PTT or tap MIC to talk." :
            "Microphone permission was not granted. Voice chat stays muted.", HaloNotice.LENGTH_LONG).show();
    }

    /** Local, bundled voice and radio samples. Android SoundPool needs no
     * TTS engine, voice download, microphone or network to play them. */
    private SoundPool rewardCallouts;
    private int bombAudioGeneration;
    private final int[] bombSamples = new int[7];
    private final boolean[] bombLoaded = new boolean[7];
    private int rewardEnhancementsSample;
    private int rewardReconSample;
    private int rewardPhantomWarningSample;
    private boolean rewardPhantomWarningLoaded;
    private int rewardActiveStream;
    private boolean rewardEnhancementsLoaded;
    private boolean rewardReconLoaded;
    private boolean rewardAudioClosed;
    private boolean rewardActivityResumed;

    @Override
    protected String[] getLibraries() {
        return new String[] { "SDL3", "main" };
    }

    @Override
    protected String[] getArguments() {
        if (getIntent().getBooleanExtra(TITLE_CAPTURE, false))
            return new String[] { "--launcher-title-capture" };
        String[] arguments = getIntent().getStringArrayExtra(OFFLINE_BOT_ARGUMENTS);
        return arguments == null ? super.getArguments() : arguments;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        titleCaptureMode = getIntent().getBooleanExtra(TITLE_CAPTURE, false);
        super.onCreate(savedInstanceState);
        // SDL loads here, before its game thread starts on resume/surface ready.
        SDLActivity.nativeSetenv("SDL_ANDROID_BLOCK_ON_PAUSE", "0");
        if (titleCaptureMode) {
            showTitlePreparation();
            return;
        }
        if (getIntent().getBooleanExtra(LOBBY_MATCH, false))
            lobbyBound = bindService(new Intent(this, LobbySessionService.class), lobbyConnection, BIND_AUTO_CREATE);
        if (savedInstanceState != null)
            pendingLayoutExport = savedInstanceState.getString("pending-layout-export");
        if (mLayout != null) {
            touchControls = new TouchControls(this);
            mLayout.addView(touchControls, new ViewGroup.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
            lobbyBotControls = new LobbyBotControls(this);
            FrameLayout.LayoutParams buttons = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT,
                ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL);
            // Lower than the old 65dp position but still above navigation.
            buttons.bottomMargin = lobbyBotSafeBottomMargin(0);
            mLayout.addView(lobbyBotControls, buttons);
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        preferHighestRefreshRate();
        trackGestureInsets();
        acquireMulticastLock();
        initializeRewardCallouts();
        if (getExternalFilesDir(null) != null &&
            new java.io.File(getExternalFilesDir(null), "bot_radio.enabled").isFile())
            BotRadio.start(this);
        // The existing public-release updater is separate from local LAN sharing.
        Updater.start(this);
        updateLanShare(getIntent());
    }

    private void showTitlePreparation() {
        if (mLayout == null) {
            returnFromTitleCapture(false, "SDL title surface unavailable.");
            return;
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        android.widget.LinearLayout overlay = new android.widget.LinearLayout(this);
        overlay.setOrientation(android.widget.LinearLayout.VERTICAL);
        overlay.setGravity(Gravity.BOTTOM);
        overlay.setClickable(true); // do not send menu input through the overlay
        android.widget.LinearLayout strip = new android.widget.LinearLayout(this);
        strip.setGravity(Gravity.CENTER_VERTICAL);
        strip.setPadding(12, 8, 12, 8);
        strip.setBackgroundColor(0xc0102235);
        android.widget.TextView status = new android.widget.TextView(this);
        status.setText("Loading the original Halo title...");
        status.setTextColor(0xffd4eaff);
        status.setTextSize(14);
        HaloTheme.font(status, false);
        strip.addView(status, new android.widget.LinearLayout.LayoutParams(0, -2, 1f));
        android.widget.Button cancel = new android.widget.Button(this);
        cancel.setText("CANCEL");
        HaloTheme.menuButtonColors(cancel);
        HaloTheme.font(cancel, true);
        strip.addView(cancel);
        overlay.addView(strip, new android.widget.LinearLayout.LayoutParams(-1, -2));
        mLayout.addView(overlay, new android.widget.FrameLayout.LayoutParams(-1, -1));
        titleCapture = new TitleBackdropCapture(this, mLayout, status);
        cancel.setOnClickListener(v -> titleCapture.cancel());
    }

    /** Called by the native host only for a dedicated title launch, when
     * the original title1 looping-sound tag starts. */
    public void onNativeTitleReady(boolean audioReady) {
        runOnUiThread(() -> {
            if (titleCaptureMode && titleCapture != null && !titleReturning)
                titleCapture.ready(audioReady);
        });
    }

    void returnFromTitleCapture(boolean success, String message) {
        if (!titleCaptureMode || titleReturning) return;
        titleReturning = true;
        if (titleCapture == null)
            TitleBackdropFiles.writeStatus(getFilesDir(), success ? "Ready" : "Title failed: " + message);
        android.content.Intent launcher = new android.content.Intent(this, LauncherActivity.class)
            .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK |
                android.content.Intent.FLAG_ACTIVITY_CLEAR_TOP |
                android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP)
            .putExtra(TITLE_RESULT, message);
        if (titleForeground)
            try { startActivity(launcher); } catch (RuntimeException ignored) { }
        // This :game process contains only the read-only title preview, never
        // a match. End it so the ordinary launcher can start a fresh game.
        finish();
        android.os.Process.killProcess(android.os.Process.myPid());
    }

    @Override public boolean dispatchKeyEvent(android.view.KeyEvent event) {
        if (titleCaptureMode) {
            int key = event.getKeyCode();
            if (key == android.view.KeyEvent.KEYCODE_VOLUME_UP ||
                key == android.view.KeyEvent.KEYCODE_VOLUME_DOWN ||
                key == android.view.KeyEvent.KEYCODE_VOLUME_MUTE)
                return super.dispatchKeyEvent(event);
            if (event.getKeyCode() == android.view.KeyEvent.KEYCODE_BACK &&
                    event.getAction() == android.view.KeyEvent.ACTION_UP && titleCapture != null)
                titleCapture.cancel();
            return true;
        }
        return super.dispatchKeyEvent(event);
    }

    @Override public void onBackPressed() {
        if (titleCaptureMode) {
            if (titleCapture != null) titleCapture.cancel();
            return;
        }
        super.onBackPressed();
    }

    /** Single-instance Android activities are reused after returning to
     * the launcher. v23-v30 started the listener only in onCreate(), so a
     * reused :game Activity could host matches with no update endpoint.
     * Always synchronize with the *new* launch role, including disabling
     * sharing when the next session is a join/ordinary game. */
    @Override
    public void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (titleCaptureMode) return;
        if ("com.halo.decomp.RESUME_SESSION".equals(intent.getAction())) return;
        publishVideoVisibility(false);
        setIntent(intent);
        if (rewardActivityResumed) publishVideoVisibility(getWindow().getDecorView().hasWindowFocus());
        /* The previous server may exist but have failed initial hotspot
         * binding. Every explicit new LAN launch is a fresh opportunity
         * to bind the currently active interface. */
        if (lanUpdateServer != null) {
            lanUpdateServer.stop();
            lanUpdateServer = null;
        }
        if (lanDiscoveryServer != null) {
            lanDiscoveryServer.stop();
            lanDiscoveryServer = null;
        }
        updateLanShare(intent);
    }

    private void updateLanShare(Intent intent) {
        boolean shouldAdvertise = intent != null &&
            intent.getBooleanExtra(LAN_DISCOVERY_HOST, false);
        boolean shouldShare = intent != null &&
            intent.getBooleanExtra(LAN_UPDATE_HOST, false);
        // LAN host discovery is independent of opt-in APK sharing.
        if (shouldAdvertise && lanDiscoveryServer == null)
            lanDiscoveryServer = LanDiscoveryServer.start();
        else if (!shouldAdvertise && lanDiscoveryServer != null) {
            lanDiscoveryServer.stop();
            lanDiscoveryServer = null;
        }
        if (shouldShare && lanUpdateServer == null) {
            lanUpdateServer = LanUpdateServer.start(this);
        } else if (!shouldShare && lanUpdateServer != null) {
            lanUpdateServer.stop();
            lanUpdateServer = null;
        }
        refreshSocialSharing();
    }

    /** Refresh the shared master setting when an existing game resumes.
     * The cross-process private setting, not a stale launch extra, controls
     * access to stats and saved reels. */
    private void refreshSocialSharing() {
        boolean shouldShareBoard = LanShareSettings.career(this);
        if (shouldShareBoard && lanBoardServer == null)
            lanBoardServer = LanBoardServer.start(this);
        else if (!shouldShareBoard && lanBoardServer != null) {
            lanBoardServer.stop();
            lanBoardServer = null;
        }
    }

    /** Preload killstreak and Bomb Run callouts. Unlike Android TTS,
     * this works even if the phone has no installed offline speech voices.
     * Each sample is under 200 KB; asynchronous load completes long before
     * the player can normally earn a three-kill streak. */
    private void initializeRewardCallouts() {
        try {
            AudioAttributes attrs = new AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_GAME)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build();
            rewardCallouts = new SoundPool.Builder()
                    .setAudioAttributes(attrs).setMaxStreams(1).build();
            rewardCallouts.setOnLoadCompleteListener((pool, sample, status) ->
                    runOnUiThread(() -> {
                        if (rewardAudioClosed || pool != rewardCallouts)
                            return;
                        if (sample == rewardEnhancementsSample)
                            rewardEnhancementsLoaded = status == 0;
                        if (sample == rewardPhantomWarningSample)
                            rewardPhantomWarningLoaded = status == 0;
                        if (sample == rewardReconSample)
                            rewardReconLoaded = status == 0;
                        for (int i = 0; i < bombSamples.length; i++)
                            if (sample == bombSamples[i]) bombLoaded[i] = status == 0;
                        if (status != 0)
                            Log.w("HaloCallouts", "Bundled reward sample failed to load: " + status);
                    }));
            rewardEnhancementsSample =
                    rewardCallouts.load(this, R.raw.halo_reward_enhancements, 1);
            rewardReconSample =
                    rewardCallouts.load(this, R.raw.halo_reward_recon, 1);
            rewardPhantomWarningSample =
                    rewardCallouts.load(this, R.raw.halo_reward_phantom_warning, 1);
            bombSamples[0] = rewardCallouts.load(this, R.raw.halo_bomb_planted, 1);
            bombSamples[1] = rewardCallouts.load(this, R.raw.halo_bomb_attackers_win, 1);
            bombSamples[2] = rewardCallouts.load(this, R.raw.halo_bomb_defenders_win, 1);
            bombSamples[3] = rewardCallouts.load(this, R.raw.halo_bomb_go, 1);
            bombSamples[4] = rewardCallouts.load(this, R.raw.halo_bomb_moveout, 1);
            bombSamples[5] = rewardCallouts.load(this, R.raw.halo_bomb_locknload, 1);
            bombSamples[6] = rewardCallouts.load(this, R.raw.halo_bomb_defused, 1);
            if (rewardEnhancementsSample == 0 || rewardReconSample == 0 ||
                    rewardPhantomWarningSample == 0)
                Log.w("HaloCallouts", "Could not queue bundled reward samples");
        } catch (RuntimeException failure) {
            Log.w("HaloCallouts", "Could not initialize bundled reward audio", failure);
            if (rewardCallouts != null) {
                rewardCallouts.release();
                rewardCallouts = null;
            }
        }
    }

    /** Bomb state already carries the host's outcome to every phone. */
    public void announceBomb(int event) {
        if (event < 0 || event >= bombSamples.length) return;
        runOnUiThread(() -> {
            final int generation = ++bombAudioGeneration;
            if (rewardAudioClosed || !rewardActivityResumed || rewardCallouts == null ||
                    isFinishing() || isDestroyed()) return;
            playCallout(bombSamples[event], bombLoaded[event]);
            if (event == 6) {
                // The classic defuse clip lasts 1.78s. Let it finish before CT win.
                getWindow().getDecorView().postDelayed(() -> {
                    if (generation == bombAudioGeneration)
                        playCallout(bombSamples[2], bombLoaded[2]);
                }, 1900);
            }
        });
    }

    private void playCallout(int sample, boolean loaded) {
        if (rewardAudioClosed || !rewardActivityResumed || rewardCallouts == null ||
                isFinishing() || isDestroyed() || sample == 0 || !loaded) return;
        if (rewardActiveStream != 0) rewardCallouts.stop(rewardActiveStream);
        rewardActiveStream = rewardCallouts.play(sample, 0.9f, 0.9f, 1, 0, 1.0f);
        if (rewardActiveStream == 0)
            Log.w("HaloCallouts", "Bundled game sample playback unavailable");
    }

    /** Invoked only from the already validated local recipient's HUD.
     * The gameplay engine gates privacy, life, streak and announcement mode.
     * Do not use Activity window focus as a gate: some Android devices
     * don't mark the SDL surface focused while touch input is active. */
    public void announceKillstreak(int award) {
        if (award != 3 && award != 5 && award != 14)
            return;
        runOnUiThread(() -> {
            if (rewardAudioClosed || !rewardActivityResumed ||
                    rewardCallouts == null || isFinishing() || isDestroyed())
                return;
            int sample = award == 3 ? rewardEnhancementsSample :
                    award == 5 ? rewardReconSample : rewardPhantomWarningSample;
            boolean loaded = award == 3 ? rewardEnhancementsLoaded :
                    award == 5 ? rewardReconLoaded : rewardPhantomWarningLoaded;
            if (sample == 0 || !loaded)
                return;  // Accurate HUD text is still displayed.
            if (rewardActiveStream != 0)
                rewardCallouts.stop(rewardActiveStream);
            rewardActiveStream = rewardCallouts.play(sample, 0.9f, 0.9f, 1, 0, 1.0f);
            if (rewardActiveStream == 0)
                Log.w("HaloCallouts", "Bundled reward sample playback unavailable");
        });
    }

    /** the system's file picker, for the touch layout; no storage permission */
    public void chooseLayoutFile(boolean export, String configuration) {
        String message = export
            ? "Choose the folder and the name of the touch layout file."
            : "Choose a touch layout file. It replaces your buttons, the look sensitivity and the General settings.";
        new HaloDialog.Builder(this)
            .setTitle(export ? "Export the layout" : "Import a layout")
            .setMessage(message)
            .setNegativeButton("Cancel", null)
            .setPositiveButton(export ? "Choose the place" : "Choose the file", (dialog, which) -> {
                Intent intent = new Intent(export ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType(export ? "text/plain" : "*/*");
                if (export) {
                    pendingLayoutExport = configuration;
                    intent.putExtra(Intent.EXTRA_TITLE, "halo-touch-layout.halolayout");
                }
                try {
                    startActivityForResult(intent, export ? EXPORT_LAYOUT : IMPORT_LAYOUT);
                } catch (android.content.ActivityNotFoundException e) {
                    pendingLayoutExport = null;
                    HaloNotice.makeText(this, "This device has no file picker.", HaloNotice.LENGTH_LONG).show();
                }
            })
            .show();
    }

    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("pending-layout-export", pendingLayoutExport);
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        if (request != EXPORT_LAYOUT && request != IMPORT_LAYOUT) {
            super.onActivityResult(request, result, data);
            return;
        }
        String exported = pendingLayoutExport;
        pendingLayoutExport = null;
        if (result != RESULT_OK || data == null || data.getData() == null)
            return;
        Uri document = data.getData();
        // (the file is read and written away from the UI thread)
        new Thread(() -> {
            try {
                if (request == EXPORT_LAYOUT)
                    writeLayoutFile(document, exported);
                else
                    readLayoutFile(document);
            } catch (Exception e) {
                runOnUiThread(() -> layoutFileError(e));
            }
        }, "halo-touch-layout-file").start();
    }

    private void writeLayoutFile(Uri document, String configuration) throws IOException {
        if (configuration == null)
            throw new IOException("the layout to export is gone");
        try (OutputStream output = getContentResolver().openOutputStream(document, "wt")) {
            if (output == null)
                throw new IOException("the file cannot be opened");
            output.write(configuration.getBytes(StandardCharsets.UTF_8));
        }
        runOnUiThread(() -> HaloNotice.makeText(this, "The layout is exported.", HaloNotice.LENGTH_SHORT).show());
    }

    private void readLayoutFile(Uri document) throws IOException {
        ByteArrayOutputStream contents = new ByteArrayOutputStream();
        try (InputStream input = getContentResolver().openInputStream(document)) {
            if (input == null)
                throw new IOException("the file cannot be opened");
            byte[] buffer = new byte[4096];
            int size;
            while ((size = input.read(buffer)) != -1) {
                if (contents.size() + size > 65536)
                    throw new IOException("the file is too large");
                contents.write(buffer, 0, size);
            }
        }
        String configuration = new String(contents.toByteArray(), StandardCharsets.UTF_8);
        // checked here, then applied to the overlay at once
        TouchLayout.importConfiguration(configuration);
        runOnUiThread(() -> {
            if (isFinishing() || isDestroyed() || touchControls == null)
                return;
            try {
                touchControls.importLayout(configuration);
                HaloNotice.makeText(this, "The layout is imported and saved.", HaloNotice.LENGTH_SHORT).show();
            } catch (IllegalArgumentException e) {
                layoutFileError(e);
            }
        });
    }

    private void layoutFileError(Exception error) {
        if (isFinishing() || isDestroyed())
            return;
        new HaloDialog.Builder(this)
            .setTitle("Touch layout file")
            .setMessage("The operation did not complete: " + error.getMessage())
            .setPositiveButton("OK", null)
            .show();
    }

    private void publishVideoVisibility(boolean visible) {
        String token = getIntent().getStringExtra(MatchVideoState.TOKEN);
        if (!MatchVideoState.id(token)) return;
        try {
            MatchVideoState.writeForeground(getExternalFilesDir(null), token, visible);
        } catch (IOException | RuntimeException failure) {
            Log.w("HaloVideo", "Could not publish game visibility", failure);
        }
        try {
            sendBroadcast(new Intent(MatchVideoState.VISIBILITY)
                .setPackage(getPackageName()).putExtra(MatchVideoState.TOKEN, token)
                .putExtra("visible", visible));
        } catch (RuntimeException failure) {
            Log.w("HaloVideo", "Could not notify recorder of game visibility", failure);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (titleCaptureMode) { titleForeground = true; return; }
        HaloNotice.foreground(this);
        refreshSocialSharing();
        publishVideoVisibility(getWindow().getDecorView().hasWindowFocus());
        if (getIntent().getBooleanExtra(NETWORK_SESSION, false)) {
            try { startForegroundService(new Intent(this, NetworkSessionService.class)); }
            catch (RuntimeException failure) {
                Log.w("Halo", "Could not protect background multiplayer", failure);
                HaloNotice.makeText(this, "Background protection unavailable. Keep the screen on during LAN play.", HaloNotice.LENGTH_LONG).show();
            }
        }
        else stopService(new Intent(this, NetworkSessionService.class));
        BotRadio.foreground(true);
        rewardActivityResumed = true;
        if (touchControls != null && getWindow().getDecorView().hasWindowFocus())
            touchControls.startDeviceInput();
    }

    @Override
    protected void onPause() {
        if (titleCaptureMode) {
            titleForeground = false;
            if (!titleReturning && titleCapture != null) titleCapture.cancel();
            super.onPause();
            return;
        }
        HaloNotice.background(this);
        publishVideoVisibility(false);
        BotRadio.foreground(false);
        rewardActivityResumed = false;
        bombAudioGeneration++;
        if (touchControls != null)
            touchControls.stopDeviceInput();
        if (rewardCallouts != null && rewardActiveStream != 0) {
            rewardCallouts.stop(rewardActiveStream);
            rewardActiveStream = 0;
        }
        super.onPause();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        if (rewardActivityResumed) publishVideoVisibility(hasFocus);
        if (touchControls != null) {
            if (hasFocus)
                touchControls.startDeviceInput();
            else
                touchControls.stopDeviceInput();
        }
        super.onWindowFocusChanged(hasFocus);
    }

    @Override
    protected void onDestroy() {
        if (titleCaptureMode) {
            if (!titleReturning && titleCapture != null) titleCapture.cancel();
            super.onDestroy();
            return;
        }
        if (lobbyBound) {
            unbindService(lobbyConnection);
            lobbyBound = false;
        }
        publishVideoVisibility(false);
        // Finalize the opt-in screen recording when gameplay closes.
        // This is a separate service in the launcher process; normal Halo
        // shutdown and saved careers do not depend on its availability.
        stopService(new Intent(this, HaloVideoCaptureService.class));
        stopService(new Intent(this, NetworkSessionService.class));
        if (lanDiscoveryServer != null) {
            lanDiscoveryServer.stop();
            lanDiscoveryServer = null;
        }
        if (lanUpdateServer != null) {
            lanUpdateServer.stop();
            lanUpdateServer = null;
        }
        if (lanBoardServer != null) {
            lanBoardServer.stop();
            lanBoardServer = null;
        }
        BotRadio.foreground(false);
        rewardActivityResumed = false;
        rewardAudioClosed = true;
        rewardEnhancementsLoaded = rewardReconLoaded = false;
        rewardPhantomWarningLoaded = false;
        if (rewardCallouts != null) {
            rewardCallouts.release();
            rewardCallouts = null;
        }
        rewardActiveStream = 0;
        if (touchControls != null)
            touchControls.stopDeviceInput();
        if (multicastLock != null && multicastLock.isHeld())
            multicastLock.release();
        multicastLock = null;
        boolean lobbyFinished = getIntent().getBooleanExtra(LOBBY_MATCH, false) &&
            isFinishing() && !isChangingConfigurations();
        RecordingLog.append(getExternalFilesDir(null),"game_activity_destroyed","lobby_finished="+lobbyFinished);
        super.onDestroy();
        if (lobbyFinished) {
            // The guest runtime and SDL must start in a fresh :game process.
            // Android may cache a finished Activity's process indefinitely;
            // that otherwise prevents the launcher's next-match gate opening.
            RecordingLog.append(getExternalFilesDir(null),"lobby_game_process_exiting","");
            android.os.Process.killProcess(android.os.Process.myPid());
        }
    }

    /**
     * keeps gestureInsets current; Android sends the insets again when the
     * activity rotates (after the game's native code has started on a phone
     * launched from portrait), so a single read at startup would keep the
     * portrait values; the listener hands the insets on so SDL's own
     * handling still sees them
     */
    private void trackGestureInsets() {
        getWindow().getDecorView().setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View view, WindowInsets insets) {
                gestureInsets = readGestureInsets(insets);
                updateLobbyBotPosition();
                return view.onApplyWindowInsets(insets);
            }
        });
    }

    private int lobbyBotSafeBottomMargin(int gestureBottomPixels) {
        float density = getResources().getDisplayMetrics().density;
        int baseline = Math.round(34 * density);
        int safe = Math.max(0, gestureBottomPixels) + Math.round(12 * density);
        return Math.max(baseline, safe);
    }

    /** Keep our lobby-only +/- controls below the damaged upper edge while
     * staying outside Android's lower gesture navigation region. Repositions
     * on orientation, cutout and system-bar changes without moving SDL. */
    private void updateLobbyBotPosition() {
        if (lobbyBotControls == null) return;
        ViewGroup.LayoutParams existing = lobbyBotControls.getLayoutParams();
        if (!(existing instanceof FrameLayout.LayoutParams)) return;
        FrameLayout.LayoutParams position = (FrameLayout.LayoutParams)existing;
        int bottom = lobbyBotSafeBottomMargin(gestureInsets[3]);
        if (position.bottomMargin != bottom) {
            position.bottomMargin = bottom;
            lobbyBotControls.setLayoutParams(position);
        }
    }

    @SuppressWarnings("deprecation") // getSystemGestureInsets is the only call on Android 10
    private static int[] readGestureInsets(WindowInsets insets) {
        Insets gesture;

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R)
            gesture = insets.getInsets(WindowInsets.Type.systemGestures());
        else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q)
            gesture = insets.getSystemGestureInsets();
        else
            return new int[] { 0, 0, 0, 0 };
        return new int[] { gesture.left, gesture.top, gesture.right, gesture.bottom };
    }

    /**
     * the edges of the screen where Android keeps its gestures; in sticky
     * full screen the first swipe from an edge only shows the system bars,
     * and Android hands that swipe to the game as an ordinary finger, so
     * the game (port/linux/src/touch_input.c) must ignore touches that
     * begin there; returns a copy of {left, top, right, bottom} in pixels:
     * all 0 before Android 10 (which has no insets) and until the first
     * insets arrive. The game's native code calls this through JNI by name
     * and signature (host_main.c GetMethodID(...,
     * "getSystemGestureInsetsPixels", "()[I")), at every finger down, so
     * it must not be renamed, retyped or removed as unused
     */
    public int[] getSystemGestureInsetsPixels() {
        return gestureInsets.clone();
    }

    /**
     * Many phones drop the Wi-Fi's broadcast and multicast datagrams to
     * save power unless an app holds this: without it they would not see
     * system link games on the local network, nor be seen hosting one.
     */
    private void acquireMulticastLock() {
        try {
            WifiManager wifi = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            if (wifi == null)
                return;
            multicastLock = wifi.createMulticastLock("halo-system-link");
            multicastLock.setReferenceCounted(false);
            multicastLock.acquire();
        } catch (RuntimeException e) {
            // (no Wi-Fi, or not allowed: the local network may miss games)
            multicastLock = null;
        }
    }

    /**
     * The game draws a frame at every display refresh, between its 30 Hz
     * ticks (port/linux/game/render_interpolation.c); Android otherwise
     * often keeps an app at 60 Hz on a faster display.
     */
    private void preferHighestRefreshRate() {
        Display display = getWindowManager().getDefaultDisplay();
        Display.Mode current = display.getMode();
        Display.Mode best = current;

        for (Display.Mode mode : display.getSupportedModes()) {
            if (mode.getPhysicalWidth() == current.getPhysicalWidth() &&
                mode.getPhysicalHeight() == current.getPhysicalHeight() &&
                mode.getRefreshRate() > best.getRefreshRate()) {
                best = mode;
            }
        }
        WindowManager.LayoutParams attributes = getWindow().getAttributes();
        attributes.preferredDisplayModeId = best.getModeId();
        getWindow().setAttributes(attributes);
    }
}
