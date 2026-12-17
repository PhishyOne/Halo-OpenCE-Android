package com.halo.decomp;

import android.content.Context;
import java.io.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipEntry;

/** One worker per game process. Only the APK's pinned assets are opened. */
final class BotRadio {
    private static final AtomicBoolean started = new AtomicBoolean();
    private static native boolean wanted();
    private static native void active(boolean active);
    private static native void listen(String path, byte[] pack);

    static void foreground(boolean on) {
        if (started.get()) active(on);
    }

    static void start(HaloActivity activity) {
        if (!started.compareAndSet(false,true)) return;
        Context app=activity.getApplicationContext();
        Thread worker=new Thread(() -> {
            try {
                android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND);
                while (!wanted()) Thread.sleep(350);
                File folder=new File(app.getNoBackupFilesDir(),"vosk-model-small-en-us-0.15");
                File ready=new File(folder,".30f26242");
                byte[] buf=new byte[65536];
                if (!ready.isFile()) {
                    try (ZipInputStream z=new ZipInputStream(new BufferedInputStream(
                            app.getAssets().open("bot_model.zip")))) {
                        ZipEntry e;
                        while ((e=z.getNextEntry())!=null) {
                            if (e.isDirectory()) continue;
                            File f=new File(folder.getParentFile(), e.getName());
                            if (!f.getCanonicalPath().startsWith(folder.getCanonicalPath()+"/"))
                                throw new IOException("Invalid speech asset");
                            f.getParentFile().mkdirs();
                            try (FileOutputStream out=new FileOutputStream(f)) {
                                int n;
                                while ((n=z.read(buf))>0) out.write(buf,0,n);
                            }
                        }
                    }
                    if (!new File(folder,"am/final.mdl").isFile() || !ready.createNewFile())
                        throw new IOException("Speech model unavailable");
                }
                ByteArrayOutputStream clips=new ByteArrayOutputStream();
                try (InputStream in=app.getAssets().open("bot_radio.opuspack")) {
                    int n;
                    while ((n=in.read(buf))>0) clips.write(buf,0,n);
                }
                listen(folder.getAbsolutePath(),clips.toByteArray());
            } catch (Exception | LinkageError failure) {
                android.util.Log.w("Halo","Bot radio unavailable",failure);
            }
            activity.runOnUiThread(() -> {
                if (!activity.isFinishing()) HaloNotice.makeText(activity,
                    "Bot radio unavailable. Voice chat still works.",HaloNotice.LENGTH_LONG).show();
            });
        }, "Bot radio");
        worker.setDaemon(true);
        worker.start();
    }
}
