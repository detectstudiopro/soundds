package pro.detectstudio.soundds;

/** Pont entre el servei (Android Auto / notificació) i la WebView.
 *  L'àudio el fa SEMPRE la web; el natiu només envia ordres i rep estat.
 *  Mai doble àudio: aquí no hi ha cap reproductor natiu. */
public class Bridge {
    public interface Listener { void onCommand(String action, long arg); }
    private static volatile Listener listener;
    private static volatile SoundService service;
    public static void setListener(Listener l) { listener = l; }
    public static void setService(SoundService s) { service = s; }
    public static boolean hasListener() { return listener != null; }
    public static void command(String action, long arg) {
        Listener l = listener;
        if (l != null) l.onCommand(action, arg);
        else if (service != null) service.launchAppForCommand(action);
    }
    public static void stateFromWeb(String json) {
        SoundService s = service;
        if (s != null) s.updateFromWeb(json);
    }
}
