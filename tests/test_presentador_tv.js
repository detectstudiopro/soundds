/* Presentador TV: fallback 2D sempre visible si el 3D no pinta. */
const fs=require('fs');const html=fs.readFileSync('tv.html','utf8');const js=fs.readFileSync('tv.js','utf8');
let ok=0;const t=(c,m)=>{if(!c){console.error('FALLA',m);process.exit(1)}ok++};
t(html.includes('id="presentador-foto"'),'img fallback');
t(html.includes('/tv/img/presentador-1.png'),'foto 1');
t(!html.includes('#presentador.visible:not(.llest) { opacity: 0'),'no amaga sense 3D');
t(html.includes('#presentador.llest #presentador-foto { display: none; }'),'3D amaga foto');
t(fs.existsSync('tv/img/presentador-1.png')&&fs.existsSync('tv/img/presentador-4.png'),'png existeixen');
t(js.includes('presentadorFoto(PRES_POR_JUEGO'),'foto per joc');
t(js.includes('grupSaltarJoc'),'saltar joc sense material');
t(js.includes('grup.final'),'ranking final per victories');
console.log('test_presentador_tv OK',ok);
