const fs=require('fs'),assert=require('assert');
const tv=fs.readFileSync('tv.html','utf8'),js=fs.readFileSync('tv.js','utf8');
const idx=fs.readFileSync('index.html','utf8'),app=fs.readFileSync('js/app.js','utf8'),i18n=fs.readFileSync('js/i18n.js','utf8');
assert(tv.includes('id="login-ver-clave"'),'ull TV');
assert(js.includes("verClave: 'Mostrar contrasenya'")&&js.includes("verClave: 'Mostrar contraseña'"),'ca/es TV');
assert(js.includes('errorEspera')&&js.includes('loginEnCurso'),'espera i anti-doble');
assert(idx.includes('id="ver-clave"')&&app.includes('acceso.verClave'),'ull principal');
assert(i18n.includes('Mostrar contrasenya')&&i18n.includes('Mostrar contraseña'),'ca/es principal');
console.log('login TV ok');
