# SoundDS — cola de trabajo

Mejoras pedidas por el propietario. **Lo pendiente está arriba**; lo terminado
queda al final, con la versión en la que entró.

---

## Pendiente

| # | Tema | Estado |
|---|---|---|
| 1 | **Probar el resolvedor de casa** (2.1.52, listo): lanzar `utilidades/arrancar-resolvedor-casa.sh` con el Mac encendido y pegar la dirección en Admin → Sistema | ⏸ cuando Albert esté en casa |
| 2 | **Proxy residencial de pago** (2-10 €/mes, 24/7): decisión de Albert. El campo del panel ya existe (mismo sitio que el de casa) | ⏸ a decidir |
| 3 | **Instagram**: cuenta restringida, hace falta levantar la restricción en la app de Instagram. Token + botón listos en cuanto se pueda | ⏸ bloqueada por Instagram |
| 4 | Mejoras de pódcasts opcionales: avance/retroceso de 30 s en episodios, descarga para sin conexión, cola automática de episodios | ⏸ sin empezar |
| 5 | **Géneros**: etiquetar las canciones desde Admin → «Completar les metadades» (ahora también rellena el género) | ⏸ para cuando quiera |
| 6 | Test con flakes conocidos: `test_importar_archivo.py` | ℹ️ conocido |

## Pendiente (lo anterior, por si acaso)

### INCIDENCIAS DE ALBERT tras 0.26.36 — las 10 revisadas, cerradas en 0.26.37 y 0.26.38

| # | Incidencia | Estado |
|---|---|---|
| 1 | Solo entraban 7 de 132 | ✅ 0.26.37: 115 de 132, medido con la lista real |
| 2 | Vistas que no ciclaban | ✅ 0.26.37: el toque llega a Disco y Análisis |
| 3 | «Conoce esta canción» sin salida | ✅ 0.26.37: botón grande fuera del notch |
| 4 | Carátula del disco = la anterior | ✅ 0.26.37: `sonandoAhora` manda |
| 5 | Charco/Disolución feas | ✅ 0.26.37: caústicas, bokeh, iris + 4 vistas |
| 6 | Análisis cortado | ✅ 0.26.37: panel desplazable |
| 7 | Reproductor sobre Novedades | ✅ 0.26.38: **faltaba el panel flotante de Novedades en el HTML**; reconstruido y verificado sobre el reproductor. Ninguna vista queda tapada (medido en escritorio y a 390 px) |
| 8 | Nombres de vistas sin traducir | ✅ 0.26.37: claves `lava.*`; auditoría nueva en 0.26.38 (0 claves huérfanas) |
| 9 | Radio no hacía nada | ✅ 0.26.38: ponía la cola pero **no arrancaba**; ahora suena (y el DJ igual) |
| 10 | Secciones tipo Spotify | ✅ 0.26.37: Hecho para ti, Más como…, Nostalgia, Ambientes, Canta tú también… |

Pedidos nuevos de Albert resueltos en 0.26.38:

- **«Si no estoy atento, el iPhone se bloquea y la lista deja de cargar»** →
  bloqueo de pantalla (Wake Lock) durante la importación; probado en el
  navegador real (pedido y concedido).
- **«Rediseña la barra de arriba: la versión debajo del título, que «salir» no
  se salga y los botones centrados»** → hecho y verificado a 320/390 px.
- Disco completo: faltaba su maqueta (anillo de progreso, barras del
  espectro, título y artista). Reconstruida.

### MISIÓN INTEGRAL: ROLES, PRIVACIDAD DE USUARIOS Y COMPARTICIÓN DE LISTAS — HECHA en 0.26.5 (pendiente de desplegar con autorización)

Encargo recibido por Albert (prompt completo conservado en este repositorio como
`docs/ENCARGO-ROLES-PRIVACIDAD-LISTAS.md`). Resumen de lo que hay que hacer:

1. **Roles**: solo «Admin» y «Pro». Desaparece «Familiar» de toda la interfaz,
   la API y la persistencia. Las cuentas con rol Familiar pasan a Pro
   conservando datos, listas, bibliotecas y permisos.
2. **Privacidad**: ningún usuario Pro puede descubrir qué otras cuentas
   existen (nada de listados, desplegables, buscadores ni endpoints que
   devuelvan directorios). Admin mantiene su gestión de usuarios.
3. **Listas**: fin del concepto «lista familiar». Las listas son **privadas**
   por defecto; el creador puede hacerlas **públicas** y volver a ocultarlas
   cuando quiera, sin perder canciones ni orden ni duplicarlas.
4. **Compartir con personas concretas**: al crear/editar una lista, opción
   «¿Quieres compartir esta lista con otros usuarios?» (No por defecto). Si
   Sí: se escriben a mano los correos (nada de desplegables); el servidor
   comprueba qué cuentas existen y avisa de las que no («El usuario X no
   existe»), sin generar invitaciones para direcciones inválidas y sin poder
   usarse para descubrir usuarios de forma masiva.
5. **Notificación interna**: cada destinatario recibe un mensaje dentro de
   SoundDS (no correo, no SMTP): «¡Hola, Nadine! Dídac te ha recomendado una
   lista musical» con «Sí, abrir lista» / «No, gracias». Abrir da acceso SOLO
   a esa lista: nunca a la biblioteca, historial ni datos de otro usuario.
   Aceptar/rechazar se comprueba en el servidor; nadie ve las invitaciones de
   otro.
6. **Independencia**: compartir una lista NO la hace pública; hacerla pública
   NO crea invitaciones.
7. **Conservar** cuentas, IDs, autenticación, bibliotecas, listas, orden,
   historiales, estadísticas, favoritos, preferencias, datos de Experience,
   notificaciones existentes y el funcionamiento del reproductor y la
   búsqueda. Nada de SkateDS ni LibraryDS. Sin costes ni servicios nuevos.
8. **Pruebas obligatorias** A–I del encargo (roles, privacidad, creación,
   compartir con varios destinatarios, correo inexistente, aceptar/rechazar,
   cambiar visibilidad, conservación de datos y seguridad/permisos en
   servidor).
9. Documentar, versionar y dejar constancia de pruebas y limitaciones.
   Producción intacta hasta autorización expresa de Albert.

**Resultado (0.26.5, sin desplegar):** roles `admin`/`pro` (familiar migra a pro,
free pasa a modalidad), `/api/usuarios` cerrado a usuarios Pro, listas privadas
por defecto, `publica` conmutable por el dueño, invitaciones internas por correo
(`lista_invitaciones`, `/api/lista-invitar`, `/api/invitaciones`,
`/api/invitacion-responder`) con tope anti-escaneo, sin correos. 18 pruebas en
`tests/test_roles_listas.py` en verde. Falta: autorización de Albert para
desplegar y reiniciar (junto con las gráficas comparativas de 0.26.4).

### INCIDENCIA DE ACCESO (0.26.2) — corregida, falta desplegar

El 25/11/2026 los usuarios no podían entrar: se veía el acceso, se escribían
las credenciales y volvía el acceso **sin mensaje**. Causa: el paquete de
0.26.1 llevaba `js/app.js` con `pintarResumenImportacion` declarada dos veces;
como el fichero se carga como módulo, eso es un `SyntaxError` que dejaba la
interfaz sin JavaScript y el formulario hacía envío nativo. Corregido en
0.26.2 (una sola declaración), con mensajes de error de acceso, aviso al
caducar la sesión y revocación del token al cerrar sesión.

- Paquete listo: `despliegue/soundds-paquete-0.26.2.tar.gz`
- Pruebas nuevas: `tests/test_arranque_js.py` (7) y `tests/test_login_flujo.py` (13)
- **Falta**: autorización de Albert para desplegar y reiniciar una vez.

### IMPORTADOR UNIVERSAL DE LISTAS (0.26.1) — hecho el código, falta que lo veas

Implementado el 24/11/2026: Spotify, YouTube/YouTube Music y Deezer se leen
por adaptadores independientes (`motor/plataformas/`), solo con metadatos y
sin descargar audio; Apple Music, Amazon, Tidal, SoundCloud y Qobuz explican
por qué hoy no se pueden. El desplegable de importar de siempre está ampliado,
se conserva el nombre original de la lista (se puede crear una lista nueva con
ese nombre) y al final hay un resumen con los totales.

**Lo que falta, y solo tú puedes hacerlo**: abrir la app y, con una lista
pública de cada plataforma de verdad, comprobar que
1. el desplegable muestra las plataformas nuevas,
2. al pegar el enlace se ven el nombre y el número de canciones,
3. el proceso avanza por tandas sin colgarse,
4. si una canción tiene varias coincidencias te pregunta cuál es,
5. al terminar aparece la lista con el nombre original y se reproduce.

**Prueba física anotada**: hasta que eso pase, el importador está
«implementado y probado automáticamente», NO «verificado físicamente».

### ESTADO A 23/11/2026 (versión 0.25.1) — qué toca ya

**Hecho esta noche, con pruebas en verde**: radar musical del usuario
(6 ejes explicados), corrección de los hitos y el calendario (tiempo
efectivo sin doble conteo, ningún hito afirmado con una sola escucha),
ficha de usuario de Admin visible, diagnóstico de Admin que ya no miente,
cuentas de Google/Microsoft que no se abren con clave vacía, el catalán de
`js/i18n.js` que rompía el módulo entero, la ventana «Configuración» que se
quedaba en blanco, y la contraseña de aplicación de Google con espacios.

**Lo siguiente, por orden**:

1. **Autorización para desplegar** (`docs/DESPLIEGUE-PENDIENTE-AUTORIZACION.md`).
   Sin ella todo se queda local. Es la palanca mayor que hay ahora mismo.
2. **Rediseño visual**: la interfaz que ve el usuario. El radar es la primera
   pieza; faltan el resto de secciones (inicio, biblioteca, reproductor,
   listas, fichas, Resumen Musical) con el mismo lenguaje visual.
3. **Pruebas físicas**: móvil Android, coche, capturas de pantalla. Necesitan
   el navegador de Albert; no se pueden hacer desde aquí.

### DECISIÓN TUYA PENDIENTE: la importación de listas (8 pruebas en rojo)

La dejaste aparcada. Queda documentada exactamente para que puedas decidir:

- **Causa 1 · el filtro de emisoras se pasa de listo.** `motor/fuentes.py`
  descarta como emisora cualquier línea que contenga «radio», «fm», «cadena»…
  Eso se lleva por delante canciones reales: «Radio Futura — Escuela de
  Calor» es una canción, y se cae. De ahí los fallos de
  `test_m3u_con_extinf`, `test_texto_una_por_linea_con_numeros` y compañía.
  **Arreglo posible y corto**: que el filtro solo descarte una línea cuando
  NO se parte como «artista — título» (o cuando es una dirección de stream),
  y que las líneas con « - » se dejen pasar. Una condición, no una reescritura.
- **Causa 2 · los topes no se avisan.** `test_limite_de_entradas` y
  `test_limite_de_tamano` esperan un 400 al pasarse de 5.000 entradas o de
  3 MB, y el servidor responde 200 procesando lo que puede. Falta el rechazo
  explícito con el motivo, para que el usuario sepa por qué no entró todo.

Si me autorizas a desaparcarla, se hace en una iteración corta y verifica con
la suite entera.

### INCIDENCIAS NUEVAS (21/11/2026, pedidas por el dueño)

Cuatro incidencias/mejoras en curso de investigacion. **No estan resueltas**
hasta tener pruebas verificables. El encargado de investigarlas es un
subagente aislado (solo lectura del proyecto; escribe sus propuestas en
`/tmp/_sds_incidencias/`, nunca en el proyecto).

#### I-1 · Importar M3U guardado en el dispositivo — ABSORBIDA por el Bloque 3 (0.24.7)

**Que pide**: en Listas, poder elegir un fichero `.m3u` (o `.m3u8`) del
aparato con el selector de archivos del navegador, y importarlo con el
sistema de identificacion musical que ya existe.

**Como esta hoy**: motor/fuentes.py `importar_lista(origen, datos)` admite
`origen="m3u"` y `origen="texto"`; `js/app.js` («IMPORTAR LISTAS»,
`$('imp-lista-buscar')`) y `/api/importar-a-lista` en servidor.py ya los
usan, pero la ventana de importar (`index.html`, `#imp-lista`) solo deja
PEGAR texto en un `textarea`. Amplia la tarea 5 de mas abajo.

**Ojo con iPhone/Safari**: `<input type="file">` con `accept` funciona, pero
hay que comprobarlo en Safari real (iOS permite elegir de iCloud Drive, que
descarga el fichero). No romper la importacion por enlace (Deezer) que ya
funciona.

#### I-2 · Anadir canciones a mano a una lista — RESUELTA (0.24.8)

**Que pide**: al anadir canciones manualmente una a una desde «Anadir
canciones» de una lista, SoundDS vuelve a la pagina de inicio y las
canciones no se incorporan.

**Donde mirar**: dialogo de elegir canciones en `js/app.js`
(`elegirCanciones`, botones `[data-anadir]`) y el endpoint
`/api/lista-anadir` de `servidor.py` (ruta alrededor de la linea 2957,
comprobado el 21/11/2026). Reproducir con servidor aislado antes de
tocar nada.

#### I-3 · «Anadir a lista» debe permitir crear lista nueva — VERIFICADA Y FIJADA (0.24.10)

**Que pide**: en el dialogo de «Anadir a lista», ademas de elegir una lista
existente, poder crear una nueva y anadir la cancion directamente.

**Estado real verificado (21/11/2026)**: `js/app.js` TIENE
`_crearListaBloque()` (linea 2768) y `elegirListaPara()` (linea 2794) la
llama en los dos casos (sin listas, linea 2802; con listas, linea 2825).
**Hay que reproducir el flujo real** para ver por que el dueño no ve la
opcion de crear: no dar por perdido el codigo existente.

### Procedimiento de integración de I-1..I-4 (acordado 21/11/2026)

El subagente de investigación trabaja AISLADO y en SOLO LECTURA sobre el
proyecto: escribe informe y parches propuestos unicamente en
`/tmp/_sds_incidencias/`. La integracion la hace el agente principal, en el
hilo de la mision, con estas reglas:

1. Revisar su informe y sus parches SIN aplicarlos a ciegas.
2. Aplicar solo lo que tenga prueba verificable detras (reproduccion del
   fallo, antes/despues).
3. Respetar el trabajo ajeno: `servidor.py`, `index.html` y `js/i18n.js`
   tienen cambios sin commitear de JCode; los parches se aplican encima,
   nunca revirtiendolos.
4. `js/app.js` lo edita solo el agente principal (evita conflictos): si un
   parche toca app.js, se integra a mano, por tramos, con `node --check`.
5. Nada de produccion ni de la instancia 8951.

#### I-4 · Karaoke: encontrar la letra correcta — CORREGIDO (0.24.10)

**Que pide**: reducir resultados incorrectos, busquedas sin fruto y
coincidencias con canciones de titulo o artista parecido.

**Como esta hoy**: letra sincronizada en `servidor.py` (funcion del lrclib,
alrededor de la linea 2134) que consulta lrclib.net por tres caminos
(`get`, `search` y busqueda amplia). Combinar titulo, artista, version,
idioma y duracion; las fuentes nuevas tienen que ser GRATIS y sin clave.
No inventar letras ni presentar una coincidencia dudosa como correcta.

---


### 5 · Cargar listas guardadas en el propio dispositivo

**Qué pide**: en Listas, además de pegar un enlace, un botón de **«Cargar
lista»** que abra un selector de ficheros del aparato (el `<input type="file">`
del navegador) y lea la lista de ahí, sin tener que copiar y pegar nada.

**Cómo está hoy**: `js/app.js` («IMPORTAR LISTAS») y `/api/importar-a-lista`
admiten tres orígenes: enlace de Deezer, **texto pegado** y **fichero M3U**.
La ventana de importar (`index.html`, `#imp-lista`) solo deja pegar texto en
un `textarea`.

**Lo que hay que hacer** (nada nuevo en el servidor, es interfaz):
1. Añadir un cuarto origen «Fichero del dispositivo» (o un botón aparte) con
   `<input type="file" accept=".m3u,.m3u8,.txt">`.
2. Leer el fichero en el navegador (`FileReader`/`file.text()`) y mandarlo por
   `datos` con `origen: "m3u"` si termina en `.m3u`, o `origen: "texto"` si es
   `.txt` (una canción por línea).
3. Ojo con los ficheros grandes: el `textarea` actual no tiene límite, pero el
   cuerpo del POST sí conviene mirarlo (si acaso, trocear o avisar).


### 3 · La carátula se ve deformada y de mala calidad

**Qué pide**: que se vea mejor, sin desbordar el tamaño ni quedar muy pequeña.

**Falta**: la captura que dijo que pasaba. Sin verla no se sabe si el problema
está en la imagen de origen (se amplía y se ve borrosa), en el escalado o en
el recorte.

**Dónde mirar cuando llegue**:
- Reproductor: `img.player-caratula` (index.html:233, 44×44) y `#p-caratula`;
  CSS `css/soundds.css:326` (`object-fit: cover`, ya puesto).
- Exploradora: `#esc-caratula` (index.html:662), CSS `css/soundds.css:668`.
- Rejija y filas: `css/soundds.css:289` (48×48) y `:437`
  (`.carrusel .tarjeta img`, `aspect-ratio: 1`).
- Acceso: `css/acceso.css:349` (`aspect-ratio: 1`).
- De dónde salen: `/api/admin/subir-caratura` (servidor.py); si la canción no
  tiene, se usa `img/sin-caratula.svg`.

### 4 · Pocas canciones con letra en karaoke

**Qué pide**: si se puede buscar en más sitios para encontrar la letra.

**Dónde está**: letra sincronizada en `servidor.py` (función del lrclib), que
consulta **lrclib.net** por tres caminos: `get`, `search` y búsqueda amplia.

**Opciones a estudiar, todas de coste 0**:
1. Reintentos y variantes como se hizo con el buscador (`motor/fuentes.py`):
   «título + artista», «título», «artista + título», y sin el featuring ni lo
   que vaya entre paréntesis, que es lo que más suele estorbar.
2. Fuentes alternativas **sin clave**: lyrics.ovh da letra en texto, no
   sincronizada. Serviría para mostrar la letra aunque no sea karaoke.
3. Para karaoke de verdad hace falta LRC sincronizado: además de lrclib, mirar
   réplicas o instancias públicas, y que el catálogo de SoundDS pueda guardar
   un `.lrc` local (ya existe `/api/letra-guardar`, la carpeta `datos/letras/`
   y la prueba `test_letra_local_del_equipo`).
4. Avisar honestamente cuando no haya letra: ya existe
   `test_letra_no_se_inventa_si_no_hay`; no inventar nunca una letra.

**No hacer**: servicios de pago ni claves que haya que crear.

---

## Hecho

### 0.25.0 · Bloque 12: estabilizacion y aceptacion

- Corregido el fallo del modulo de traducciones (`AP` inexistente).
- `tests/test_i18n_modulo.js`: 703 claves por idioma, paridad y huecos.
- Rendimiento medido (2.000 canciones / 8.000 escuchas): 198 ms biblioteca.
- Paquete reconstruido y probado; copia recuperable de 3,8 MB.
- **Sin desplegar**: `docs/DESPLIEGUE-PENDIENTE-AUTORIZACION.md`.
- Pendiente fisico: capturas, telefono Android y coche, incidencia #3.


### 0.24.14 · Bloque 11 (1ª parte): listas inteligentes y radio

- Listas inteligentes con 5 criterios reales, privadas y luego normales.
- Radio de una canción: mismo artista/disco + resto al azar, sin repetir.
- 15 pruebas nuevas; aislamiento entre cuentas comprobado por HTTP.
- **Pendiente**: integraciones externas gratuitas (Last.fm/MusicBrainz),
  fichas de artista/álbum, velocidad/tono, cola multidispositivo.


### 0.24.13 · Android: controles completos y dossier Android Auto

- `stop` y `seekto` en MediaSession (Android; iOS/CarPlay intactos).
- 13 comprobaciones reales de los controles (`tests/test_media_session.js`).
- Dossier `docs/ANDROID-AUTO.md`: causas, arquitectura mínima y validación.
- **Bloqueado**: componente nativo (sin SDK Android en este equipo).

### 0.24.12 · Bloque 10 (1ª parte): accesibilidad y reproductor

- Contraste auditado (WCAG AA en todos los pares medibles).
- Caratula del reproductor con forma fija; barra de progreso mas comoda.
- Movimiento reducido para quien lo pide.
- **Pendiente**: revision visual completa (necesita verse en pantalla).


### 0.24.11 · Bloque 9: correo simulado, historial, privacidad y mis datos

- Envío simulado (sin SMTP) + historial de envíos en la ventana de correo.
- Consentimientos por finalidad (aceptar/revocar, con versión y fecha).
- Consulta y descarga de mis datos (sin sal ni hash).
- Token de aceptación de listas: firmado, 7 días, un solo uso, idempotente.
- 12 pruebas nuevas (PruebasBloque9). Suite: 218 en verde.

### 0.24.10 · I-3 verificada, I-4 corregida, prueba Free de 30 dias y auditoria

- **I-3**: el flujo de crear lista desde «Añadir a lista» funciona (no se
  pudo reproducir el fallo original); se fija con prueba real de flujo
  (14 comprobaciones) y prueba HTTP con aislamiento, y se hace visible con
  un rotulo sobre el bloque de crear.
- **I-4**: la busqueda de letra ya no acepta el primer resultado: puntua
  titulo, artista y duracion; 12 pruebas con lrclib mockeado.
- **Prueba Free**: rol free con 30 dias, bloqueo al vencer sin borrar nada,
  ampliacion por admin con historial y cerrojo, auditoria en fichero de
  solo-anadir y pestana nueva en administracion. 11 pruebas.


### 0.24.8 · I-2 resuelta: importar canciones a mano funciona y guarda el orden

- Dos causas raiz: la tanda avanzaba antes de resolver las ambiguas (la
  eleccion se perdia: «Añadida · 0») y `pintarListaDetalle` no existia (el
  camino de exito lanzaba ReferenceError y la interfaz nunca se actualizaba).
- El servidor resuelve la tanda entera y solo inserta cuando no queda ninguna
  ambigua, en el orden del fichero y sin duplicados.
- Prueba real de flujo (`tests/test_importar_flujo.js`, 24 comprobaciones)
  enganchada a la suite.

### 0.24.7 · Importar listas desde un archivo del dispositivo (incluye I-1)

- Selector de archivos nativo (`.m3u`, `.m3u8`, `.txt`) que se lee en el
  navegador y alimenta el flujo de importar que yaexistía.
- M3U con EXTINF y sin EXTINF (rutas); BOM de UTF-8 fuera; formato no
  admitido rechazado; límites de 1 MB y 1000 entradas.
- Coincidencias ambiguas: se pregunta cuál es la correcta (o «ninguna») en
  vez de elegir en silencio.
- Catalán completo de la ventana de importar (faltaba entero).
- 21 pruebas nuevas (`PruebasImportarArchivo`).
- **I-1 queda absorbida por este bloque** (era la misma tarea). I-2, I-3 e
  I-4 siguen PENDIENTES.


### 0.24.6 · OAuth administrable (Google y Microsoft desde Administración)

- Pestaña nueva con Client ID / Client Secret / Tenant por proveedor.
- El secreto NUNCA viaja al navegador: solo una pista del Client ID.
- Estados: sin configurar / guardada / verificada (verificada la marca el
  servidor tras un acceso real; se reinicia al cambiar credenciales).
- Efecto inmediato al guardar o borrar, sin reiniciar el servidor.
- 8 pruebas nuevas (`PruebasOAuthAdmin`).

### 0.24.5 · Administración: gráficas de uso y ficha de usuario (frontal)

El backend de JCode estaba escrito pero SIN CABLEAR. Ahora funciona:

- **Gráficas**: seis SVG reales (reproducciones, horas, activos, uso por
  función, Experience, completas/saltos/parciales) con tooltips, ejes y
  estado vacío traducido. Los datos salen de `/api/admin/graficas`.
- **Ficha de usuario**: selector de cuentas reales + ficha completa en 9
  bloques desde `/api/admin/ficha-usuario`, con estados de carga/error/vacío.
  Nunca muestra sal ni hash.
- **68 claves nuevas es/ca**; orígenes y tipos de evento traducidos.
- **7 pruebas nuevas** (`PruebasAdminGraficasFichas`).

**Tres fallos de fondo encontrados y corregidos al verificar** (no al
programar), todos con prueba que los cubre:

1. `esc()` de `js/app.js` estaba roto: no escapaba nada salvo el apóstrofe.
   Cualquier texto de usuario entraba crudo en HTML y SVG. Arreglado en su
   origen; regresión cubierta por `test_esc_escapa_de_verdad`.
2. El servidor no arrancaba con `SOUNDDS_MOTOR_SIMULADO` (la suite y las
   instancias de validación arrancan así): `motor` caía en el paquete
   simulado, sin los módulos de OAuth, y el import moría.
   `tests/simulado/motor/__init__.py` ahora superpone el motor real.
3. `js/i18n.js` no parseaba: apóstrofe recto en una clave catalana nueva
   rompía el módulo entero (el frontal no cargaba). Arreglado.


### 0.23.1 · Barra de 6, inicio en 5 bloques, listas y correos

- **Barra de abajo en 6 botones** (Inicio · Buscar · Biblioteca · Listas ·
  Tu música · Experience): con siete el propietario lo vio apretado en su
  móvil; «Favoritos» se quitó y se alcanza desde el bloque de la pantalla de
  inicio. Medido a 390 px: nada se corta. En escritorio siguen los 7.
- **Pantalla de inicio en 5 bloques** (Seguir escuchando · Mi música · Mis
  listas · Favoritos · Biblioteca), y se eliminó el atajo `bib-accesos`.
- **Correos**: logo centrado con tabla (Gmail no entiende `flex`),
  cabeceras `List-Unsubscribe(-Post)` con el enlace personal, «Para» propio y
  `Reply-To`; sin envoltorio para que el enlace no se parta.
- **Arreglos**: barra de «Terminar» de Experience que no se ocultaba
  (`display:flex` pisaba el `hidden`), importar listas con números
  («1. Artista - Canción»), «Añadir a lista» sin opción de crear lista nueva
  cuando ya existían, y la ventana de una lista que ignoraba la vista
  iconos/lista (ahora lleva su selector).
- Pruebas: **140 en verde**.


### 0.22.20 · Correos: plantillas nuevas, lista compartida y botón de guardar

Todo el encargo de correo quedó como pedía el propietario, en los **dos
idiomas** y con **pie de baja** en todos:

- **Novedades**: la plantilla se alimenta de las novedades de la última
  versión (viñetas «• texto»). Si esa versión no tiene ninguna, se deja el
  texto de partida editable con el formato «• [Nombre de la función]:
  [explicación breve]».
- **Reinicios programados**: las horas ya no se escriben a mano dentro del
  texto. Hay tres campos (inicio, fin, zona horaria) que se meten solos en
  `[Hora inicio]`, `[Hora fin]` y `[Zona horaria]`, se avisa antes de enviar
  si queda alguno vacío, y solo se ven con esa plantilla.
- **Errores o caídas**: texto nuevo, tono cercano.
- **Diseño del correo**: dos temas sobre la misma estructura (logo arriba,
  texto aireado, pie de baja). «Vivo» (novedades y lista compartida) con fondo
  oscuro, GIF de onda de sonido animado (`img/onda-sonido.gif`, generado con
  PIL) y botón grande de degradado rosa-naranja, esquinas muy redondeadas y
  texto en mayúsculas y negrita. «Sereno» (avisos) con fondo claro, colores
  tranquilos, sin animaciones y sin botón que no lleve a ningún sitio.
- **El HTML se pinta del mismo texto que se envía**: si el administrador edita
  el cuerpo, el correo que se ve cambia igual. Nunca se contradicen.
- **Compartir una lista ya no comparte al marcar**: hay un botón «Guardar y
  avisar por correo» por lista, las casillas solo apuntan el cambio, y si
  cierras la configuración con algo sin guardar te avisa. Al guardar se manda
  el correo a quien acaba de recibir la lista (a los que ya la tenían no se
  les repite), en su idioma y con su enlace de baja. Quien esté de baja se
  excluye; quien no tenga correo se dice.
- **Pruebas**: 22 en la clase de correos (eran 16), 115 en total.
- **Logo nuevo de SoundDS**: se va el fondo verde con la onda blanca fija. Los
  iconos del sistema (favicon, instalar la app, mediaSession) son ahora la
  onda de cinco colores sobre fondo oscuro, y **el logo de la app se anima**
  (`img/onda-logo.gif`) junto al nombre de marca: acceso, cabecera y página
  de baja. `theme_color` del manifiesto ya no es verde. Copia del logo
  anterior en `despliegue/copias-de-seguridad/img-pre-onda-*`.
- **Paleta completa (0.22.21)**: el verde se va también de los botones y de
  las carátulas de reserva. Acento `#8f74ff` (violeta), tinta `#17093a`,
  `sin-caratula.svg` violeta y `caratula-t1.svg` rosa. Solo quedan en verde
  los verdes semánticos de «OK» de las pruebas internas.
- **Cinco avisos de producción cerrados (0.22.22)**: «A uno» enviaba por id
  y la ventana manda el nombre (por eso no enviaba); los textos sin idioma
  venían de un `i18n.js` cacheado (imports y precache con `?v=` ahora); la
  regla de avisos es ahora **todos los avisos a todos los usuarios**
  (novedades, errores, reinicios o mensaje a mano), con el contenido técnico
  de «Novedades» sin viñetas para los familiares; el logo se queda sin la
  tarjeta de fondo (`mix-blend-mode: screen`); y los iconos del móvil llevan
  `?v=` para que el SO los renueve. El botón de probar correo explica ahora
  el motivo del fallo. Segunda tanda del mismo día: se descargaba otra
  canción (el botón miraba la biblioteca, no la que suena), las canciones
  descargadas no se podían oír desde «Baixades», la pestaña no se marcaba,
  botón de VISTA PREVIA en los correos, SMTP listo para contraseña de
  aplicación y el icono de marca (onda animada, transparente) en «Tu música».
  125 pruebas.
- **0.22.23 (19-20/11)**: el correo NO SALÍA por un fallo nuestro: el
  formulario guarda el usuario como `usuario` y el enviador lo buscaba como
  `user` (nunca hacía login → «530 Authentication Required» de Gmail).
  Arreglado leyendo las dos claves; la contraseña de aplicación se guarda sin
  espacios; el logo del correo es el animado por URL pública; la vista previa
  ya se abre delante de todo; las novedades se pueden escribir en castellano y
  en catalán (el correo coge las de su idioma); la carátula de la vista de
  escucha se ve entera con su proporción; el icono de «Tu música» centrado con
  los demás. 128 pruebas.
- **En cola (20/11, del correo de 0.22.23)**: en el correo de novedades (tema
  vivo) el logo se ve DOS veces: la onda animada de la cabecera (44 px) y
  además el `onda-sonido.gif` de 40x20 del mismo tema. Se quita el segundo.

- **0.23.0 — Experience fase 1 + escritorio (noche del 19 al 20/11)**: barra
  lateral en pantallas grandes, rejillas y listas a varias columnas,
  reproductor en barra ancha, vista de escucha como ventana, pestaña
  Experience con 6 ambientes y fotos de IA, eventos de escucha y de actividad
  guardados en el servidor con aislamiento por usuario, ajuste de privacidad y
  11 pruebas nuevas. 138 pruebas en verde.


---

## Hecho

### IMPORTADOR UNIVERSAL DE LISTAS (0.26.0, noche del 24/11)

Encargo del propietario: que se pueda pegar el enlace de una lista de otra
plataforma en el desplegable que ya existía y que SoundDS la importe. Hecho
con adaptadores independientes; documentación y pruebas reales de cada
plataforma en `docs/IMPORTADOR-UNIVERSAL.md`.

- **Spotify, YouTube/YouTube Music y Deezer funcionan sin cuenta y sin gasto.**
  Spotify por su página embed pública; YouTube/YouTube Music con el `yt-dlp`
  que ya viajaba dentro de SoundDS, en modo solo-lectura; Deezer por su API
  pública de siempre, ahora envuelta en adaptador.
- **Apple Music, Amazon Music, Tidal, SoundCloud y Qobuz se dicen con su
  motivo** (credenciales de pago o clave de API) en los dos idiomas. No se
  simula ninguna importación.
- **El enlace manda**: si se elige Spotify en el desplegable pero el enlace es
  de Deezer, se usa Deezer; si es de Apple, se explica el límite de Apple.
- **El nombre original de la lista se conserva** y se puede crear una lista
  nueva con ese nombre (opción por omisión). El orden original se mantiene.
- **Resumen final**: nombre, plataforma, total, identificadas solas, las que
  hubo que confirmar una a una y las que no se encontraron.
- **Ningún audio se descarga ni se copia**: los adaptadores solo leen
  metadatos y la reproducción sigue siendo la de SoundDS.
- 26 pruebas nuevas (`tests/test_plataformas.py`) y 3 casos reales más en el
  arnés del flujo del cliente (`tests/test_importar_flujo.js`): 56
  comprobaciones en total.

### CONSENTIMIENTO ACTIVO POR OMISIÓN (0.26.0, 24/11)

Petición del propietario: «por defecto en privacidad y mis datos esté todo
activado; que sea el usuario que si no quiere que se recogan datos lo tenga
que desactivar». Antes era al revés. Con registro con fecha y versión de los
textos en cada cuenta nueva, y 5 pruebas nuevas.

### HIGIENE DEL ARNÉS (0.26.0, 24/11) — detectado, NO arreglado

Las pruebas del parser de M3U/texto (`tests/test_importar_archivo.py`) se
ejecutan con el motor **real** o el **simulado** según el orden alfabético de
los ficheros de prueba: `tests/test_buscador_real.py` necesita la red de verdad,
así que deja `motor` cargado en el proceso y los que van después lo heredan.
Resultado: dos pruebas del parser fallan dentro de la suite completa y pasan
cuando se ejecutan solas. No es un fallo de la importación.

**Arreglo intentado y revertido**: forzar la recarga del motor simulado dentro
del fichero. Rompía `tests/test_servidor.py`, que comparte el módulo
`servidor` ya cargado con el motor real (de 14 rojos a 25).

**Arreglo de verdad, para cuando haya tiempo**: que cada fichero de prueba
corra en su propio proceso (por ejemplo con `pytest-forked` o un
`conftest.py` que reparta por fichero), manteniendo `tests/test_buscador_real.py`
como el único que habla con la red de verdad. Mientras tanto, el recuento
de rojos de la suite completa incluye esas dos de más; las pruebas SOLAS
pasan.

---

# COLA DE TRABAJO PENDIENTE (persistente)

Orden de la cola. Cada tarea se retoma sola al terminar la anterior: no hace
falta que Albert la recuerde.

| # | Tarea | Estado | Dependencia |
|---|---|---|---|
| COLA-05 | Corrección del envío de correo SMTP («SMTP AUTH extension not supported by server») | **CERRADA en 0.26.19** | — |
| COLA-06 | (libre) | — | — |

## COLA-05 · Corrección del envío de correo SMTP

Encargo de Albert (27/11/2026, después de lanzar la misión 1.x):
«AÑADIR A LA COLA DE TRABAJO. NO EJECUTAR TODAVÍA.»

- **Prioridad**: corrección funcional pendiente.
- **Dependencia**: finalización de la misión SoundDS 1.x actualmente en curso.
- **Estado**: **CERRADA** — resuelta y desplegada en 0.26.19.
  Causa real: `smtp.json` se guardaba sin la clave `tls`, así que la
  negociación STARTTLS no ocurría y el servidor rechazaba «SMTP AUTH
  extension not supported by server». Ahora STARTTLS se negocia siempre
  antes de autenticarse y se vuelve a enviar EHLO después. Pruebas en
  `tests/test_servidor.py::PruebasSMTP` y `::PruebasCorreoMasivo`.

**Síntoma** — al usar la función de prueba de correo de SoundDS:
`SMTP AUTH extension not supported by server`, con servidor `smtp.gmail.com`,
puerto `587`, TLS activado y proveedor Gmail.

**Trabajo a realizar cuando llegue el turno** (investigar la causa real en la
implementación SMTP de SoundDS, no suponer que la contraseña está mal):

1. que la conexión SMTP se establezca correctamente;
2. que se envíe EHLO;
3. que se negocie STARTTLS antes de autenticarse;
4. que se vuelva a enviar EHLO **después** de STARTTLS;
5. que SMTP AUTH esté disponible antes de intentar la autenticación;
6. que la autenticación use correctamente las credenciales existentes.

**Protección de credenciales**: no mostrar ni registrar contraseñas, tokens ni
secretos; no sobrescribir credenciales existentes; mantener el comportamiento de
contraseña vacía (no cambiar la que ya está guardada); no modificar otros
sistemas de correo ni configuraciones compartidas; no enviar mensajes reales sin
autorización.

**Pruebas**: reproducir el problema, verificar la negociación STARTTLS y la
autenticación, comprobar errores de conexión y de autenticación, y dejar las
funciones existentes intactas. Documentar resultado y procedimiento de
recuperación.

**Restricciones**: no interrumpir la misión 1.x; no modificar producción ni
desplegar sin autorización expresa; no generar costes; backup recuperable y
SHA-256 antes de los cambios; no hacer una auditoría general.

**Dónde mirar primero**: `motor/correo.py` (o el módulo que abra la sesión
SMTP), `servidor.py` (ruta de prueba de correo de Administración) y
`tests/test_correo.py`.

---

## INCIDENCIA 03/12/2026 (noche) — «no pasa de canción» y el Dúo invisible

**Síntoma** (Albert, en el coche con Android Auto y luego en casa): al acabar
una canción la siguiente no arrancaba. Y el botón «Dúo» no aparecía por
ningún sitio.

**Causa 1 — la dirección de audio envuelta DOS veces** (309 × 403 en el
registro de producción de una sola tarde):
`precargarSiguiente` guardaba la dirección YA envuelta
(`/api/audio-remoto?url=…`) y `sonarFicha` la envolvía otra vez, así que el
navegador pedía `/api/audio-remoto?url=/api/audio-remoto?url=…` y el servidor
contestaba **403 «dirección no permitida»**. Con la pantalla bloqueada aún
peor: el reintento depende de un `setTimeout`, y bloqueada los temporizadores
están suspendidos → la canción no arrancaba NUNCA.

- Arreglado en 2.1.9: `urlDeAudio(r)` envuelve **una sola vez** y la precarga
  guarda la dirección LIMPIA (`url`, `mime`).
- Prueba de regresión: `tests/test_audio_precarga.js` (viaje completo
  resolvedor → precarga → navegador) y comprobado en navegador real: la
  canción avanza y suena (`vecesEnvoltorio: 1`, `pausado: false`).

**Causa 2 — los botones del karaoke DEBAJO de la letra**: la caja de la letra
crece al cargar y se llevaba «Dúo», «Canta y puntúa» y «Poner la letra» por
debajo del borde (nunca se veían con letra larga).

- Arreglado en 2.1.9: fila `.kar-acciones` ARRIBA de la letra, con la caja
  del dúo justo debajo. Comprobado a 640 px de alto (móvil) sin scroll.
- Prueba de regresión: `tests/test_escucha_flujo.js` (la fila antes de
  `#esc-letra`).

**Lección para no repetir**: cuando una función guarda un valor que otra va a
transformar, se transforma en UN solo sitio (`urlDeAudio`) y se prueba el
viaje completo, no cada tramo por separado.

---

# 11/12/2026 — Integración IA: SoundDS → FreeLLMAPI (3.x)

**Decisión de arquitectura (de Albert):** FreeLLMAPI del contenedor es el ÚNICO
sitio con claves de proveedores. SoundDS solo consume su `/v1` por red interna
(127.0.0.1:31415). Nada de claves externas en SoundDS: ni en variables de
entorno, ni en ficheros, ni en código, ni en registros, ni en el navegador.

**Estado:**
- `motor/orquestador_ia.py` hecho (varios proveedores, rotación, descanso,
  validación estricta de la intención).
- `datos/ia.json` + rutas `/api/admin/ia-claves` y `/api/admin/ia-probar` +
  panel en la app (como el SMTP): recarga en caliente, sin reiniciar.
- Proveedor nuevo a añadir: **`freellmapi`** con URL por omisión
  `http://127.0.0.1:31415/v1` y `model: auto`, que ya está en `CONOCIDOS`.
- Pendiente: la clave de SoundDS para FreeLLMAPI (la genera Albert en su panel)
  y verificar el endpoint real en producción.

---

# 11/12/2026 (noche) — Estado de la integración IA

| Pieza | Estado |
|---|---|
| FreeLLMAPI como proveedor (127.0.0.1:31415, model auto) | funcionó una vez (22:15) |
| TIMEOUT del freellmapi | 75 s (el router hace fallback interno de hasta 60 s) |
| Plan B si el JSON viene roto | hecho (se recupera clave a clave; texto plano → nada) |
| Registro de lo que contesta un modelo raro | hecho (200 chars al log del servidor) |
| Mensaje de espera de Albert («Buscando las mejores canciones…») | hecho (es+ca) |
| Notificación «ahora suena» | 1 vez por canción; por omisión solo Android |
| Pendiente | reiniciar contenedor en producción y volver a probar |

---

# 12/12/2026 — 4.0.0 DESPLEGADA (paquete verificado)

| Pieza | Estado |
|---|---|
| Diccionario de ánimo es+ca (motor/animo.py) | subido, probado con historial real |
| Botones «Estoy apagado» / «Estoy nervioso» en Experience | subidos |
| Razones con números reales + «te conozco un poco» | subidos |
| Música de fuera mezclada (comunidad/deezer/artistas) | subida |
| Suite completa | 61 ficheros, 116 en verde, 0 en rojo |
| Paquete | 30 443 802 bytes, coincide con el servidor |
| Lo que FALTA | que Albert reinicie el contenedor y lo pruebe |

Incidencias nuevas: 74-79. La suite completa encontró un fallo REAL
(notificación que rompía los controles multimedia) que el rápido no veía: por
eso `tests/test_media_session.js` entra ahora en `tests/rapid.sh`.
