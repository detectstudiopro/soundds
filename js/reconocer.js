/* SoundDS — RECONOCER UNA CANCIÓN (mejora 2, tipo Shazam).
 *
 * Escucha por el micrófono y dice qué canción de TU biblioteca es.
 *
 * A 0 € y sin clave no se puede consultar un catálogo mundial: hace falta un
 * servicio de pago. Lo que SÍ se puede hacer, y se hace aquí, es reconocer
 * entre lo que ya está en casa. Para eso hace falta tres cosas:
 *
 *   1. una HUELLA de cada canción. Se saca del propio audio: se trocea en
 *      ventanas, se buscan los picos del espectro y se apuntan las parejas de
 *      picos con el tiempo que las separa. Es la idea clásica de Shazam
 *      (pares de «landmarks»), hecha a mano.
 *   2. La huella se calcula UNA vez por canción, cuando se escucha, y se
 *      guarda en IndexedDB: así no se vuelve a decodificar.
 *   3. Comparar la huella del micrófono con las guardadas: gana la que
 *      comparte más parejas.
 *
 * Nada sale de este aparato: ni el audio del micro ni las huellas. */
(function () {
  'use strict';

  var BD_NOMBRE = 'soundds-huellas';
  var BD_TIENDA = 'huellas';
  var VENTANA = 1024;          /* muestras por ventana espectral */
  var SALTO = 512;             /* avance entre ventanas */
  var PICOS = 5;               /* picos por ventana */
  var MAX_HUELLAS = 400000;    /* techo por canción: no desbordar */

  var api1 = {};              /* lo que se exporta; se rellena al final */

  /* ---------- FFT (raíz 2, sin librerías) ---------- */
  function fft(re, im) {
    var n = re.length;
    if (n <= 1) return;
    // inversión de bits
    for (var i = 1, j = 0; i < n; i++) {
      var bit = n >> 1;
      for (; j & bit; bit >>= 1) j ^= bit;
      j ^= bit;
      if (i < j) {
        var t = re[i]; re[i] = re[j]; re[j] = t;
        var t2 = im[i]; im[i] = im[j]; im[j] = t2;
      }
    }
    for (var len = 2; len <= n; len <<= 1) {
      var ang = -2 * Math.PI / len;
      var wr = Math.cos(ang), wi = Math.sin(ang);
      for (var i = 0; i < n; i += len) {
        var cwr = 1, cwi = 0;
        for (var k = 0; k < len / 2; k++) {
          var ur = re[i + k], ui = im[i + k];
          var vr = re[i + k + len / 2] * cwr - im[i + k + len / 2] * cwi;
          var vi = re[i + k + len / 2] * cwi + im[i + k + len / 2] * cwr;
          re[i + k] = ur + vr; im[i + k] = ui + vi;
          re[i + k + len / 2] = ur - vr; im[i + k + len / 2] = ui - vi;
          var nwr = cwr * wr - cwi * wi;
          cwi = cwr * wi + cwi * wr; cwr = nwr;
        }
      }
    }
  }

  /* ---------- huella de un AudioBuffer completo ---------- */
  function huellaDeBuffer(buf) {
    var datos = buf.getChannelData(0);
    var tasa = buf.sampleRate;
    var huellas = [];
    var anterior = [];                     /* picos de la ventana anterior */
    for (var inicio = 0; inicio + VENTANA <= datos.length;
         inicio += SALTO) {
      var re = new Float64Array(VENTANA), im = new Float64Array(VENTANA);
      for (var i = 0; i < VENTANA; i++) {
        /* Ventana de Hann: suaviza los bordes y evita picos falsos. */
        var w = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / (VENTANA - 1));
        re[i] = datos[inicio + i] * w;
      }
      fft(re, im);
      var magnitudes = new Float64Array(VENTANA / 2);
      for (var k = 0; k < VENTANA / 2; k++) {
        magnitudes[k] = Math.sqrt(re[k] * re[k] + im[k] * im[k]);
      }
      // Picos: máximos locales que destacan sobre la media.
      var media = 0;
      for (var k = 0; k < magnitudes.length; k++) media += magnitudes[k];
      media /= magnitudes.length;
      var umbral = media * 2.2;
      var picos = [];
      for (var k = 2; k < magnitudes.length - 2; k++) {
        if (magnitudes[k] > umbral &&
            magnitudes[k] >= magnitudes[k - 1] &&
            magnitudes[k] > magnitudes[k + 1] &&
            magnitudes[k] >= magnitudes[k - 2] &&
            magnitudes[k] > magnitudes[k + 2]) {
          picos.push([k, magnitudes[k]]);
        }
      }
      picos.sort(function (a, b) { return b[1] - a[1]; });
      picos = picos.slice(0, PICOS).sort(function (a, b) { return a[0] - b[0]; });
      // Parejas con el pico anterior: (f1, f2, dt).
      var t = inicio / tasa;
      for (var a = 0; a < picos.length; a++) {
        for (var b = 0; b < anterior.length; b++) {
          var dt = Math.round((t - anterior[b][1]) * 1000);
          if (dt <= 0 || dt > 2000) continue;
          huellas.push(hash(picos[a][0], anterior[b][0], dt));
          if (huellas.length >= MAX_HUELLAS) return huellas;
        }
      }
      anterior = picos.map(function (p) { return [p[0], t]; });
    }
    return huellas;
  }

  function hash(f1, f2, dt) {
    /* Un número que depende de las tres cosas: si dos audios tienen la misma
       pareja de picos separada por el mismo tiempo, da el mismo número. */
    var h = (f1 * 73856093) ^ (f2 * 19349663) ^ (dt * 83492791);
    return (h >>> 0).toString(36);
  }

  /* ---------- comparar ---------- */
  function comparar(a, b) {
    if (!a || !a.length || !b || !b.length) return 0;
    var sb = {};
    for (var i = 0; i < b.length; i++) sb[b[i]] = 1;
    var comunes = 0;
    for (var j = 0; j < a.length; j++) if (sb[a[j]]) comunes++;
    /* Normalizado por lo más pequeño de las dos: así una canción larga no
       gana solo por tener más huellas. */
    return comunes / Math.min(a.length, b.length);
  }

  /* ---------- almacén (IndexedDB) ---------- */
  function abrir() {
    return new Promise(function (res, rej) {
      if (!indexedDB) { rej(new Error('sin indexedDB')); return; }
      var peticion = indexedDB.open(BD_NOMBRE, 1);
      peticion.onupgradeneeded = function () {
        var bd = peticion.result;
        if (!bd.objectStoreNames.contains(BD_TIENDA)) {
          bd.createObjectStore(BD_TIENDA, { keyPath: 'id' });
        }
      };
      peticion.onsuccess = function () { res(peticion.result); };
      peticion.onerror = function () { rej(peticion.error); };
    });
  }

  function guardar(id, huellas) {
    return abrir().then(function (bd) {
      return new Promise(function (res, rej) {
        var tx = bd.transaction(BD_TIENDA, 'readwrite');
        tx.objectStore(BD_TIENDA).put({ id: id, h: huellas, n: huellas.length });
        tx.oncomplete = res;
        tx.onerror = function () { rej(tx.error); };
      });
    });
  }

  function leerTodas() {
    return abrir().then(function (bd) {
      return new Promise(function (res, rej) {
        var tx = bd.transaction(BD_TIENDA, 'readonly');
        var out = [];
        tx.objectStore(BD_TIENDA).openCursor().onsuccess = function (e) {
          var c = e.target.result;
          if (c) { out.push({ id: c.value.id, h: c.value.h }); c.continue(); }
        };
        tx.oncomplete = function () { res(out); };
        tx.onerror = function () { rej(tx.error); };
      });
    });
  }

  /* ---------- del micrófono ---------- */
  function escucharMicro(segundos) {
    segundos = segundos || 8;
    /* En un iPhone con la app instalada, `navigator.mediaDevices` puede no
       existir: en ese caso no hay forma de llegar al micro y se dice claro. */
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return Promise.reject(new Error('sin mediaDevices'));
    }
    return navigator.mediaDevices.getUserMedia({ audio: true })
      .then(function (flujo) {
        var ctx = new (window.AudioContext || window.webkitAudioContext)();
        var src = ctx.createMediaStreamSource(flujo);
        var proc = ctx.createScriptProcessor
          ? ctx.createScriptProcessor(4096, 1, 1) : null;
        var trozos = [];
        if (proc) {
          proc.onaudioprocess = function (e) {
            trozos.push(new Float32Array(e.inputBuffer.getChannelData(0)));
          };
          src.connect(proc);
          proc.connect(ctx.destination);
        } else {
          /* Sin ScriptProcessor: se pide el buffer entero al navegador. */
          return flujo.getAudioTracks().forEach(function (t) { t.stop(); }),
                 Promise.reject(new Error('sin scriptprocessor'));
        }
        return new Promise(function (res, rej) {
          /* Igual que con el fichero: sin contexto en marcha, no hay audio. */
          if (ctx.state === 'suspended' && ctx.resume) ctx.resume();
          setTimeout(function () {
            flujo.getAudioTracks().forEach(function (t) { t.stop(); });
            try { src.disconnect(); proc.disconnect(); } catch (e) {}
            var largura = trozos.reduce(function (n, t) { return n + t.length; }, 0);
            var buf = ctx.createBuffer(1, largura, ctx.sampleRate);
            var datos = buf.getChannelData(0);
            var off = 0;
            trozos.forEach(function (t) { datos.set(t, off); off += t.length; });
            res(huellaDeBuffer(buf));
          }, segundos * 1000);
        });
      });
  }

  /* ¿Es esta canción la que está sonando por los altavoces?
     Devuelve algo SIEMPRE, para que la app pueda decir QUÉ ha pasado:
       {cancion, puntos}  → encontrada
       {error: 'micro'}   → no se ha podido escuchar
       {error: 'sinHuellas'} → todavía no hay nada que comparar
       {error: 'noEncontrada'} → se escuchó, pero no está */
  /* La misma huella, pero de un FICHERO elegido en el selector.
     Es la vía que funciona en el iPhone: en iOS las apps web no pueden usar
     el micrófono, pero sí elegir un archivo de audio. La persona graba unos
     segundos con las Notas de Voz, lo guarda en Archivos y lo elige aquí. */
  function huellaDeFichero(fichero) {
    if (!fichero) return Promise.reject(new Error('sin fichero'));
    var ctx = new (window.AudioContext || window.webkitAudioContext)();
    var lector = new FileReader();
    return new Promise(function (res, rej) {
      function decodificar(trozos) {
        // En el iPhone el AudioContext arranca SUSPENDIDO si no se ha
        // creado con un gesto del usuario, y decodificar entonces FALLA.
        // Se le da al play antes y ya funciona. (Esto es lo que hacía que
        // «elegir una grabación» no funcionara en el iPhone.)
        var listo = ctx.state === 'suspended' && ctx.resume
          ? ctx.resume() : Promise.resolve();
        listo.then(function () {
          return ctx.decodeAudioData(trozos);
        }).then(function (buf) {
          res(huellaDeBuffer(buf));
        }).catch(function (e) { rej(e); });
      }
      lector.onload = function () { decodificar(lector.result); };
      lector.onerror = function () { rej(lector.error); };
      lector.readAsArrayBuffer(fichero);
    });
  }

  /* ¿Qué ha dicho el sistema del micrófono? Sirve para avisar ANTES de
     gastar 8 segundos escuchando algo que no va a llegar.
       'granted'   → ya hay permiso
       'denied'    → lo negó: hay que ir a los ajustes
       'prompt'    → todavía no ha preguntado
       'desconocido' → el navegador no deja consultarlo */
  function permisoMicro() {
    /* Siempre una promesa: quien llama hace `await` sin mirar el tipo. */
    try {
      if (!navigator.permissions || !navigator.permissions.query) {
        return Promise.resolve('desconocido');
      }
      return navigator.permissions.query({ name: 'microphone' })
        .then(function (r) { return r.state; })
        .catch(function () { return 'desconocido'; });
    } catch (e) {
      return Promise.resolve('desconocido');
    }
  }

  /* Se mira en `api1` (lo que se exporta) y no en las funciones de dentro:
     así se puede sustituir en las pruebas y la app no se enreda. */
  /* Comparar una huella contra todas las guardadas. Sirve igual para la del
     micro que para la de un fichero: quien llama solo tiene que conseguir la
     huella como pueda. Misma forma de responder siempre. */
  async function identificarHuella(escuchada, biblioteca, umbral) {
    umbral = umbral || 0.12;
    if (!escuchada || !escuchada.length) {
      return { error: 'micro', motivo: 'sin audio' };
    }
    var guardadas;
    try { guardadas = await api1.leerTodas(); } catch (e) { guardadas = []; }
    if (!guardadas.length) return { error: 'sinHuellas' };
    var mejor = null, mejorPuntos = 0;
    for (var i = 0; i < guardadas.length; i++) {
      var puntos = comparar(escuchada, guardadas[i].h);
      if (puntos > mejorPuntos) { mejorPuntos = puntos; mejor = guardadas[i].id; }
    }
    if (mejorPuntos < umbral || !mejor) return { error: 'noEncontrada' };
    var cancion = biblioteca.filter(function (c) {
      return String(c.id) === String(mejor);
    })[0];
    return cancion ? { cancion: cancion, puntos: mejorPuntos }
                   : { error: 'noEncontrada' };
  }

  async function entreLasBiblioteca(biblioteca, umbral) {
    umbral = umbral || 0.12;
    var escuchada = null, porQue = '';
    try { escuchada = await api1.escucharMicro(8); }
    catch (e) {
      escuchada = null;
      /* El nombre si es un error de verdad (NotAllowedError, NotFoundError…);
         si es un Error genérico, se usa su mensaje: es donde está el dato. */
      var nom = e && e.name && e.name !== 'Error' ? e.name : '';
      porQue = nom || (e && e.message) || 'rechazado';
    }
    if (!escuchada) return { error: 'micro', motivo: porQue };
    return identificarHuella(escuchada, biblioteca, umbral);
  }

  /* Se expone con los dos nombres: «Reconocer» por claridad y «Reconoco»,
     que es el que usa la app. Así un cambio de nombre en un sitio no deja la
     función muerta en el otro. */
  api1 = {
    permisoMicro: permisoMicro,
    huellaDeFichero: huellaDeFichero,
    huellaDeBuffer: huellaDeBuffer,
    comparar: comparar,
    guardar: guardar,
    leerTodas: leerTodas,
    escucharMicro: escucharMicro,
    entreLasBiblioteca: entreLasBiblioteca,
    identificarHuella: identificarHuella,
    fft: fft
  };
  window.Reconocer = api1;
  window.Reconoco = api1;
})();