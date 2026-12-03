/* Puente Node: resuelve el audio de YouTube SIN yt-dlp (motor de respaldo).
 *
 * Lo llama `motor/fuentes.py` como un proceso más:
 *     node puente-youtubei.mjs <url-o-id-de-youtube> [ms-tope]
 *
 * Sale por stdout UNA línea de JSON:
 *     {"ok":true,"url":"https://…","mime":"audio/mp4","formato":"m4a",
 *      "duracion":242,"titulo":"…","artista":"…","calidad":128000}
 *     {"ok":false,"error":"…"}                 (para que la cadena siga)
 *
 * Reglas: fallar RÁPIDO (tope por dentro), no dejar procesos colgados y no
 * imprimir nada más que ese JSON (los avisos de la librería van a stderr).
 */
'use strict';

const TOPE_DURO = parseInt(process.argv[3] || '20000', 10);   // 20 s por defecto

/* Ni avisos ni rastros en stdout: lo que se ve por ahí lo llama el resolvedor. */
const calla = () => {
  const original = process.stdout.write.bind(process.stdout);
  process.stdout.write = (...args) => {
    const s = String(args[0] || '');
    if (s.startsWith('{') || s.startsWith('[')) return original(...args);
    return true;
  };
};

function salir(datos) {
  process.stdout.write(JSON.stringify(datos) + '\n');
  process.exit(0);
}

/* El id de vídeo dentro de cualquier forma de enlace de YouTube. */
function idDeYouTube(texto) {
  const t = (texto || '').trim();
  if (/^[A-Za-z0-9_-]{11}$/.test(t)) return t;
  const m = t.match(/(?:youtube\.com\/(?:watch\?v=|shorts\/|embed\/|v\/)|youtu\.be\/)([A-Za-z0-9_-]{11})/);
  return m ? m[1] : '';
}

async function principal() {
  const id = idDeYouTube(process.argv[2] || '');
  if (!id) return salir({ ok: false, error: 'no es un enlace de YouTube válido' });

  /* Ruta relativa a la librería VENDIDA (motor/youtubei/node_modules). Se
     importa el punto de entrada de Node (no el genérico) y sus dependencias se
     resuelven solas desde ahí. Así no hace falta NODE_PATH ni npm en el
     servidor. */
  const ruta = new URL('./youtubei/node_modules/youtubei.js/dist/src/platform/node.js',
                       import.meta.url);
  const { Innertube } = await import(ruta.href);
  /* `generate_session_locales` y `lang` evitan que se invente sesiones raras. */
  const yt = await Innertube.create({ lang: 'es', location: 'ES', generate_session_locales: true });

  const tope = setTimeout(() => salir({ ok: false, error: 'tiempo agotado' }), TOPE_DURO);

  let info;
  try {
    info = await yt.getBasicInfo(id);
  } catch (e) {
    clearTimeout(tope);
    return salir({ ok: false, error: 'no se pudo leer el vídeo: ' + String(e && e.message || e).slice(0, 120) });
  }

  const estado = (info.playability_status || {}).status;
  if (estado && estado !== 'OK') {
    clearTimeout(tope);
    return salir({ ok: false, error: 'vídeo no disponible: ' + estado });
  }

  /* El formato de audio: primero m4a (lo oye cualquier navegador, lección ya
     aprendida en SkateDS), luego lo que haya. Sin fichero descargado: solo la
     dirección, que es lo que consume el reproductor. */
  let formato = null;
  for (const quiero of [{ type: 'audio', format: 'm4a' }, { type: 'audio', format: 'any' }]) {
    try {
      formato = info.chooseFormat(quiero) || null;
    } catch (e) { formato = null; }
    if (formato && formato.url) break;
  }

  clearTimeout(tope);
  if (!formato || !formato.url) {
    return salir({ ok: false, error: 'el vídeo no trae audio reproducible' });
  }

  const tipo = (formato.mime_type || 'audio/mp4').split(';')[0];
  salir({
    ok: true,
    url: formato.url,
    mime: tipo,
    formato: (tipo.includes('mp4') ? 'm4a' : (tipo.includes('webm') ? 'webm' : 'audio')),
    duracion: Number((info.basic_info || {}).duration_seconds || 0),
    titulo: (info.basic_info || {}).title || '',
    artista: (info.basic_info || {}).author || '',
    calidad: Number(formato.bitrate || 0)
  });
}

calla();
principal().catch(e => salir({ ok: false, error: 'error interno: ' + String(e && e.message || e).slice(0, 120) }));