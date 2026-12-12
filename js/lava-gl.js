/* ============================================================
   SoundDS — LAVA REAL (WebGL)
   ============================================================
   La lava de las capturas no se puede dibujar con círculos: es
   un fluido. Aquí se calcula de verdad en la tarjeta gráfica con
   ruido fractal y guerra de dominios, con superficie especular,
   refracción y la carátula REAL deshaciéndose dentro.

   Sin librerías y sin coste: WebGL1 a pelo, un cuadro a pantalla
   completa y un sombreador. Si el navegador no da WebGL, la app
   sigue con la versión en canvas 2D (js/lava.js).

   Uso (desde js/app.js):

       import { LavaGL } from './lava-gl.js?v=__VERSION__';
       lavaGL = new LavaGL(canvas, analizador, audio, () => portada(c));
       lavaGL.arrancar();
   ============================================================ */

const VERT = `
attribute vec2 a_pos;
varying vec2 v_uv;
void main() {
  v_uv = vec2(a_pos.x * 0.5 + 0.5, 0.5 - a_pos.y * 0.5);
  gl_Position = vec4(a_pos, 0.0, 1.0);
}`;

/* El sombreador: TODO el aspecto de la lava está aquí. */
const FRAG = `
precision highp float;
varying vec2 v_uv;
uniform vec2  u_res;
uniform float u_t;
uniform float u_nivel;      /* 0..1 volumen general */
uniform float u_graves;
uniform float u_medios;
uniform float u_agudos;
uniform float u_disolver;   /* 0..1 cuánto se ha comido la lava a la foto */
uniform float u_vista;      /* 0 disolución · 1 anillo · 2 charco · 3 vertido
                                4 cubo · 5 marcos · 6 vinilo */
uniform sampler2D u_foto;
uniform float u_hayFoto;

/* ---------- ruido ---------- */
float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}
float ruido(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
             mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float fbm(vec2 p) {
  float s = 0.0, a = 0.5;
  for (int i = 0; i < 6; i++) { s += a * ruido(p); p *= 2.03; a *= 0.5; }
  return s;
}

/* La forma del fluido: ruido con guerra de dominios (dos capas de
   desplazamiento). Es lo que hace que parezca lava y no humo. */
float fluido(vec2 p, float t) {
  vec2 q = vec2(fbm(p + t * 0.20), fbm(p + vec2(5.2, 1.3) - t * 0.15));
  vec2 r = vec2(fbm(p + 2.4 * q + vec2(1.7, 9.2) + t * 0.12),
                fbm(p + 2.4 * q + vec2(8.3, 2.8) - t * 0.10));
  return fbm(p + 2.6 * r);
}

void main() {
  vec2 uv = v_uv;
  float ar = u_res.x / max(1.0, u_res.y);
  vec2 p = vec2(uv.x * ar, uv.y) * 3.0;
  float t = u_t;

  /* ---------- el campo de lava ---------- */
  float f = fluido(p, t);
  /* los hilos que caen: ruido estirado en vertical, empujados por los agudos */
  float hilos = fbm(vec2(p.x * 14.0, p.y * 2.6 - t * (0.7 + u_agudos * 2.6)));
  /* gotas que se desprenden: puntuos blancos que bajan con los agudos */
  float gotas = smoothstep(0.62, 0.78,
      fbm(vec2(p.x * 40.0, p.y * 3.0 - t * (1.2 + u_agudos * 4.0))));
  float alturaLava = 0.30 + 0.40 * u_nivel + 0.22 * f + 0.10 * hilos;

  /* ---------- la carátula: entera, en su cuadrado ---------- */
  vec3 colFoto = vec3(0.02, 0.02, 0.05);
  float dentroFoto = 0.0;
  vec2 dj = uv;                       /* coordenadas dentro de la foto */
  if (u_hayFoto > 0.5) {
    vec2 caja = vec2(0.62, 0.62);
    vec2 d = (uv - vec2(0.5, 0.56)) / caja + 0.5;
    dentroFoto = step(0.0, d.x) * step(d.x, 1.0) * step(0.0, d.y) * step(d.y, 1.0);
    /* la foto se ve ENTERA: se ajusta al cuadrado sin recortar */
    dj = clamp(d, 0.0, 1.0);
    colFoto = texture2D(u_foto, dj).rgb;
  }

  /* ---------- la máscara de líquido ---------- */
  float esLava = smoothstep(alturaLava, alturaLava - 0.05, uv.y + 0.10 * f);

  /* la carátula se DESHACE: su borde inferior se come con el ruido y el
     nivel de la música, y por donde pasa la lava la foto se refracta */
  float comer = u_disolver * (0.55 + 0.45 * f);
  float bordeFoto = dentroFoto * smoothstep(0.0, 0.35, uv.y + 0.05 * f);
  float fotoViva = dentroFoto * smoothstep(comer, comer - 0.25, uv.y + 0.10 * f);
  float fotoRota = dentroFoto * (1.0 - fotoViva);

  /* ---------- color de la lava ---------- */
  /* temperatura: lo de abajo y lo que más «f» tiene, más caliente */
  float calor = clamp((alturaLava - uv.y) * 1.6 + f * 0.8 + u_graves * 0.4,
                      0.0, 1.0);
  vec3 profundo  = vec3(0.35, 0.02, 0.10);
  vec3 rojo      = vec3(0.85, 0.10, 0.16);
  vec3 naranja   = vec3(1.00, 0.42, 0.08);
  vec3 amarillo  = vec3(1.00, 0.85, 0.45);
  vec3 lava = mix(profundo, rojo, smoothstep(0.0, 0.45, calor));
  lava = mix(lava, naranja, smoothstep(0.40, 0.80, calor));
  lava = mix(lava, amarillo, smoothstep(0.80, 1.0, calor));

  /* ---------- superficie especular: la normal se saca del ruido ---------- */
  float e = 0.012;
  float fx = fluido(p + vec2(e, 0.0), t) - fluido(p - vec2(e, 0.0), t);
  float fy = fluido(p + vec2(0.0, e), t) - fluido(p - vec2(0.0, e), t);
  vec3 normal = normalize(vec3(-fx * 6.0, -fy * 6.0, 1.0));
  vec3 luz = normalize(vec3(0.45, 0.75, 0.6));
  float espec = pow(max(dot(normal, luz), 0.0), 28.0);
  float difusa = max(dot(normal, luz), 0.0);
  lava += espec * vec3(1.0, 0.9, 0.8) * (0.6 + u_medios * 0.8);
  lava *= 0.75 + 0.45 * difusa;
  /* las gotas que caen brillan más: es el destello de la lava viva */
  lava += gotas * vec3(1.0, 0.55, 0.25) * (0.5 + u_agudos * 2.2) * esLava;

  /* brillo propio: la lava emite, no solo refleja */
  lava += vec3(1.0, 0.25, 0.35) * calor * (0.25 + u_nivel * 0.55);

  /* ---------- caústicas: la luz que el líquido concentra en el suelo ----
     En las capturas de referencia es lo que más «caro» hace el render: una
     red de brillos que se mueve con la superficie. */
  float caust = pow(fbm(vec2(p.x * 3.0 + t * 0.4, p.y * 6.0 - t * 0.6)), 3.0);
  vec3 caustica = vec3(1.0, 0.55, 0.75) * caust * (0.35 + u_medios * 0.9);

  /* ---------- bokeh: las burbujas y gotas suspendidas -------------------
     Círculos suaves a distintas profundidades: dan el aire de foto de estudio
     con poca profundidad de campo que tienen las imágenes de referencia. */
  float bokeh = 0.0;
  for (int i = 0; i < 3; i++) {
    float fi = float(i);
    vec2 bp = vec2(p.x * (2.0 + fi * 1.7) + fi * 7.0,
                   p.y * (2.0 + fi * 1.3) - t * (0.35 + fi * 0.18));
    vec2 celda = fract(bp) - 0.5;
    float burbuja = smoothstep(0.34, 0.0, length(celda));
    float centelleo = 0.6 + 0.4 * sin(t * (2.0 + fi) + fi * 5.0);
    bokeh += burbuja * centelleo * (0.12 + 0.05 * fi)
           * (0.4 + u_agudos * 1.6);
  }

  /* ---------- arcoíris: el reflejo de película de aceite -----------------
     Mismo principio que un CD: el ángulo decide el color. Es lo que hace que
     la lava parezca líquido real y no plástico de un color. */
  float ang = atan(normal.z, normal.x) + f * 2.0 + t * 0.3;
  vec3 iris = 0.5 + 0.5 * cos(ang * 3.0 + vec3(0.0, 2.1, 4.2));
  float capaIris = smoothstep(0.25, 0.9, espec + 0.35 * calor);

  /* ---------- mezcla ---------- */
  vec3 color;
  if (u_vista < 0.5) {
    /* disolución: la foto entera y la lava subiendo desde abajo */
    float refraccion = 0.03 * (1.0 - u_nivel);
    vec3 fotoRef = u_hayFoto > 0.5
      ? texture2D(u_foto, clamp(dj + normal.xy * refraccion * 6.0, 0.0, 1.0)).rgb
      : colFoto;
    color = mix(fotoRef, lava, esLava * 0.92);
    /* el filo donde la lava se come la foto: blanco anaranjado */
    float filo = (1.0 - fotoViva) * dentroFoto;
    color += filo * vec3(1.0, 0.55, 0.25) * (0.5 + u_agudos * 1.5);
    /* lo que se ha deshecho del todo se vuelve lava */
    color = mix(color, lava, fotoRota * 0.85);
    color *= mix(1.0, 0.25, fotoRota);
  } else if (u_vista < 1.5) {
    /* anillo: la foto redonda y la lava rodeándola, goteando por fuera */
    vec2 c = uv - vec2(0.5, 0.54);
    float dist = length(c * vec2(ar, 1.0));
    float radio = 0.30;
    float disco = smoothstep(radio, radio - 0.005, dist);
    float anillo = smoothstep(radio + 0.02, radio + 0.06, dist)
                 * smoothstep(radio + 0.20, radio + 0.10, dist);
    color = u_hayFoto > 0.5 ? texture2D(u_foto, clamp(c / radio * 0.5 + 0.5,
                                                      0.0, 1.0)).rgb
                            : vec3(0.05);
    color *= disco;
    color += lava * anillo * (0.8 + 0.6 * u_graves);
    color += lava * esLava * 0.55;
    color += lava * hilos * 0.25;
  } else if (u_vista < 2.5) {
    /* charco: la foto flota y la lava la lama desde abajo */
    float ondular = sin(uv.x * 12.0 + t * 2.0) * 0.01 * u_medios;
    vec3 foto = u_hayFoto > 0.5
      ? texture2D(u_foto, clamp(dj + vec2(0.0, ondular), 0.0, 1.0)).rgb
      : colFoto;
    color = mix(foto, lava, esLava * 0.95);
    color += (1.0 - fotoViva) * dentroFoto * vec3(1.0, 0.5, 0.2) * u_agudos * 2.0;
    /* el reflejo de la lava en el suelo */
    float suelo = smoothstep(0.16, 0.0, uv.y);
    color += lava * suelo * 0.35;
  } else if (u_vista < 3.5) {
    /* vertido: un chorro grueso que cae de arriba y salpica al aterrizar,
       como la primera captura de referencia. */
    float chorroX = 0.5 + 0.05 * sin(t * 0.8) + 0.03 * f;
    float ancho = 0.075 + 0.02 * f + 0.012 * u_graves;
    float chorro = smoothstep(ancho, ancho - 0.05, abs(uv.x - chorroX))
                 * step(uv.y, 0.82);
    /* el cuerpo del chorro se estira y se retuerce al caer */
    float torsion = sin(uv.y * 9.0 - t * 2.2) * 0.035;
    chorro *= smoothstep(ancho + 0.05, 0.0,
                         abs(uv.x - chorroX - torsion * uv.y));
    /* el charco donde aterriza, que late con los graves */
    float sueloY = 0.16 + 0.01 * sin(t * 3.0);
    float charco = smoothstep(0.34, 0.10, abs(uv.y - sueloY))
                 * smoothstep(0.05, 0.0, abs(uv.y - sueloY) + 0.12 * f);
    /* salpicadura: ondas que se alejan del punto de impacto */
    float d = length((uv - vec2(chorroX, sueloY)) * vec2(ar, 1.0));
    float ola = sin(d * 46.0 - t * 7.0) * smoothstep(0.32, 0.04, d);
    float salpica = max(0.0, ola) * smoothstep(0.30, 0.0, d);
    color = vec3(0.02, 0.01, 0.03);
    color += lava * chorro * 1.15;
    color += lava * charco * (0.85 + 0.4 * u_graves);
    color += lava * salpica * (0.8 + u_agudos * 2.4);
    color += caustica * smoothstep(0.30, 0.0, abs(uv.y - sueloY)) * 1.6;
  } else if (u_vista < 4.5) {
    /* cubo: los dados de la segunda captura, girando con la música */
    float gira = t * 0.35 + f * 1.4;
    vec2 c = uv - vec2(0.5, 0.52);
    vec2 g = vec2(c.x * cos(gira) - c.y * sin(gira), c.x * sin(gira) + c.y * cos(gira));
    g.y -= 0.02 * sin(t * 1.6);
    float lado = 0.075 + 0.02 * f + 0.01 * u_graves;
    vec2 celda = abs(fract(g / lado) - 0.5) * lado;
    float cubo = smoothstep(lado * 0.42, lado * 0.30, max(celda.x, celda.y));
    /* los que se desprenden flotan y brillan */
    float flotar = smoothstep(0.02, 0.0, length(fract(g / lado) - 0.5) - 0.22);
    color = vec3(0.02, 0.01, 0.03);
    color += lava * cubo * (0.7 + 0.5 * u_nivel);
    color += lava * flotar * (0.4 + u_agudos * 2.0);
    color += caustica * 0.9;
    color += iris * capaIris * 0.55;
  } else if (u_vista < 5.5) {
    /* marcos: los marcos que gotean de la captura, uno dentro de otro */
    float gotaAbajo = sin(uv.x * 7.0 + t) * 0.02;
    float borde = max(abs(uv.x - 0.5), abs(uv.y - 0.52 + gotaAbajo));
    float marco = smoothstep(0.30, 0.285, borde) * smoothstep(0.22, 0.25, borde);
    float marco2 = smoothstep(0.17, 0.155, borde) * smoothstep(0.10, 0.13, borde);
    float goteo = smoothstep(0.35, 0.0, abs(uv.y - 0.2))
                * smoothstep(0.02, 0.0, abs(fract(uv.x * 12.0 + t * 0.2) - 0.5) - 0.42);
    color = vec3(0.03, 0.01, 0.05);
    color += lava * (marco + marco2) * 1.1;
    color += lava * goteo * (0.5 + u_medios * 1.4);
    color += caustica * 1.2;
    color += iris * capaIris * 0.7;
  } else {
    /* vinilo: el disco que se derrite con el paisaje de fondo */
    vec2 c = uv - vec2(0.5, 0.55);
    float dist = length(c * vec2(ar, 1.0));
    float disco = smoothstep(0.30, 0.285, dist);
    float surco = smoothstep(0.115, 0.10, dist);
    float etiqueta = smoothstep(0.085, 0.07, dist);
    /* el borde se derrama hacia abajo, como la tinta de la captura */
    float derrame = smoothstep(0.30, 0.0, dist)
                  * smoothstep(0.42, 0.0, abs(uv.y + dist * 0.6 - 0.24));
    float vias = sin(dist * 90.0 + f * 6.0) * 0.5 + 0.5;
    color = vec3(0.02, 0.01, 0.03);
    /* el paisaje: el propio campo de líquido, muy oscuro al fondo */
    color += lava * 0.18 * (1.0 - disco);
    color += vec3(0.05) * vias * disco * (1.0 - etiqueta);
    color += lava * derrame * (0.9 + 0.4 * u_graves);
    color += vec3(0.9, 0.25, 0.15) * etiqueta * 1.2;
    color += caustica * smoothstep(0.4, 0.0, dist) * 1.4;
  }

  /* ---------- debajo de la lava: el fondo «húmedo» ----------
     La lava ilumina lo que tiene debajo: un reflejo difuso del color del
     fluido sobre el fondo negro. Es lo que hace que la escena tenga profundidad
     en vez de parecer un recorte. */
  float humedo = smoothstep(alturaLava + 0.30, alturaLava - 0.05,
                            uv.y + 0.10 * f);
  vec3 refl = mix(vec3(0.30, 0.02, 0.06), vec3(1.0, 0.35, 0.10),
                  clamp(calor, 0.0, 1.0));
  color += refl * humedo * 0.12 * (0.4 + u_nivel * 1.4);

  /* ---------- ambiente, bokeh y viñeta ---------- */
  color += iris * capaIris * 0.35;
  color += vec3(1.0, 0.75, 0.85) * bokeh;
  float v = distance(v_uv, vec2(0.5));
  color *= 1.0 - v * 0.55;
  color += vec3(0.35, 0.05, 0.12) * u_nivel * 0.18 *
           (1.0 - smoothstep(0.2, 0.9, v));
  gl_FragColor = vec4(color, 1.0);
}`;

export class LavaGL {
  constructor(canvas, analizador, audio, portadaDe) {
    this.canvas = canvas;
    this.analizador = analizador;
    this.audio = audio;
    this.portadaDe = portadaDe;
    this.vista = 0;
    this.t = 0;
    this.raf = null;
    this.freq = null;
    this.disolver = 0.25;
    this.gl = null;
    this.listo = false;
    this._texSrc = '';
  }

  /* ---------- arranque ---------- */
  iniciar() {
    const gl = this.canvas.getContext('webgl', { antialias: true, alpha: false })
           || this.canvas.getContext('experimental-webgl');
    if (!gl) return false;
    this.gl = gl;
    const prog = this._compilar(VERT, FRAG);
    if (!prog) return false;
    this.prog = prog;
    gl.useProgram(prog);

    /* un cuadro que cubre toda la lona */
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER,
                  new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const aPos = gl.getAttribLocation(prog, 'a_pos');
    gl.enableVertexAttribArray(aPos);
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

    this.u = {};
    for (const n of ['u_res', 'u_t', 'u_nivel', 'u_graves', 'u_medios',
                     'u_agudos', 'u_disolver', 'u_vista', 'u_foto',
                     'u_hayFoto']) {
      this.u[n] = gl.getUniformLocation(prog, n);
    }

    /* la textura con la carátula */
    this.tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    /* un píxel de relleno mientras no haya foto */
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA,
                  gl.UNSIGNED_BYTE, new Uint8Array([10, 10, 18, 255]));

    this.listo = true;
    this.medir();
    return true;
  }

  _compilar(v, f) {
    const gl = this.gl;
    const mk = (tipo, src) => {
      const s = gl.createShader(tipo);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
        console.warn('[lava GL] ' + gl.getShaderInfoLog(s));
        return null;
      }
      return s;
    };
    const sv = mk(gl.VERTEX_SHADER, v);
    const sf = mk(gl.FRAGMENT_SHADER, f);
    if (!sv || !sf) return null;
    const p = gl.createProgram();
    gl.attachShader(p, sv);
    gl.attachShader(p, sf);
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
      console.warn('[lava GL] ' + gl.getProgramInfoLog(p));
      return null;
    }
    return p;
  }

  medir() {
    const gl = this.gl;
    if (!gl) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = this.canvas.clientWidth || 320;
    const h = this.canvas.clientHeight || 320;
    this.canvas.width = Math.max(1, Math.round(w * dpr));
    this.canvas.height = Math.max(1, Math.round(h * dpr));
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    this.w = w;
    this.h = h;
  }

  /* ---------- la foto ---------- */
  _foto() {
    if (!this.portadaDe) return 0;
    let src = '';
    try { src = this.portadaDe() || ''; } catch (e) { return 0; }
    if (!src) return 0;
    if (src !== this._texSrc) {
      this._texSrc = src;
      const img = new Image();
      /* WebGL exige CORS para poder subir la foto a la tarjeta: sin esto,
         texImage2D revienta con SecurityError y no se ve la carátula. */
      img.crossOrigin = 'anonymous';
      img.onload = () => {
        const gl = this.gl;
        if (!gl) return;
        gl.bindTexture(gl.TEXTURE_2D, this.tex);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        this.hayFoto = 1;
      };
      img.onerror = () => { this.hayFoto = 0; };
      img.src = src;
    }
    return this.hayFoto || 0;
  }

  /* Las vistas, con su clave de traducción: los nombres los pone la
     aplicación (js/app.js), que es quien conoce el idioma. */
  static vistas() {
    return [
      { id: 0, clave: 'lava.disolucion' },
      { id: 1, clave: 'lava.anillo' },
      { id: 2, clave: 'lava.charco' },
      { id: 3, clave: 'lava.vertido' },
      { id: 4, clave: 'lava.cubo' },
      { id: 5, clave: 'lava.marcos' },
      { id: 6, clave: 'lava.vinilo' },
    ];
  }

  siguiente() {
    const vistas = LavaGL.vistas();
    this.vista = (this.vista + 1) % vistas.length;
    return vistas[this.vista];
  }

  /* ---------- sonido ---------- */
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
      const media = (d, h2) => {
        let s = 0;
        for (let i = d; i < h2 && i < f.length; i++) s += f[i];
        return s / Math.max(1, Math.min(h2, f.length) - d);
      };
      graves = media(0, tercio) / 255;
      medios = media(tercio, tercio * 2) / 255;
      agudos = media(tercio * 2, f.length) / 255;
      nivel = (graves + medios + agudos) / 3;
    }
    return { nivel, graves, medios, agudos };
  }

  /* ---------- dibujo ---------- */
  dibujar(dt) {
    const gl = this.gl;
    if (!gl || !this.listo) return;
    const d = this.leer();
    this.t += dt * (0.6 + d.nivel * 0.8);
    /* la lava va comiéndose la foto poco a poco, y vuelve a empezar */
    this.disolver = Math.min(1, this.disolver + dt * 0.02 * (0.4 + d.nivel));

    gl.useProgram(this.prog);
    gl.uniform2f(this.u.u_res, this.canvas.width, this.canvas.height);
    gl.uniform1f(this.u.u_t, this.t);
    gl.uniform1f(this.u.u_nivel, d.nivel);
    gl.uniform1f(this.u.u_graves, d.graves);
    gl.uniform1f(this.u.u_medios, d.medios);
    gl.uniform1f(this.u.u_agudos, d.agudos);
    gl.uniform1f(this.u.u_disolver, this.disolver);
    gl.uniform1f(this.u.u_vista, this.vista);
    gl.uniform1f(this.u.u_hayFoto, this._foto());
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.uniform1i(this.u.u_foto, 0);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  arrancar() {
    if (this.raf) return;
    if (!this.listo && !this.iniciar()) return false;
    let ultimo = 0;
    const bucle = (ts) => {
      this.raf = requestAnimationFrame(bucle);
      const dt = ultimo ? Math.min(0.06, (ts - ultimo) / 1000) : 0.016;
      ultimo = ts;
      if (this.canvas.clientWidth !== this.w
          || this.canvas.clientHeight !== this.h) this.medir();
      this.dibujar(dt);
    };
    this.raf = requestAnimationFrame(bucle);
    return true;
  }

  parar() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = null;
  }
}