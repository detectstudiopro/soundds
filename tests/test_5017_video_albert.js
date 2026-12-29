/* 5.0.17: punts 5-20 del vídeo de l'Albert (29/12/2026). */
const fs = require('fs');
const read = p => fs.readFileSync(p, 'utf8');
let fallas = 0;
const ok = (cond, msg) => { if (!cond) { fallas++; console.log('  FALLA ' + msg); } };
const css = read('css/temas.css'), app = read('js/app.js'),
  ini = read('js/inicio-v3.js'), bus = read('js/buscar-v3.js'),
  bib = read('js/biblioteca-v3.js'), idx = read('index.html'),
  srv = read('servidor.py'), i18n = read('js/i18n.js');
ok(css.includes('.muneco-navidad { display: none'), '5 neu discreta');
ok(ini.includes('data-v3-vista'), '6 selector inici');
ok(css.includes('.cf-ayuda { display: none'), '6 ajuda no repetida');
ok(ini.includes('buscando-inicio'), '7 cerca inici neta');
ok(app.includes("'<div class=\"' + (modoVista === 'lista'"), '8 graella cerca');
ok(bus.includes('data-gen-vista'), '9 selector gènere');
ok(bus.includes("caja.querySelector('.buscador')"), '10 cercador a dalt');
ok(app.includes("t('cola.despues')"), '11 següent etiquetada');
ok(app.includes('_tiempoMostrado'), '11 temps no torna a 0');
ok(app.includes('listasPintar'), '12 llista duplicada fora');
ok(idx.indexOf('bib-descargas-btn') > idx.indexOf('data-modo="carrusel"'), '14 baixades fora selector');
ok(bib.includes('el carrusel mostra LLISTES'), '14 llistes en carrusel');
ok(bib.includes("sel.hidden = pestana === 'artistas'"), '14 artistes sense selector');
ok(idx.indexOf('panel-familiar') < idx.indexOf('data-vista="banda-sonora"'), '15 panell familiar al seu lloc');
ok(app.includes('pulsoCrudo >= 50 && pulsoCrudo <= 180'), '16 pulso estable');
ok(app.includes('Math.pow(n, i / BARRAS)'), '17 EQ logarítmic');
ok(app.includes("vb.hidden = true"), '18 sense barra òrfena');
ok(app.includes("localStorage.setItem('soundds.vistaDisco'"), '19 disc es queda');
ok(srv.includes('_canals_falsos'), '20 dedup i artistes falsos');
ok(i18n.includes("'listas.personalizada': 'Lista personalizada'") &&
   i18n.includes("'listas.personalizada': 'Llista personalitzada'"), 'paritat ca/es');
console.log(fallas ? 'FALLAS:' + fallas : 'OK 5.0.17 vídeo Albert');
process.exit(fallas ? 1 : 0);
