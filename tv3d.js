/* SoundDS TV — presentadores 3D (Ara 3D Gen, rig Mixamo).
 *
 * Arreglos 16/12/2026 (Albert: lento, micro al revés, sale tarde,
 * desincronizado, poco agradable):
 * - Precarga prioritaria: primero el presentador del juego elegido y
 *   el otro en segundo plano; tv.js llama a p3dCargar() al abrir
 *   Juegos, no al empezar la primera ronda.
 * - Bucle rAF a 30 fps (antes setInterval 50 ms = 20 fps a tirones),
 *   pixelRatio limitado y pausa si la pantalla de juego no se ve.
 * - Al hablar: brazo derecho procedural con el micro cerca de la
 *   boca (el micro ya viene inclinado en el GLB), gestos con la otra
 *   mano, balanceo y cabeceo; antes señala hacia el juego (point).
 * - Mandíbula con más recorrido y respuesta rápida a la amplitud
 *   real de la voz (#voz-audio, Web Audio AnalyserNode), visible a
 *   distancia de tele. Sin morphs faciales (venían rotos).
 * - Encuadre: 1,70 m, pies en y=0, cabeza con margen arriba, cuerpo
 *   girado hacia el juego (a su izquierda en pantalla) como en un
 *   plató de verdad.
 *
 * API para tv.js: p3dCargar(), p3dCambiar(n), p3dHablar(anim),
 * p3dSenalar(), p3dIdle(). Si Three.js no carga, falla en silencio.
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const COLORES_FOCO = { 1: 0xe8b54d, 4: 0x35c7e8 };
const canvas = document.getElementById('presentador3d');
const vozEl = document.getElementById('voz-audio');
const caja = document.getElementById('presentador');

let renderer = null, scene = null, camera = null, foco = null;
let modelos = {};
let activo = 1;
let animPendiente = null;
let cargando = null;
let reloj = null;
let analyser = null, bufAudio = null, ctxAudio = null;
let amp = 0;
let hablando = false;
let pesoHabla = 0;          // 0..1, entrada/salida suave del gesto de hablar
let animActual = 'idle';
let timerSenalar = 0;
let ultimoFrame = 0;

function asegurarAudio() {
  if (analyser || !vozEl) return;
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    ctxAudio = new AC();
    const src = ctxAudio.createMediaElementSource(vozEl);
    analyser = ctxAudio.createAnalyser();
    analyser.fftSize = 512;
    analyser.smoothingTimeConstant = 0.35;
    src.connect(analyser);
    analyser.connect(ctxAudio.destination);
    bufAudio = new Uint8Array(analyser.fftSize);
    vozEl.addEventListener('play', () => {
      if (ctxAudio.state === 'suspended') ctxAudio.resume().catch(() => {});
    });
  } catch (e) { /* sin Web Audio: la mandíbula no se mueve, el resto sí */ }
}

function montarEscena() {
  renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.setSize(canvas.clientWidth || 380, canvas.clientHeight || 520, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(34, (canvas.clientWidth || 380) / (canvas.clientHeight || 520), 0.1, 50);
  camera.position.set(0, 1.45, 5.15);
  camera.lookAt(0, 1.2, 0);

  // Plató: clave cálida, relleno frío, foco trasero de color y
  // un punto de luz suave sobre la cara para que se lea la boca.
  scene.add(new THREE.HemisphereLight(0xfff2dd, 0x223344, 0.85));
  const clave = new THREE.DirectionalLight(0xffe3b3, 2.3);
  clave.position.set(2.4, 3.2, 3);
  scene.add(clave);
  const relleno = new THREE.DirectionalLight(0xbcd6ff, 0.75);
  relleno.position.set(-2.5, 1.6, 2.5);
  scene.add(relleno);
  foco = new THREE.DirectionalLight(COLORES_FOCO[1], 1.9);
  foco.position.set(-1.8, 2.4, -2.4);
  scene.add(foco);
  const cara = new THREE.PointLight(0xfff0d8, 6, 6, 2);
  cara.position.set(0.4, 1.75, 1.6);
  scene.add(cara);
}

function cargarModelo(n) {
  if (modelos[n]) return Promise.resolve();
  return new GLTFLoader().loadAsync('/tv/3d/presentador-' + n + '.glb').then((gltf) => {
    const grupo = gltf.scene;
    const box = new THREE.Box3().setFromObject(grupo);
    const size = new THREE.Vector3(); box.getSize(size);
    const centro = new THREE.Vector3(); box.getCenter(centro);
    if (size.y > 0) {
      const esc = 1.7 / size.y;
      grupo.scale.multiplyScalar(esc);
      grupo.position.x -= centro.x * esc;
      grupo.position.z -= centro.z * esc;
      grupo.position.y -= box.min.y * esc;
    }
    // Girado hacia el juego (queda a su izquierda en pantalla).
    grupo.rotation.y = 0.24;
    grupo.visible = false;
    scene.add(grupo);
    const mixer = new THREE.AnimationMixer(grupo);
    const actions = {};
    for (const clip of gltf.animations) {
      if (clip && clip.name) actions[clip.name] = mixer.clipAction(clip);
    }
    const jaw = grupo.getObjectByName('Jaw');
    modelos[n] = {
      grupo, mixer, actions, current: null,
      jaw: jaw || null, jawBaseX: jaw ? jaw.rotation.x : 0,
      brazoD: grupo.getObjectByName('RightArm'),
      anteD: grupo.getObjectByName('RightForeArm'),
      anteI: grupo.getObjectByName('LeftForeArm'),
      cabeza: grupo.getObjectByName('Head'),
      baseY: grupo.position.y,
    };
  });
}

function mostrarModelo(n) {
  activo = n;
  /* «llest»: el model es veu de veritat. Fins llavors el CSS amaga el
     plató buit (webOS: con i resplendor sense presentador, 24/12/2026). */
  if (caja) caja.classList.add('llest');
  document.body.classList.add('presentador-llest');
  for (const k of Object.keys(modelos)) modelos[k].grupo.visible = (Number(k) === n);
  if (foco) foco.color.setHex(COLORES_FOCO[n] || COLORES_FOCO[1]);
  anclarSuelo();
}

/* Dónde pisa el presentador, en píxeles de SU caja.
   El charco de luz estaba puesto a ojo (un 12,5 % de la caja) y en según
   qué tamaños de pantalla el presentador se quedaba FLOTANDO sobre él
   (Albert, 16/12/2026). Aquí se proyecta el suelo real de la escena 3D y
   se le dice al CSS: así pisa en todas las teles. */
function anclarSuelo() {
  if (!camera || !canvas) return;
  try {
    const v = new THREE.Vector3(0, 0, 0).project(camera);
    if (!isFinite(v.y)) return;
    /* La tele aplica un zoom del 92% (anti-overscan): el canvas mide más de
       lo que se ve. El CSS del presentador trabaja en píxeles VISUALES, así
       que se usa la caja del contenedor (#presentador), no la del canvas. */
    const caja3d = document.getElementById('presentador');
    const alto = (caja3d && caja3d.clientHeight) || canvas.clientHeight || 1;
    /* NDC: +1 arriba del todo, -1 abajo. A píxeles desde ARRIBA. */
    const piesPx = (0.5 - v.y * 0.5) * alto;
    if (caja3d) caja3d.style.setProperty('--suelo-pies', Math.max(0, Math.round(alto - piesPx)) + 'px');
  } catch (e) {}
}
window.addEventListener('resize', () => { if (camera) anclarSuelo(); });

function play(nombre, fade) {
  const m = modelos[activo];
  if (!m) { animPendiente = nombre; return; }
  const next = m.actions[nombre] || m.actions.idle;
  if (!next) return;
  animActual = nombre;
  if (next === m.current) return;
  const f = (fade === undefined ? 0.15 : fade);
  next.reset().setLoop(THREE.LoopRepeat).fadeIn(f).play();
  if (m.current) m.current.fadeOut(f);
  m.current = next;
  if (caja) {
    const celebra = (nombre === 'celebrate' || nombre === 'clap' || nombre === 'dance');
    caja.classList.toggle('zoom', celebra);
  }
}

const GESTO_MICRO = { talk: 1, present: 1 };
function paso(dt, t) {
  if (!renderer) return;
  const m = modelos[activo];
  if (m) {
    m.mixer.update(dt);
    // Al señalar se gira hacia el juego (a la derecha en pantalla).
    const giro = animActual === 'point' ? 0.85 : 0.24;
    m.grupo.rotation.y += (giro - m.grupo.rotation.y) * Math.min(1, dt * 5);
    // Peso del gesto de hablar: entra y sale suave, sin tirones.
    const objetivo = (hablando && GESTO_MICRO[animActual]) ? 1 : 0;
    pesoHabla += (objetivo - pesoHabla) * Math.min(1, dt * 6);
    if (pesoHabla > 0.01) {
      const p = pesoHabla;
      // Micro a la boca: codo doblado + brazo algo abierto, con
      // balanceo vivo sincronizado con la frase.
      if (m.anteD) m.anteD.rotation.x += (1.9 + Math.sin(t * 2.3) * 0.08) * p;
      if (m.brazoD) m.brazoD.rotation.z += 0.3 * p;
      if (m.anteI) m.anteI.rotation.x += (0.55 + Math.sin(t * 1.7 + 1) * 0.2) * p;
      if (m.cabeza) {
        m.cabeza.rotation.x += Math.sin(t * 2.3) * 0.035 * p;
        m.cabeza.rotation.y += Math.sin(t * 0.9) * 0.06 * p;
      }
      m.grupo.position.y = m.baseY + Math.abs(Math.sin(t * 2.3)) * 0.012 * p;
    }
    if (pesoHabla <= 0.01 && m.baseY !== undefined) m.grupo.position.y = m.baseY;
    // Mandíbula DESPUÉS del mixer, con recorrido amplio para la tele.
    if (m.jaw && analyser && bufAudio && vozEl && !vozEl.paused) {
      analyser.getByteTimeDomainData(bufAudio);
      let sum = 0;
      for (let i = 0; i < bufAudio.length; i++) {
        const x = (bufAudio[i] - 128) / 128;
        sum += x * x;
      }
      const rms = Math.sqrt(sum / bufAudio.length);
      // Ataque rápido, caída algo más lenta: sigue las sílabas.
      amp = rms > amp ? amp * 0.35 + rms * 0.65 : amp * 0.72 + rms * 0.28;
      m.jaw.rotation.x = m.jawBaseX + Math.min(0.55, amp * 3.6);
    } else if (m.jaw) {
      amp *= 0.8;
      m.jaw.rotation.x = m.jawBaseX + Math.min(0.55, amp * 3.6);
    }
  }
  renderer.render(scene, camera);
}

function bucle(ms) {
  requestAnimationFrame(bucle);
  if (document.hidden) return;
  if (ms - ultimoFrame < 33) return;           // 30 fps: suave sin gastar TV
  const dt = reloj ? Math.min(reloj.getDelta(), 0.1) : 0.033;
  ultimoFrame = ms;
  // Solo renderiza si el presentador está en pantalla.
  const juego = document.getElementById('juego-tv');
  const enJuego = juego && !juego.hidden;
  const saludando = caja && caja.classList.contains('visible');
  if (!enJuego && !saludando) return;
  paso(dt, ms / 1000);
}

window.p3dCargar = function () {
  if (cargando) return cargando;
  cargando = (async () => {
    if (!canvas || !window.WebGLRenderingContext) return;
    montarEscena();
    // Primero el que se va a ver; el otro, en segundo plano.
    await cargarModelo(activo);
    reloj = new THREE.Clock();
    mostrarModelo(activo);
    play(animPendiente || 'idle', 0.1);
    animPendiente = null;
    requestAnimationFrame(bucle);
    const otro = activo === 1 ? 4 : 1;
    const cargarOtro = () => cargarModelo(otro).catch(() => {});
    if (window.requestIdleCallback) requestIdleCallback(cargarOtro, { timeout: 4000 });
    else setTimeout(cargarOtro, 800);
  })().catch((e) => {
    if (caja) caja.classList.remove('llest');
    document.body.classList.remove('presentador-llest');
    console.error('[p3d] no se pudo cargar\n' + (e && e.stack ? e.stack : String(e)));
  });
  return cargando;
};

window.p3dCambiar = function (n) {
  activo = n;
  if (!modelos[n]) {
    // Aún no está: se carga ya (prioritario) y se muestra al llegar.
    if (renderer) cargarModelo(n).then(() => { mostrarModelo(n); play('idle', 0.2); }).catch(() => {});
    return;
  }
  mostrarModelo(n);
  play('idle', 0.25);
};

window.p3dHablar = function (anim) {
  asegurarAudio();
  if (ctxAudio && ctxAudio.state === 'suspended') ctxAudio.resume().catch(() => {});
  hablando = true;
  clearTimeout(timerSenalar);
  const a = anim || 'talk';
  if (a === 'talk' || a === 'present') {
    // Señala hacia el juego y luego habla con el micro en la boca.
    play('point', 0.2);
    timerSenalar = setTimeout(() => { if (hablando) play('talk', 0.3); }, 800);
  } else {
    play(a);
  }
};

window.p3dSenalar = function () {
  hablando = false;
  clearTimeout(timerSenalar);
  play('point', 0.2);
  timerSenalar = setTimeout(() => { if (!hablando) play('idle', 0.35); }, 1300);
};

window.p3dIdle = function () {
  hablando = false;
  clearTimeout(timerSenalar);
  play('idle');
};

window.__p3dDebug = function () {
  const m = modelos[activo];
  let caja3d = null;
  if (m) {
    try {
      const b = new THREE.Box3().setFromObject(m.grupo);
      caja3d = {
        min: [b.min.x, b.min.y, b.min.z].map((v) => +v.toFixed(2)),
        max: [b.max.x, b.max.y, b.max.z].map((v) => +v.toFixed(2)),
      };
    } catch (e) {}
  }
  return {
    modelos: Object.keys(modelos),
    activo,
    accion: m && m.current ? m.current.getClip().name : null,
    hablando, pesoHabla: +pesoHabla.toFixed(2),
    jaw: !!(m && m.jaw),
    mandibula: m && m.jaw ? +m.jaw.rotation.x.toFixed(3) : null,
    caja: caja3d,
    camara: camera ? camera.position.toArray().map((v) => +v.toFixed(2)) : null,
  };
};
