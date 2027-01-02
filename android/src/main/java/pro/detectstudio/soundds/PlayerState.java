package pro.detectstudio.soundds;

import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.List;

/** Estat rebut de la web (única font de veritat: el <audio> de SoundDS).
 *  Aquí només es valida i s'extrapola la posició perquè la línia del
 *  cotxe corri suau sense inventar temps: posició monotònica dins la
 *  cançó, mai per sobre de la durada real, mai negativa. */
public class PlayerState {
    public String id = "", title = "SoundDS", artist = "", album = "", artwork = "";
    public long durationMs = 0, positionMs = 0;
    public boolean playing = false, shuffle = false, liked = false;
    public String repeat = "no"; // no | toda | una
    public String listName = "";
    public int index = -1;
    public long receivedAtMs = 0;
    public static class Item { public String id="", title="", artist="", artwork=""; }
    public List<Item> queue = new ArrayList<>();

    public static PlayerState fromJson(String json, long nowMs) {
        PlayerState s = new PlayerState();
        s.receivedAtMs = nowMs;
        try {
            JSONObject o = new JSONObject(json == null ? "{}" : json);
            s.id = o.optString("id", "");
            s.title = o.optString("title", "SoundDS");
            if (s.title.isEmpty()) s.title = "SoundDS";
            s.artist = o.optString("artist", "");
            s.album = o.optString("album", "");
            s.artwork = o.optString("artwork", "");
            s.durationMs = Math.max(0, o.optLong("durationMs", 0));
            s.positionMs = clampPosition(o.optLong("positionMs", 0), s.durationMs);
            s.playing = o.optBoolean("playing", false);
            s.shuffle = o.optBoolean("shuffle", false);
            s.liked = o.optBoolean("liked", false);
            s.repeat = o.optString("repeat", "no");
            if (!s.repeat.equals("toda") && !s.repeat.equals("una")) s.repeat = "no";
            s.listName = o.optString("listName", "");
            s.index = o.optInt("index", -1);
            JSONArray q = o.optJSONArray("queue");
            if (q != null) {
                for (int i = 0; i < q.length() && i < 500; i++) {
                    JSONObject it = q.optJSONObject(i);
                    if (it == null) continue;
                    Item item = new Item();
                    item.id = it.optString("id", "");
                    item.title = it.optString("title", "");
                    item.artist = it.optString("artist", "");
                    item.artwork = it.optString("artwork", "");
                    s.queue.add(item);
                }
            }
        } catch (Exception ignored) { }
        return s;
    }

    public static long clampPosition(long pos, long duration) {
        if (pos < 0) return 0;
        if (duration > 0 && pos > duration) return duration;
        return pos;
    }

    /** Posició ara: extrapolada si sona, sempre dins [0, durada]. */
    public long positionNow(long nowMs) {
        long p = positionMs;
        if (playing && nowMs > receivedAtMs) p += (nowMs - receivedAtMs);
        return clampPosition(p, durationMs);
    }

    /** La posició publicada mai va enrere dins la mateixa cançó sonant
     *  (sense salts enrere de la línia), llevat d'un seek explícit o
     *  canvi de cançó, que arriben com a estat nou amb marca. */
    public static long monotonic(long previousPublished, long candidate,
                                 boolean sameTrack, boolean explicitSeek) {
        if (sameTrack && !explicitSeek && candidate < previousPublished)
            return previousPublished;
        return candidate;
    }
}
