/* Mix One + Sidefind: crossfade a tiempo, palabras, juntos con ficha. */
const fs = require('fs');
const app = fs.readFileSync('js/app.js', 'utf8');
const html = fs.readFileSync('index.html', 'utf8');
let fallos = 0;
const ok = (c, m) => { console.log((c ? '✓ ' : '✗ ') + m); if (!c) fallos++; };
ok(html.includes('id="casa-etapa-anadir"'), 'etapas en la radio de casa');
ok(html.includes('id="casa-equipo-enlace"'), 'enlace secreto visible');
ok(html.includes('id="intel-reglas"'), 'reglas combinables');
ok(html.includes('id="perfil-crossfade"'), 'crossfade configurable');
ok(app.includes('function automixTick()'), 'crossfade empieza antes del final');
ok(!app.includes("audio.addEventListener('ended', () => {\n  if (!AUTOMIX.activo)"), 'crossfade ya no espera a ended');
ok(app.includes('tiemposLinea'), 'palabras repartidas hasta la frase siguiente');
ok(app.includes("backgroundSize = pct + '% 100%,100% 100%'"), 'palabra llenándose');
ok(app.includes('ficha: c,'), 'junts: anfitrión manda ficha completa');
ok(app.includes('|| e.ficha'), 'junts: invitado sigue sin tenerla en biblioteca');
process.exit(fallos ? 1 : 0);
