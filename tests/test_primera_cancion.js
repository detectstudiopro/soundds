/* Primera canción (Albert, 24/12/2026: 15 s; el resto <1 s).
   Las precargas competían por la cola de la Pi con la canción tocada.
   Uso: node tests/test_primera_cancion.js */
const fs = require('fs');
const app = fs.readFileSync(__dirname + '/../js/app.js', 'utf8');
let fallos = 0;
const ok = (cond, msg) => { if (!cond) { console.error('✗ ' + msg); fallos++; } };

ok(!app.includes('precargarSiguiente(true)'),
   'no se precarga la siguiente mientras la tocada espera');
ok(app.includes('await resolverCandidatas([c])'),
   'las primeras de una lista se precargan una a una');
ok(app.includes('!r.via_casa'),
   'sin probe de 64 KB cuando la dirección viene fresca de la Pi');

if (fallos) process.exit(1);
console.log('test_primera_cancion OK');
