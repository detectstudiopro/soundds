 (async()=>{
// Paritat ca/es de tot el nou de 4.7.8 i 4.7.9 + lletra visible.
const fs=require('fs'),assert=require('assert');
const i18n=fs.readFileSync('js/i18n.js','utf8');
global.localStorage={getItem:()=>null,setItem:()=>{}};global.document={documentElement:{},querySelectorAll:()=>[]};
const {TEXTOS}=await import('../js/i18n.js');
const compta={};Object.keys(TEXTOS.es).forEach(c=>compta[c]=(compta[c]||0)+1);
Object.keys(TEXTOS.ca).forEach(c=>compta[c]=(compta[c]||0)+1);
const noves=['importar.enlaceApple','importar.appleNoPublica','importar.limiteApple','saltar.titulo',
'casa.etapas','casa.etapasAyuda','casa.etapaNombre','casa.etapaFiltro','casa.etapaAnadir','casa.etapaAhora',
'casa.etapasVacio','casa.equipo','casa.equipoAyuda','casa.equipoCopiar','casa.equipoRotar','casa.equipoCopiado',
'casa.equipoCambiado','casa.etapaInvalida','casa.enlaceInvalido','casa.sinAudioLocal','casa.noEncontrado',
'intel.reglas','intel.genero','intel.artistaRegla','intel.desde','intel.hasta','intel.minVeces','intel.sinDias',
'intel.soloFav','intel.ordenMas','intel.ordenRecientes','intel.ordenTitulo','perfil.crossfade','crossfade.no',
'ayuda.crossfade','crossfade.puesto'];
noves.forEach(c=>assert.strictEqual(compta[c],2,c+' ha d estar en ca i es'));
// Cap clau de tot i18n sense parella
const sense=Object.keys(compta).filter(c=>compta[c]!==2);
assert.deepStrictEqual(sense,[],'claus sense parella: '+sense.join(','));
// radio-equipo en els dos idiomes
const radio=fs.readFileSync('radio-equipo.html','utf8');
['Ràdio de casa','Radio de casa','Escoltar','Escuchar','Ve després','Viene después','Enllaç no vàlid','Enlace no válido'].forEach(s=>assert(radio.includes(s),s));
assert(radio.includes("q.get('lang')"),'idioma per enllac');
// servidor: errors nous amb clau traduible
const srv=fs.readFileSync('servidor.py','utf8');
['casa.enlaceInvalido','casa.sinAudioLocal','casa.noEncontrado','casa.etapaInvalida'].forEach(c=>assert(srv.includes('"clave": "'+c+'"'),c));
// lletra paraula a paraula ben visible
const idx=fs.readFileSync('index.html','utf8');
assert(idx.includes('opacity:.88;color:#dbe4f0'),'paraules per venir clares');
assert(idx.includes('span.dicha{opacity:.95'),'paraules dites clares');
assert(!idx.includes('#8a94a6'),'res de gris fosc a la paraula que canta');
console.log('paritat 4.7.8/4.7.9 i lletra visible OK');

})().catch(e=>{console.error(e);process.exit(1)});
