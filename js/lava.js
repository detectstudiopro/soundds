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
  { id: 'lava', clave: 'vistas.lava' },
  { id: 'rueda', clave: 'vistas.rueda' },
  /* La vista ELEGIDA por Albert para sustituir la de la portada
     derritida (04/12/2026): copos de nieve cayendo sobre la carátula que llena la escena. */
  { id: 'copos', clave: 'vistas.copos' },
];

/* Paleta: la misma que el sistema de diseño (rosa → violeta → agua). */
const PALETA = [
  [255, 46, 99], [255, 94, 122], [177, 77, 255], [122, 92, 255],
  [31, 227, 189], [255, 171, 61],
];

/* El color de la lava de verdad: naranja que se enfría a rojo y a violeta. */
const COLOR_LAVA = [[255, 138, 61], [255, 82, 63], [226, 46, 99], [150, 40, 120]];

/* Las TRES lámparas de lava, para que Albert elija la suya (04/12/2026:
   «me tenías que dar 3 versiones de lava para escoger»). Cada una cambia la
   forma del bote, el color de la cera y el carácter del movimiento:
     · clasica: el cono de siempre, cera naranja que se enfría a violeta;
     · burbuja: bote redondo, burbujas GRANDES y lentas, colores vivos;
     · volcan: bote ancho y bajo, cera pequeña y RÁPIDA, rojo de magma. */
const LAMPARAS = {
  clasica: {
    techo: 0.16, fondo: 0.88, semi: 0.40, cuello: 0.50, nivel: 0.26,
    cera: 9, rMin: 0.045, rMax: 0.120, empuje: 0.034, vel: 1.0,
    bamboleo: 0.06, colores: [[255, 168, 70], [255, 110, 55], [226, 46, 99],
                              [150, 40, 120]],
    liquido: ['rgba(60,12,60,0.55)', 'rgba(120,20,70,0.75)',
              'rgba(255,110,40,0.85)', 'rgba(255,140,55,0.96)'],
    forma: 0, sala: ['#07060e', '#0d0812', '#1a0a14'],
    bombilla: [255, 120, 50],
  },
  burbuja: {
    techo: 0.08, fondo: 0.90, semi: 0.33, cuello: 0.68, nivel: 0.30,
    cera: 6, rMin: 0.075, rMax: 0.165, empuje: 0.020, vel: 0.55,
    bamboleo: 0.09, colores: [[255, 94, 122], [255, 46, 99], [177, 77, 255],
                              [31, 227, 189]],
    liquido: ['rgba(30,20,60,0.50)', 'rgba(80,30,110,0.70)',
              'rgba(255,94,122,0.80)', 'rgba(255,120,150,0.94)'],
    forma: 1, sala: ['#06060f', '#0a0a18', '#160a20'],
    bombilla: [255, 94, 122],
  },
  volcan: {
    techo: 0.22, fondo: 0.92, semi: 0.46, cuello: 0.34, nivel: 0.32,
    cera: 15, rMin: 0.028, rMax: 0.090, empuje: 0.055, vel: 1.9,
    bamboleo: 0.03, colores: [[255, 190, 60], [255, 120, 30], [226, 40, 20],
                              [120, 20, 10]],
    liquido: ['rgba(50,6,6,0.50)', 'rgba(120,24,8,0.75)',
              'rgba(255,90,20,0.90)', 'rgba(255,125,25,0.98)'],
    forma: 2, sala: ['#0a0505', '#140808', '#200a06'],
    bombilla: [255, 90, 20],
  },
};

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
    this.cera = {};                 /* la cera de cada lámpara */
    /* La lámpara se dibuja en canvas 2D. El intento con shader
       (js/lampara-gl.js) no arrancaba fiable dentro de la app y quedó
       apartado: si algún día se retoma, el motor está hecho
       (Albert, 04/12/2026). */
    this.gl = null;
    this.ceraH = {};                /* alto con el que nació */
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


  /* La carátula RODONA dentro del CÍRCULO de la vista (Albert,
     23/12/2026: «la caratula ha d'estar en rodó dins del cercle», como
     en las capturas que aprobó). Nada de cuadrado redondeado grande ni
     de ambiente desenfocado como sustituto: la foto, nítida y grande,
     recortada en redondo dentro del aro de cada vista. El motivo
     (nieve, bolas) se dibuja DESPUÉS, encima. Sin foto, caratula()
     deja un vinilo de mentira: nunca un círculo vacío ni negro. */
  caratulaEnCirculo(cx, cy, r, d, aro, brillo) {
    const g = this.ctx;
    this.caratula(cx, cy, r, d);
    const grosor = Math.max(10, r * 0.11);
    g.save();
    g.beginPath();
    g.arc(cx, cy, r + grosor * 0.55, 0, Math.PI * 2);
    g.strokeStyle = aro;
    g.lineWidth = grosor;
    g.shadowColor = brillo || aro;
    g.shadowBlur = 22 + (d ? d.nivel * 18 : 0);
    g.stroke();
    g.shadowBlur = 0;
    /* un hilo de luz por dentro del aro, como el borde del círculo */
    g.beginPath();
    g.arc(cx, cy, r + 1.5, 0, Math.PI * 2);
    g.strokeStyle = 'rgba(255,255,255,.35)';
    g.lineWidth = 2;
    g.stroke();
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

  /* 2) BOLAS: la carátula de la canción, REDONDA dentro del círculo de
        lava, y las bolas suben por todo el panel sobre un mar de lava
        (Albert, 23/12/2026: «la caratula ha d'estar en rodó dins del
        cercle», como en las capturas que aprobó). */
  escLava(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    const cx = w / 2, cy = h * 0.42;
    const r = Math.min(w * 0.32, h * 0.24);

    /* fondo: cielo oscuro con un respiro cálido donde está la carátula */
    const fondo = g.createLinearGradient(0, 0, 0, h);
    fondo.addColorStop(0, '#08060f');
    fondo.addColorStop(0.45, '#150a18');
    fondo.addColorStop(1, '#3a1020');
    g.fillStyle = fondo;
    g.fillRect(0, 0, w, h);

    /* el calor de la lava ilumina la escena desde abajo */
    const calor = g.createRadialGradient(cx, cy + r, r * 0.4, cx, cy + r, r * 2.6);
    calor.addColorStop(0, 'rgba(255,90,50,' + (0.35 + d.nivel * 0.4) + ')');
    calor.addColorStop(1, 'rgba(255,60,40,0)');
    g.fillStyle = calor;
    g.fillRect(0, 0, w, h);

    /* la carátula en rodó dins del cercle de lava, gran i nítida. Las
       bolas y el mar van encima, así la lava la envuelve. El círculo
       entero cabe: ni recortado por los lados ni tapado por el mar. */
    this.caratulaEnCirculo(cx, h * 0.34,
                           Math.min(w * 0.35, h * 0.24) *
                           (1 + d.graves * 0.02),
                           d, 'rgba(255,90,50,0.95)',
                           'rgba(255,90,50,0.8)');

    /* bolas grandes subiendo por TODA la escena: el motivo manda y
       llena el panel, sin ninguna imagen pequeña dentro */
    for (let i = 0; i < 26; i++) {
      const f = (this.t * (0.045 + (i % 5) * 0.014) + i / 26) % 1;
      const ox = w * (0.06 + ((i * 37) % 88) / 100)
        + Math.sin(i * 2.3 + this.t * 0.5) * w * 0.03;
      const oy = h * (0.94 - f * 0.88);
      const orad = (7 + (i % 5) * 6) * (1 + d.graves * 0.35);
      const colB = COLOR_LAVA[i % COLOR_LAVA.length];
      const bola = g.createRadialGradient(ox - orad * 0.3, oy - orad * 0.3,
                                          orad * 0.1, ox, oy, orad);
      bola.addColorStop(0, 'rgba(255,240,200,' + (0.85 * (1 - f * 0.5)) + ')');
      bola.addColorStop(0.45, 'rgba(' + (colB[0]|0) + ',' + (colB[1]|0) + ','
                        + (colB[2]|0) + ',' + (0.75 * (1 - f * 0.5)) + ')');
      bola.addColorStop(1, 'rgba(' + (colB[0]|0) + ',' + (colB[1]|0) + ','
                        + (colB[2]|0) + ',0)');
      g.fillStyle = bola;
      g.beginPath(); g.arc(ox, oy, orad, 0, Math.PI * 2); g.fill();
    }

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

    /* salpicaduras que SUBEN desde el mar y golpean la carátula: se dibujan
       DESPUÉS, así que caen por encima de ella. */
    if (Math.random() < 0.35 + d.nivel * 0.65) {
      const col = COLOR_LAVA[Math.floor(Math.random() * COLOR_LAVA.length)];
      const x = cx + (Math.random() - 0.5) * w * 0.7;
      const altura = base * (0.25 + Math.random() * 0.7);
      this.nuevaGota(x, base, (Math.random() - 0.5) * 120,
                     -Math.sqrt(Math.max(20, altura)) * 26,
                     2 + Math.random() * 4, col);
    }
    this.gotasDibujar(dt, 1.2);
    /* Orbes de resplandor que suben del mar (22/12/2026): pocos y
       deterministas, sin shadowBlur (caro en móvil viejo). */
    for (let i = 0; i < 18; i++) {
      const f = (this.t * (0.05 + (i % 5) * 0.013) + i / 18) % 1;
      const ox = cx + Math.sin(i * 2.7 + this.t * 0.4) * w * 0.36;
      const oy = base - f * h * 0.42;
      const orad = 3 + (i % 4) * 2.2 + d.nivel * 3;
      g.beginPath();
      g.fillStyle = 'rgba(255,' + (150 + (i % 3) * 30) + ',70,'
        + (0.30 * (1 - f) * (0.5 + d.nivel)) + ')';
      g.arc(ox, oy, orad, 0, Math.PI * 2); g.fill();
      g.beginPath();
      g.fillStyle = 'rgba(255,240,200,' + (0.5 * (1 - f)) + ')';
      g.arc(ox, oy, orad * 0.35, 0, Math.PI * 2); g.fill();
    }
  }

  /* 3) RUEDA DEL TIEMPO: la carátula dentro de un círculo y el aro va
        CAMBIANDO DE COLOR con el tiempo de la canción. */
  escRueda(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    const cx = w / 2, cy = h * 0.47;
    /* grande: el círculo completo manda en la escena, sin recorte */
    const r = Math.min(w * 0.395, h * 0.335);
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

    /* Luz que gira alrededor del aro, con cabeza de cometa (22/12/2026). */
    const ga = this.t * 0.9;
    g.strokeStyle = 'rgba(255,255,255,' + (0.35 + d.nivel * 0.4) + ')';
    g.lineWidth = 4; g.lineCap = 'round';
    g.beginPath();
    g.arc(cx, cy, r + grosor * 0.75, ga, ga + 0.9); g.stroke();
    g.beginPath();
    g.fillStyle = 'rgba(255,255,255,.95)';
    g.arc(cx + Math.cos(ga + 0.9) * (r + grosor * 0.75),
          cy + Math.sin(ga + 0.9) * (r + grosor * 0.75),
          4 + d.nivel * 3, 0, Math.PI * 2); g.fill();
    /* la carátula de la canción, redonda y grande, en el centro del aro */
    this.caratula(cx, cy, r, d);
  }

  /* 4) LAS LÁMPARAS DE LAVA: tres versiones para que Albert elija la suya
          (04/12/2026). Un quinqué de cristal con cera que sube, se UNE con la
          que se cruza, se enfría y vuelve a bajar. La cera se dibuja con mezcla
          ADITIVA: donde dos gotas se tocan se funden en una sola masa, que es
          justo lo que hace la cera de verdad. La forma, el color y el carácter
          los pone LAMPARAS[variante]. */
  escLampara(d, dt, variante) {
    const g = this.ctx, w = this.w, h = this.h;
    const C = LAMPARAS[variante] || LAMPARAS.clasica;
    const cx = w / 2;
    /* el bote de cristal: ancho abajo y estrecho arriba */
    const techo = h * C.techo, fondo = h * C.fondo;
    const semiAbajo = Math.min(w * C.semi, h * C.semi * 0.78);
    const semiArriba = semiAbajo * C.cuello;
    /* el líquido: desde aquí sube la cera */
    const nivelLiquido = techo + (fondo - techo) * C.nivel;

    /* --- la cera: gotas que suben y bajan con el calor de la música --- */
    /* Si la lona cambió de alto (la vista pasa a ocupar la pantalla entera),
       la cera se vuelve a colocar: si no, se queda fuera del bote. */
    if (!this.cera[variante] || this.ceraH[variante] !== h) {
      this.cera[variante] = this.ceraNacer(h, variante);
      this.ceraH[variante] = h;
    }
    const cera = this.cera[variante];
    const H = fondo - nivelLiquido;
    for (const b of cera) {
      /* la primera vez se coloca con la fracción con la que nació */
      if (!b.puesta) {
        b.y = nivelLiquido + b.fy * H;
        b.x = cx + b.fx * semiAbajo;
        b.puesta = true;
      }
      /* la temperatura ES la altura: abajo hierve, arriba se enfría */
      const temp = 1 - (b.y - nivelLiquido) / H;
      b.temp = temp;
      const empuje = (temp - 0.5) * h * C.empuje * (1 + d.graves * 1.6);
      b.vy += empuje * dt * 3;
      b.vy *= 0.982;                       /* la cera es espesa: no acelera */
      b.y += b.vy * dt;
      b.x += Math.sin(this.t * b.vel * C.vel + b.fase) * w * C.bamboleo * dt;
      /* el radio late con la música */
      b.r = b.r0 * (1 + d.graves * 0.35) *
            (1 + Math.sin(this.t * (1.2 + b.vel * C.vel) + b.fase) * 0.07);
      /* que no se salga del bote ni del líquido */
      const ancho = semiArriba + (semiAbajo - semiArriba) *
                    ((b.y - techo) / (fondo - techo));
      b.x = Math.max(cx - ancho + b.r * 0.5, Math.min(cx + ancho - b.r * 0.5, b.x));
      if (b.y < nivelLiquido + b.r * 0.3) { b.y = nivelLiquido + b.r * 0.3; b.vy *= -0.4; }
      if (b.y > fondo - b.r * 0.3) { b.y = fondo - b.r * 0.3; b.vy *= -0.6; }
    }

    /* --- sin WebGL: la lámpara dibujada en canvas 2D --- */

    /* --- la habitación oscura, con el calor de la bombilla abajo --- */
    g.clearRect(0, 0, w, h);
    const sala = g.createLinearGradient(0, 0, 0, h);
    sala.addColorStop(0, C.sala[0]);
    sala.addColorStop(0.6, C.sala[1]);
    sala.addColorStop(1, C.sala[2]);
    g.fillStyle = sala;
    g.fillRect(0, 0, w, h);

    const bombilla = g.createRadialGradient(cx, fondo, 10, cx, fondo,
                                            Math.max(w, h) * 0.55);
    bombilla.addColorStop(0, 'rgba(' + C.bombilla[0] + ',' + C.bombilla[1] +
                               ',' + C.bombilla[2] + ',' +
                               (0.30 + d.nivel * 0.35) + ')');
    bombilla.addColorStop(0.45, 'rgba(' + C.bombilla[0] + ',' + C.bombilla[1] +
                                 ',' + C.bombilla[2] + ',' +
                                 (0.10 + d.nivel * 0.12) + ')');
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
    /* El líquido lleva una rampa SUAVE (seis paradas): con tres se veían
       escalones, líneas horizontales de dibujo, y Albert lo llamó «robótico»
       (04/12/2026). */
    const liquido = g.createLinearGradient(0, nivelLiquido, 0, fondo);
    liquido.addColorStop(0, C.liquido[0]);
    liquido.addColorStop(0.25, C.liquido[0]);
    liquido.addColorStop(0.55, C.liquido[1]);
    liquido.addColorStop(0.8, C.liquido[2]);
    liquido.addColorStop(1, C.liquido[3]);
    g.fillStyle = liquido;
    g.fillRect(0, nivelLiquido, w, fondo - nivelLiquido);

    /* la cera del fondo: la masa hirviendo, siempre encendida */
    const masa = g.createRadialGradient(cx, fondo, 10, cx, fondo, semiAbajo * 1.5);
    masa.addColorStop(0, 'rgba(' + C.colores[0][0] + ',' + C.colores[0][1] + ',' +
                           C.colores[0][2] + ',' + (0.55 + d.nivel * 0.35) + ')');
    masa.addColorStop(0.5, 'rgba(' + C.colores[1][0] + ',' + C.colores[1][1] + ',' +
                             C.colores[1][2] + ',0.35)');
    masa.addColorStop(1, 'rgba(' + C.colores[1][0] + ',' + C.colores[1][1] + ',' +
                           C.colores[1][2] + ',0)');
    g.fillStyle = masa;
    g.fillRect(cx - semiAbajo * 1.6, fondo - semiAbajo, semiAbajo * 3.2,
               semiAbajo * 2);
    /* La cera de VERDAD no es una esfera perfecta: se estira y se deforma
       al subir, es translúcida (se ve el líquido detrás) y tiene un brillo
       en el borde de arriba. Así dejó de parecer un dibujo de círculos
       (Albert, 04/12/2026: «líneas muy artificiales y robóticas»). */
    g.globalCompositeOperation = 'lighter';
    for (const b of cera) {
      const col = mezcla(C.colores[0], C.colores[C.colores.length - 1], 1 - b.temp);
      const R = (col[0] | 0), G = (col[1] | 0), B = (col[2] | 0);
      /* el contorno: un círculo con ondas, que respira con la música */
      const puntas = 14;
      const ondas = (a) =>
        Math.sin(a * 3 + this.t * b.vel + b.fase) * 0.11 +
        Math.sin(a * 5 - this.t * b.vel * 0.7 + b.fase) * 0.05;
      g.beginPath();
      for (let i = 0; i <= puntas; i++) {
        const a = (i / puntas) * Math.PI * 2;
        const r = b.r * (1 + ondas(a) * (1 + d.nivel * 0.6));
        const x = b.x + Math.cos(a) * r, y = b.y + Math.sin(a) * r;
        if (i === 0) g.moveTo(x, y); else g.lineTo(x, y);
      }
      g.closePath();
      /* translúcida: clarito por el borde, densa por el centro */
      const grd = g.createRadialGradient(b.x, b.y, b.r * 0.10, b.x, b.y, b.r);
      grd.addColorStop(0, 'rgba(' + R + ',' + G + ',' + B + ',' +
                            (0.55 + d.nivel * 0.25) + ')');
      grd.addColorStop(0.45, 'rgba(' + R + ',' + G + ',' + B + ',0.42)');
      grd.addColorStop(0.82, 'rgba(' + R + ',' + G + ',' + B + ',0.14)');
      grd.addColorStop(1, 'rgba(' + R + ',' + G + ',' + B +
                            ',0)');
      g.fillStyle = grd;
      g.fill();
      /* el brillo de la cera: un reflejo pequeñito arriba, como el vidrio */
      const hr = b.r * 0.30;
      const hx = b.x - b.r * 0.28, hy = b.y - b.r * 0.34;
      const bril = g.createRadialGradient(hx, hy, 1, hx, hy, hr);
      bril.addColorStop(0, 'rgba(255,244,225,' + (0.30 + d.nivel * 0.20) + ')');
      bril.addColorStop(1, 'rgba(255,244,225,0)');
      g.fillStyle = bril;
      g.beginPath();
      g.arc(hx, hy, hr, 0, Math.PI * 2);
      g.fill();
    }
    g.globalCompositeOperation = 'source-over';

    /* el brillo de la superficie del líquido */
    g.strokeStyle = 'rgba(255,235,200,' + (0.25 + d.nivel * 0.25) + ')';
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
    luz.addColorStop(0.4, 'rgba(' + C.bombilla[0] + ',' + C.bombilla[1] + ',' +
                           C.bombilla[2] + ',' + (0.30 + d.nivel * 0.25) + ')');
    luz.addColorStop(1, 'rgba(' + C.bombilla[0] + ',' + C.bombilla[1] + ',' +
                         C.bombilla[2] + ',0)');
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
     píxeles, cuando ya se sabe el tamaño de la lona. Cada variedad guarda
     su cera aparte, con su tamaño y su cuenta. */
  ceraNacer(h, variante) {
    const C = LAMPARAS[variante] || LAMPARAS.clasica;
    const n = C.cera;
    const fuera = [];
    for (let i = 0; i < n; i++) {
      fuera.push({
        fx: (i % 2 ? 0.30 : -0.30) + (Math.random() - 0.5) * 0.25,
        fy: 0.10 + (i / n) * 0.80,
        x: 0, y: 0, puesta: false,
        r0: h * (C.rMin + Math.random() * (C.rMax - C.rMin)),
        vy: (Math.random() - 0.5) * 8,
        vel: 0.4 + Math.random() * 0.8,
        fase: Math.random() * Math.PI * 2,
        temp: 1,
      });
    }
    return fuera;
  }

  /* ============ LAS CUATRO OPCIONES PARA LA VISTA «A» ============
     Albert no puede elegir sin verlas (04/12/2026), así que están las cuatro
     montadas como vistas del modo disco. Cuando elija una, las otras tres se
     van y la elegida se queda con su nombre de siempre. */





  /* FLOCOS: la carátula de la canción, REDONDA dentro del círculo de
     hielo, y los copos caen por TODO el panel encima de ella (Albert,
     23/12/2026: «la caratula ha d'estar en rodó dins del cercle»). */
  escCopos(d, dt) {
    const g = this.ctx, w = this.w, h = this.h;
    g.clearRect(0, 0, w, h);
    const fondo = g.createRadialGradient(w / 2, h * 0.42, 10, w / 2, h * 0.42,
                                         Math.max(w, h) * 0.72);
    fondo.addColorStop(0, '#161226');
    fondo.addColorStop(1, '#06050c');
    g.fillStyle = fondo;
    g.fillRect(0, 0, w, h);
    /* velo frío de invierno sobre el fondo, y la nieve se lee */
    const frio = g.createLinearGradient(0, 0, 0, h);
    frio.addColorStop(0, 'rgba(40,60,140,.22)');
    frio.addColorStop(1, 'rgba(10,16,48,.42)');
    g.fillStyle = frio;
    g.fillRect(0, 0, w, h);
    /* la carátula en rodó dins del cercle de gel, gran i nítida, amb
       la neu caient per sobre. El cercle sencer hi cap, sense tallar. */
    this.caratulaEnCirculo(w / 2, h * 0.42,
                           Math.min(w * 0.36, h * 0.27) *
                           (1 + (d ? d.graves : 0) * 0.02),
                           d, 'rgba(190,220,255,0.95)',
                           'rgba(150,190,255,0.8)');
    /* los copos: nacen ARRIBA y caen por toda la escena, más con los
       agudos; tamaños variados para que haya profundidad */
    if (Math.random() < 0.30 + (d ? d.agudos : 0) * 0.6) {
      const blanco = [[255, 255, 255], [224, 236, 255], [186, 210, 255],
                      [214, 198, 255]];
      this.nuevaGota(Math.random() * w, -12,
                     (Math.random() - 0.5) * 26,
                     30 + Math.random() * 70 * (1 + (d ? d.nivel : 0)),
                     1.8 + Math.random() * 4.2,
                     blanco[Math.floor(Math.random() * blanco.length)]);
    }
    this.gotasDibujar(dt, 0.55);          /* la gravedad de toda la vida: caen */
    /* Centelleos con profundidad: cruces de luz que laten por toda la
       escena, deterministas y baratas (sin blur). */
    for (let i = 0; i < 34; i++) {
      const px = ((i * 137.5) % 100) / 100 * w;
      const py = ((i * 89.3 + this.t * (7 + (i % 4) * 3)) % 100) / 100 * h;
      const brillo = 0.30 + 0.60 * Math.abs(Math.sin(this.t * 1.6 + i * 1.7));
      const brazo = 3.5 + (i % 3) * 3;
      g.strokeStyle = 'rgba(225,238,255,' + brillo + ')';
      g.lineWidth = 1.3;
      g.beginPath();
      g.moveTo(px - brazo, py); g.lineTo(px + brazo, py);
      g.moveTo(px, py - brazo); g.lineTo(px, py + brazo);
      g.stroke();
    }
    /* la nieve acumulada abajo: dos lomas suaves que cierran la escena */
    for (let k = 0; k < 2; k++) {
      g.beginPath();
      g.moveTo(0, h);
      for (let x = 0; x <= w; x += Math.max(4, w / 40)) {
        const y = h * (0.93 - k * 0.035)
          + Math.sin((x / w) * Math.PI * (1.6 + k) + k * 2.1) * h * 0.016;
        g.lineTo(x, y);
      }
      g.lineTo(w, h);
      g.closePath();
      g.fillStyle = k ? 'rgba(235,242,255,.30)' : 'rgba(220,232,255,.16)';
      g.fill();
    }
  }

  /* ---------- el bucle ---------- */
  dibujar(dt) {
    const d = this.leer();
    const escena = ESCENAS[this.escena] ? ESCENAS[this.escena].id : 'copos';
    if (escena === 'cubo') this.escCubo(d, dt);
    else if (escena === 'lava') this.escLava(d, dt);
    else if (escena === 'copos') this.escCopos(d, dt);
    else if (escena === 'lampara') this.escLampara(d, dt, 'clasica');
    else if (escena === 'lampara-burbuja') this.escLampara(d, dt, 'burbuja');
    else if (escena === 'lampara-volcan') this.escLampara(d, dt, 'volcan');
    else this.escRueda(d, dt);
  }
}