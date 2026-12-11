/* Pruebas de VOLUMEN EQUILIBRADO (2.2.29).

   Todas las canciones suenan parecido de fuerte: se mide cada una mientras
   suena y se le pone un ajuste, que queda guardado en el móvil.

   Lo que se puede romper sin navegador (y aquí se vigila):
     · que TODO el volumen de la app pase por volPoner() — si alguno se cuela
       directo, el ajuste se pierde con el fundido y el volumen se va de sitio;
     · que la canción que empieza lance su medición;
     · el interruptor de Configuración y sus textos en los dos idiomas.

   Uso: node tests/test_volumen_equilibrado.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const HTML = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

/* --- 1. todo audio.volume pasa por volPoner --- */
const cuerpoVolPoner = APP.slice(APP.indexOf('function volPoner'),
                                 APP.indexOf('function eqSubirA'));
const afuera = APP.split('\n').filter(l =>
  /audio\.volume\s*=/.test(l) && !/^function volPoner/.test(l) &&
  !cuerpoVolPoner.includes(l));
ok('volPoner es el único que toca audio.volume', afuera.length === 0,
   afuera.join(' | '));

ok('volPoner acota entre 0 y 1',
   /Math\.max\(0, Math\.min\(1, total\)\)/.test(cuerpoVolPoner));

ok('el ajuste respeta el volumen de la persona',
   /_volPuro \* _equilibrio/.test(cuerpoVolPoner));

/* --- 2. la canción que empieza se mide (o se aplica la guardada) --- */
ok('sonarFicha lanza eqEmpezar', /eqEmpezar\(ficha\)/.test(APP));
ok('eqEmpezar aplica el ajuste guardado al instante',
   APP.includes('if (guardado) { eqSubirA(guardado, 400); return; }'));
ok('si no está guardado, se mide a los 3,5 s',
   APP.includes('setTimeout(() => { _eqTemporizador = null; eqMedir(id); }, 3500)'));

/* --- 3. el ajuste está acotado: ni a cero ni a un grito --- */
ok('el ajuste no baja de 0,55 ni sube de 1,8',
   /const EQ_MIN = 0\.55, EQ_MAX = 1\.8;/.test(APP));
ok('los cambios de ajuste son despacio (fundido)',
   /function eqSubirA\(nuevo, ms\)/.test(APP) &&
   /requestAnimationFrame\(paso\)/.test(APP));

/* --- 4. la medición es ignorar el volumen que tiene la persona --- */
ok('la medición normaliza por el volumen de la persona',
   APP.includes('const pleno = rms / Math.max(0.08, _volPuro);'));
ok('una canción casi muda no se toca', APP.includes('if (!(pleno > 0.004)) return;'));

/* --- 5. la caché no crece sin límite --- */
ok('la caché guarda por canción y se recorta',
   APP.includes("localStorage.setItem(EQ_CACHE, JSON.stringify(c))") &&
   APP.includes('if (claves.length > 400) delete c[claves[0]];'));

/* --- 6. interruptor en Configuración --- */
ok('el desplegable está en Configuración', HTML.includes('id="perfil-equilibrio"'));
ok('el desplegable tiene las dos opciones',
   /id="perfil-equilibrio"[\s\S]*?value="1"[\s\S]*?value="0"/.test(HTML));
ok('la preferencia se lee al entrar',
   APP.includes('usuario.pref && usuario.pref.equilibrio_volumen === false'));
ok('la preferencia se guarda en el servidor',
   APP.includes('pref: { equilibrio_volumen: si }'));

/* --- 7. textos en español y en catalán --- */
['perfil.equilibrio', 'ayuda.equilibrio', 'eq.activado', 'eq.apagado']
  .forEach(k => {
    const n = (I18N.match(new RegExp("'" + k + "':", 'g')) || []).length;
    ok('texto «' + k + '» en los dos idiomas', n === 2, n + ' veces');
  });

console.log(fallos === 0 ? '\nVOLUMEN EQUILIBRADO EN VERDE'
                         : '\n' + fallos + ' EN ROJO');
process.exit(fallos ? 1 : 0);
