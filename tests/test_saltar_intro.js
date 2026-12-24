/* Saltar intro/sponsor (24/12/2026): SponsorBlock + capítulos, apagable. */
const fs = require('fs');
const app = fs.readFileSync('js/app.js', 'utf8');
const html = fs.readFileSync('index.html', 'utf8');
const i18n = fs.readFileSync('js/i18n.js', 'utf8');
let fallos = 0;
const ok = (cond, msg) => { console.log((cond ? '✓ ' : '✗ ') + msg); if (!cond) fallos++; };
ok(html.includes('id="esc-saltar-intro"'), 'interruptor visible para apagarlo');
ok(app.includes("localStorage.getItem('soundds.saltarIntro')"), 'preferencia guardada');
ok(app.includes("api('/api/segmentos'"), 'pide segmentos al servidor');
ok(app.includes('_segmentosDeCapitulos'), 'capítulos Intro también se saltan');
ok(app.includes('aplicarSaltoSegmento'), 'salta durante la reproducción');
ok(app.includes('cargarSegmentosSaltar(ficha, r)'), 'se carga al sonar, sin esperar');
ok(i18n.includes("'saltar.titulo': 'Saltar intro y anuncios'"), 'texto es');
ok(i18n.includes("'saltar.titulo': 'Saltar intro i anuncis'"), 'texto ca');
process.exit(fallos ? 1 : 0);
