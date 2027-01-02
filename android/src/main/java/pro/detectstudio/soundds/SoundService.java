package pro.detectstudio.soundds;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.core.app.NotificationCompat;
import androidx.media.MediaBrowserServiceCompat;
import androidx.media.session.MediaButtonReceiver;
import androidx.media.app.NotificationCompat.MediaStyle;
import android.support.v4.media.MediaBrowserCompat;
import android.support.v4.media.MediaDescriptionCompat;
import android.support.v4.media.MediaMetadataCompat;
import android.support.v4.media.session.MediaSessionCompat;
import android.support.v4.media.session.PlaybackStateCompat;

import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;

/** Servei de mitjans per a Android Auto (pantalla completa, com una app
 *  de música de veritat) i notificació. NO reprodueix àudio: la web
 *  SoundDS és l'única font; aquí es publica el seu estat (caràtula,
 *  línia i temps junts, anterior/següent MAI ±10) i les ordres del
 *  cotxe tornen a la web pel pont. */
public class SoundService extends MediaBrowserServiceCompat {
    public static final String ACTION_CMD = "pro.detectstudio.soundds.CMD";
    private static final String ROOT = "root", QUEUE = "queue", LIST = "list";
    private MediaSessionCompat session;
    private PlayerState state = new PlayerState();
    private Bitmap artBitmap;
    private String artForUrl = "";
    private long lastPublishedPos = 0;
    private String lastTrackId = "";
    private boolean resumeAfterFocus = false;
    private AudioManager audioManager;
    private AudioFocusRequest focusRequest;

    @Override public void onCreate() {
        super.onCreate();
        Bridge.setService(this);
        audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        session = new MediaSessionCompat(this, "SoundDS");
        session.setCallback(new MediaSessionCompat.Callback() {
            @Override public void onPlay() { requestFocus(); Bridge.command("play", 0); }
            @Override public void onPause() { Bridge.command("pause", 0); }
            @Override public void onStop() { Bridge.command("stop", 0); }
            @Override public void onSkipToNext() { Bridge.command("next", 0); }
            @Override public void onSkipToPrevious() { Bridge.command("prev", 0); }
            @Override public void onSeekTo(long pos) {
                lastPublishedPos = PlayerState.clampPosition(pos, state.durationMs);
                Bridge.command("seek", lastPublishedPos);
            }
            @Override public void onSkipToQueueItem(long id) {
                Bridge.command("queueItem", id);
            }
            @Override public void onPlayFromMediaId(String mediaId, Bundle extras) {
                if (mediaId != null && mediaId.startsWith("q:"))
                    Bridge.command("queueItem", Long.parseLong(mediaId.substring(2)));
                else Bridge.command("play", 0);
            }
            @Override public void onCustomAction(String action, Bundle extras) {
                Bridge.command(action, 0);
            }
            @Override public void onSetRepeatMode(int mode) { Bridge.command("repeat", 0); }
            @Override public void onSetShuffleMode(int mode) { Bridge.command("shuffle", 0); }
        });
        session.setFlags(MediaSessionCompat.FLAG_HANDLES_MEDIA_BUTTONS
                | MediaSessionCompat.FLAG_HANDLES_TRANSPORT_CONTROLS
                | MediaSessionCompat.FLAG_HANDLES_QUEUE_COMMANDS);
        setSessionToken(session.getSessionToken());
        session.setActive(true);
        createChannel();
        publish(false);
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_CMD.equals(intent.getAction())) {
            Bridge.command(intent.getStringExtra("cmd"), 0);
        } else {
            MediaButtonReceiver.handleIntent(session, intent);
        }
        return START_STICKY;
    }

    @Override public void onDestroy() {
        session.setActive(false);
        session.release();
        super.onDestroy();
    }

    void launchAppForCommand(String action) {
        Intent i = new Intent(this, MainActivity.class);
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        i.putExtra("cmd", action);
        try { startActivity(i); } catch (Exception ignored) { }
    }

    private void requestFocus() {
        if (audioManager == null) return;
        AudioAttributes attrs = new AudioAttributes.Builder()
                .setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build();
        if (Build.VERSION.SDK_INT >= 26) {
            focusRequest = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                    .setAudioAttributes(attrs)
                    .setOnAudioFocusChangeListener(this::onFocusChange)
                    .setWillPauseWhenDucked(false).build();
            audioManager.requestAudioFocus(focusRequest);
        }
    }

    /** Trucada/interrupció: pausa en perdre el focus, reprèn en recuperar-lo
     *  només si sonava (mai damunt una trucada, mai si l'usuari va pausar). */
    void onFocusChange(int change) {
        if (change == AudioManager.AUDIOFOCUS_LOSS
                || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) {
            resumeAfterFocus = state.playing;
            if (state.playing) Bridge.command("pause", 0);
        } else if (change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK) {
            Bridge.command("duck", 0);
        } else if (change == AudioManager.AUDIOFOCUS_GAIN) {
            Bridge.command("unduck", 0);
            if (resumeAfterFocus) { resumeAfterFocus = false; Bridge.command("play", 0); }
        }
    }

    /** Estat nou de la web: es publica tal qual (validat a PlayerState). */
    public synchronized void updateFromWeb(String json) {
        PlayerState s = PlayerState.fromJson(json, SystemClock.elapsedRealtime());
        boolean sameTrack = s.id != null && s.id.equals(lastTrackId) && !s.id.isEmpty();
        state = s;
        publish(sameTrack);
        maybeLoadArt(s.artwork);
    }

    private synchronized void publish(boolean sameTrack) {
        long now = SystemClock.elapsedRealtime();
        long pos = PlayerState.monotonic(lastPublishedPos, state.positionNow(now),
                sameTrack && state.playing, false);
        if (!sameTrack) pos = state.positionNow(now);
        lastPublishedPos = pos;
        lastTrackId = state.id == null ? "" : state.id;

        MediaMetadataCompat.Builder mb = new MediaMetadataCompat.Builder()
                .putString(MediaMetadataCompat.METADATA_KEY_MEDIA_ID, state.id)
                .putString(MediaMetadataCompat.METADATA_KEY_TITLE, state.title)
                .putString(MediaMetadataCompat.METADATA_KEY_ARTIST, state.artist)
                .putString(MediaMetadataCompat.METADATA_KEY_ALBUM, state.album)
                .putString(MediaMetadataCompat.METADATA_KEY_DISPLAY_TITLE, state.title)
                .putString(MediaMetadataCompat.METADATA_KEY_DISPLAY_SUBTITLE, state.artist);
        if (state.durationMs > 0)
            mb.putLong(MediaMetadataCompat.METADATA_KEY_DURATION, state.durationMs);
        if (artBitmap != null)
            mb.putBitmap(MediaMetadataCompat.METADATA_KEY_ALBUM_ART, artBitmap);
        else if (!state.artwork.isEmpty())
            mb.putString(MediaMetadataCompat.METADATA_KEY_ALBUM_ART_URI, state.artwork);
        session.setMetadata(mb.build());

        long actions = PlaybackStateCompat.ACTION_PLAY
                | PlaybackStateCompat.ACTION_PAUSE
                | PlaybackStateCompat.ACTION_PLAY_PAUSE
                | PlaybackStateCompat.ACTION_STOP
                | PlaybackStateCompat.ACTION_SKIP_TO_NEXT
                | PlaybackStateCompat.ACTION_SKIP_TO_PREVIOUS
                | PlaybackStateCompat.ACTION_SEEK_TO
                | PlaybackStateCompat.ACTION_SKIP_TO_QUEUE_ITEM
                | PlaybackStateCompat.ACTION_PLAY_FROM_MEDIA_ID
                | PlaybackStateCompat.ACTION_SET_REPEAT_MODE
                | PlaybackStateCompat.ACTION_SET_SHUFFLE_MODE;
        // MAI ACTION_REWIND / ACTION_FAST_FORWARD: res de ±10 al cotxe.
        PlaybackStateCompat.Builder pb = new PlaybackStateCompat.Builder()
                .setActions(actions)
                .setState(state.playing ? PlaybackStateCompat.STATE_PLAYING
                                : PlaybackStateCompat.STATE_PAUSED,
                        pos, state.playing ? 1.0f : 0.0f, now)
                .setActiveQueueItemId(state.index);
        // Botons extra que Android Auto ensenya a pantalla completa:
        pb.addCustomAction(new PlaybackStateCompat.CustomAction.Builder(
                "repeat", state.repeat.equals("una") ? "Repetir aquesta"
                        : state.repeat.equals("toda") ? "Repetir llista" : "Repetir",
                state.repeat.equals("una") ? R.drawable.ic_repeat_one
                        : R.drawable.ic_repeat).build());
        pb.addCustomAction(new PlaybackStateCompat.CustomAction.Builder(
                "shuffle", state.shuffle ? "Aleatori activat" : "Aleatori",
                R.drawable.ic_shuffle).build());
        pb.addCustomAction(new PlaybackStateCompat.CustomAction.Builder(
                "like", state.liked ? "Treure de favorits" : "M'agrada",
                state.liked ? R.drawable.ic_fav : R.drawable.ic_fav_border).build());
        pb.addCustomAction(new PlaybackStateCompat.CustomAction.Builder(
                "queue", "Cua", R.drawable.ic_queue).build());
        pb.addCustomAction(new PlaybackStateCompat.CustomAction.Builder(
                "list", state.listName.isEmpty() ? "Llista" : state.listName,
                R.drawable.ic_list).build());
        session.setPlaybackState(pb.build());
        session.setRepeatMode(state.repeat.equals("una")
                ? PlaybackStateCompat.REPEAT_MODE_ONE
                : state.repeat.equals("toda")
                ? PlaybackStateCompat.REPEAT_MODE_ALL
                : PlaybackStateCompat.REPEAT_MODE_NONE);
        session.setShuffleMode(state.shuffle
                ? PlaybackStateCompat.SHUFFLE_MODE_ALL
                : PlaybackStateCompat.SHUFFLE_MODE_NONE);

        List<MediaSessionCompat.QueueItem> q = new ArrayList<>();
        for (int i = 0; i < state.queue.size(); i++) {
            PlayerState.Item it = state.queue.get(i);
            MediaDescriptionCompat d = new MediaDescriptionCompat.Builder()
                    .setMediaId("q:" + i).setTitle(it.title).setSubtitle(it.artist)
                    .setIconUri(it.artwork.isEmpty() ? null : Uri.parse(it.artwork))
                    .build();
            q.add(new MediaSessionCompat.QueueItem(d, i));
        }
        session.setQueue(q);
        session.setQueueTitle(state.listName.isEmpty() ? "Cua" : state.listName);
        startForeground(1, notification());
    }

    private Notification notification() {
        Intent open = new Intent(this, MainActivity.class);
        PendingIntent openPi = PendingIntent.getActivity(this, 0, open,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        NotificationCompat.Builder b = new NotificationCompat.Builder(this, "soundds")
                .setSmallIcon(R.drawable.ic_play)
                .setContentTitle(state.title)
                .setContentText(state.artist)
                .setLargeIcon(artBitmap)
                .setContentIntent(openPi)
                .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
                .setOnlyAlertOnce(true)
                .addAction(R.drawable.ic_prev, "Anterior", cmdIntent("prev", 1))
                .addAction(state.playing ? R.drawable.ic_pause : R.drawable.ic_play,
                        state.playing ? "Pausa" : "Reprodueix", cmdIntent("toggle", 2))
                .addAction(R.drawable.ic_next, "Següent", cmdIntent("next", 3))
                .setStyle(new MediaStyle().setMediaSession(session.getSessionToken())
                        .setShowActionsInCompactView(0, 1, 2));
        return b.build();
    }

    private PendingIntent cmdIntent(String cmd, int req) {
        Intent i = new Intent(this, SoundService.class);
        i.setAction(ACTION_CMD); i.putExtra("cmd", cmd);
        return PendingIntent.getService(this, req, i,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel("soundds", "SoundDS",
                    NotificationManager.IMPORTANCE_LOW);
            ch.setShowBadge(false);
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
    }

    private void maybeLoadArt(String url) {
        if (url == null || url.isEmpty() || url.equals(artForUrl)) return;
        artForUrl = url;
        Executors.newSingleThreadExecutor().execute(() -> {
            try {
                HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
                c.setConnectTimeout(5000); c.setReadTimeout(5000);
                try (InputStream in = c.getInputStream()) {
                    Bitmap bmp = BitmapFactory.decodeStream(in);
                    if (bmp != null) {
                        synchronized (SoundService.this) {
                            artBitmap = bmp;
                            publish(true);
                        }
                    }
                }
            } catch (Exception ignored) { }
        });
    }

    @Nullable @Override
    public BrowserRoot onGetRoot(@NonNull String clientPackageName, int clientUid,
                                 @Nullable Bundle rootHints) {
        return new BrowserRoot(ROOT, null);
    }

    @Override
    public void onLoadChildren(@NonNull String parentId,
                               @NonNull Result<List<MediaBrowserCompat.MediaItem>> result) {
        List<MediaBrowserCompat.MediaItem> items = new ArrayList<>();
        if (ROOT.equals(parentId)) {
            items.add(browsable(QUEUE, "Cua",
                    state.queue.size() + " cançons"));
            items.add(browsable(LIST,
                    state.listName.isEmpty() ? "Llista actual" : state.listName,
                    state.queue.size() + " cançons"));
        } else if (QUEUE.equals(parentId) || LIST.equals(parentId)) {
            for (int i = 0; i < state.queue.size(); i++) {
                PlayerState.Item it = state.queue.get(i);
                MediaDescriptionCompat d = new MediaDescriptionCompat.Builder()
                        .setMediaId("q:" + i)
                        .setTitle((i == state.index ? "▶ " : "") + it.title)
                        .setSubtitle(it.artist)
                        .setIconUri(it.artwork.isEmpty() ? null : Uri.parse(it.artwork))
                        .build();
                items.add(new MediaBrowserCompat.MediaItem(d,
                        MediaBrowserCompat.MediaItem.FLAG_PLAYABLE));
            }
        }
        result.sendResult(items);
    }

    private MediaBrowserCompat.MediaItem browsable(String id, String title, String sub) {
        MediaDescriptionCompat d = new MediaDescriptionCompat.Builder()
                .setMediaId(id).setTitle(title).setSubtitle(sub).build();
        return new MediaBrowserCompat.MediaItem(d,
                MediaBrowserCompat.MediaItem.FLAG_BROWSABLE);
    }
}
