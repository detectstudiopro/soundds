/* ============================================================
   SoundDS — motor de LAVA (experiencia 1.x)
   ============================================================
   Una sola lona (canvas) y seis ESCENAS que se dibujan con el
   sonido de verdad: la lava crece, cae y salpica al ritmo de la
   música que está sonando. Nada de lo que se ve es una animación
   fija: si el audio está en silencio, la lava se queda tranquila.

   El clic DENTRO de la imagen cambia de escena (no hay pestañas
   nuevas): anillo → vertido → gota → cubo → marcos → vinilo.

   Cómo se usa (desde js/app.js):

       import { Lava } from './lava.js?v=__VERSION__';
       lava = new Lava(canvas, analizador, audio);
       lava.arrancar();

   El analizador lo crea la app (solo se puede crear una vez por
   elemento de audio); aquí solo se LEEN sus datos.
   ============================================================ */

/* Cada escena se identifica por su clave de traducción: los NOMBRES los pone
   la aplicación (js/app.js), que es quien conoce el idioma de quien mira. */
export const ESCENAS = [
  { id: 'disolucion', clave: 'lava.disolucion' },
  { id: 'anillo',  clave: 'lava.anillo' },
  { id: 'vertido', clave: 'lava.vertido' },
  { id: 'gota',    clave: 'lava.gota' },
  { id: 'cubo',    clave: 'lava.cubo' },
  { id: 'marcos',  clave: 'lava.marcos' },
  { id: 'vinilo',  clave: 'lava.vinilo' },
];

/* Paleta: la misma que el sistema de diseño (rosa → violeta → agua). */
const PALETA = [
  [255, 46, 99], [255, 94, 122], [177, 77, 255], [122, 92, 255],
  [31, 227, 189], [255, 171, 61],
];

export class Lava {
  constructor(canvas, analizador, audio, portadaDe) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.analizador = analizador;
    this.audio = audio;
    this.portadaDe = portadaDe;      // () => dirección de la carátula
    this.portada = null;             // la imagen, ya cargada
    this._src = '';
    this.escena = 0;
    this.raf = null;
    this.t = 0;
    this.freq = null;
    this.gotas = [];                 /* partículas de lava que caen */
    this.chispas = [];
    this.ultimo = 0;
  }

  /* ---------- datos del sonido ---------- */
  leer() {
    const a = this.analizador;
    let nivel = 0, graves = 0, medios = 0, agudos = 0;
    if (a) {
      if (!this.freq || this.freq.length !== a.frequencyBinCount) {
        this.freq = new Uint8Array(a.frequencyBinCount);
      }
      a.getByteFrequencyData(this.freq);
      const f = this.freq;
      const tercio = Math.floor(f.length / 3) || 1;
      const media = (desde, hasta) => {
        let s = 0;
        for (let i = desde; i < hasta && i < f.length; i++) s += f[i];
        return s / Math.max(1, Math.min(hasta, f.length) - desde);
      };
      graves = media(0, tercio) / 255;
      medios = media(tercio, tercio * 2) / 255;
      agudos = media(tercio * 2, f.length) / 255;
      nivel = (graves + medios + agudos) / 3;
      this.espectro = f;
    }
    return { nivel, graves, medios, agudos };
  }

  /* ---------- ciclo de vida ---------- */
  arrancar() {
    if (this.raf) return;
    this.medir();
    const bucle = (ts) => {
      this.raf = requestAnimationFrame(bucle);
      const dt = this.ultimo ? Math.min(0.05, (ts - this.ultimo) / 1000) : 0.016;
      this.ultimo = ts;
      this.t += dt;
      this.dibujar(dt);
    };
    this.raf = requestAnimationFrame(bucle);
  }

  parar() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = null;
  }

  siguiente() {
    this.escena = (this.escena + 1) % ESCENAS.length;
    this.gotas = [];
    this.chispas = [];
    return ESCENAS[this.escena];
  }

  medir() {
    const c = this.canvas;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const ancho = c.clientWidth || 320;
    const alto = c.clientHeight || 320;
    c.width = Math.round(ancho * dpr);
    c.height = Math.round(alto * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.w = ancho;
    this.h = alto;
  }

  /* ---------- la carátula ---------- */
  imagen() {
    /* La foto se carga AQUÍ, no se lee del HTML: el motor se busca la vida.
       Así da igual qué pantalla esté abierta. */
    if (!this.portadaDe) return null;
    let src = '';
    try { src = this.portadaDe() || ''; } catch (e) { return null; }
    if (src && src !== this._src) {
      this._src = src;
      const img = new Image();
      /* Sin crossOrigin: solo se DIBUJA la foto, no se leen sus píxeles.
         Pedir CORS aquí hacía que algunas carátulas no cargasen. */
      img.onload = () => { this.portada = img; };
      img.onerror = () => { this.portada = null; };
      img.src = src;
      this.portada = null;      // hasta que cargue, no se dibuja
    }
    if (this.portada && this.portada.complete && this.portada.naturalWidth) {
      return this.portada;
    }
    return null;
  }

  /* ---------- partículas ---------- */
  nuevaGota(x, y, vx, vy, r, color) {
    this.gotas.push({ x, y, vx, vy, r, color, vida: 1 });
    if (this.gotas.length > 220) this.gotas.shift();
  }

  gotasDibujar(dt, empujar) {
    const g = this.ctx;
    for (let i = this.gotas.length - 1; i >= 0; i--) {
      const p = this.gotas[i];
      p.vy += 620 * dt * (empujar || 1);
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vida -= dt * 0.35;
      if (p.vida <= 0 || p.y > this.h + 40) { this.gotas.splice(i, 1); continue; }
      g.beginPath();
      g.fillStyle = `rgba(${p.color[0]},${p.color[1]},${p.color[2]},${Math.max(0, p.vida) * 0.9})`;
      g.shadowColor = `rgba(${p.color[0]},${p.color[1]},${p.color[2]},.8)`;
      g.shadowBlur = 14;
      g.arc(p.x, p.y, p.r * (0.4 + p.vida * 0.6), 0, Math.PI * 2);
      g.fill();
    }
    g.shadowBlur = 0;
  }

  /* ================= las seis escenas ================= */

  /* 1) Anillo de lava alrededor de la carátula */
  escAnillo(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    const cx = w / 2, cy = h / 2 - 8;
    const r = Math.min(w, h) * 0.33;
    g.clearRect(0, 0, w, h);

    /* halo */
    const halo = g.createRadialGradient(cx, cy, r * 0.6, cx, cy, r * 2.1);
    halo.addColorStop(0, `rgba(255,46,99,${0.16 + d.nivel * 0.3})`);
    halo.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = halo;
    g.fillRect(0, 0, w, h);

    /* la carátula, redonda y entera */
    const img0 = this.imagen();
    if (img0) {
      g.save();
      g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.clip();
      const img = img0;
      const esc = Math.max((r * 2) / img.naturalWidth, (r * 2) / img.naturalHeight);
      const aw = img.naturalWidth * esc, ah = img.naturalHeight * esc;
      g.drawImage(img, cx - aw / 2, cy - ah / 2, aw, ah);
      g.restore();
    }

    /* el anillo de lava: su grosor va con el espectro, banda a banda */
    const bandas = 72;
    for (let i = 0; i < bandas; i++) {
      const ang = (i / bandas) * Math.PI * 2 - Math.PI / 2;
      const espec = this.espectro
        ? (this.espectro[Math.floor(i / bandas * this.espectro.length * 0.6)] || 0) / 255
        : 0;
      const grosor = 6 + espec * 26 + d.graves * 8;
      const col = PALETA[i % PALETA.length];
      const x1 = cx + Math.cos(ang) * (r + 6);
      const y1 = cy + Math.sin(ang) * (r + 6);
      const x2 = cx + Math.cos(ang) * (r + 6 + grosor);
      const y2 = cy + Math.sin(ang) * (r + 6 + grosor);
      g.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},${0.55 + espec * 0.45})`;
      g.lineWidth = 4 + espec * 5;
      g.lineCap = 'round';
      g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
      /* de vez en cuando, una gota que se desprende y cae */
      if (espec > 0.55 && Math.random() < 0.05) {
        this.nuevaGota(x2, y2, Math.cos(ang) * 20, 40 + Math.random() * 40,
                       2 + Math.random() * 3, col);
      }
    }
    /* el progreso real, como una línea brillante sobre el anillo */
    const dur = this.audio && this.audio.duration ? this.audio.duration : 0;
    const pct = dur ? Math.min(1, (this.audio.currentTime || 0) / dur) : 0;
    g.strokeStyle = 'rgba(255,255,255,.9)';
    g.lineWidth = 3;
    g.beginPath();
    g.arc(cx, cy, r + 10, -Math.PI / 2, -Math.PI / 2 + pct * Math.PI * 2);
    g.stroke();
    this.gotasDibujar(dt, 1);
  }

  /* 2) Vertido: un chorro de lava que cae y salpica */
  escVertido(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const cx = w / 2;
    const ancho = 14 + d.nivel * 60;
    const alto = h * 0.55;

    const chorro = g.createLinearGradient(cx, 0, cx, alto);
    chorro.addColorStop(0, 'rgba(255,46,99,.95)');
    chorro.addColorStop(0.5, 'rgba(255,120,60,.9)');
    chorro.addColorStop(1, 'rgba(177,77,255,.85)');
    g.fillStyle = chorro;
    g.shadowColor = 'rgba(255,60,90,.9)';
    g.shadowBlur = 30;
    g.beginPath();
    g.moveTo(cx - ancho / 2, 0);
    g.bezierCurveTo(cx - ancho / 2 + 8, alto * 0.5, cx - ancho * 0.7, alto * 0.8,
                    cx - ancho * 0.4, alto);
    g.lineTo(cx + ancho * 0.4, alto);
    g.bezierCurveTo(cx + ancho * 0.7, alto * 0.8, cx + ancho / 2 - 8, alto * 0.5,
                    cx + ancho / 2, 0);
    g.closePath();
    g.fill();
    g.shadowBlur = 0;

    /* el charco de abajo, que respira con los graves */
    const r = 40 + d.graves * 90;
    const charco = g.createRadialGradient(cx, alto + 10, 4, cx, alto + 10, r);
    charco.addColorStop(0, 'rgba(255,140,80,.85)');
    charco.addColorStop(1, 'rgba(255,46,99,0)');
    g.fillStyle = charco;
    g.beginPath(); g.ellipse(cx, alto + 10, r, r * 0.34, 0, 0, Math.PI * 2); g.fill();

    /* salpicaduras: gotas que suben y caen alrededor */
    if (Math.random() < 0.3 + d.nivel * 0.7) {
      const col = PALETA[Math.floor(Math.random() * PALETA.length)];
      this.nuevaGota(cx + (Math.random() - 0.5) * ancho, alto,
                     (Math.random() - 0.5) * 260, -120 - Math.random() * 260,
                     2 + Math.random() * 4, col);
    }
    this.gotasDibujar(dt, 1.4);
  }

  /* 3) Gota: una gota enorme que gotea, con el color al ritmo */
  escGota(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h * 0.42;
    const r = 40 + d.nivel * 90 + Math.sin(this.t * 2) * 4;
    const col = PALETA[Math.floor(this.t * 0.7) % PALETA.length];

    const grad = g.createRadialGradient(cx - r * 0.3, cy - r * 0.3, r * 0.1,
                                        cx, cy, r);
    grad.addColorStop(0, `rgba(255,255,255,.9)`);
    grad.addColorStop(0.3, `rgba(${col[0]},${col[1]},${col[2]},1)`);
    grad.addColorStop(1, `rgba(${col[0] * .5},${col[1] * .3},${col[2] * .6},.95)`);
    g.fillStyle = grad;
    g.shadowColor = `rgba(${col[0]},${col[1]},${col[2]},.9)`;
    g.shadowBlur = 40;
    g.beginPath();
    /* gota: círculo con punta arriba */
    g.moveTo(cx, cy - r * 1.9);
    g.bezierCurveTo(cx + r * 0.9, cy - r * 0.6, cx + r, cy + r * 0.2,
                     cx, cy + r);
    g.bezierCurveTo(cx - r, cy + r * 0.2, cx - r * 0.9, cy - r * 0.6,
                     cx, cy - r * 1.9);
    g.fill();
    g.shadowBlur = 0;

    /* goteo: hilos que caen y se sueltan */
    for (let i = 0; i < 4; i++) {
      const ang = -Math.PI / 2 + (i - 1.5) * 0.5;
      const largo = 20 + d.medios * 80;
      const x = cx + Math.cos(ang) * r * 0.8;
      const y = cy + Math.sin(ang) * r * 0.8;
      g.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},.8)`;
      g.lineWidth = 8;
      g.beginPath(); g.moveTo(x, y);
      g.lineTo(x + Math.cos(ang) * largo, y + Math.sin(ang) * largo + 20);
      g.stroke();
    }
    if (Math.random() < 0.12 + d.agudos * 0.5) {
      this.nuevaGota(cx + (Math.random() - 0.5) * r * 1.4, cy + r * 0.6,
                     0, 30 + Math.random() * 60, 2 + Math.random() * 3, col);
    }
    /* brillo */
    g.fillStyle = 'rgba(255,255,255,.5)';
    g.beginPath(); g.ellipse(cx - r * 0.32, cy - r * 0.28, r * 0.18, r * 0.1,
                             -0.6, 0, Math.PI * 2); g.fill();
    this.gotasDibujar(dt, 1);
  }

  /* 4) Cubo: un cubo de baldosas que gira, cada una con su banda */
  escCubo(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h * 0.44;
    const lado = Math.min(w, h) * (0.13 + d.graves * 0.03);
    const n = 3;
    const giro = this.t * (0.3 + d.medios * 0.8);

    /* el reflejo en el suelo: un degradado que late */
    const suelo = g.createLinearGradient(0, cy + lado * 2, 0, h);
    suelo.addColorStop(0, 'rgba(177,77,255,.22)');
    suelo.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = suelo;
    g.fillRect(0, cy + lado * 2, w, h - cy - lado * 2);

    for (let x = 0; x < n; x++) {
      for (let y = 0; y < n; y++) {
        for (let z = 0; z < n; z++) {
          /* proyección muy simple de un cubo 3x3 que gira */
          const px = (x - 1) * lado, py = (y - 1) * lado, pz = (z - 1) * lado;
          const rx = px * Math.cos(giro) - pz * Math.sin(giro);
          const rz = px * Math.sin(giro) + pz * Math.cos(giro);
          const ry = py - rz * 0.35;
          const escx = cx + rx;
          const escy = cy + ry;
          const banda = this.espectro
            ? (this.espectro[((x * 3 + y * 3 + z * 3) * 7) % this.espectro.length] || 0) / 255
            : 0;
          const col = PALETA[(x + y + z) % PALETA.length];
          const tam = lado * (0.9 - rz / (lado * 12));
          g.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},${0.25 + banda * 0.75})`;
          g.shadowColor = `rgba(${col[0]},${col[1]},${col[2]},${banda})`;
          g.shadowBlur = 18 * banda;
          g.fillRect(escx - tam / 2, escy - tam / 2, tam, tam);
        }
      }
    }
    g.shadowBlur = 0;
    if (Math.random() < d.agudos * 0.6) {
      const col = PALETA[Math.floor(Math.random() * PALETA.length)];
      this.nuevaGota(cx + (Math.random() - 0.5) * lado * 2.4, cy + lado * 2,
                     0, -40, 2 + Math.random() * 3, col);
    }
    this.gotasDibujar(dt, 1);
  }

  /* 5) Marcos: marcos uno dentro de otro, todos goteando */
  escMarcos(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h / 2;
    const cuantos = 5;
    for (let i = cuantos; i >= 1; i--) {
      const k = i / cuantos;
      const aw = w * 0.16 + k * w * 0.6;
      const ah = h * 0.2 + k * h * 0.52;
      const col = PALETA[(cuantos - i) % PALETA.length];
      g.strokeStyle = `rgba(${col[0]},${col[1]},${col[2]},${0.35 + k * 0.6})`;
      g.lineWidth = 8 + k * 10 + d.graves * 8;
      g.shadowColor = `rgba(${col[0]},${col[1]},${col[2]},.7)`;
      g.shadowBlur = 16;
      g.strokeRect(cx - aw / 2, cy - ah / 2, aw, ah);
      g.shadowBlur = 0;
      /* goteo por las esquinas de abajo */
      if (Math.random() < 0.05 + d.medios * 0.2) {
        const lado = Math.random() < 0.5 ? -1 : 1;
        this.nuevaGota(cx + lado * aw / 2, cy + ah / 2, lado * 12, 30,
                       3 + Math.random() * 3, col);
      }
    }
    this.gotasDibujar(dt, 1);
  }

  /* 6) Vinilo: un disco que gotea y un paisaje de barras */
  escVinilo(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h * 0.4;
    const r = Math.min(w, h) * 0.3;

    /* el paisaje de barras de abajo (el espectro de verdad) */
    const barras = 40;
    const bw = w / barras;
    for (let i = 0; i < barras; i++) {
      const espec = this.espectro
        ? (this.espectro[Math.floor(i / barras * this.espectro.length * 0.7)] || 0) / 255
        : 0;
      const bh = 6 + espec * (h * 0.3);
      const col = PALETA[i % PALETA.length];
      g.fillStyle = `rgba(${col[0]},${col[1]},${col[2]},${0.35 + espec * 0.65})`;
      g.fillRect(i * bw + 1, h - bh, bw - 2, bh);
    }

    /* el disco */
    g.save();
    g.translate(cx, cy);
    g.rotate(this.t * (0.4 + d.medios * 1.2));
    const disco = g.createRadialGradient(0, 0, r * 0.2, 0, 0, r);
    disco.addColorStop(0, 'rgba(255,60,90,.9)');
    disco.addColorStop(0.35, 'rgba(20,10,30,.98)');
    disco.addColorStop(1, 'rgba(10,6,20,.98)');
    g.fillStyle = disco;
    g.beginPath(); g.arc(0, 0, r, 0, Math.PI * 2); g.fill();
    g.strokeStyle = 'rgba(255,255,255,.10)';
    g.lineWidth = 2;
    for (let i = 1; i <= 6; i++) {
      g.beginPath(); g.arc(0, 0, r * (i / 6.5), 0, Math.PI * 2); g.stroke();
    }
    g.restore();

    /* goteo desde el borde del disco */
    if (Math.random() < 0.08 + d.nivel * 0.4) {
      const ang = Math.random() * Math.PI * 2;
      const col = PALETA[Math.floor(Math.random() * PALETA.length)];
      this.nuevaGota(cx + Math.cos(ang) * r, cy + Math.sin(ang) * r,
                     0, 40 + Math.random() * 60, 2 + Math.random() * 3, col);
    }
    this.gotasDibujar(dt, 1);
  }

  /* 0) Disolución: la carátula REAL, que se va deshaciendo en lava.
        Es la escena que pide Albert: el borde de la foto se derrite y caen
        hilos de color por abajo, al ritmo de la música. La foto se ve ENTERA
        (contain) dentro de un cuarto redondeado. */
  escDisolucion(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const caja = Math.min(w * 0.82, h * 0.62);
    const x = (w - caja) / 2, y = h * 0.16;

    /* la carátula, entera */
    const img = this.imagen();
    if (img) {
      g.save();
      g.shadowColor = `rgba(255,46,99,${0.25 + d.nivel * 0.5})`;
      g.shadowBlur = 30 + d.graves * 40;
      /* marco redondeado del tamaño justo de la foto */
      const esc = Math.min(caja / img.naturalWidth, caja / img.naturalHeight);
      const aw = img.naturalWidth * esc, ah = img.naturalHeight * esc;
      g.beginPath();
      const r = Math.min(aw, ah) * 0.08;
      g.moveTo(x + (caja - aw) / 2 + r, y + (caja - ah) / 2);
      g.lineTo(x + (caja + aw) / 2 - r, y + (caja - ah) / 2);
      g.quadraticCurveTo(x + (caja + aw) / 2, y + (caja - ah) / 2,
                         x + (caja + aw) / 2, y + (caja - ah) / 2 + r);
      g.lineTo(x + (caja + aw) / 2, y + (caja + ah) / 2 - r);
      g.quadraticCurveTo(x + (caja + aw) / 2, y + (caja + ah) / 2,
                         x + (caja + aw) / 2 - r, y + (caja + ah) / 2);
      g.lineTo(x + (caja - aw) / 2 + r, y + (caja + ah) / 2);
      g.quadraticCurveTo(x + (caja - aw) / 2, y + (caja + ah) / 2,
                         x + (caja - aw) / 2, y + (caja + ah) / 2 - r);
      g.lineTo(x + (caja - aw) / 2, y + (caja - ah) / 2 + r);
      g.quadraticCurveTo(x + (caja - aw) / 2, y + (caja - ah) / 2,
                         x + (caja - aw) / 2 + r, y + (caja - ah) / 2);
      g.closePath();
      g.clip();
      g.drawImage(img, x + (caja - aw) / 2, y + (caja - ah) / 2, aw, ah);
      g.restore();
    }

    /* la lava por el borde inferior: hilos que caen y se sueltan.
       Cada hilo nace donde el espectro tiene fuerza: la foto se «derrite»
       justo por donde suena la música. */
    const base = y + caja * 0.86;
    for (let i = 0; i < 46; i++) {
      const t = i / 46;
      const px = x + caja * 0.08 + t * caja * 0.84;
      const espec = this.espectro
        ? (this.espectro[Math.floor(t * this.espectro.length * 0.55)] || 0) / 255
        : 0;
      const largo = 4 + espec * 46;
      const col = PALETA[Math.floor(t * PALETA.length) % PALETA.length];
      const grd = g.createLinearGradient(px, base, px, base + largo);
      grd.addColorStop(0, `rgba(${col[0]},${col[1]},${col[2]},${0.25 + espec * 0.7})`);
      grd.addColorStop(1, `rgba(${col[0]},${col[1]},${col[2]},0)`);
      g.fillStyle = grd;
      g.fillRect(px - 2.5, base, 5, largo);
      if (espec > 0.5 && Math.random() < 0.05) {
        this.nuevaGota(px, base + largo, 0, 30 + Math.random() * 50,
                       2 + Math.random() * 3, col);
      }
    }

    /* el charco de abajo, que late con los graves */
    const cy = y + caja * 1.02;
    const r = 30 + d.graves * 70;
    const charco = g.createRadialGradient(x + caja / 2, cy, 4, x + caja / 2, cy, r);
    charco.addColorStop(0, 'rgba(255,120,80,.5)');
    charco.addColorStop(1, 'rgba(255,46,99,0)');
    g.fillStyle = charco;
    g.beginPath();
    g.ellipse(x + caja / 2, cy, r * 1.6, r * 0.34, 0, 0, Math.PI * 2);
    g.fill();

    /* títulos */
    const c = this.audio && this.audio.dataset ? this.audio.dataset : {};
    g.fillStyle = '#f3f4fa';
    g.font = '800 20px -apple-system, system-ui, sans-serif';
    g.textAlign = 'center';
    this.gotasDibujar(dt, 1);
  }

  /* ---------- el bucle ---------- */
  dibujar(dt) {
    const d = this.leer();
    const g = this.ctx;
    /* fondo: un respiro oscuro con un halo que sube con el nivel */
    g.fillStyle = `rgba(7,7,14,${0.35})`;
    g.fillRect(0, 0, this.w, this.h);
    const fondo = g.createRadialGradient(this.w / 2, this.h * 0.45, 10,
                                        this.w / 2, this.h * 0.45,
                                        Math.max(this.w, this.h) * 0.7);
    fondo.addColorStop(0, `rgba(255,46,99,${0.05 + d.nivel * 0.12})`);
    fondo.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = fondo;
    g.fillRect(0, 0, this.w, this.h);

    const escena = ESCENAS[this.escena].id;
    if (escena === 'disolucion') this.escDisolucion(d, dt);
    else if (escena === 'anillo') this.escAnillo(d, dt);
    else if (escena === 'vertido') this.escVertido(d, dt);
    else if (escena === 'gota') this.escGota(d, dt);
    else if (escena === 'cubo') this.escCubo(d, dt);
    else if (escena === 'marcos') this.escMarcos(d, dt);
    else this.escVinilo(d, dt);
  }
}