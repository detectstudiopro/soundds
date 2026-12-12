# Lo incorporado para el salto a 2.0 — listo para desplegar mañana

Todo está en local, con prueba propia, y **sin desplegar** (a la espera del
reinicio del contenedor). Nada de esto se ha commitado a GitHub tampoco.

## Lo grande (lo que cuesta de verdad)

### 1. Las CINCO VISTAS del modo Disco — como las pediste el 01/12

Tocando dentro se pasa de una a otra. El nombre sale abajo.

| # | Vista | Qué se ve |
|---|---|---|
| 1 | **Dalí** | solo la carátula derritiéndose y goteando |
| 2 | **Cubo** | la carátula en el anillo y debajo un cubo 3D de verdad: tres caras a la vista, nueve baldosas de color en cada una, la de arriba con más luz que la de lado, girando y encendiendo cada baldosa con SU banda del espectro |
| 3 | **Lava** | el panel entero es un mar de lava (tres capas de olas, costra brillante) y la carátula flota encima: la lava **salpica la carátula** y gotea por ella |
| 4 | **Rueda del tiempo** | la carátula dentro de un círculo y el aro **va cambiando de color con el tiempo de la canción** (recorre la paleta entera de principio a fin), con las marcas de minuto y lo que falta como hilo de luz |
| 5 | **Cassette** | el cassette de siempre, como una vista más |

Pruebas: `tests/test_vistas_disco.js` (17 comprobaciones) y
`tests/test_lava_motor.js` (el motor pinta de verdad, con un lienzo de mentira:
9 comprobaciones, incluida la de que el aro cambia de color).

### 2. DESCUBRIMIENTOS: lo que no sabías que tenías en casa

Nueva sección en el Inicio («Todo»):

- **«Nunca has oído a…» / Joyas escondidas** — de tus artistas de siempre, lo
  que menos has escuchado, incluido lo que no has oído NUNCA. Cada fila dice
  por qué está: *no la has oído nunca*, *apenas la has oído*, *se te había
  quedado atrás*.
- **«Descubre esta semana»** — una lista que se **renueva cada lunes** (la
  semilla es la semana ISO: toda la semana la misma lista, el lunes cambia
  sola) y con botón «Poner toda la lista». Sin más de dos seguidas del mismo
  artista.
- **«Tu día musical»** — lo que más sonaba el día que abriste la cuenta.

Pruebas: `test_descubrimientos.py` (9) y `test_descubrir_rutas.py` (4, con
servidor real: dos cuentas, sin sesión no hay rutas, sin historial no se
inventa nada).

### 3. El karaoke guarda tu nota en el servidor (+ ranking de la casa)

Antes el récord vivía en el navegador: al cambiar de móvil se perdía y no
había comparativa. Ahora:

- la nota se guarda **solo si superas** tu mejor de esa canción;
- **«tu mejor te sigue a cualquier aparato»**;
- **ranking de la casa**: nombre y nota, nada más (ni correos ni datos).

Pruebas: `test_karaoke_notas.py` (4).

### 4. CALLEJÓN SIN SALIDA

Si te pones tres canciones seguidas del mismo artista, el automático salta a
otra y te lo dice. No molesta: solo cambia. Si la lista es de un solo artista,
no rompe nada.

Prueba: `test_callejon.js` (10).

## Los arreglos que también van en el paquete

| Arreglo | Prueba |
|---|---|
| **Spotify sí se lee en el Buscador** (página embed, sin clave): canción, lista o álbum. Antes decía «no se puede» y ni lo intentaba | `test_enlaces_spotify.py` (5) |
| **`test_enlace_cliente.js` estaba en rojo** por un marcador viejo del test | verde |
| **Cambio de cuenta ya no deja datos de la otra** (memoria, gustos, biblioteca, favoritos e historial se vacían; al entrar, recarga entera). Este es el fallo grave que viste con Eric | `test_cambio_cuenta.js` (7) |
| **Ninguna cuenta puede nacer con un id repetido** | `test_ids_usuario.py` (3) |
| El correo con «Tus datos» ya salta de línea (no enseñaba `<br>` escrito) | `test_servidor.py` |
| Correo de bienvenida (es/ca) con el icono en Android e iPhone | `docs/correo-bienvenida.md` |

## Estado de las pruebas

- JavaScript: los 30 ficheros en verde.
- Python: `test_servidor.py` en verde salvo el rojo conocido de siempre
  (`test_los_controles_multimedia_estan_completos`).
- Queda pendiente pasar la suite COMPLETA con `tests/correr_suite.sh` justo
  antes de empaquetar.

## Lo que falta para desplegar (mañana)

1. `bash tests/correr_suite.sh` completo.
2. `printf '2.0.0\n' > version.txt` + entrada en el CHANGELOG.
3. Copia de seguridad + SHA-256.
4. Paquete → SFTP → verificación → GitHub → borrar el paquete local.
5. Reinicio del contenedor.

---

# RONDA 2 (mientras dormías): seis mejoras más, seguidas

Todas con prueba propia, en local, sin desplegar.

| # | Mejora | Qué se ve | Prueba |
|---|---|---|---|
| 1 | **Décadas y salto de década** | Tu música década a década (80s, 90s, 2000…) y la década donde andas flojo **se marca**. Tocas una y busca **fuera** música de esa década, diciéndote cuántas ya tienes | `test_descubrir_rutas.py` (3) |
| 2 | **Banda sonora del mes** | Lo que más ha sonado en casa este mes, con los minutos de cada una | `test_descubrimientos.py` + rutas |
| 3 | **Lo que escucháis juntos** | Las canciones que han escuchado dos o más de casa. De los demás solo se ve **cuántos**, nunca quién | ídem |
| 4 | **Letra que se ilumina con el pulso** | La línea de la letra **se enciende cuando la cantas afinada** (en el momento, no solo la nota al final) | motor + CSS |
| 5 | **Karaoke con nota en el servidor** | Tu mejor nota por canción se guarda en el servidor (te sigue a cualquier aparato) y hay **ranking de la casa** | `test_karaoke_notas.py` (4) |
| 6 | **Página pública de presentación** | `presentacion.html`, suelta y estática (para que Google la indexe): qué hace, cómo se instala en Android e iPhone, 0 €, enlace a GitHub | `test_presentacion.py` (4) |

## Cómo se ve en el Inicio (aparte «Descubre»)

Décadas → Banda del mes → Lo que escucháis juntos → Joyas escondidas →
Descubre esta semana → Tu día musical.

## Estado

- JavaScript: **37 ficheros, todos en verde** (8 pruebas nuevas: 5 de vistas y
  motor, callejón, cambio de cuenta).
- Python: suite completa lanzada con `correr_suite.sh` (sin red).


---

# RONDA 3 (todavía de madrugada): el fallo que yo mismo metí

La suite completa lo cazó y está ARREGLADO. Lo cuento porque es de los que
enseñan:

**Qué pasó.** Al añadir la ruta del «salto de década» puse
`from motor import fuentes` DENTRO de `_api`. Python hace que ese nombre sea
**local de la función entera**, así que el buscador de más arriba —que usa el
`fuentes` del módulo— reventaba con `UnboundLocalError` y el servidor cerraba
la conexión. Síntoma: **cualquier búsqueda se quedaba sin respuesta**, y las
pruebas de privacidad y de búsqueda se ponían en rojo sin tener nada roto el
buscador.

**Arreglo.** Se quita el import local (el del módulo ya vale).

**Prueba nueva** para que no vuelva: `tests/test_imports_locales.py` — con el
árbol de sintaxis comprueba que ninguna función haga `from X import Y` de un
nombre que ya esté importado en el módulo. Verificado que pilla el fallo
original.


---

# RONDA 4 (mañana): la puerta con cerradura (registro con aprobación)

Lo que pidió Albert: «no debe entrar cualquiera; para entrar debe darle permiso
un admin». Copiado el patrón de LibraryDS, que lo tiene resuelto.

## Qué cambia

| Antes | Ahora |
|---|---|
| Cualquiera se creaba una cuenta **Pro** y entraba | Registrarse es **pedir entrar**: se guarda la solicitud y no se crea nada |
| — | En el panel de admin, sección **«Solicitudes de ingreso»**: usuario + correo + cuándo. **Aceptar** (crea la cuenta con **7 días de prueba** como LibraryDS y manda el correo de bienvenida) o **Denegar** (manda el correo de rechazo) |
| — | Correo de rechazo: formal pero desenfadado, con `detect.studio.pro@gmail.com` y **sin pie de baja** |
| El récord del karaoke… | (nada que ver, pero venía) |

## Cuenta Pro: 15 € al año, como LibraryDS

- En tu **perfil** aparece «Hacerme Pro (15 €/año)».
- Se **pide** (nunca te la concedes tú).
- En el panel: **«Solicitudes de cuenta Pro»** con «Marcar como pagado y
  aprobar» o «Rechazar».
- Al aprobar, la cuenta pasa a Pro **un año entero**; si ya tenía Pro, los
  días se **suman** desde la fecha de fin (no se pierde lo pagado).

## Detalles que también se arreglaron por el camino

- **El correo de los usuarios ahora se ve en el panel**: va debajo del nombre
  de usuario, para que quepa en el móvil sin desplazar la tabla (era una
  columna aparte que había que buscar).
- **Rutas de administración sin sesión**: reventaban con `None.get(...)` y el
  servidor cerraba la conexión. Ahora: sin sesión → 401, con sesión pero sin
  rol → 403.
- `test_enlace_cliente.js` sigue verde; el índice de HTML se recuperó de
  GitHub tras un fallo de edición mío (queda anotado: hago copia antes de
  escribir el HTML).
