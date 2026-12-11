/* Pruebas de VOTAR PARA SALTAR en la radio de la casa (2.2.30, de Prisma).

   Quien está oyendo la radio vota por saltar la que suena, y con la mayoría
   de los oyentes la canción salta para todos.

   Sin navegador: se comprueba el contrato entre las tres piezas (botón del
   cliente, handler de app.js y la acción del servidor), que es donde se
   puede romper sin que se note hasta que alguien la vote en una fiesta.

   Uso: node tests/test_voto_salto.js   (desde soundds/)
*/
'use strict';

const fs = require('fs');
const path = require('path');

const BASE = path.dirname(path.dirname(__filename));
const APP = fs.readFileSync(path.join(BASE, 'js', 'app.js'), 'utf8');
const HTML = fs.readFileSync(path.join(BASE, 'index.html'), 'utf8');
const I18N = fs.readFileSync(path.join(BASE, 'js', 'i18n.js'), 'utf8');
const SRV = fs.readFileSync(path.join(BASE, 'servidor.py'), 'utf8');

let fallos = 0;
function ok(n, c, x) {
  if (c) { console.log('  OK  ' + n); return; }
  fallos++;
  console.log('  FALLA ' + n + (x ? ' -> ' + x : ''));
}

/* --- 1. el botón y su marcador --- */
ok('el botón de votar está en la radio de la casa', HTML.includes('id="casa-votar"'));
ok('el recuento de votos tiene sitio', HTML.includes('id="casa-votos"'));
ok('el marcador empieza oculto (sin votos no se molesta)',
   /id="casa-votos" hidden/.test(HTML));

/* --- 2. el cliente --- */
ok('el botón manda la acción votar-saltar',
   APP.includes("accion: 'votar-saltar'"));
ok('con los votos suficientes, el cliente se entera',
   APP.includes('if (r.saltar) { aviso(t(\'casa.saltando\')); casaCargar(); }'));
ok('el recuento se pinta bajo los botones', APP.includes('function casaVotosPintar'));
ok('la radio se refresca cada 15 s mientras se oye',
   /setInterval\(async \(\) => \{\s*\n\s*if \(!casaOyendo\) return;/.test(APP));
ok('el refresco manda el latido de oyente',
   APP.includes("try { await api('/api/casa-radio', { accion: 'oyente' }); } catch (e) {}"));
ok('si alguien salta, aquí se salta también',
   APP.includes('if (casaIndice !== antes && actual') &&
   APP.includes('await sonarFicha(actual);'));
ok('poner algo a mano sale del modo radio',
   APP.includes('if (casaOyendo && !casaCola.some(c => c && c.id === ficha.id)) casaOyendo = false;'));

/* --- 3. el servidor --- */
ok('existe la tabla de votos', SRV.includes('CREATE TABLE IF NOT EXISTS casa_radio_votos'));
ok('la acción votar-saltar está', SRV.includes('if accion == "votar-saltar":'));
ok('cada persona cuenta una vez por canción',
   SRV.includes('INSERT OR REPLACE INTO casa_radio_votos'));
ok('los votos de canciones viejas se limpian',
   SRV.includes('DELETE FROM casa_radio_votos WHERE cancion != ?'));
ok('el umbral es MAYORÍA estricta (nadie es saltado por una minoría)',
   SRV.includes('umbral = max(1, max(1, _oyentes()) // 2 + 1)'));
ok('al saltar se avanza el índice y se limpian los votos',
   /"saltar":\s*True,\s*\n?\s*"indice":\s*indice/.test(SRV) &&
   SRV.includes('_db("DELETE FROM casa_radio_votos", ())'));
ok('quien vota manda su latido de oyente',
   /votar-saltar[\s\S]{0,1500}INSERT OR REPLACE INTO casa_radio_oyentes/.test(SRV));
ok('el GET devuelve el recuento (no un 500)',
   SRV.includes('votos, umbral = _votos(actual)') &&
   !SRV.includes('_votos(actual and actual.get("id"))'));

/* --- 4. textos en los dos idiomas --- */
['casa.votar', 'casa.voto', 'casa.saltando'].forEach(k => {
  const n = (I18N.match(new RegExp("'" + k + "':", 'g')) || []).length;
  ok('texto «' + k + '» en los dos idiomas', n === 2, n + ' veces');
});

console.log(fallos === 0 ? '\nVOTO PARA SALTAR EN VERDE'
                         : '\n' + fallos + ' EN ROJO');
process.exit(fallos ? 1 : 0);
