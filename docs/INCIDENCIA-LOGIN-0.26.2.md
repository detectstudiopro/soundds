# Incidencia de acceso en producción — 25/11/2026 (0.26.1 → 0.26.2)

## 1. Síntoma

- SoundDS mostraba la pantalla de acceso.
- Se escribían las credenciales correctas y **volvía a salir el acceso, sin
  ningún mensaje de error**.
- Pasaba también en una pestaña privada de Safari.
- En producción constaban 8 cuentas activas, todas con `sal` y `hash`.
- El backend respondía **200** en `POST /api/entrar`: ni la contraseña ni la
  cookie estaban mal.

## 2. Causa raíz (demostrada, no supuesta)

El paquete desplegado (0.26.1) traía `js/app.js` con **dos** declaraciones de
la misma función:

```
$ grep -n "function pintarResumenImportacion" app.js   # paquete 0.26.1
4980:function pintarResumenImportacion(T) {   ← versión vieja, quedó al fusionar
5002:function pintarResumenImportacion(T) {   ← versión nueva
```

`index.html` carga el fichero como módulo:

```html
<script type="module" src="js/app.js?v=__VERSION__"></script>
```

En un módulo, las declaraciones de nivel superior son **léxicas**: repetir el
nombre es un `SyntaxError` y el navegador **no ejecuta ni una línea** del
fichero. Reproducido con el mismo motor que usa el navegador:

```
$ node --input-type=module --check < app.js
[stdin]:5002
function pintarResumenImportacion(T) {
^
SyntaxError: Identifier 'pintarResumenImportacion' has already been declared
```

Consecuencia en cadena:

1. `app.js` no se ejecuta → no se engancha `$('form-entrar').onsubmit`.
2. El formulario hace su **envío nativo** (POST a `/`, sin `preventDefault`).
3. El navegador recarga la página, `/api/estado` dice `conectado: false` (no
   llegó a crearse sesión porque el login nunca se envió por `fetch`).
4. Vuelve a pintarse el acceso **sin mensaje**: no hay error que mostrar.

Eso explica los tres detalles que despistaban: funciona igual en ventana
privada (es un error de análisis, no de cookies), las cuentas eran correctas y
el servidor respondía 200 cuando se le llamaba por otras vías.

**La cookie nunca fue el problema.** Se comprobó aparte: el login por HTTP
emite `soundds_sesion` con `HttpOnly; Path=/; SameSite=Lax; Max-Age=2592000`,
la sesión se guarda como hash del token y persiste entre peticiones y recargas.

Origen del duplicado: el paquete se construyó **antes** de borrar la versión
vieja de la función en el árbol local. El código local ya estaba bien; lo que
se subió estaba obsoleto. Por eso el fallo no aparecía en las pruebas locales.

## 3. Corrección

| Fichero | Cambio |
|---|---|
| `js/app.js` | Una sola `pintarResumenImportacion` (la nueva, con plataforma y `esc()`). |
| `js/app.js` | `api(ruta, datos, { sinAcceso })`: un 401 de `/api/entrar` ya no se trata como sesión caducada; el formulario lee el cuerpo y muestra el motivo. |
| `js/app.js` | `mostrarAcceso(motivo)` avisa cuando la vuelta al acceso es por caducidad («Tu sesión ha caducado. Entra de nuevo.»). |
| `servidor.py` | `/api/entrar` añade `clave: "err.usuarioClave"` al 401 (se traduce en es/ca en el cliente). |
| `servidor.py` | `/api/salir` **revoca** el token en el servidor además de borrar la cookie; las sesiones caducadas se purgan al crear una nueva. |

No se ha tocado ninguna cuenta, contraseña ni dato de usuario. No se ha
cambiado el sistema de autenticación.

## 4. Pruebas

### Nuevas

`tests/test_arranque_js.py` — 7 pruebas (guardia del paquete):

1. Todos los `js/*.js` parsean **como módulo** (el modo real de servicio).
2. Ninguna declaración de nivel superior repetida.
3. `index.html` sigue cargando `app.js` como módulo.
4. El formulario sigue atado (`#form-entrar`, campos y caja de error únicos).
5. El login usa `sinAcceso` y lee el cuerpo del 401.
6. `mostrarAcceso` acepta motivo y avisa.
7. Las claves `err.sesion`, `err.usuarioClave` y `err.red` existen en es y ca.

`tests/test_login_flujo.py` — 13 pruebas (circuito completo por HTTP real):

| # | Qué comprueba | Resultado |
|---|---|---|
| 1 | Login correcto, cookie `HttpOnly/Path=/; SameSite=Lax; Max-Age=2592000`, token guardado como hash | OK |
| 2 | Contraseña incorrecta → 401 con `clave` y **sin** cookie | OK |
| 2b | Usuario inexistente → mismo 401 genérico (no revela nada) | OK |
| 4 | Persistencia entre peticiones y conexiones nuevas | OK |
| 5 | Cookie inventada no autentica | OK |
| 6 | Ruta protegida: 401 sin sesión, nunca 401 con sesión | OK |
| 7 | Recarga de la página conservando la sesión | OK |
| 8 | Cierre de sesión: cookie a `Max-Age=0` **y** token revocado | OK |
| 10 | Sesión caducada no autentica | OK |
| 10b | Las caducadas se limpian al entrar de nuevo | OK |
| 11 | Dos dispositivos, tokens distintos y ambos válidos | OK |
| — | Cuentas existentes (forma real de `usuarios.json`, con y sin `clave_cambiada`) entran sin migrar | OK |
| — | Entrar no reescribe `usuarios.json` (ni claves ni `sal`) | OK |

### En navegador real (Chromium, instancia local aislada)

| Escenario | Paquete 0.26.1 | Build 0.26.2 |
|---|---|---|
| Consola al cargar | `SyntaxError: Identifier 'pintarResumenImportacion' has already been declared` | sin errores de JavaScript |
| Entrar con credenciales correctas | la página se recarga y vuelve el acceso, sin mensaje | entra en la aplicación |
| Recargar (F5) | — | sigue dentro, sesión viva |
| Contraseña incorrecta | — | «Usuario o contraseña incorrectos.» visible |
| Sesión caducada a mitad de uso | — | vuelve al acceso avisando «Tu sesión ha caducado. Entra de nuevo.» |
| `document.cookie` tras entrar | — | vacío (la cookie es `HttpOnly`, como debe ser) |

## 5. Despliegue y recuperación

- Paquete: `despliegue/soundds-paquete-0.26.2.tar.gz` (y copia como
  `soundds-paquete.tar.gz`, que es el nombre que busca el arranque).
- Verificación: SHA-256 de los dos ficheros y extracción de prueba en local
  (incluye `node --check` del `app.js` **extraído del paquete**).
- Copia de seguridad previa a esta corrección:
  `~/albertai-manteniment/backups-soundds/login-0.26.2/pre-login-fix-2026-11-25.tar.gz`
  (SHA-256 `ccf2ec681783732248fe43339b4a9101f63e4cd89d016e4462bee8a940f5f82c`).
- Volver atrás: restaurar ese tar sobre `soundds/` y reiniciar. No toca
  `datos/`: ni el paquete ni la vuelta atrás escriben en la carpeta de datos.
