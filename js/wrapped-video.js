/* ============================================================
   SoundDS — GRABAR el «año musical» en vídeo
   ============================================================
   Convierte la tarjeta actual en un vídeo corto (6-8 s) con el fondo de
   luz MOVIENDOSE de verdad y los textos encima, listo para subirlo a
   Instagram o WhatsApp.

   Cómo funciona, sin librerías:
     1. se crea un lienzo del tamaño de la historia (1080x1920);
     2. en cada fotograma se pide al motor un cuadro con el tiempo que
        toque (motor.tiempo(t)) y se dibuja encima el lienzo del shader;
     3. se pintan los textos con Canvas 2D;
     4. el lienzo se graba con MediaRecorder (captureStream).

   Si el navegador no sabe grabar (Safari antiguo, sobre todo), videoSoportado()
   lo dice y el visor ofrece la imagen de siempre: nadie se queda sin nada.
   ============================================================ */

/* Los textos de la tarjeta, sacados de su propio HTML. */
function textosDe(html) {
  const ps = (html.match(/<p class="w-[^"]*">([\s\S]*?)<\/p>/g) || [])
    .map(l => l.replace(/<[^>]+>/g, '').replace(/&[a-z]+;/g, ' ')
                .replace(/\s+/g, ' ').trim())
    .filter(Boolean);
  const grande = (html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/) || [])[1] || '';
  return { etiqueta: ps[0] || '', grande, medio: ps.slice(1, 3) };
}

export function videoSoportado() {
  return typeof MediaRecorder !== 'undefined' &&
         !!document.createElement('canvas').captureStream;
}

/* ============================================================
   Grabar una tarjeta. Devuelve un Blob de vídeo.
   ============================================================ */
export async function grabarTarjeta({ lona, motor, tarjeta, formato, duracion,
                                    alProgreso }) {
  const AN = 1080, AL = formato ? 1920 : 1350;
  const SEG = Math.max(3, Math.min(12, duracion || 7));
  const c = document.createElement('canvas');
  c.width = AN; c.height = AL;
  const g = c.getContext('2d');

  /* ---- el motor, a mi tiempo ---- */
  const rafAntes = motor && motor.raf;
  if (motor && motor.listo) motor.parar();

  const tx = textosDe(tarjeta.html);
const items = (tarjeta.html.match(/<li>[\s\S]*?<\/li>/g) || []).map(l => {
  const limpio = (x) => x.replace(/<[^>]+>/g, '').replace(/&[a-z]+;/g, ' ')
                          .replace(/\s+/g, ' ').trim();
  const cuerpo = (l.match(/<span>([\s\S]*?)<\/span>/) || [])[1] || '';
  return {
    num: limpio((l.match(/<b>([\s\S]*?)<\/b>/) || [])[1] || ''),
    titulo: limpio(cuerpo.replace(/<i>[\s\S]*?<\/i>/g, '')),
    artista: limpio((cuerpo.match(/<i>([\s\S]*?)<\/i>/) || [])[1] || '')
  };
});
  const foto = document.querySelector('#wrapped-tarjeta img.w-foto');
  const conFoto = foto && foto.style.display !== 'none' && foto.naturalWidth;

  /* ---- la cinta de vídeo ---- */
  let tipo = 'video/mp4;codecs=avc1.42E01E';
  if (typeof MediaRecorder.isTypeSupported === 'function' &&
      !MediaRecorder.isTypeSupported(tipo)) {
    tipo = MediaRecorder.isTypeSupported('video/webm;codecs=vp9') ? 'video/webm;codecs=vp9'
         : MediaRecorder.isTypeSupported('video/webm') ? 'video/webm' : '';
  }
  if (!tipo) throw new Error('sin-codec');

  /* captureStream(0) = sin tasa fija: los fotogramas los mando YO con
     requestFrame(), y el navegador les pone el tiempo real de cada uno.
     Así la duración del vídeo queda bien calculada y la línea de tiempo del
     reproductor avanza como debe. Antes se capturaba a 25 fps fijas y los
     tiempos se acumulaban mal: la barra corría y volvía atrás (Albert,
     05/12/2026). */
  const stream = c.captureStream(0);
  const pista = stream.getVideoTracks()[0];
  const trozos = [];
  /* 2,5 Mbps es la tasa que el codificador del móvil puede sostener de verdad
     a 1080x1920. Con 6 Mbps se atascaba y soltaba fotogramas con tiempos
     irregulares: la línea de tiempo del reproductor se descuadraba (Albert,
     05/12/2026). */
  const rec = new MediaRecorder(stream, { mimeType: tipo, videoBitsPerSecond: 2500000 });
  rec.ondataavailable = (e) => { if (e.data && e.data.size) trozos.push(e.data); };

  const acabado = new Promise((listo, mal) => {
    rec.onstop = () => listo(new Blob(trozos, { type: tipo.split(';')[0] }));
    rec.onerror = (e) => mal(e.error || new Error('grabacion'));
  });

  /* ---- un fotograma ---- */
  const pinta = (t) => {
    if (motor && motor.listo) {
      motor.tiempo(t);
      motor.dibujar();
    }
    /* este frame, con su hora de verdad */
    if (pista && pista.requestFrame) pista.requestFrame();
    /* el fondo del shader, escalado al tamaño de la historia */
    g.drawImage(lona, 0, 0, AN, AL);

    /* un zoom lentísimo: da sensación de cine */
    if (t > 0) {
      const k = 1 + 0.045 * (t / SEG);
      g.save();
      g.translate(AN / 2, AL / 2); g.scale(k, k); g.translate(-AN / 2, -AL / 2);
    }

    /* los textos */
    const cx = AN / 2;
    let y = AL * 0.11;
    g.textAlign = 'center';
    if (tx.etiqueta) {
      g.font = '600 ' + Math.round(AN * 0.030) + 'px system-ui, sans-serif';
      g.fillStyle = 'rgba(255,255,255,.78)';
      g.fillText(tx.etiqueta.toUpperCase(), cx, y);
      y += AL * 0.045;
    }
    if (tx.grande) {
      g.fillStyle = '#fff';
      const tam = tx.grande.length > 12 ? Math.round(AN * 0.10) : Math.round(AN * 0.155);
      g.font = '800 ' + tam + 'px system-ui, sans-serif';
      y += AL * 0.035;
      if (g.measureText(tx.grande).width > AN - 140) {
        const palabras = tx.grande.split(' ');
        const m = Math.ceil(palabras.length / 2);
        g.fillText(palabras.slice(0, m).join(' '), cx, y);
        g.fillText(palabras.slice(m).join(' '), cx, y + tam);
        y += tam * 1.4;
      } else {
        g.fillText(tx.grande, cx, y);
        y += tam * 1.3;
      }
    }
    g.font = '600 ' + Math.round(AN * 0.042) + 'px system-ui, sans-serif';
    g.fillStyle = 'rgba(255,255,255,.82)';
    tx.medio.forEach(l => { y += AL * 0.035; g.fillText(l, cx, y); });

    /* las filas de la lista (top 5): sin esto el vídeo se quedaba solo con
       la etiqueta y las canciones no se veían (Albert, 05/12/2026). */
    if (items.length) {
      y += AL * 0.02;
      const ind = AN * 0.42;
      items.forEach((it) => {
        if (it.num) {
          g.font = '800 ' + Math.round(AN * 0.030) + 'px system-ui, sans-serif';
          g.fillStyle = 'rgba(255,255,255,.55)';
          g.fillText(it.num, cx - ind, y);
        }
        g.font = '700 ' + Math.round(AN * 0.044) + 'px system-ui, sans-serif';
        g.fillStyle = '#fff';
        g.fillText(it.titulo, cx, y);
        if (it.artista) {
          g.font = '400 ' + Math.round(AN * 0.028) + 'px system-ui, sans-serif';
          g.fillStyle = 'rgba(255,255,255,.66)';
          g.fillText(it.artista, cx, y + AN * 0.042);
          y += AL * 0.058;
        } else {
          y += AL * 0.042;
        }
      });
    }

    /* la firma */
    g.font = '600 ' + Math.round(AN * 0.026) + 'px system-ui, sans-serif';
    g.fillStyle = 'rgba(255,255,255,.45)';
    g.fillText('soundds.duckdns.org · Tu año musical', cx, AL - AL * 0.045);

    if (t > 0) g.restore();
  };

  /* ---- la foto, si la tarjeta la trae (fija, quieta) ---- */
  const pintaFoto = () => {
    if (!conFoto) return;
    const lado = Math.round(AN * (formato ? 0.66 : 0.62));
    const x = (AN - lado) / 2;
    const y = formato ? Math.round(AL * 0.56) : Math.round(AL * 0.62);
    g.save();
    g.shadowColor = 'rgba(0,0,0,.6)'; g.shadowBlur = 55; g.shadowOffsetY = 16;
    g.drawImage(foto, x, y, lado, lado);
    g.restore();
  };

  rec.start(200);          /* trozos de 200 ms: así el cierre es limpio */
  pinta(0);
  if (conFoto) pintaFoto();

  /* ---- el bucle: un cuadro cada 40 ms, 25 por segundo ---- */
  const PASO = 1000 / 25;
  let t = 0;
  await new Promise((listo) => {
    const paso = () => {
      t += PASO / 1000;
      pinta(t);
      if (alProgreso) alProgreso(Math.min(1, t / SEG));
      if (t >= SEG) { listo(); return; }
      setTimeout(paso, PASO - 4);
    };
    setTimeout(paso, PASO);
  });

  /* Un margen de medio segundo antes de cerrar: sin él, el MP4 que fabrica
     el navegador se queda con la duración mal calculada y la línea de tiempo
     del reproductor hace cosas raras (no avanza, marca el doble, no se deja
     mover). Con el margen el muxer cierra bien el último trozo. */
  await new Promise(res => setTimeout(res, 500));
  rec.stop();
  const blob = await acabado;

  /* ---- el motor vuelve a su ritmo ---- */
  if (motor) motor.tiempo(null);
  if (motor && motor.listo) motor.arrancar();
  void rafAntes;
  return blob;
}