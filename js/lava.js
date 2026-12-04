/* ============================================================
   SoundDS — motor de las VISTAS del modo disco (1.x)
   ============================================================
   Una sola lona (canvas) y TRES escenas que se dibujan con el sonido de
   verdad: la lava crece, cae y salpica al ritmo de la música que está
   sonando. Nada de lo que se ve es una animación fija: si el audio está en
   silencio, todo se queda tranquilo.

   Las otras dos vistas del modo no las dibuja este motor:
     · el DERRETIDO de la carátula (vista «Dalí») → js/derretir.js;
     · el CASSETTE (vista «Cassette») → la casa del cassette, en app.js.

   El orden de las CINCO vistas y el cambio de una a otra los lleva
   js/app.js (VISTAS_DISCO): este motor solo dibuja las suyas.

   Cómo se usa (desde js/app.js):

       import { Lava, ESCENAS } from './lava.js?v=__VERSION__';
       lava = new Lava(canvas, analizador, audio, () => portada(laQueSuena));
       lava.medir();
       lava.arrancar();

   El analizador lo crea la app (solo se puede crear una vez por elemento de
   audio); aquí solo se LEEN sus datos.
   ============================================================ */

/* Cada escena se identifica por su clave de traducción: los NOMBRES los pone
   la aplicación (js/app.js), que es quien conoce el idioma de quien mira.
   La «Lava» de siempre son bolas que saltan: se llamó BOLAS (Albert,
   04/12/2026) y la LAMPARA es la lámpara de lava de verdad, nueva. */
export const ESCENAS = [
  { id: 'cubo', clave: 'vistas.cubo' },
  { id: 'lava', clave: 'vistas.lava' },
  { id: 'lampara', clave: 'vistas.lampara' },
  { id: 'rueda', clave: 'vistas.rueda' },
];

/* Paleta: la misma que el sistema de diseño (rosa → violeta → agua). */
const PALETA = [
  [255, 46, 99], [255, 94, 122], [177, 77, 255], [122, 92, 255],
  [31, 227, 189], [255, 171, 61],
];

/* El color de la lava de verdad: naranja que se enfría a rojo y a violeta. */
const COLOR_LAVA = [[255, 138, 61], [255, 82, 63], [226, 46, 99], [150, 40, 120]];

function mezcla(a, b, k) {
  return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k,
          a[2] + (b[2] - a[2]) * k];
}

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
      /* Si la lona cambió de tamaño (la vista pasa de estar dentro del panel
         a llenarlo entero) se vuelve a medir: si no, el dibujo se queda
         estirado o recortado. */
      if (this.canvas.clientWidth !== this.w ||
          this.canvas.clientHeight !== this.h) this.medir();
      this.t += dt;
      this.dibujar(dt);
    };
    this.raf = requestAnimationFrame(bucle);
  }

  parar() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = null;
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

  /* La carátula REDONDA, con su brillo: la usan la lava y la rueda. */
  caratula(cx, cy, r, d) {
    const g = this.ctx;
    const img = this.imagen();
    g.save();
    g.beginPath();
    g.arc(cx, cy, r, 0, Math.PI * 2);
    g.closePath();
    g.shadowColor = 'rgba(255,46,99,' + (0.3 + (d ? d.nivel : 0) * 0.4) + ')';
    g.shadowBlur = 26 + (d ? d.graves * 26 : 0);
    g.fillStyle = '#14141f';
    g.fill();
    g.shadowBlur = 0;
    if (img) {
      g.clip();
      const esc = Math.max((r * 2) / img.naturalWidth, (r * 2) / img.naturalHeight);
      const aw = img.naturalWidth * esc, ah = img.naturalHeight * esc;
      g.drawImage(img, cx - aw / 2, cy - ah / 2, aw, ah);
    } else {
      /* Sin foto: un vinilo de mentira, que no queda un círculo vacío. */
      g.clip();
      const dis = g.createRadialGradient(cx, cy, r * 0.15, cx, cy, r);
      dis.addColorStop(0, 'rgba(255,255,255,.16)');
      dis.addColorStop(0.4, 'rgba(20,10,30,.9)');
      dis.addColorStop(1, 'rgba(8,4,16,.96)');
      g.fillStyle = dis;
      g.fillRect(cx - r, cy - r, r * 2, r * 2);
    }
    g.restore();
  }

  /* ---------- partículas ---------- */
  nuevaGota(x, y, vx, vy, r, color) {
    this.gotas.push({ x, y, vx, vy, r, color, vida: 1 });
    if (this.gotas.length > 260) this.gotas.shift();
  }

  gotasDibujar(dt, empujar) {
    const g = this.ctx;
    for (let i = this.gotas.length - 1; i >= 0; i--) {
      const p = this.gotas[i];
      p.vy += 620 * dt * (empujar || 1);
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.vida -= dt * 0.32;
      if (p.vida <= 0 || p.y > this.h + 40) { this.gotas.splice(i, 1); continue; }
      g.beginPath();
      g.fillStyle = 'rgba(' + (p.color[0] | 0) + ',' + (p.color[1] | 0) + ',' +
                    (p.color[2] | 0) + ',' + Math.max(0, p.vida) * 0.9 + ')';
      g.shadowColor = 'rgba(' + (p.color[0] | 0) + ',' + (p.color[1] | 0) + ',' +
                      (p.color[2] | 0) + ',' + Math.max(0, p.vida) * 0.8 + ')';
      g.shadowBlur = 14;
      g.arc(p.x, p.y, p.r * (0.4 + p.vida * 0.6), 0, Math.PI * 2);
      g.fill();
    }
    g.shadowBlur = 0;
  }

  /* ================= las vistas que dibuja este motor ================= */

  /* 1) CUBO: un cubo de verdad, con sus TRES caras a la vista y nueve
        baldosas de color en cada una (el de la foto de Albert). Gira solo,
        cada baldosa se enciende con SU banda del espectro y la cara de arriba
        recibe más luz que la de lado, que es lo que hace que parezca un
        objeto y no un dibujo plano. */
  escCubo(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const cx = w / 2, cy = h / 2 - h * 0.04;
    /* El cubo crece con los graves, como si respirara con la música. */
    const lado = Math.min(w / 3.4, h / 1.9) * (1 + d.graves * 0.06);
    const a = lado;                       /* media arista */
    const yaw = this.t * (0.32 + d.medios * 0.75);
    const pitch = 0.42 + Math.sin(this.t * 0.35) * 0.2;
    const cyaw = Math.cos(yaw), syaw = Math.sin(yaw);
    const cpit = Math.cos(pitch), spit = Math.sin(pitch);

    /* los 8 vértices, girados y proyectados */
    const vert = [];
    for (let x = -1; x <= 1; x += 2) {
      for (let y = -1; y <= 1; y += 2) {
        for (let z = -1; z <= 1; z += 2) {
          const px = x * a, py = y * a, pz = z * a;
          const rx = px * cyaw - pz * syaw;
          const rz = px * syaw + pz * cyaw;
          const ry = py * cpit - rz * spit;
          /* perspectiva suave: lo de delante, un pelín más grande */
          const persp = 3.2 / (3.2 + rz / a);
          vert.push({ x: cx + rx * persp, y: cy + ry * persp, z: rz,
                      persp: persp });
        }
      }
    }
    /* las seis caras: sus cuatro vértices y su inclinación.
       El orden de vértices es (x,y,z) con x=-1..1, y=-1..1, z=-1..1:
       índice = ((x+1)/2)*4 + ((y+1)/2)*2 + ((z+1)/2). */
    const v = (ix, iy, iz) =>
      vert[((ix + 1) / 2) * 4 + ((iy + 1) / 2) * 2 + ((iz + 1) / 2)];
    const CARAS = [
      { nombre: 'frente', luz: 1.0, vs: [v(-1,-1,1), v(1,-1,1), v(1,1,1), v(-1,1,1)] },
      { nombre: 'detras', luz: 0.8, vs: [v(1,-1,-1), v(-1,-1,-1), v(-1,1,-1), v(1,1,-1)] },
      { nombre: 'arriba', luz: 1.22, vs: [v(-1,-1,-1), v(1,-1,-1), v(1,-1,1), v(-1,-1,1)] },
      { nombre: 'abajo', luz: 0.55, vs: [v(-1,1,1), v(1,1,1), v(1,1,-1), v(-1,1,-1)] },
      { nombre: 'derecha', luz: 0.72, vs: [v(1,-1,-1), v(1,1,-1), v(1,1,1), v(1,-1,1)] },
      { nombre: 'izquierda', luz: 0.72, vs: [v(-1,-1,1), v(-1,1,1), v(-1,1,-1), v(-1,-1,-1)] },
    ];
    /* se pintan de lejos a cerca: la de delante tapa las demás */
    const ver = CARAS.filter(c => {
      const z = c.vs.reduce((s, p) => s + p.z, 0) / 4;
      c.z = z;
      return z < a * 0.9;                /* la de detrás del todo se omite */
    }).sort((p, q) => q.z - p.z);

    /* la sombra en el suelo */
    const suelo = g.createRadialGradient(cx, cy + lado * 1.25, 4,
                                         cx, cy + lado * 1.25, lado * 1.5);
    suelo.addColorStop(0, 'rgba(177,77,255,' + (0.22 + d.graves * 0.3) + ')');
    suelo.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = suelo;
    g.beginPath();
    g.ellipse(cx, cy + lado * 1.25, lado * 1.1, lado * 0.26, 0, 0, Math.PI * 2);
    g.fill();

    /* cada cara y sus nueve baldosas */
    for (const cara of ver) {
      const A = cara.vs[0], B = cara.vs[1], C = cara.vs[2], D = cara.vs[3];
      const px = (u, v) => ({
        x: (A.x * (1 - u) + B.x * u) * (1 - v) + (D.x * (1 - u) + C.x * u) * v,
        y: (A.y * (1 - u) + B.y * u) * (1 - v) + (D.y * (1 - u) + C.y * u) * v
      });
      for (let i = 0; i < 3; i++) {
        for (let j = 0; j < 3; j++) {
          const u0 = i / 3, u1 = (i + 1) / 3;
          const v0 = j / 3, v1 = (j + 1) / 3;
          const p0 = px(u0 + 0.04, v0 + 0.04), p1 = px(u1 - 0.04, v0 + 0.04);
          const p2 = px(u1 - 0.04, v1 - 0.04), p3 = px(u0 + 0.04, v1 - 0.04);
          const banda = this.espectro
            ? (this.espectro[Math.floor(((i * 3 + j) / 9 +
                 (cara.nombre === 'arriba' ? 0.15 : 0)) *
                 this.espectro.length * 0.6)] || 0) / 255
            : 0;
          const col = PALETA[(i + j + (cara.nombre === 'arriba' ? 2 : 0)) %
                            PALETA.length];
          const luz = cara.luz * (0.42 + banda * 0.75);
          g.fillStyle = 'rgba(' + Math.min(255, col[0] * luz | 0) + ',' +
                        Math.min(255, col[1] * luz | 0) + ',' +
                        Math.min(255, col[2] * luz | 0) + ',' +
                        (0.85 + banda * 0.15) + ')';
          g.beginPath();
          g.moveTo(p0.x, p0.y);
          g.lineTo(p1.x, p1.y);
          g.lineTo(p2.x, p2.y);
          g.lineTo(p3.x, p3.y);
          g.closePath();
          g.fill();
          /* el brillo de la baldosa que suena */
          if (banda > 0.55) {
            g.strokeStyle = 'rgba(255,255,255,' + (banda * 0.6) + ')';
            g.lineWidth = 1.5;
            g.stroke();
          }
        }
      }
      /* el filo de la cara: sin él, las cuadrículas se mezclan */
      g.strokeStyle = 'rgba(255,255,255,.30)';
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(A.x, A.y);
      g.lineTo(B.x, B.y);
      g.lineTo(C.x, C.y);
      g.lineTo(D.x, D.y);
      g.closePath();
      g.stroke();
    }

    /* chispas que suben del cubo con los agudos */
    if (Math.random() < d.agudos * 0.6) {
      const col = PALETA[Math.floor(Math.random() * PALETA.length)];
      this.nuevaGota(cx + (Math.random() - 0.5) * lado,
                     cy + lado * 0.9, 0, -50 - Math.random() * 70,
                     2 + Math.random() * 3, col);
    }
    this.gotasDibujar(dt, 1);
  }

  /* 2) LAVA: el panel entero es un mar de lava y la carátula flota encima.
        La lava sube, salpica y GOLPEA la carátula (las salpicaduras se
        dibujan después, por encima de ella). */
  escLava(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    const cx = w / 2, cy = h * 0.33;
    const r = Math.min(w * 0.32, h * 0.24);

    /* fondo: cielo oscuro con un respiro cálido donde está la carátula */
    const fondo = g.createLinearGradient(0, 0, 0, h);
    fondo.addColorStop(0, '#08060f');
    fondo.addColorStop(0.45, '#150a18');
    fondo.addColorStop(1, '#3a1020');
    g.fillStyle = fondo;
    g.fillRect(0, 0, w, h);

    /* el calor de la lava ilumina la carátula desde abajo */
    const calor = g.createRadialGradient(cx, cy + r, r * 0.4, cx, cy + r, r * 2.6);
    calor.addColorStop(0, 'rgba(255,90,50,' + (0.35 + d.nivel * 0.4) + ')');
    calor.addColorStop(1, 'rgba(255,60,40,0)');
    g.fillStyle = calor;
    g.fillRect(0, 0, w, h);

    /* la carátula, flotando */
    this.caratula(cx, cy, r, d);

    /* el mar de lava: tres capas de olas, la de delante más brillante */
    const base = h * (0.60 + 0.03 * Math.sin(this.t * 0.3));
    for (let k = 2; k >= 0; k--) {
      const amp = h * (0.015 + k * 0.012 + d.graves * 0.02);
      const vel = 1.1 + k * 0.5;
      const col = COLOR_LAVA[k % COLOR_LAVA.length];
      const y0 = base + k * h * 0.045;
      g.beginPath();
      g.moveTo(0, h);
      for (let x = 0; x <= w; x += Math.max(4, w / 50)) {
        const y = y0
          + Math.sin((x / w) * Math.PI * 2 * (1 + k * 0.5) + this.t * vel) * amp
          + Math.sin((x / w) * Math.PI * 5 + this.t * 1.7) * amp * 0.4;
        g.lineTo(x, y);
      }
      g.lineTo(w, h);
      g.closePath();
      const grd = g.createLinearGradient(0, y0 - amp, 0, h);
      grd.addColorStop(0, 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                           (col[2] | 0) + ',' + (0.95 - k * 0.12) + ')');
      grd.addColorStop(0.35, 'rgba(' + ((col[0] * 0.6) | 0) + ',' +
                             ((col[1] * 0.22) | 0) + ',' +
                             ((col[2] * 0.45) | 0) + ',0.95)');
      grd.addColorStop(1, 'rgba(40,4,20,0.98)');
      g.fillStyle = grd;
      g.fill();

      /* la costra de arriba: la línea brillante donde la lava se enfría */
      g.strokeStyle = 'rgba(255,220,160,' + (0.5 - k * 0.12) + ')';
      g.lineWidth = 2;
      g.beginPath();
      for (let x = 0; x <= w; x += Math.max(4, w / 50)) {
        const y = y0
          + Math.sin((x / w) * Math.PI * 2 * (1 + k * 0.5) + this.t * vel) * amp
          + Math.sin((x / w) * Math.PI * 5 + this.t * 1.7) * amp * 0.4;
        if (x === 0) g.moveTo(x, y); else g.lineTo(x, y);
      }
      g.stroke();
    }

    /* lo que gotea de la carátula: la lava que le ha salpicado y se
       descuelga por abajo, justo por donde el espectro tiene fuerza */
    const lomo = cy + r * 0.97;
    for (let i = 0; i < 34; i++) {
      const t = i / 34;
      const ang = Math.PI * (0.06 + t * 0.88);
      const px = cx - Math.cos(ang) * r;
      const py = lomo - Math.sin(ang) * r * 0.25;
      const espec = this.espectro
        ? (this.espectro[Math.floor(t * this.espectro.length * 0.55)] || 0) / 255
        : 0;
      const largo = 3 + espec * r * 0.4;
      const col = COLOR_LAVA[Math.floor(t * COLOR_LAVA.length) %
                            COLOR_LAVA.length];
      const grd = g.createLinearGradient(px, py, px, py + largo);
      grd.addColorStop(0, 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                          (col[2] | 0) + ',' + (0.3 + espec * 0.6) + ')');
      grd.addColorStop(1, 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                          (col[2] | 0) + ',0)');
      g.fillStyle = grd;
      g.fillRect(px - 2.5, py, 5, largo);
    }

    /* salpicaduras que SUBEN desde el mar y golpean la carátula: se dibujan
       DESPUÉS, así que caen por encima de ella. */
    if (Math.random() < 0.35 + d.nivel * 0.65) {
      const col = COLOR_LAVA[Math.floor(Math.random() * COLOR_LAVA.length)];
      const x = cx + (Math.random() - 0.5) * w * 0.7;
      const altura = base - r * (0.2 + Math.random() * 1.6);
      this.nuevaGota(x, base, (Math.random() - 0.5) * 120,
                     -Math.sqrt(Math.max(20, altura)) * 26,
                     2 + Math.random() * 4, col);
    }
    this.gotasDibujar(dt, 1.2);
  }

  /* 3) RUEDA DEL TIEMPO: la carátula dentro de un círculo y el aro va
        CAMBIANDO DE COLOR con el tiempo de la canción. */
  escRueda(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    const cx = w / 2, cy = h * 0.42;
    const r = Math.min(w * 0.30, h * 0.23);
    const audio = this.audio;
    const dur = audio && audio.duration && isFinite(audio.duration)
              ? audio.duration : 0;
    const pct = dur ? Math.max(0, Math.min(1, (audio.currentTime || 0) / dur)) : 0;

    /* fondo oscuro, teñido del color que lleva el aro ahora mismo */
    const pos = pct * PALETA.length;
    const i0 = Math.floor(pos) % PALETA.length;
    const i1 = (i0 + 1) % PALETA.length;
    const k = pos - Math.floor(pos);
    const col = mezcla(PALETA[i0], PALETA[i1], k);
    const fondo = g.createLinearGradient(0, 0, 0, h);
    fondo.addColorStop(0, '#07060e');
    fondo.addColorStop(1, 'rgba(' + (col[0] * 0.25 | 0) + ',' +
                          (col[1] * 0.12 | 0) + ',' + (col[2] * 0.25 | 0) + ',1)');
    g.fillStyle = fondo;
    g.fillRect(0, 0, w, h);

    /* el halo que late con el sonido */
    const halo = g.createRadialGradient(cx, cy, r, cx, cy, r * 2.6);
    halo.addColorStop(0, 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                         (col[2] | 0) + ',' + (0.18 + d.nivel * 0.3) + ')');
    halo.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = halo;
    g.fillRect(0, 0, w, h);

    /* las marcas del tiempo: el aro partido en trozos, como un reloj */
    const marcas = 40;
    for (let i = 0; i < marcas; i++) {
      const a = (i / marcas) * Math.PI * 2 - Math.PI / 2;
      const dentro = (i / marcas) <= pct;
      g.strokeStyle = dentro
        ? 'rgba(255,255,255,' + (0.35 + 0.4 * (i / marcas)) + ')'
        : 'rgba(255,255,255,.10)';
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(cx + Math.cos(a) * (r + r * 0.10), cy + Math.sin(a) * (r + r * 0.10));
      g.lineTo(cx + Math.cos(a) * (r + r * 0.18), cy + Math.sin(a) * (r + r * 0.18));
      g.stroke();
    }

    /* EL ARO: grueso, y su color va pasando por la paleta con el tiempo */
    const grosor = r * (0.16 + d.graves * 0.05);
    g.strokeStyle = 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                    (col[2] | 0) + ',0.95)';
    g.lineWidth = grosor;
    g.lineCap = 'round';
    g.shadowColor = 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                    (col[2] | 0) + ',0.9)';
    g.shadowBlur = 18 + d.nivel * 20;
    g.beginPath();
    g.arc(cx, cy, r + grosor * 0.75, 0, Math.PI * 2);
    g.stroke();
    g.shadowBlur = 0;

    /* lo que falta de canción, como un hilo de luz */
    g.strokeStyle = 'rgba(255,255,255,.9)';
    g.lineWidth = 3;
    g.beginPath();
    g.arc(cx, cy, r + grosor * 0.75, -Math.PI / 2 + pct * Math.PI * 2,
          Math.PI / 2 + pct * Math.PI * 2);
    g.stroke();

    /* la carátula dentro */
    this.caratula(cx, cy, r, d);
  }

  /* 4) LA LÁMPARA DE LAVA: la de verdad. Un quinqué de cristal con cera que
         sube, se UNE con la que se cruza, se enfría y vuelve a bajar. La cera
         se dibuja con mezcla ADITIVA: donde dos gotas se tocan se funden en
         una sola masa, que es justo lo que hace la cera de verdad. */
  escLampara(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    const cx = w / 2;
    /* la lámpara: bote de cristal ancho abajo y estrecho arriba. Ocupa casi
       todo el panel: es la vista, no un adorno (Albert, 04/12/2026). */
    const techo = h * 0.16, fondo = h * 0.88;      /* el cristal */
    const semiAbajo = Math.min(w * 0.40, h * 0.30);
    const semiArriba = semiAbajo * 0.50;
    /* el líquido: desde aquí sube la cera */
    const nivelLiquido = techo + (fondo - techo) * 0.26;

    /* --- la habitación oscura, con el calor de la bombilla abajo --- */
    g.clearRect(0, 0, w, h);
    const sala = g.createLinearGradient(0, 0, 0, h);
    sala.addColorStop(0, '#07060e');
    sala.addColorStop(0.6, '#0d0812');
    sala.addColorStop(1, '#1a0a14');
    g.fillStyle = sala;
    g.fillRect(0, 0, w, h);

    const bombilla = g.createRadialGradient(cx, fondo, 10, cx, fondo, Math.max(w, h) * 0.55);
    bombilla.addColorStop(0, 'rgba(255,120,50,' + (0.30 + d.nivel * 0.35) + ')');
    bombilla.addColorStop(0.45, 'rgba(226,46,99,' + (0.10 + d.nivel * 0.12) + ')');
    bombilla.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = bombilla;
    g.fillRect(0, 0, w, h);

    /* --- el contorno del cristal (para recortar la cera dentro) --- */
    const contorno = () => {
      g.beginPath();
      g.moveTo(cx - semiArriba, techo);
      g.lineTo(cx + semiArriba, techo);
      g.quadraticCurveTo(cx + semiAbajo * 1.02, (techo + fondo) / 2,
                         cx + semiAbajo, fondo);
      g.lineTo(cx - semiAbajo, fondo);
      g.quadraticCurveTo(cx - semiAbajo * 1.02, (techo + fondo) / 2,
                         cx - semiArriba, techo);
      g.closePath();
    };

    /* --- el líquido: oscuro, cálido abajo --- */
    contorno();
    g.save();
    g.clip();
    const liquido = g.createLinearGradient(0, nivelLiquido, 0, fondo);
    liquido.addColorStop(0, 'rgba(60,12,60,0.55)');
    liquido.addColorStop(0.5, 'rgba(120,20,70,0.75)');
    liquido.addColorStop(1, 'rgba(255,110,40,0.85)');
    g.fillStyle = liquido;
    g.fillRect(0, nivelLiquido, w, fondo - nivelLiquido);

    /* --- la cera: gotas que suben y bajan con el calor de la música --- */
    /* Si la lona cambió de alto (la vista pasa a ocupar la pantalla entera),
       la cera se vuelve a colocar: si no, se queda fuera del bote. */
    if (!this.cera || this.cera.length === 0 || this.ceraH !== h) {
      this.ceraNacer(h);
      this.ceraH = h;
    }
    const H = fondo - nivelLiquido;
    for (const b of this.cera) {
      /* la primera vez se coloca con la fracción con la que nació */
      if (!b.puesta) {
        b.y = nivelLiquido + b.fy * H;
        b.x = cx + b.fx * semiAbajo;
        b.puesta = true;
      }
      /* la temperatura ES la altura: abajo hierve, arriba se enfría */
      const t = 1 - (b.y - nivelLiquido) / H;
      b.temp = t;
      const empuje = (t - 0.5) * h * (0.034 + d.graves * 0.075);
      b.vy += empuje * dt * 3;
      b.vy *= 0.982;                       /* la cera es espesa: no acelera */
      b.y += b.vy * dt;
      b.x += Math.sin(this.t * b.vel + b.fase) * w * 0.06 * dt;
      /* el radio late con la música */
      b.r = b.r0 * (1 + d.graves * 0.35) *
            (1 + Math.sin(this.t * (1.2 + b.vel) + b.fase) * 0.07);
      /* que no se salga del bote ni del líquido */
      const ancho = semiArriba + (semiAbajo - semiArriba) *
                    ((b.y - techo) / (fondo - techo));
      b.x = Math.max(cx - ancho + b.r * 0.5, Math.min(cx + ancho - b.r * 0.5, b.x));
      if (b.y < nivelLiquido + b.r * 0.3) { b.y = nivelLiquido + b.r * 0.3; b.vy *= -0.4; }
      if (b.y > fondo - b.r * 0.3) { b.y = fondo - b.r * 0.3; b.vy *= -0.6; }
    }
    /* la cera del fondo: la masa hirviendo, siempre encendida */
    const masa = g.createRadialGradient(cx, fondo, 10, cx, fondo, semiAbajo * 1.5);
    masa.addColorStop(0, 'rgba(255,170,70,' + (0.55 + d.nivel * 0.35) + ')');
    masa.addColorStop(0.5, 'rgba(255,96,50,0.35)');
    masa.addColorStop(1, 'rgba(255,60,30,0)');
    g.fillStyle = masa;
    g.fillRect(cx - semiAbajo * 1.6, fondo - semiAbajo, semiAbajo * 3.2, semiAbajo * 2);
    /* la mezcla aditiva: donde dos gotas se tocan, SE UNEN */
    g.globalCompositeOperation = 'lighter';
    for (const b of this.cera) {
      const col = mezcla([255, 168, 70], [160, 50, 130], 1 - b.temp);
      const grd = g.createRadialGradient(b.x, b.y, b.r * 0.05, b.x, b.y, b.r);
      grd.addColorStop(0, 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                            (col[2] | 0) + ',' + (0.92 + d.nivel * 0.08) + ')');
      grd.addColorStop(0.45, 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                              (col[2] | 0) + ',0.55)');
      grd.addColorStop(1, 'rgba(' + (col[0] | 0) + ',' + (col[1] | 0) + ',' +
                            (col[2] | 0) + ',0)');
      g.fillStyle = grd;
      g.beginPath();
      g.arc(b.x, b.y, b.r, 0, Math.PI * 2);
      g.fill();
    }
    g.globalCompositeOperation = 'source-over';

    /* el brillo de la superficie del líquido */
    g.strokeStyle = 'rgba(255,190,140,' + (0.25 + d.nivel * 0.25) + ')';
    g.lineWidth = 1.5;
    g.beginPath();
    g.moveTo(cx - semiArriba, nivelLiquido);
    g.lineTo(cx + semiArriba, nivelLiquido);
    g.stroke();
    g.restore();

    /* --- el cristal: filo y reflejo --- */
    contorno();
    g.strokeStyle = 'rgba(255,255,255,' + (0.22 + d.nivel * 0.15) + ')';
    g.lineWidth = 2;
    g.stroke();
    contorno();
    g.save();
    g.clip();
    const brillo = g.createLinearGradient(cx - semiAbajo, 0, cx - semiAbajo * 0.2, 0);
    brillo.addColorStop(0, 'rgba(255,255,255,.16)');
    brillo.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = brillo;
    g.fillRect(cx - semiAbajo, techo, semiAbajo * 0.8, fondo - techo);
    g.restore();

    /* --- la base y el tapón, de metal, con la bombilla encendida --- */
    const baseAlto = h * 0.045;
    const base = g.createLinearGradient(0, fondo, 0, fondo + baseAlto);
    base.addColorStop(0, '#2a2233');
    base.addColorStop(0.5, '#171320');
    base.addColorStop(1, '#0c0a12');
    g.fillStyle = base;
    g.beginPath();
    g.moveTo(cx - semiAbajo * 1.05, fondo);
    g.lineTo(cx + semiAbajo * 1.05, fondo);
    g.lineTo(cx + semiAbajo * 0.72, fondo + baseAlto);
    g.lineTo(cx - semiAbajo * 0.72, fondo + baseAlto);
    g.closePath();
    g.fill();
    /* el halo de la bombilla asomando por abajo */
    const luz = g.createRadialGradient(cx, fondo + baseAlto * 0.4, 2,
                                       cx, fondo + baseAlto * 0.4, semiAbajo);
    luz.addColorStop(0, 'rgba(255,226,170,' + (0.75 + d.nivel * 0.25) + ')');
    luz.addColorStop(0.4, 'rgba(255,150,60,' + (0.30 + d.nivel * 0.25) + ')');
    luz.addColorStop(1, 'rgba(255,120,40,0)');
    g.fillStyle = luz;
    g.fillRect(cx - semiAbajo, fondo, semiAbajo * 2, baseAlto * 1.6);
    /* el tapón de arriba */
    const tapa = g.createLinearGradient(0, techo - h * 0.05, 0, techo);
    tapa.addColorStop(0, '#241d2e');
    tapa.addColorStop(1, '#100c18');
    g.fillStyle = tapa;
    g.beginPath();
    g.moveTo(cx - semiArriba * 1.15, techo);
    g.lineTo(cx + semiArriba * 1.15, techo);
    g.lineTo(cx + semiArriba * 0.8, techo - h * 0.05);
    g.lineTo(cx - semiArriba * 0.8, techo - h * 0.05);
    g.closePath();
    g.fill();
  }

  /* Las gotas de cera de la lámpara: pocas y gordas, como las de verdad.
     Nacen en FRACCIONES del bote (fx, fy): el primer dibujo las pasa a
     píxeles, cuando ya se sabe el tamaño de la lona. */
  ceraNacer(h) {
    const n = 9;
    this.cera = [];
    for (let i = 0; i < n; i++) {
      this.cera.push({
        fx: (i % 2 ? 0.30 : -0.30) + (Math.random() - 0.5) * 0.25,
        fy: 0.10 + (i / n) * 0.80,
        x: 0, y: 0, puesta: false,
        r0: h * (0.045 + Math.random() * 0.075),
        vy: (Math.random() - 0.5) * 8,
        vel: 0.4 + Math.random() * 0.8,
        fase: Math.random() * Math.PI * 2,
        temp: 1,
      });
    }
  }

  /* ---------- el bucle ---------- */
  dibujar(dt) {
    const d = this.leer();
    const escena = ESCENAS[this.escena] ? ESCENAS[this.escena].id : 'cubo';
    if (escena === 'cubo') this.escCubo(d, dt);
    else if (escena === 'lava') this.escLava(d, dt);
    else if (escena === 'lampara') this.escLampara(d, dt);
    else this.escRueda(d, dt);
  }
}