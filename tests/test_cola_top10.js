/* «Les 10 d'avui (Deezer)»: tocar la 5ª debe seguir con la 6ª de la lista.
   La ficha tocada y las de la lista salen de JSON.parse distintos.
   Uso: node tests/test_cola_top10.js */
const fs = require('fs');
const app = fs.readFileSync(__dirname + '/../js/app.js', 'utf8');
const ini = app.indexOf('function indiceEnLista');
const fin = app.indexOf('\n}\n', ini) + 3;
if (ini < 0) { console.error('✗ falta indiceEnLista'); process.exit(1); }
const indiceEnLista = eval('(' + app.slice(ini, fin) + ')');

const lista = Array.from({ length: 10 }, (_, i) => ({
  id: 'dz' + i, fuente: 'deezer', titulo: 'Canción ' + i, artista: 'Artista ' + i,
}));
/* Como en la app: la tocada es OTRO objeto con los mismos datos. */
const tocada = JSON.parse(JSON.stringify(lista[4]));
const i = indiceEnLista(lista, tocada);
if (i !== 4) { console.error('✗ índice ' + i + ', esperaba 4'); process.exit(1); }
if (lista[i + 1].titulo !== 'Canción 5') {
  console.error('✗ la siguiente no es la de la lista'); process.exit(1);
}
console.log('test_cola_top10 OK');
