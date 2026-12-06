package com.halo.decomp;

import android.app.Service;
import android.content.Intent;
import android.os.Binder;
import android.os.IBinder;

/** Keep the process owning the live LAN roster and playlist bound to its foreground game. */
public final class LobbySessionService extends Service {
    private final IBinder binder = new Binder();

    /** A stopped launcher's Activity can be recreated while :game remains
     * alive. Keep transports, never the old Activity or its views. */
    static final class Session {
        final LanLobbyTransport.Host host;
        final LanLobbyTransport.Client guest;
        final LobbyModel.Snapshot snapshot;
        final String round;
        final LanMapServer maps;
        final LanUpdateServer updates;
        final java.util.List<WorkshopMapCatalog.MapItem> catalog;
        Session(LanLobbyTransport.Host host,LanLobbyTransport.Client guest,LobbyModel.Snapshot snapshot,
                String round,LanMapServer maps,LanUpdateServer updates,java.util.List<WorkshopMapCatalog.MapItem> catalog){
            this.host=host;this.guest=guest;this.snapshot=snapshot;this.round=round;
            this.maps=maps;this.updates=updates;this.catalog=catalog;
        }
    }
    private static Session retained;
    static synchronized boolean keep(Session session){
        if(retained!=null)return false;
        retained=session;return true;
    }
    static synchronized Session take(){Session saved=retained;retained=null;return saved;}

    @Override public IBinder onBind(Intent intent) { return binder; }
}
