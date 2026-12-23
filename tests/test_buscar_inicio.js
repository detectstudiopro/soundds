/* Buscar desde el Inicio (23/12/2026): campo real, resultados allí mismo,
   sin navegar a la pestaña Buscar. */
const fs = require('fs');
const inicio = fs.readFileSync('js/inicio-v3.js', 'utf8');
const app = fs.readFileSync('js/app.js', 'utf8');
let fallos = 0;
const ok = (cond, msg) => { console.log((cond ? '✓ ' : '✗ ') + msg); if (!cond) fallos++; };
ok(inicio.includes('id="v3-buscador-campo"'), 'campo real en el Inicio');
ok(inicio.includes('type="search"'), 'input de búsqueda');
ok(!inicio.includes("data-ir=\"buscar\""), 'no navega a la pestaña Buscar');
ok(inicio.includes('v3-resultados-inicio'), 'resultados debajo, allí mismo');
ok(inicio.includes('window.buscarDesdeInicio'), 'usa el puente de búsqueda');
ok(inicio.includes('window.oirDesdeInicio'), 'tocar un resultado lo oye');
ok(app.includes('window.buscarDesdeInicio'), 'puente buscarDesdeInicio en app.js');
ok(app.includes('window.oirDesdeInicio'), 'puente oirDesdeInicio en app.js');
process.exit(fallos ? 1 : 0);
