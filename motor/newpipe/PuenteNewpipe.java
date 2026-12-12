/* Puente Java: resuelve el audio de YouTube y SoundCloud con NewPipe
 * Extractor, SIN yt-dlp.
 *
 * Lo arranca motor/puente-newpipe.py cuando hace falta:
 *     java -cp «lib/*» PuenteNewpipe <puerto>
 * y responde por HTTP en 127.0.0.1:<puerto>:
 *     GET /resolver?url=<url>   → {"ok":true,"url":"…","mime":"…",
 *                                  "formato":"m4a|mp3|webm","duracion":n}
 *                               → {"ok":false,"error":"…"}   (y la cadena sigue)
 *     GET /salud                → {"ok":true}
 *
 * Solo usa la biblioteca estándar de Java para el HTTP y para bajar: nada de
 * OkHttp ni de Android. Se para solo a los 10 minutos sin uso. */
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetSocketAddress;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import org.schabi.newpipe.extractor.NewPipe;
import org.schabi.newpipe.extractor.downloader.Downloader;
import org.schabi.newpipe.extractor.downloader.Request;
import org.schabi.newpipe.extractor.downloader.Response;
import org.schabi.newpipe.extractor.exceptions.ReCaptchaException;
import org.schabi.newpipe.extractor.linkhandler.LinkHandler;
import org.schabi.newpipe.extractor.linkhandler.LinkHandlerFactory;
import org.schabi.newpipe.extractor.stream.AudioStream;
import org.schabi.newpipe.extractor.stream.StreamInfo;
import org.schabi.newpipe.extractor.services.youtube.linkHandler.YoutubeStreamLinkHandlerFactory;
import org.schabi.newpipe.extractor.services.soundcloud.linkHandler.SoundcloudStreamLinkHandlerFactory;

public class PuenteNewpipe {

    /* ---- el descargador: java.net pelado, sin dependencias ---- */
    static class Descargador extends Downloader {
        Descargador() {
            super();
        }

        @Override
        public Response execute(Request request) throws IOException, ReCaptchaException {
            String url = request.url();
            HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
            con.setInstanceFollowRedirects(true);
            con.setConnectTimeout(15000);
            con.setReadTimeout(25000);
            con.setRequestMethod("GET".equals(request.httpMethod()) ? "GET" : request.httpMethod());
            /* La identidad con la que se habla con YouTube. Acepta una por
               variable de entorno: muchas veces YouTube contesta con una
               página de protección según quién pregunta. Se prueba de móvil
               (Android), que es lo que a yt-dlp le funciona. */
            String ua = System.getenv("NEWPIPE_UA");
            if (ua == null || ua.isEmpty()) {
                ua = "com.google.android.youtube/20.10.38 (Linux; U; Android 14)";
            }
            con.setRequestProperty("User-Agent", ua);
            con.setRequestProperty("Accept-Language", "es-ES,es;q=0.9");
            for (var e : request.headers().entrySet()) {
                for (var v : e.getValue()) con.setRequestProperty(e.getKey(), v);
            }
            int estado = con.getResponseCode();
            String cuerpo;
            try (InputStream in = estado >= 400 ? con.getErrorStream() : con.getInputStream()) {
                cuerpo = in == null ? "" : new String(in.readAllBytes(), StandardCharsets.UTF_8);
            }
            var cabeceras = new java.util.HashMap<String, List<String>>();
            for (var e : con.getHeaderFields().entrySet()) {
                if (e.getKey() != null) cabeceras.put(e.getKey(), e.getValue());
            }
            /* El constructor de Response pide (estado, mensaje, cabeceras,
               cuerpo, url): el orden se comprueba con javap si algún día
               cambia la librería. */
            return new Response(estado,
                    con.getResponseMessage() == null ? "" : con.getResponseMessage(),
                    cabeceras, cuerpo, url);
        }


    }

    /* ---- resolver: la mejor pista de audio, entera ---- */
    static String resolver(String urlTexto) throws Exception {
        if (urlTexto == null || urlTexto.isBlank()) return "null";
        if (!(urlTexto.contains("youtube.com") || urlTexto.contains("youtu.be")
                || urlTexto.contains("soundcloud.com"))) {
            return "{\"ok\":false,\"error\":\"plataforma no soportada\"}";
        }
        StreamInfo info = StreamInfo.getInfo(urlTexto.trim().replace(" ", "%20"));
        String titulo = info.getName();
        String artista = info.getUploaderName();
        long dur = info.getDuration();
        AudioStream mejor = null;
        for (AudioStream a : info.getAudioStreams()) {
            /* HLS (m3u8) NO lo oye el <audio> de Chrome/Safari: apartado. */
            String contenido = a.getContent() == null ? "" : a.getContent();
            if (contenido.contains(".m3u8") || a.getFormat() == null
                    || "HLS".equalsIgnoreCase(a.getFormat().name())) {
                continue;
            }
            /* entera y sin bitrate inventado; m4a primero si hay */
            if (mejor == null) { mejor = a; continue; }
            boolean esteM4a = "m4a".equalsIgnoreCase(a.getFormat() != null ? a.getFormat().name() : "");
            boolean mejorM4a = "m4a".equalsIgnoreCase(mejor.getFormat() != null ? mejor.getFormat().name() : "");
            if (esteM4a && !mejorM4a) { mejor = a; continue; }
            if (esteM4a == mejorM4a && a.getBitrate() > mejor.getBitrate()) mejor = a;
        }
        if (mejor == null || mejor.getContent() == null || mejor.getContent().isEmpty()) {
            return "{\"ok\":false,\"error\":\"sin pista de audio\"}";
        }
        String mime = mejor.getFormat() != null && mejor.getFormat().getMimeType() != null
                ? mejor.getFormat().getMimeType() : "audio/mp4";
        StringBuilder sb = new StringBuilder();
        sb.append("{\"ok\":true,\"url\":\"").append(esc(mejor.getContent())).append("\"");
        sb.append(",\"mime\":\"").append(esc(mime)).append("\"");
        sb.append(",\"formato\":\"").append(esc(mejor.getFormat() != null ? mejor.getFormat().name() : "audio")).append("\"");
        sb.append(",\"duracion\":").append(dur);
        sb.append(",\"titulo\":\"").append(esc(titulo)).append("\"");
        sb.append(",\"artista\":\"").append(esc(artista)).append("\"}");
        return sb.toString();
    }

    static String esc(String s) {
        if (s == null) return "";
        return s.replace("\\", "\\\\").replace("\"", "\\\"")
                .replace("\n", " ").replace("\r", " ");
    }

    public static void main(String[] args) throws Exception {
        int puerto = args.length > 0 ? Integer.parseInt(args[0]) : 0;
        if (NewPipe.getDownloader() == null) {
            NewPipe.init(new Descargador());
        }

        HttpServer servidor = HttpServer.create(new InetSocketAddress("127.0.0.1", puerto), 32);
        var sinUso = new long[]{System.currentTimeMillis()};
        servidor.createContext("/salud", cambio -> {
            responder(cambio, 200, "{\"ok\":true}");
        });
        servidor.createContext("/resolver", cambio -> {
            sinUso[0] = System.currentTimeMillis();
            String consulta = cambio.getRequestURI().getQuery();
            String url = "";
            if (consulta != null) {
                for (var par : consulta.split("&")) {
                    var kv = par.split("=", 2);
                    if (kv.length == 2 && kv[0].equals("url")) {
                        url = java.net.URLDecoder.decode(kv[1], StandardCharsets.UTF_8);
                    }
                }
            }
            try {
                responder(cambio, 200, resolver(url));
            } catch (Throwable t) {
                responder(cambio, 200, "{\"ok\":false,\"error\":\"" + esc(String.valueOf(t).substring(0, Math.min(140, String.valueOf(t).length()))) + "\"}");
            }
        });
        ScheduledExecutorService reloj = Executors.newSingleThreadScheduledExecutor();
        reloj.scheduleAtFixedRate(() -> {
            if (System.currentTimeMillis() - sinUso[0] > 600000) {
                System.exit(0);                 // 10 minutos sin uso: a dormir
            }
        }, 60, 60, TimeUnit.SECONDS);
        servidor.setExecutor(Executors.newFixedThreadPool(2));
        servidor.start();
        System.out.println("{\"listo\":true,\"puerto\":" + servidor.getAddress().getPort() + "}");
    }

    static void responder(HttpExchange cambio, int estado, String cuerpo) throws IOException {
        byte[] b = cuerpo.getBytes(StandardCharsets.UTF_8);
        cambio.getResponseHeaders().set("Content-Type", "application/json; charset=utf-8");
        cambio.sendResponseHeaders(estado, b.length);
        try (OutputStream os = cambio.getResponseBody()) { os.write(b); }
    }
}