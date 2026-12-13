/* Prueba de las frases pregrabadas del DJ (4.3.1): manifiesto completo,
   MP3 válidos en disco y presupuesto de caracteres respetado.
   Uso: node tests/test_dj_frases.js */
'use strict';
const fs = require('fs');
const path = require('path');

let fallos = 0;
let total = 0;
function bien(que, cond, extra) {
  total++;
  if (cond) console.log('  OK  ' + que);
  else { console.log('  FALLA ' + que + (extra ? ' → ' + extra : '')); fallos++; }
}

const dirAudio = path.join(__dirname, '..', 'audio', 'dj');
const rutaManifiesto = path.join(dirAudio, 'frases.json');
bien('existe el manifiesto de frases', fs.existsSync(rutaManifiesto));

let man = null;
try { man = JSON.parse(fs.readFileSync(rutaManifiesto, 'utf8')); }
catch (e) { bien('el manifiesto es JSON válido', false, String(e).slice(0, 80)); }

const COMBOS = [['ca', 'roger'], ['ca', 'eli'], ['es', 'bernardo'], ['es', 'eli']];
const PIZARRAS = { kar: 8, jueg: 4, sue: 1, sal: 2,
                   rondaAn: 1, rondaCan: 1, racha3: 1, racha5: 1,
                   revela: 1, sueno5: 1, duo1: 1, duo2: 1 };
let caracteres = 0;
if (man) {
  for (const [lang, voz] of COMBOS) {
    const lista = man[lang] && man[lang][voz];
    bien(`hay 25 frases en ${lang}/${voz}`, Array.isArray(lista) && lista.length === 25,
      lista && lista.length);
    if (!Array.isArray(lista)) continue;
    for (const f of lista) {
      caracteres += (f.texto || '').length;
      const ruta = path.join(dirAudio, f.archivo || '');
      let cabeceraOk = false;
      let tam = 0;
      try {
        const fd = fs.openSync(ruta, 'r');
        const buf = Buffer.alloc(3);
        fs.readSync(fd, buf, 0, 3, 0);
        fs.closeSync(fd);
        tam = fs.statSync(ruta).size;
        cabeceraOk = (buf[0] === 0x49 && buf[1] === 0x44 && buf[2] === 0x33) ||
          (buf[0] === 0xff && (buf[1] & 0xe0) === 0xe0);
      } catch (e) { /* cabeceraOk queda false */ }
      bien(`${f.archivo}: texto corto y MP3 válido en disco`,
        typeof f.texto === 'string' && f.texto.length >= 3 && f.texto.length <= 60 &&
        f.archivo.indexOf(lang + '/' + voz + '/') === 0 &&
        tam > 1000 && cabeceraOk,
        `tam=${tam}`);
    }
  }
}
bien('el total de caracteres no pasa de 4000', caracteres > 0 && caracteres <= 4000,
  caracteres);

if (man) {
  for (const [tipo, esperadas] of Object.entries(PIZARRAS)) {
    for (const [lang, voz] of COMBOS) {
      const lista = man[tipo] && man[tipo][lang] && man[tipo][lang][voz];
      bien(`pizarra ${tipo}: ${esperadas} frases en ${lang}/${voz}`,
        Array.isArray(lista) && lista.length === esperadas, lista && lista.length);
      if (!Array.isArray(lista)) continue;
      for (const f of lista) {
        const ruta = path.join(dirAudio, f.archivo || '');
        let ok = false;
        try {
          const fd = fs.openSync(ruta, 'r');
          const buf = Buffer.alloc(3);
          fs.readSync(fd, buf, 0, 3, 0);
          fs.closeSync(fd);
          ok = (buf[0] === 0x49 && buf[1] === 0x44 && buf[2] === 0x33) ||
            (buf[0] === 0xff && (buf[1] & 0xe0) === 0xe0) &&
            fs.statSync(ruta).size > 1000;
        } catch (e) {}
        bien(`${f.archivo}: MP3 válido`, ok);
      }
    }
  }
}

console.log(fallos
  ? '\n' + fallos + ' FALLOS de ' + total + ' pruebas'
  : '\nOK las ' + total + ' pruebas de las frases del DJ');
process.exit(fallos ? 1 : 0);
