/* SoundDS — descargas OFFLINE y memoria automática de canciones.
 *
 * Las descargas manuales siguen siendo voluntarias y separadas. Además,
 * la «Memòria de cançons automàtica» (activada por defecto, desactivable
 * expresamente en Configuración) guarda en un almacén SEPARADO las
 * canciones ya escuchadas, con techo de 500 MB y borrado LRU de las más
 * viejas, para que al repetirlas suenen casi al instante. La evicción
 * automática nunca toca las descargas manuales.
 *
 * DÓNDE se guarda: en IndexedDB, en un almacén propio de SoundDS
 * («soundds-descargas»). No se usa la caché del service worker a propósito:
 * el sistema borra esa caché cuando le conviene y las canciones
 * desaparecerían. IndexedDB con `navigator.storage.persist()` pedido al
 * usuario es lo más firme que una PWA puede ofrecer hoy.
 *
 * LÍMITE HONESTO (comprobado en documentación, no prometido): en iPhone,
 * Safari puede liberar el almacenamiento de las webs si al dispositivo le
 * falta espacio, y si la app no se abre en un tiempo. SoundDS avisa del
 * espacio que ocupa y permite borrar cada descarga; si el sistema limpia, la
 * canción se vuelve a descargar con un toque porque la ficha de la biblioteca
 * sigue intacta. Para garantizar almacenamiento inquebrantable haría falta
 * una app nativa: queda anotado como pendiente del encargo.
 */

/* --- límites, para que el móvil no se llene sin avisar --- */
export const MAX_CANCIONES = 300;      /* unas 2 GB de música: razonable */
export const MAX_MB_CANCION = 30;      /* si pesa más, aquí no (vídeos largos) */
export const MAX_MB_TOTAL = 3000;      /* techo total en el dispositivo */
export const MAX_MB_MEMORIA = 500;     /* memoria automática (Albert) */
export const CLAVE_AJUSTE_MEMORIA = 'soundds.memoriaCanciones';

/* Avisos de espacio del MÓVIL (navegador). `navigator.storage.estimate()` nos
   dice cuánto nos deja el navegador: con eso se avisa ANTES de quedarse sin
   sitio, que es cuando Safari empieza a borrar cosas (Albert, 08/12/2026). */
export const MB_AVISO = 1024;      /* por debajo de 1 GB, avisar */
export const MB_MINIMO = 300;      /* por debajo de 300 MB, no dejar bajar */

const BD_NOMBRE = 'soundds-descargas';
const BD_VERSION = 2;
const ALMACEN = 'canciones';
const ALMACEN_MEMORIA = 'memoria';

let _bd = null;

function abrirBD() {
  if (_bd) return Promise.resolve(_bd);
  return new Promise((ok, no) => {
    if (!('indexedDB' in window)) { no(new Error('sin IndexedDB')); return; }
    const peticion = indexedDB.open(BD_NOMBRE, BD_VERSION);
    peticion.onupgradeneeded = () => {
      const bd = peticion.result;
      if (!bd.objectStoreNames.contains(ALMACEN)) {
        bd.createObjectStore(ALMACEN, { keyPath: 'id' });
      }
      if (!bd.objectStoreNames.contains(ALMACEN_MEMORIA)) {
        bd.createObjectStore(ALMACEN_MEMORIA, { keyPath: 'id' });
      }
    };
    peticion.onsuccess = () => { _bd = peticion.result; ok(_bd); };
    peticion.onerror = () => no(peticion.error || new Error('no se pudo abrir'));
  });
}

function _tx(modo, almacen) {
  return abrirBD().then(bd => bd.transaction(almacen || ALMACEN, modo)
    .objectStore(almacen || ALMACEN));
}

/* ---- guardar / consultar / borrar ---- */

/* La CLAVE con la que se guarda una canción en el dispositivo.
 *
 * Las canciones de casa (y las guardadas en la biblioteca) tienen id de
 * base («m_…»). Los resultados de internet NO: solo fuente e id externo.
 * Sin clave, `put()` guardaba la descarga con clave `undefined` y después
 * no se encontraba; con esto, una canción de internet se baja y se vuelve a
 * encontrar con la misma clave con la que el reproductor la identifica.
 */
export function claveDescarga(ficha) {
  if (!ficha) return '';
  if (ficha.id) return String(ficha.id);
  if (ficha.fuente && ficha.id_externo) {
    return ficha.fuente + ':' + ficha.id_externo;
  }
  return '';
}

export async function guardarDescarga(ficha, blob) {
  const tx = await _tx('readwrite');
  return new Promise((ok, no) => {
    const p = tx.put({
      id: claveDescarga(ficha), titulo: ficha.titulo, artista: ficha.artista,
      album: ficha.album, portada: ficha.portada || '',
      fuente: ficha.fuente || 'local',
      id_externo: ficha.id_externo || '', referencia: ficha.referencia || '',
      duracion: ficha.duracion || 0, tipo: blob.type || 'audio/mp4',
      bytes: blob.size, cuando: Date.now(), audio: blob
    });
    p.onsuccess = ok;
    p.onerror = () => no(p.error);
  });
}

/* MP4 fragmentado (ftypdash/iso5/iso6, el de YouTube itag 140): guardado
   como blob, Safari lo «reproduce» en silencio con el tiempo corriendo y
   una duración inventada que crece (7:11 → 8:04 en «Viva la Vida»,
   29/12/2026). La 5.0.18 dejó de GUARDARLO, pero las copias viejas ya
   guardadas seguían sirviéndose: hay que validar también al LEER y
   borrar la copia mala para resolver de red, que sí suena por rangos. */
export async function esAudioFragmentado(blob) {
  try {
    if (!blob || !blob.slice) return false;
    /* 31/12/2026 («Cadillac solitario» corría muda 0:22/3:35): mirar solo
       la marca mayor (ftypdash/iso5/iso6) se dejaba fuera fragmentados
       con marca mayor mp42/isom y dash/iso5/iso6 entre las COMPATIBLES,
       y los que declaran moof/mfra como cajas. Se lee la cabecera ftyp
       entera y se recorren las cajas de primer nivel de los primeros
       64 KB: moof/mfra = fragmentado, lo diga la marca o no. */
    const cab = new Uint8Array(await blob.slice(0, 65536).arrayBuffer());
    if (cab.length < 12) return false;
    const txt = (a, b) => String.fromCharCode(...cab.slice(a, b));
    if (txt(4, 8) !== 'ftyp') return false;
    const tamFtyp = Math.min(cab.length,
      ((cab[0] << 24) | (cab[1] << 16) | (cab[2] << 8) | cab[3]) >>> 0);
    for (let i = 8; i + 4 <= tamFtyp; i += 4) {
      const marca = txt(i, i + 4);
      if (marca === 'dash' || marca === 'iso5' || marca === 'iso6'
          || marca === 'msdh' || marca === 'msix') return true;
    }
    let pos = 0;
    while (pos + 8 <= cab.length) {
      let tam = ((cab[pos] << 24) | (cab[pos + 1] << 16)
        | (cab[pos + 2] << 8) | cab[pos + 3]) >>> 0;
      const tipo = txt(pos + 4, pos + 8);
      if (tipo === 'moof' || tipo === 'mfra') return true;
      if (tam === 1 && pos + 16 <= cab.length) {
        tam = Number(new DataView(cab.buffer, cab.byteOffset + pos + 8, 8)
          .getBigUint64(0));
      } else if (tam === 0) break;      /* caja hasta el final: no se sigue */
      if (!(tam >= 8)) break;
      if (tipo === 'mdat' && pos > 0) break;  /* datos: moof iría antes */
      pos += tam;
    }
    return false;
  } catch (e) { return false; }
}

export async function leerDescarga(id) {
  const tx = await _tx('readonly');
  const d = await new Promise((ok) => {
    const p = tx.get(id);
    p.onsuccess = () => ok(p.result || null);
    p.onerror = () => ok(null);
  });
  if (d && d.audio && await esAudioFragmentado(d.audio)) {
    await borrarDescarga(id);
    return null;   /* a resolver de red: nunca servirla muda */
  }
  return d;
}

export async function listarDescargas() {
  const tx = await _tx('readonly');
  return new Promise((ok) => {
    const p = tx.getAll();
    p.onsuccess = () => ok((p.result || []).sort((a, b) => b.cuando - a.cuando));
    p.onerror = () => ok([]);
  });
}

export async function borrarDescarga(id) {
  const tx = await _tx('readwrite');
  return new Promise((ok) => {
    const p = tx.delete(id);
    p.onsuccess = ok;
    p.onerror = ok;
  });
}

export async function espacioUsado() {
  try {
    const descargas = await listarDescargas();
    return descargas.reduce((t, d) => t + (d.bytes || 0), 0);
  } catch (e) {
    return 0;
  }
}

/* ---- memoria automática: separada, 500 MB, LRU ---- */

/* Activada por defecto para todo el mundo; solo se apaga expresamente. */
export function memoriaActivada() {
  try {
    return !(typeof localStorage !== 'undefined'
      && localStorage.getItem(CLAVE_AJUSTE_MEMORIA) === '0');
  } catch (e) { return true; }
}

export function ponerMemoriaActivada(si) {
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(CLAVE_AJUSTE_MEMORIA, si ? '1' : '0');
    }
  } catch (e) { /* vale para esta sesión si el navegador no deja */ }
  return !!si;
}

/* Clave canónica: ISRC si la ficha lo trae (la misma canción encontrada
   mañana por otra fuente hace hit); si no, la clave de siempre. */
export function claveMemoria(ficha) {
  if (!ficha) return '';
  const isrc = String(ficha.isrc || ficha.ISRC || '').trim().toUpperCase();
  if (isrc) return 'isrc:' + isrc;
  return claveDescarga(ficha);
}

function _clavesMemoria(ficha) {
  const claves = [];
  const principal = claveMemoria(ficha);
  const normal = claveDescarga(ficha);
  if (principal) claves.push(principal);
  if (normal && normal !== principal) claves.push(normal);
  return claves;
}

/* Plan LRU puro (probable con node): qué entradas viejas salen para que
   quepa la nueva sin pasar el límite. La nueva nunca se evicta a sí misma. */
export function planEviccionMemoria(lista, bytesNuevo, limiteBytes, claveNueva) {
  const limite = limiteBytes || MAX_MB_MEMORIA * 1048576;
  if (!bytesNuevo || bytesNuevo > limite) return null;
  const otras = (lista || []).filter(d => d && d.id !== claveNueva)
    .slice().sort((a, b) => (a.ultimoUso || a.cuando || 0)
      - (b.ultimoUso || b.cuando || 0));
  let total = otras.reduce((t, d) => t + (d.bytes || 0), 0) + bytesNuevo;
  const fuera = [];
  for (const d of otras) {
    if (total <= limite) break;
    fuera.push(d.id);
    total -= (d.bytes || 0);
  }
  return total <= limite ? fuera : null;
}

async function _leerMemoriaClave(clave) {
  const tx = await _tx('readonly', ALMACEN_MEMORIA);
  return new Promise((ok) => {
    const p = tx.get(clave);
    p.onsuccess = () => ok(p.result || null);
    p.onerror = () => ok(null);
  });
}

export async function listarMemoria() {
  try {
    const tx = await _tx('readonly', ALMACEN_MEMORIA);
    return await new Promise((ok) => {
      const p = tx.getAll();
      p.onsuccess = () => ok((p.result || [])
        .sort((a, b) => (b.ultimoUso || b.cuando || 0)
          - (a.ultimoUso || a.cuando || 0)));
      p.onerror = () => ok([]);
    });
  } catch (e) { return []; }
}

export async function espacioMemoria() {
  const lista = await listarMemoria();
  return lista.reduce((t, d) => t + (d.bytes || 0), 0);
}

async function _borrarMemoriaClave(clave) {
  const tx = await _tx('readwrite', ALMACEN_MEMORIA);
  return new Promise((ok) => {
    const p = tx.delete(clave);
    p.onsuccess = ok;
    p.onerror = ok;
  });
}

export async function borrarMemoria(ficha) {
  let n = 0;
  for (const clave of _clavesMemoria(ficha)) {
    await _borrarMemoriaClave(clave); n++;
  }
  return n;
}

export async function borrarMemoriaAutomatica() {
  const lista = await listarMemoria();
  for (const d of lista) await _borrarMemoriaClave(d.id);
  return lista.length;
}

async function _ponerMemoria(registro) {
  const tx = await _tx('readwrite', ALMACEN_MEMORIA);
  return new Promise((ok, no) => {
    const p = tx.put(registro);
    p.onsuccess = ok;
    p.onerror = () => no(p.error || new Error('memoria'));
  });
}

/* Lee sin bloquear la reproducción: si hay hit, el toque LRU va detrás. */
export async function leerMemoria(ficha) {
  if (!memoriaActivada()) return null;
  try {
    for (const clave of _clavesMemoria(ficha)) {
      const d = await _leerMemoriaClave(clave);
      /* Copia corrupta/incompleta (bytes que no cuadran o tipo no audio):
         fuera y a resolver de red; nunca servirla muda (29/12/2026). */
      if (d && d.audio && ((d.bytes && d.audio.size !== d.bytes)
          || (d.tipo && !String(d.tipo).startsWith('audio/'))
          || await esAudioFragmentado(d.audio))) {
        await _borrarMemoriaClave(clave);
        continue;
      }
      if (d && d.audio) {
        d.ultimoUso = Date.now();
        _ponerMemoria(d).catch(() => {});
        return d;
      }
    }
  } catch (e) { /* sin memoria: camino actual exacto */ }
  return null;
}

/* Guarda la canción ENTERA ya escuchada. Nunca compite con el arranque:
   quien llama lo programa en segundo plano tras sonar. Si la cuota iOS
   aprieta, evicta la mitad vieja y reintenta una sola vez; si aun así no
   cabe, se rinde en silencio y la música sigue como siempre. */
export async function guardarMemoria(ficha, blob, limiteBytes) {
  if (!memoriaActivada() || !ficha || !blob || !blob.size) return false;
  if (blob.type && !String(blob.type).startsWith('audio/')) return false;
  const clave = claveMemoria(ficha);
  if (!clave || blob.size > MAX_MB_CANCION * 1048576) return false;
  if (await esAudioFragmentado(blob)) return false;  /* muda en blob: no */
  const limite = limiteBytes || MAX_MB_MEMORIA * 1048576;
  const registro = {
    id: clave, titulo: ficha.titulo, artista: ficha.artista,
    album: ficha.album, portada: ficha.portada || '',
    fuente: ficha.fuente || 'local', id_externo: ficha.id_externo || '',
    referencia: ficha.referencia || '', isrc: ficha.isrc || '',
    duracion: ficha.duracion || 0, tipo: blob.type || 'audio/mp4',
    bytes: blob.size, cuando: Date.now(), ultimoUso: Date.now(),
    automatica: true, audio: blob
  };
  try {
    const lista = await listarMemoria();
    const fuera = planEviccionMemoria(lista, blob.size, limite, clave);
    if (!fuera) return false;
    for (const id of fuera) await _borrarMemoriaClave(id);
    await _ponerMemoria(registro);
    return true;
  } catch (e) {
    try {
      const lista = await listarMemoria();
      const viejas = lista.slice().sort((a, b) =>
        (a.ultimoUso || a.cuando || 0) - (b.ultimoUso || b.cuando || 0));
      for (const d of viejas.slice(0, Math.ceil(viejas.length / 2))) {
        if (d.id !== clave) await _borrarMemoriaClave(d.id);
      }
      await _ponerMemoria(registro);
      return true;
    } catch (e2) { return false; }
  }
}

/* ---- pedir al sistema que no borre nuestro almacenamiento ---- */
export async function pedirPersistencia() {
  try {
    if (navigator.storage && navigator.storage.persist) {
      return await navigator.storage.persist();
    }
  } catch (e) { /* no pasa nada: se avisa en la interfaz */ }
  return false;
}

/* ---- descargar el audio de una canción al dispositivo ----
 * Avanza de verdad: se lee la respuesta con un lector y se informa del
 * porcentaje. Si la canción ya está descargada, no se repite. */
export async function descargar(ficha, alProgreso, senal) {
  const clave = claveDescarga(ficha);
  if (!clave) throw new Error('esta canción no tiene clave');
  const existente = await leerDescarga(clave);
  if (existente) return { yaEstaba: true, bytes: existente.bytes };
  await pedirPersistencia();

  // La dirección del audio: si es de casa, la de siempre; si es remota, se
  // resuelve en el servidor (que sabe de dónde sale ahora mismo).
  const r = await fetch('/api/resolver', {
    method: 'POST', credentials: 'same-origin', signal: senal || undefined,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ficha: {
      id: ficha.id, fuente: ficha.fuente, archivo: ficha.archivo,
      referencia: ficha.referencia, previa: ficha.previa,
      id_externo: ficha.id_externo,
      titulo: ficha.titulo, artista: ficha.artista,
      duracion: ficha.duracion } })
  }).then(x => x.json()).catch(() => ({ ok: false, error: 'sin red' }));
  if (!r || !r.ok) throw new Error((r && r.error) || 'no se pudo resolver');

  const url = r.tipo === 'remoto'
    ? '/api/audio-remoto?url=' + encodeURIComponent(r.url) : r.url;
  const respuesta = await fetch(url, { credentials: 'same-origin', signal: senal || undefined });
  if (!respuesta.ok) throw new Error('la fuente no ha dejado descargar');

  const total = Number(respuesta.headers.get('Content-Length') || 0);
  const lector = respuesta.body ? respuesta.body.getReader() : null;
  let recibido = 0;
  const trozos = [];
  for (;;) {
    const { done, value } = lector
      ? await lector.read()
      : { done: true, value: undefined };
    if (done) break;
    trozos.push(value);
    recibido += value.length;
    if (alProgreso) alProgreso(total ? recibido / total : 0, recibido);
  }
  if (!trozos.length) throw new Error('no llegó audio');
  const blob = new Blob(trozos, { type: r.mime || 'audio/mp4' });
  if (await esAudioFragmentado(blob)) {
    throw new Error('esta copia no se puede guardar en el aparato');
  }
  await guardarDescarga(ficha, blob);
  return { bytes: blob.size };
}

/* ---- reproducir sin conexión desde el almacén local ---- */
export async function urlOffline(id) {
  const d = await leerDescarga(id);
  if (!d) return null;
  return URL.createObjectURL(d.audio);
}

export function textoBytes(n) {
  if (!n && n !== 0) return '';
  const u = ['B', 'KB', 'MB', 'GB'];
  let i = 0, v = n;
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i += 1; }
  return (i === 0 ? v : v.toFixed(1)) + ' ' + u[i];
}

/* ---- comprobación de límites (pura: se puede probar con node) ---- */

/** ¿Se puede descargar esta canción?
 *  `descargas`: lo que ya hay (listarDescargas).
 *  Devuelve {ok, motivo, cuantas, megas} con el motivo traducible. */
export function limiteDeDescarga(descargas, ficha) {
  const lista = descargas || [];
  const cuantas = lista.length;
  const megas = lista.reduce((t, d) => t + (d.bytes || 0), 0) / 1048576;
  const clave = claveDescarga(ficha);
  if (clave && lista.some((d) => d.id === clave)) {
    return { ok: false, motivo: 'descargas.yaEstaba', cuantas, megas };
  }
  if (cuantas >= MAX_CANCIONES) {
    return { ok: false, motivo: 'descargas.llenoCanciones', cuantas, megas };
  }
  if (megas >= MAX_MB_TOTAL) {
    return { ok: false, motivo: 'descargas.llenoEspacio', cuantas, megas };
  }
  const peso = (ficha && ficha.duracion ? Number(ficha.duracion) : 0);
  /* Pesada de más: 30 MB son ~30 min a 128 kbps. Sin conocer el bitrate real
     se estima por la duración; si no hay duración, se deja pasar. */
  if (peso > 0) {
    const mbEstimados = peso * 128 / 8 / 1024;      /* kbps → MB */
    if (mbEstimados > MAX_MB_CANCION) {
      return { ok: false, motivo: 'descargas.muyGrande', cuantas, megas };
    }
  }
  return { ok: true, motivo: '', cuantas, megas };
}

/** Sobre el límite de descargas: cuántas quedan. */
export function cuantoQueda(descargas) {
  const lista = descargas || [];
  const megas = lista.reduce((t, d) => t + (d.bytes || 0), 0) / 1048576;
  return {
    canciones: Math.max(0, MAX_CANCIONES - lista.length),
    megas: Math.max(0, Math.round((MAX_MB_TOTAL - megas) * 10) / 10),
  };
}


/** Espacio que el navegador nos deja: {uso, cuota, libre} en bytes.
 *  Si el navegador no sabe, devuelve ceros (y no se avisa). */
export async function espacioDelMovil() {
  try {
    if (navigator.storage && navigator.storage.estimate) {
      const e = await navigator.storage.estimate();
      const uso = Number(e.usage) || 0;
      const cuota = Number(e.quota) || 0;
      return { uso: uso, cuota: cuota, libre: Math.max(0, cuota - uso) };
    }
  } catch (err) { /* sin dato: no se avisa */ }
  return { uso: 0, cuota: 0, libre: 0 };
}

/** ¿Hay que avisar del espacio del móvil? (pura: se prueba con node).
 *  Devuelve {nivel, motivo} con nivel 'ok' | 'poco' | 'lleno'. */
export function avisoEspacio(libreBytes) {
  const mb = (libreBytes || 0) / 1048576;
  if (mb <= 0) return { nivel: 'ok', motivo: '' };   /* no sabemos: no molestar */
  if (mb < MB_MINIMO) return { nivel: 'lleno', motivo: 'descargas.movilLleno' };
  if (mb < MB_AVISO) return { nivel: 'poco', motivo: 'descargas.movilPoco' };
  return { nivel: 'ok', motivo: '' };
}


/* SIN EXPORTAR (24/12/2026, Albert): la copia temporal vive DENTRO de
   SoundDS, en este dispositivo, para escuchar sin cobertura. No se saca
   como fichero ni se comparte: eso oscurecería la zona gris. Se borra
   canción a canción o todo de golpe, cuando la persona quiera. */
export async function borrarTodas() {
  const lista = await listarDescargas();
  for (const d of lista) await borrarDescarga(d.id);
  return lista.length;
}
