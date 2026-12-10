/* Prueba del juego «Adivina la canción»: que las opciones y los puntos
   salgan como deben, sin necesitar navegador ni sonido.

   Uso: node tests/test_juego_adivina.js
*/

'use strict';
const path = require('path');
const JuegoAdivina =
  require(path.join(__dirname, '..', 'js', 'juego-adivina.js')).JuegoAdivina;

let fallos = 0;
function bien(que, cond, extra) {
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

// biblioteca de mentira: 10 canciones de 4 artistas
const BIB = [];
for (let i = 0; i < 10; i++) {
  BIB.push({ id: 'c' + i, titulo: 'Canción ' + i,
             artista: 'Artista ' + (i % 4), duracion: 180 + i * 5 });
}

console.log('preparar el juego:');
bien('con pocas canciones no se puede jugar', JuegoAdivina.preparar(BIB.slice(0, 3)) === 3
  && JuegoAdivina.nuevaRonda(() => {}, () => {}) === null);

console.log('\nuna ronda:');
JuegoAdivina.preparar(BIB);
JuegoAdivina.reiniciar();
let opcionesVistas = [];
const ronda = JuegoAdivina.nuevaRonda(
  () => BIB[0],
  (ops) => { opcionesVistas = ops; });
bien('se ofrecen cuatro opciones', opcionesVistas.length === 4, opcionesVistas.length);
bien('las cuatro son distintas', new Set(opcionesVistas.map(o => o.id)).size === 4);
bien('las cuatro tienen título y artista',
    opcionesVistas.every(o => o.titulo && o.artista));
bien('la ronda dice cuál es la buena y cuánto dura',
    ronda && ronda.correcta && ronda.segundos === 6);

console.log('\nacertar y fallar:');
const m0 = JuegoAdivina.marcador();
bien('se empieza a cero', m0.puntos === 0 && m0.rondas === 0);
const bueno = JuegoAdivina.responder(ronda.correcta);
bien('acertar suma puntos', bueno.ok && bueno.puntos > 0, bueno.puntos);
bien('acertar sube la racha', bueno.racha === 1);
JuegoAdivina.responder('no-existe');
const trasFallo = JuegoAdivina.marcador();
bien('fallar borra la racha', trasFallo.racha === 0, trasFallo.racha);
bien('fallar cuenta la ronda', trasFallo.rondas === 2, trasFallo.rondas);
bien('se guarda la mejor racha', trasFallo.mejorRacha === 1, trasFallo.mejorRacha);
bien('los aciertos se cuentan', trasFallo.aciertos === 1, trasFallo.aciertos);

console.log('\nla pista no empieza por el principio:');
const dur = 200;
bien('cae hacia el final, no al inicio', JuegoAdivina.puntoDePartida(dur) > 20,
    JuegoAdivina.puntoDePartida(dur));
bien('nunca se pasa del final', JuegoAdivina.puntoDePartida(dur) <= dur - 8);
bien('con una canción corta empieza al principio',
    JuegoAdivina.puntoDePartida(10) === 0);

console.log('\nreiniciar:');
JuegoAdivina.reiniciar();
const m1 = JuegoAdivina.marcador();
bien('vuelve a cero', m1.puntos === 0 && m1.rondas === 0 && m1.aciertos === 0);

console.log(fallos ? '\n' + fallos + ' FALLOS' : '\nOK todo el juego');
process.exit(fallos ? 1 : 0);