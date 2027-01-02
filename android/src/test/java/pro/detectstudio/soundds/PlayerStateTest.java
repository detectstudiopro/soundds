package pro.detectstudio.soundds;
public class PlayerStateTest {
    static int fallos = 0;
    static void ok(String que, boolean cond) {
        System.out.println((cond ? "  OK  " : "  FALLA ") + que);
        if (!cond) fallos++;
    }
    public static void main(String[] a) {
        String json = "{\"id\":\"7\",\"title\":\"Volverá\",\"artist\":\"Dani Martín\","
            + "\"durationMs\":256000,\"positionMs\":144000,\"playing\":true,"
            + "\"repeat\":\"toda\",\"shuffle\":true,\"liked\":true,\"index\":1,"
            + "\"listName\":\"Llista\",\"queue\":[{\"id\":\"6\",\"title\":\"A\",\"artist\":\"X\"},"
            + "{\"id\":\"7\",\"title\":\"Volverá\",\"artist\":\"Dani Martín\"}]}";
        PlayerState s = PlayerState.fromJson(json, 10000);
        ok("títol/artista", s.title.equals("Volverá") && s.artist.contains("Dani"));
        ok("durada real", s.durationMs == 256000);
        ok("posició extrapolada +2s", s.positionNow(12000) == 146000);
        ok("posició mai supera durada", s.positionNow(10000 + 999999) == 256000);
        ok("repeat/shuffle/like", s.repeat.equals("toda") && s.shuffle && s.liked);
        ok("cua 2 i índex", s.queue.size() == 2 && s.index == 1);
        PlayerState pausa = PlayerState.fromJson(
            "{\"durationMs\":100000,\"positionMs\":50000,\"playing\":false}", 0);
        ok("en pausa la posició no avança", pausa.positionNow(60000) == 50000);
        PlayerState dolent = PlayerState.fromJson(
            "{\"durationMs\":-5,\"positionMs\":-100,\"repeat\":\"xxx\"}", 0);
        ok("valors impossibles sanejat", dolent.durationMs == 0
            && dolent.positionMs == 0 && dolent.repeat.equals("no"));
        PlayerState sobre = PlayerState.fromJson(
            "{\"durationMs\":60000,\"positionMs\":90000,\"playing\":true}", 0);
        ok("posició > durada retallada", sobre.positionMs == 60000);
        ok("monotònica: no salta enrere sonant",
            PlayerState.monotonic(50000, 49000, true, false) == 50000);
        ok("seek explícit sí pot anar enrere",
            PlayerState.monotonic(50000, 10000, true, true) == 10000);
        ok("canvi de cançó reseteja",
            PlayerState.monotonic(250000, 0, false, false) == 0);
        ok("clamp negatiu", PlayerState.clampPosition(-1, 100) == 0);
        PlayerState buit = PlayerState.fromJson("no json", 0);
        ok("json dolent no peta", buit.title.equals("SoundDS") && buit.queue.isEmpty());
        System.out.println(fallos == 0 ? "TOT OK" : fallos + " FALLOS");
        System.exit(fallos == 0 ? 0 : 1);
    }
}
