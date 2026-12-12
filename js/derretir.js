/* SoundDS — LA CARÁTULA QUE SE DESHACE (estilo Dalí).
 *
   Lo que pidió Albert (01/12/2026): «que se viera que la carátula se deshace,
   al estilo un cuadro de Dalí, en movimiento, con diferentes imágenes, como
   las que te pasé. No que se vea algo fijo y detrás o delante la carátula:
   que fuera la carátula dinámica que hace algo la PROPIA carátula».

   Cómo funciona, en corto:
     · la carátula se dibuja en franjas verticales;
     · cada franja se ESTRIRA hacia abajo con su propio retardo y su propia
       velocidad, como algo que se escurre (los relojes de Dalí);
     · la parte de abajo se destensa más que la de arriba: el goteo crece
       hacia el borde inferior;
     · cada pocos segundos entra OTRA carátula en fundido, y la mezcla se
       corta por las mismas franjas: ninguna imagen se ve quieta;
     · unas «gotas» sueltas caen desde el borde, que es lo que remata la
       sensación de que algo se está cayendo.

   Todo en canvas 2D: sin shaders ni librerías, para que funcione en el móvil
   y en el ordenador sin instalar nada. */
(function () {
  'use strict';

  /* --- configuración, en valores que se entienden leyendo --- */
  const FRANJAS = 46;          /* cuántas tiras verticales: más = más suave */
  const GOTAS = 14;            /* gotas sueltas que caen */
  const CADA_IMAGEN = 6;        /* segundos que dura cada carátula */
  const CICLO_SEGS = 4.5;       /* segundos que tarda un escurrido completo */
  const AMP_ONDA = 16;         /* cuánto sube y baja la onda */
  const VEL_ONDA = 0.55;       /* velocidad de la onda */

  function Derretir(opciones) {
    opciones = opciones || {};
    this.lona = opciones.lona || null;
    this.ctx = this.lona ? this.lona.getContext('2d') : null;
    this.imagenes = opciones.imagenes || [];   /* [{url}] */
    this.iActual = 0;
    this.iSiguiente = -1;
    this.tMezcla = 0;          /* 0..1 entre la actual y la siguiente */
    this.t = 0;                /* tiempo total, en segundos */
    this.gotas = [];
    this.raf = 0;
    this.cargadas = [];        /* Image[] una por cada url, o null si falló */
    this.ultimo = 0;
    this._prepararGotas();
  }

  /* Carga las imágenes. Las que fallan se quedan en null y no se usan. */
  Derretir.prototype.cargar = function (urls) {
    this.imagenes = (urls || []).filter(Boolean);
    this.cargadas = [];
    this.imagenes.forEach((url, i) => {
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => { this.cargadas[i] = img; };
      img.onerror = () => { this.cargadas[i] = null; };
      img.src = url;
    });
    return this;
  };

  Derretir.prototype._prepararGotas = function () {
    this.gotas = [];
    for (let i = 0; i < GOTAS; i++) {
      this.gotas.push({
        x: Math.random(),            /* 0..1 del ancho */
        y: Math.random(),            /* 0..1 del alto, de donde arranca */
        v: 0.10 + Math.random() * 0.35,   /* velocidad de caída, en alturas/s */
        r: 0.006 + Math.random() * 0.022, /* radio, en anchos */
        fase: Math.random() * 6.28
      });
    }
  };

  /* La imagen que toca ahora (y la siguiente, si está mezclando). */
  Derretir.prototype._par = function () {
    const a = this.cargadas[this.iActual];
    if (this.iSiguiente >= 0 && this.cargadas[this.iSiguiente]) {
      return [a, this.cargadas[this.iSiguiente]];
    }
    return [a, a];
  };

  /* Dibuja una imagen cubriendo el lienzo (cover), como un fondo. */
  Derretir.prototype._cubrir = function (ctx, img, w, h) {
    if (!img || !img.width) return;
    const esc = Math.max(w / img.width, h / img.height);
    const dw = img.width * esc, dh = img.height * esc;
    ctx.drawImage(img, (w - dw) / 2, (h - dh) / 2, dw, dh);
  };

  Derretir.prototype.paso = function (dt) {
    if (!this.ctx || !this.lona) return;
    this.t += dt;

    /* Cambio de imagen: cada CADA_IMAGEN segundos entra otra en fundido. */
    const cuantas = this.cargadas.filter(Boolean).length;
    if (cuantas > 1) {
      if (this.iSiguiente < 0 && this.t >= CADA_IMAGEN) {
        this.iSiguiente = (this.iActual + 1) % cuantas;
        while (!this.cargadas[this.iSiguiente]) {
          this.iSiguiente = (this.iSiguiente + 1) % cuantas;
        }
        this.tMezcla = 0;
      }
      if (this.iSiguiente >= 0) {
        this.tMezcla += dt / 1.6;
        if (this.tMezcla >= 1) {
          this.iActual = this.iSiguiente;
          this.iSiguiente = -1;
          this.tMezcla = 0;
          this.t = 0;
        }
      }
    }

    const ctx = this.ctx;
    const dpr = window.devicePixelRatio || 1;
    const w = this.lona.clientWidth || 320;
    const h = this.lona.clientHeight || 320;
    if (this.lona.width !== Math.round(w * dpr) ||
        this.lona.height !== Math.round(h * dpr)) {
      this.lona.width = Math.round(w * dpr);
      this.lona.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const par = this._par();
    const ancho = w / FRANJAS;
    for (let i = 0; i < FRANJAS; i++) {
      /* Cada franja tiene su retardo y su amplitud: dos franjas vecinas no se
         mueven igual, y eso es lo que hace que parezca que se derrite. */
      const fase = i * 0.38;
      const onda = Math.sin(this.t * VEL_ONDA + fase) * AMP_ONDA;
      /* El escurrido crece hacia ABAJO: (y/h)^2. */
      const empuje = 1 + (i / FRANJAS) * 1.6;

      /* El escurrido es un CICLO, no una caída sin fin: la franja se estira, se
         «suelta», y vuelve a empezar.

         NO se desplaza: se ESTIRA hacia abajo. Desplazarla dejaba la parte
         de arriba vacía en cuanto avanzaba el ciclo, y un hueco negro en una
         animación de pintura parece un fallo, no un efecto. */
      const ciclo = (this.t % CICLO_SEGS) / CICLO_SEGS;      /* 0…1 */
      const estirado = 1 + (0.45 * empuje * ciclo);     /* cuánto se alarga */
      const desde = i * ancho;
      const srcW = ancho + 1;                     /* +1: que no quede rendija */
      const dy = (h * 0.05 * empuje * ciclo) + onda;

      for (let cual = 0; cual < 2; cual++) {
        const img = par[cual];
        if (!img) continue;
        const alfa = cual === 0 ? (1 - this.tMezcla) : this.tMezcla;
        if (alfa <= 0.01) continue;
        ctx.globalAlpha = alfa;
        /* Recorte de la franja en la imagen original. */
        const esc = Math.max(w / img.width, h / img.height);
        const ox = (w - img.width * esc) / 2;
        const sx = (desde - ox) / esc;
        const sw = srcW / esc;
        const sh = h / esc;
        if (sw <= 0 || sx + sw < 0 || sx > img.width) continue;
        this._cubrirFranja(ctx, img, sx, sw, sh, desde, dy, srcW, h, estirado);
      }
    }
    ctx.globalAlpha = 1;

    /* ---- ONDAS DE ENERGÍA ----
       Lo que separa «una mancha» de las imágenes de referencia: bandas de
       color que fluyen por abajo y por los bordes, subiendo y bajando, con
       los colores del acento de la app. No tapan la carátula: van con poca
       opacidad por detrás y con más presencia por los bordes. */
    this._ondas(w, h);
    /* Las gotas: círculos que caen desde el borde y se llevan un poco de la
       carátula con ellas. */
    this._gotas(par, w, h);
  };

  /* Tres ondas de color, cada una con su fase y su color. */
  Derretir.prototype._ondas = function (w, h) {
    const ctx = this.ctx;
    const colores = ['#ff2e63', '#b14dff', '#1fe3bd'];
    const base = h * 0.78;                 /* de aquí hacia abajo */
    for (let k = 0; k < colores.length; k++) {
      const amp = h * (0.05 + k * 0.025);
      const vel = 0.9 + k * 0.35;
      const grosor = h * (0.16 + k * 0.10);
      const fase = k * 2.1;
      ctx.globalAlpha = 0.30 - k * 0.07;
      ctx.fillStyle = colores[k];
      ctx.beginPath();
      ctx.moveTo(0, h);
      for (let x = 0; x <= w; x += Math.max(4, w / 60)) {
        const y = base
          + Math.sin((x / w) * Math.PI * 2 * (1 + k * 0.4) + this.t * vel + fase) * amp
          + Math.sin((x / w) * Math.PI * 5 + this.t * 1.4 + fase) * (amp * 0.4);
        ctx.lineTo(x, y - grosor / 2);
      }
      ctx.lineTo(w, h);
      ctx.closePath();
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  };

  /* Pinta UNA franja: recorta de la imagen y la pega estirada. */
  Derretir.prototype._cubrirFranja = function (ctx, img, sx, sw, sh,
                                                dx, dy, dw, dh, estirado) {
    /* Se recorta la parte de arriba de la franja y se estira hacia abajo:
       el borde inferior «cuelga» más, que es la forma del derretido. */
    /* La franja se ALARGA: la imagen se estira hacia abajo con el ciclo,
       como pintura que pesa y se descuelga. */
    const altoVisible = dh * 0.92 * (estirado || 1);
    try {
      ctx.drawImage(img,
                    Math.max(0, sx), 0, Math.min(sw, img.width - Math.max(0, sx)), sh,
                    dx, dy, dw, altoVisible);
      /* El resto, estirado otro poco, para que no se vea el corte. */
      ctx.drawImage(img,
                    Math.max(0, sx), sh * 0.92, Math.min(sw, img.width - Math.max(0, sx)), sh * 0.08,
                    dx, dy + altoVisible, dw, dh - altoVisible);
    } catch (e) { /* imagen que no se puede recortar: se pasa de ella */ }
  };

  Derretir.prototype._gotas = function (par, w, h) {
    const ctx = this.ctx;
    const a = par[0];
    for (const g of this.gotas) {
      const x = g.x * w;
      const y = ((g.y + this.t * g.v) % 1.25) * h;
      if (y > h) continue;
      const r = g.r * w * (1 + 0.25 * Math.sin(this.t * 2 + g.fase));
      if (a && a.width) {
        /* La gota se lleva un trozo de la carátula. */
        ctx.globalAlpha = 0.55;
        try {
          ctx.drawImage(a,
                        ((g.x * a.width) | 0), ((g.y * a.height) | 0),
                        Math.max(1, (r / w * a.width * 2) | 0),
                        Math.max(1, (r / h * a.height * 2) | 0),
                        x - r, y - r, r * 2, r * 2);
        } catch (e) { /* se pasa */ }
        ctx.globalAlpha = 1;
      }
      /* Y un brillo alrededor, para que se lea como gota. */
      const grad = ctx.createRadialGradient(x, y, 0, x, y, r * 2.4);
      grad.addColorStop(0, 'rgba(255,255,255,.30)');
      grad.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(x, y, r * 2.4, 0, 6.2832);
      ctx.fill();
    }
  };

  Derretir.prototype.arrancar = function () {
    if (this.raf || this.timer) return;
    /* UNA sola fuente de tiempo para los dos caminos. `requestAnimationFrame`
       da un `performance.now()` (segundos desde que se abrió la página) y
       `Date.now()` da la época: RESTARLOS devuelve un número de millones, y
       multiplicado por la velocidad del derretido la franja salía disparada
       FUERA del lienzo: el lienzo se quedaba en blanco sin ningún error
       (Albert, 01/12/2026: «Dalí no se ve»). */
    let anterior = -1;
    const darPaso = (derretir) => {
      const ahora = performance.now();
      const crudo = anterior < 0 ? 0 : (ahora - anterior) / 1000;
      anterior = ahora;
      // acotado: ni negativo ni un salto grande
      const dt = Math.max(0, Math.min(0.05, crudo));
      derretir.paso(dt);
    };
    const bucle = (ahora) => {
      if (!this._vivo) return;
      darPaso(this);
      this.raf = requestAnimationFrame(bucle);
    };
    /* requestAnimationFrame es lo correcto… salvo que el navegador no pinte
       frames (una ventana a medias, un sistema sin render), y entonces el
       cuadro se queda en blanco sin ningún error que lo explique. Con este
       respaldo por temporizador el derretido se ve siempre. */
    const timer = () => {
      if (!this._vivo) return;
      darPaso(this);
      this.timer = setTimeout(timer, 40);
    };
    this._vivo = true;
    this.raf = requestAnimationFrame(bucle) || 1;
    this.timer = setTimeout(timer, 40);
  };

  Derretir.prototype.parar = function () {
    this._vivo = false;
    if (this.raf) { cancelAnimationFrame(this.raf); this.raf = 0; }
    if (this.timer) { clearTimeout(this.timer); this.timer = 0; }
  };

  if (typeof window !== 'undefined') window.Derretir = Derretir;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { Derretir };
  }
})();