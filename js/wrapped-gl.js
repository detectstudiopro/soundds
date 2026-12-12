/* ============================================================
   SoundDS — MOTOR DE ESCENAS del «Wrapped» (WebGL)
   ============================================================
   Nada de líneas ni formas planas: aquí todo es luz. Un sombreador por
   escena, con raymarching volumétrico, campo de partículas, iridiscencia de
   película fina y post-proceso (bloom, grano de película, viñeta, aberración
   cromática y tonemapping). Cada escena se mueve con el TIEMPO y, si hay
   datos, con lo que cuenta la tarjeta.

   Sin librerías y sin coste: WebGL1 a pelo, tres pasadas (escena → bloom →
   composite). Si el navegador no da WebGL, el visor se queda con un fondo
   degradado: la tarjeta se lee igual.

   Uso:

       const m = new WrappedGL(canvas);
       m.arrancar();
       m.escena = 1;          // 1 nébula · 2 vinilo · 3 iridiscencia
       m.dato('artista', 'Coldplay');   // si se quiere, reacciona
   ============================================================ */

const VERT = `
attribute vec2 a_pos;
varying vec2 v_uv;
void main() {
  v_uv = vec2(a_pos.x * 0.5 + 0.5, 0.5 - a_pos.y * 0.5);
  gl_Position = vec4(a_pos, 0.0, 1.0);
}`;

/* ---------- ruido y utilidades compartidas ---------- */
const RUIDO = `
float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}
float hash13(vec3 p) {
  p = fract(p * 0.1031);
  p += dot(p, p.yzx + 33.33);
  return fract((p.x + p.y) * p.z);
}
/* ruido suave (value noise) en 2D */
float ruido(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  float a = hash(i), b = hash(i + vec2(1.0, 0.0));
  float c = hash(i + vec2(0.0, 1.0)), d = hash(i + vec2(1.0, 1.0));
  return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
/* fbm: el que da las nubes y las nebulosas */
float fbm(vec2 p) {
  float s = 0.0, a = 0.5;
  for (int i = 0; i < 6; i++) {
    s += a * ruido(p);
    p = p * 2.02 + vec2(1.7, 9.2);
    a *= 0.5;
  }
  return s;
}
/* fbm de CRESTAS (ridged): en lugar de nubes da HEBRAS de gas con
   filamentos definidos, que es lo que hace que una nebulosa parezca real
   y no una mancha difusa. */
float ridge(vec2 p) {
  float s = 0.0, a = 0.5;
  for (int i = 0; i < 5; i++) {
    float n = 1.0 - abs(ruido(p) * 2.0 - 1.0);
    s += a * n * n;
    p = p * 2.07 + vec2(3.1, 7.7);
    a *= 0.52;
  }
  return s;
}
float fbm3(vec3 p) {
  float s = 0.0, a = 0.5;
  for (int i = 0; i < 5; i++) {
    s += a * hash13(floor(p * 4.0 + float(i))) * 0.25;
    p = p * 1.9 + 0.13;
    a *= 0.55;
  }
  return s;
}
`;

/* ---------- la escena ---------- */
const FRAG_ESCENA = `
precision highp float;
varying vec2 v_uv;
uniform vec2  u_res;
uniform float u_t;          /* tiempo en segundos */
uniform float u_nivel;      /* 0..1, por si un día suena con la música */
uniform float u_escena;     /* 1 nébula · 2 vinilo · 3 iridiscencia */
uniform vec3  u_colorA;     /* color principal de la tarjeta */
uniform vec3  u_colorB;     /* color secundario */
` + RUIDO + `

const vec3 LUZ = vec3(1.0, 0.96, 0.94);

/* Campo de estrellas: tres capas de puntos con profundidad. */
float estrellas(vec2 p, float escala, float brillo) {
  vec2 q = p * escala;
  vec2 id = floor(q);
  vec2 f = fract(q) - 0.5;
  float s = 0.0;
  for (int j = -1; j <= 1; j++) {
    for (int i = -1; i <= 1; i++) {
      vec2 c = vec2(float(i), float(j));
      vec2 o = vec2(hash(id + c), hash(id + c + 7.3)) - 0.5;
      float d = length(f - c - o * 0.7);
      float mag = pow(hash(id + c + 3.1), 22.0);
      /* el parpadeo: cada estrella late a su ritmo */
      float parp = 0.65 + 0.35 * sin(u_t * (0.6 + hash(id + c) * 2.4) + hash(id + c) * 30.0);
      s += mag * parp * brillo * exp(-d * d * 90.0);
    }
  }
  return s;
}

/* Rayos de luz volumétrica: se pasean 24 pasos por un cono de polvo. */
float rayos(vec2 p, float ang, float ancho, float intensidad) {
  float s = 0.0;
  for (int i = 0; i < 24; i++) {
    float d = float(i) / 24.0;
    vec2 q = p * (1.0 - d * 0.55);
    /* el polvo se mueve: nubes que atraviesan el rayo */
    float n = ridge(q * 2.6 + vec2(u_t * 0.05, -u_t * 0.035) + d * 1.5);
    float haz = exp(-pow((q.y - 0.15) * 3.2, 2.0)) *
                smoothstep(0.25, 0.75, n);
    s += haz * (1.0 - d) * intensidad;
  }
  return s / 24.0 * 2.6;
}

void main() {
  vec2 p = v_uv;
  vec2 q = (p * 2.0 - 1.0);
  q.x *= u_res.x / u_res.y;
  vec3 col = vec3(0.0);

  /* ================= 1 · LA NÉBULA ================= */
  if (u_escena < 1.5) {
    float r = length(q);
    /* filamentos de gas: TRES capas de crestas encadenadas (grueso × medio
       × fino) y ESTIRADAS en distinto eje. Multiplicar capas estiradas es lo
       que hace hebras largas y orientadas, no burbujas: sin anisotropia el
       ruido siempre cae en manchas redondas. */
    vec2 w1 = q * 3.2 + vec2(u_t * 0.022, u_t * -0.013);
    float n1 = ridge(w1 + ridge(w1 * 0.8) * 1.2);
    vec2 w2 = q * vec2(8.0, 3.2) - vec2(u_t * 0.016, u_t * 0.010) + 5.0;
    float n2 = ridge(w2);
    float fino = ridge(q * vec2(20.0, 8.0) + vec2(u_t * 0.008, 0.0));
    float gas = pow(n1, 2.5) * (0.45 + 0.85 * n2) * (0.55 + 0.75 * fino);
    /* la nebulosa VIVE en el centro; el borde del marco queda a oscuras */
    gas *= 1.0 - smoothstep(0.45, 1.85, r);
    vec3 neb = mix(u_colorA, u_colorB, clamp(n1 * 1.4, 0.0, 1.0));
    /* las crestas más densas QUEMAN a luz blanca: núcleo caliente */
    neb = mix(neb, LUZ, pow(clamp(gas * 1.8, 0.0, 1.0), 3.0) * 0.80);
    col += neb * gas * 0.95;
    /* el núcleo: punto de luz pequeño, no un foco que inunde todo */
    col += LUZ * (exp(-r * 6.0) * 0.90 + exp(-r * 3.4) * 0.10);
    /* rayos volumétricos que barren el polvo */
    col += LUZ * rayos(q, 0.0, 0.4, 0.55 + u_nivel * 0.45) * 0.30 *
           (0.55 + 0.45 * exp(-r * 0.9));
    /* estrellas de fondo, tres capas */
    col += vec3(0.85, 0.9, 1.0) * (estrellas(q * 0.7, 3.0, 0.9) * 0.30 +
                                   estrellas(q * 0.7 + 11.0, 6.0, 0.6) * 0.20 +
                                   estrellas(q * 0.7 + 23.0, 13.0, 0.35) * 0.14);
    /* velo oscuro en las esquinas: la mirada va al centro */
    col *= 1.0 - 0.55 * smoothstep(0.35, 1.35, r);
    /* CIELO NEGRO: sin esto el fondo gris mata el contraste de la luz */
    col += vec3(0.010, 0.008, 0.020);
  }

  /* ================= 2 · EL VINILO ================= */
  else if (u_escena < 2.5) {
    /* disco en el centro, con su surco y su brillo */
    float r = length(q);
    float disco = smoothstep(1.02, 1.0, r);
    float giro = u_t * 0.35;
    float ang = atan(q.y, q.x) + giro;
    /* surcos concéntricos que giran */
    float surcos = 0.5 + 0.5 * sin(r * 190.0 + ang * 2.0);
    /* rayas finas de desgaste, todas distintas */
    float rayas = hash13(vec3(floor(r * 320.0), floor(ang * 12.0), 1.0));
    /* brillo anisótropo: una franja de luz que barre el disco */
    float franja = exp(-pow((q.x * 0.7 + q.y * 1.2) * 2.1, 2.0));
    /* la etiqueta del centro, de color de la tarjeta */
    float etiqueta = smoothstep(0.34, 0.33, r);
    vec3 base = vec3(0.02, 0.02, 0.03);
    vec3 plastico = base + surcos * 0.035 + rayas * 0.05;
    plastico += LUZ * franja * (0.16 + 0.10 * surcos) * disco;
    /* reflejo del ambiente: la nebulosa se ve en el vinilo */
    plastico += u_colorA * (0.10 + 0.12 * fbm(vec2(ang * 0.6, r * 2.5))) * disco;
    col += plastico;
    /* la etiqueta del centro, con el color de la tarjeta */
    col = mix(col, u_colorB * (0.55 + 0.45 * fbm(q * 3.0)), etiqueta);
    /* el agujero central */
    col = mix(col, vec3(0.01), smoothstep(0.05, 0.045, r));
    /* el brillo que rebota en el suelo */
    col += u_colorA * exp(-pow((r - 1.35) * 3.0, 2.0)) * 0.10;
    /* y la misma nebulosa de fondo, más tenue */
    float rb = length(q);
    float n2 = fbm(q * 1.3 + u_t * 0.03);
    col += mix(u_colorA, u_colorB, n2) * pow(n2, 1.7) * 0.22 * (1.15 - rb * 0.4);
    col += LUZ * exp(-rb * 2.2) * 0.22;
    col += vec3(0.025, 0.02, 0.05);
  }

  /* ================= 3 · EL PODIO ================= */
  /* Tres discos apilados, inclinados, girando cada uno a su velocidad:
     el top 5 de la tarjeta, pero de verdad (plastico, surcos, etiqueta
     de color y reflejo que barre). Reutiliza el aspect de «vinilo». */
  else if (u_escena < 3.5) {
    vec3 colp = vec3(0.008, 0.007, 0.016);
    /* estrellas detras del podio */
    colp += vec3(1.0) * estrellas(q * 0.9 + 3.0, 4.0, 0.7) * 0.30;
    for (int k = 0; k < 3; k++) {
      float f = float(k);
      /* giro propio: el de arriba gira mas lento */
      float giro = u_t * (0.30 - f * 0.07) + f * 2.0;
      /* centro del disco: apilados hacia arriba */
      vec2 cen = q - vec2(0.0, -0.62 + f * 0.40);
      /* inclinacion: se aplana en vertical (elipse) */
      vec2 pq = vec2(cen.x, cen.y * 0.34);
      float pr = length(pq);
      float R = 1.02 - f * 0.13;
      float disco = smoothstep(R, R - 0.014, pr);
      float ang = atan(cen.y / 0.34, cen.x) + giro;
      /* surcos concentricos, como el vinilo */
      float surcos = 0.5 + 0.5 * sin(pr * 150.0 - ang * 1.5);
      vec3 vinilo = vec3(0.02, 0.02, 0.024) + surcos * 0.032;
      /* brillo: una franja barre cada disco */
      float franja = exp(-pow((pq.x * 0.6 + pq.y * 1.4 + f * 0.3) * 2.4, 2.0));
      vinilo += LUZ * franja * (0.14 + 0.10 * surcos) * disco;
      /* el plastico devuelve el color de la tarjeta */
      vinilo += mix(u_colorA, u_colorB, f / 2.0) * (0.06 + 0.10 * surcos) * disco;
      colp = mix(colp, vinilo, disco);
      /* la etiqueta del centro, con su color */
      vec3 et = mix(u_colorA, u_colorB, f / 2.0);
      colp = mix(colp, et * (0.55 + 0.35 * surcos),
                 smoothstep(0.33, 0.32, pr));
      /* el agujero central */
      colp = mix(colp, vec3(0.004), smoothstep(0.045, 0.04, pr));
      /* sombra del disco sobre el de abajo */
      colp *= 1.0 - 0.30 * (1.0 - disco) * smoothstep(0.0, R, pr) * 0.5;
    }
    /* halo de luz detras de la pila */
    colp += mix(u_colorA, u_colorB, 0.5) *
            exp(-length(q - vec2(0.0, 0.05)) * 2.0) * 0.10;
    col += colp + vec3(0.010, 0.009, 0.020);
  }

  /* ================= 4 · IRIDISCENCIA ================= */
  else {
    /* lámina arrugada: los pliegues son crestas ESTIRADAS, no burbujas */
    vec2 w1 = q * 2.4 + vec2(u_t * 0.03, u_t * -0.02);
    float pl = ridge(w1 * 1.5 + ridge(w1) * 0.9);
    float d1 = fbm(w1 * 0.45 + u_t * 0.04);
    /* solo hay película donde la lámina se arruga: el resto, fondo negro */
    float lamina = smoothstep(0.18, 0.62, pl);
    /* el ESPESOR manda el color, y cambia con la fase de la luz */
    float fase = pl * 3.4 + d1 * 1.6 + u_t * 0.22;
    float espesor = 0.5 + 0.5 * sin(fase);
    /* interferencia de película fina: varias vueltas de fase, colores
       que se recorren enteros según el espesor */
    vec3 t1 = vec3(0.35, 0.55, 0.95);
    vec3 t2 = vec3(0.95, 0.35, 0.65);
    vec3 t3 = vec3(0.98, 0.75, 0.35);
    vec3 iris = t1 * pow(espesor, 0.7) + t2 * pow(1.0 - espesor, 1.3);
    iris = mix(iris, t3, pow(espesor * (1.0 - espesor) * 4.0, 2.0));
    iris = mix(iris, u_colorA, 0.30);
    /* relieve: las normales salen del PROPIO pliegue */
    float e = 0.02;
    float hx = ridge((w1 + vec2(e, 0.0)) * 1.5) - pl;
    float hy = ridge((w1 + vec2(0.0, e)) * 1.5) - pl;
    vec3 n = normalize(vec3(-hx * 3.0, -hy * 3.0, 0.45));
    vec3 v = normalize(vec3(q * 0.35, 1.0));
    /* especular duro: el reflejo solo cae en las crestas de la lámina */
    vec3 l = normalize(vec3(-0.5, 0.7, 0.9));
    float espec = pow(max(dot(reflect(-v, n), l), 0.0), 48.0);
    /* Fresnel: la lámina vista de canto devuelve más color */
    float fres = pow(1.0 - max(dot(n, v), 0.0), 3.0);
    /* volumen: la luz entra en el material y sale teñida */
    float subsuperficie = pow(max(dot(n, LUZ * vec3(0.0, -1.0, 1.0)), 0.0), 2.0);
    col += iris * lamina * (0.30 + 0.45 * subsuperficie);
    col += iris * fres * lamina * 0.85;
    col += LUZ * espec * lamina * (0.50 + u_nivel * 0.30);
    /* partículas que flotan sobre la superficie */
    col += vec3(1.0) * estrellas(q * 1.1 + u_t * 0.02, 5.0, 0.5) * 0.4;
    col += vec3(0.012, 0.010, 0.022);
  }

  /* ni quemar las luces ni empastar las sombras */
  col = max(col, vec3(0.0));
  gl_FragColor = vec4(col, 1.0);
}
`;

/* ---------- bloom: pasa lo brillante y lo difumina ---------- */
const FRAG_BLOOM = `
precision highp float;
varying vec2 v_uv;
uniform sampler2D u_tex;
uniform vec2 u_dir;       /* dirección del difuminado, en píxeles */
void main() {
  /* 9 tomas en cruz: bastante para un brillo suave y barato */
  vec3 s = vec3(0.0);
  float total = 0.0;
  for (int i = -4; i <= 4; i++) {
    float w = exp(-float(i * i) / 8.0);
    s += texture2D(u_tex, v_uv + u_dir * float(i)).rgb * w;
    total += w;
  }
  s /= total;
  /* umbral: solo lo muy brillante hace bloom */
  float lum = dot(s, vec3(0.2126, 0.7152, 0.0722));
  float k = smoothstep(0.55, 1.3, lum);
  gl_FragColor = vec4(s * k, 1.0);
}
`;

/* ---------- composite: mezcla, tonemapping, grano, viñeta ---------- */
const FRAG_POST = `
precision highp float;
varying vec2 v_uv;
float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}
uniform sampler2D u_escena;
uniform sampler2D u_bloom;
uniform vec2  u_res;
uniform float u_t;
uniform float u_bloomF;
void main() {
  vec3 c = texture2D(u_escena, v_uv).rgb;
  /* aberración cromática mínima en los bordes: lente de verdad */
  float r = length(v_uv - 0.5);
  vec2 dir = (v_uv - 0.5) * 0.0022 * r;
  c.r = mix(c.r, texture2D(u_escena, v_uv + dir).r, 0.85);
  c.b = mix(c.b, texture2D(u_escena, v_uv - dir).b, 0.85);
  c += texture2D(u_bloom, v_uv).rgb * u_bloomF * 0.55;
  /* tonemapping filmico (ACES aproximado) */
  c *= 0.16;
  c = max(vec3(0.0), c);
  vec3 x = c * 2.35;
  c = (x * (2.35 * x + 0.09)) / (x * (2.35 * x + 0.5) + 0.09);
  /* grano de película: quieto, no como nieve digital */
  float g = hash(v_uv * u_res + u_t * 60.0);
  c += (g - 0.5) * 0.022;
  /* viñeta suave */
  c *= 1.0 - 0.85 * pow(r * 1.25, 2.0);
  gl_FragColor = vec4(pow(max(c, vec3(0.0)), vec3(1.0 / 2.2)), 1.0);
}
`;

export class WrappedGL {
  constructor(canvas) {
    this.canvas = canvas;
    this.escena = 1;
    this.nivel = 0;
    this.colorA = [0.42, 0.20, 0.62];   /* violeta */
    this.colorB = [1.00, 0.18, 0.53];   /* rosa */
    this.listo = false;
    /* `preserveDrawingBuffer` hace falta para poder COMPARTIR la tarjeta como
       imagen y para mirar los píxeles en las pruebas: sin él, el navegador
       vacía el lienzo justo después de dibujarlo. */
    const gl = canvas.getContext('webgl', { alpha: false,
                                            antialias: false,
                                            premultipliedAlpha: false,
                                            preserveDrawingBuffer: true })
               || canvas.getContext('experimental-webgl', {
                    alpha: false, antialias: false,
                    preserveDrawingBuffer: true });
    if (!gl) return;                    /* sin WebGL: fondo degradado */
    this.gl = gl;
    try {
      this._preparar();
      this.listo = true;
    } catch (e) {
      this.listo = false;
      window.__glError = String(e && e.message || e);
    }
  }

  _preparar() {
    const gl = this.gl;
    const prog = (fuentes) => {
      const p = gl.createProgram();
      fuentes.forEach(([tipo, src]) => {
        const s = gl.createShader(tipo);
        gl.shaderSource(s, src);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
          throw new Error(gl.getShaderInfoLog(s));
        }
        gl.attachShader(p, s);
      });
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
        throw new Error(gl.getProgramInfoLog(p));
      }
      return p;
    };
    this.pEscena = prog([[gl.VERTEX_SHADER, VERT],
                         [gl.FRAGMENT_SHADER, FRAG_ESCENA]]);
    this.pBloom = prog([[gl.VERTEX_SHADER, VERT],
                        [gl.FRAGMENT_SHADER, FRAG_BLOOM]]);
    this.pPost = prog([[gl.VERTEX_SHADER, VERT],
                       [gl.FRAGMENT_SHADER, FRAG_POST]]);

    /* un cuadro que ocupa todo */
    this.buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    gl.bufferData(gl.ARRAY_BUFFER,
                  new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]),
                  gl.STATIC_DRAW);
    for (const p of [this.pEscena, this.pBloom, this.pPost]) {
      const a = gl.getAttribLocation(p, 'a_pos');
      gl.enableVertexAttribArray(a);
      gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    }
    /* las texturas: escena a pantalla completa y bloom a un cuarto */
    this.texEscena = this._textura();
    this.texBloom = this._textura();
    this.fboEscena = gl.createFramebuffer();
    this.fboBloom = gl.createFramebuffer();
    this.res = [1, 1];
    this.start = performance.now();
    /* tiempo forzado: cuando se GRABA el video, el motor dibuja con el
       tiempo que le digo yo y no con el reloj, para que los fotogramas
       salgan iguales siempre (05/12/2026). */
    this.tForzado = null;
  }

  _textura() {
    const gl = this.gl;
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }

  medir() {
    const c = this.canvas;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.max(1, Math.round((c.clientWidth || 320) * dpr));
    const h = Math.max(1, Math.round((c.clientHeight || 320) * dpr));
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    this.res = [w, h];
  }

  /* Colores de la tarjeta, en 0..1. */
  colores(a, b) {
    this.colorA = a;
    this.colorB = b;
    if (this.listo) this.dibujar();     /* que se vea al momento */
  }

  /* Poner la escena vuelve a pintar: cambiar de tarjeta no puede dejar un
     cuadro de más. */
  /* Fijar el tiempo a mano (grabacion de video): null = volver al reloj. */
  tiempo(t) { this.tForzado = (t === null ? null : Number(t)); }

  ponerEscena(n) {
    this.escena = n;
    if (this.listo) this.dibujar();
  }

  arrancar() {
    if (!this.listo) return;
    this.medir();
    const bucle = () => {
      this.raf = requestAnimationFrame(bucle);
    /* Un cuadro YA: si el navegador tiene la pestaña en segundo plano (o la
       ventana sin foco), rAF no dispara y la lona se quedaría negra para
       siempre (Albert, 04/12/2026). */
    this.dibujar();
      const c = this.canvas;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      if (c.clientWidth * dpr !== this.res[0] ||
          c.clientHeight * dpr !== this.res[1]) this.medir();
      this.dibujar();
    };
    this.raf = requestAnimationFrame(bucle);
  }

  parar() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = null;
  }

  dibujar() {
    if (!this.listo) return;
    try {
      this._pintar();
    } catch (e) {
      /* Un fallo del shader no puede dejar la pantalla negra sin más: se
         anota para poder mirarlo y se deja el último cuadro puesto. */
      window.__glDraw = String(e && e.message || e);
    }
  }

  _pintar() {
    const gl = this.gl;
    const [w, h] = this.res;
    const bw = Math.max(1, (w / 4) | 0), bh = Math.max(1, (h / 4) | 0);
    const t = this.tForzado !== null ? this.tForzado
                                   : (performance.now() - this.start) / 1000;

    /* --- pasada 1: la escena a su textura --- */
    gl.bindTexture(gl.TEXTURE_2D, this.texEscena);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA,
                  gl.UNSIGNED_BYTE, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fboEscena);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0,
                            gl.TEXTURE_2D, this.texEscena, 0);
    gl.viewport(0, 0, w, h);
    gl.useProgram(this.pEscena);
    const u = (n) => gl.getUniformLocation(this.pEscena, n);
    gl.uniform2f(u('u_res'), w, h);
    gl.uniform1f(u('u_t'), t);
    gl.uniform1f(u('u_nivel'), this.nivel);
    gl.uniform1f(u('u_escena'), this.escena);
    gl.uniform3f(u('u_colorA'), this.colorA[0], this.colorA[1], this.colorA[2]);
    gl.uniform3f(u('u_colorB'), this.colorB[0], this.colorB[1], this.colorB[2]);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);

    /* --- pasada 2: brillo + difuminado a un cuarto --- */
    gl.bindTexture(gl.TEXTURE_2D, this.texBloom);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, bw, bh, 0, gl.RGBA,
                  gl.UNSIGNED_BYTE, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.fboBloom);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0,
                            gl.TEXTURE_2D, this.texBloom, 0);
    gl.viewport(0, 0, bw, bh);
    gl.useProgram(this.pBloom);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.texEscena);
    const ub = (n) => gl.getUniformLocation(this.pBloom, n);
    gl.uniform1i(ub('u_tex'), 0);
    gl.uniform2f(ub('u_dir'), 1.0 / bw, 0.0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    gl.uniform2f(ub('u_dir'), 0.0, 1.0 / bh);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);

    /* --- pasada 3: mezcla final a pantalla --- */
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, w, h);
    gl.useProgram(this.pPost);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.texEscena);
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, this.texBloom);
    const up = (n) => gl.getUniformLocation(this.pPost, n);
    gl.uniform2f(up('u_res'), w, h);
    gl.uniform1i(up('u_escena'), 0);
    gl.uniform1i(up('u_bloom'), 1);
    gl.uniform1f(up('u_t'), t);
    gl.uniform1f(up('u_bloomF'), 0.85);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }
}