# SoundDS — registro de cambios

## 0.22.2 — dos fallos reales corregidos

- **Enlaces cortos de Deezer**: `link.deezer.com/s/XXXX` ya se pueden importar.
  Antes el importador buscaba `playlist/<id>` en el texto y, como el enlace
  corto no lo lleva, no importaba nada. Ahora se resuelve la redirección y se
  saca el id de la dirección final. Comprobado con una lista real: 100 temas.
- **Añadir el correo a una cuenta ya creada**: desde Administración → usuarios,
  el correo ahora se guarda en cuanto se confirma. Antes había que pasar también
  por el prompt del rol y, si se cancelaba, el correo se perdía sin avisar.
- **4 pruebas nuevas** (77/77), sin depender de la red: enlace corto resuelto,
  enlace largo sin resolver, enlace irresoluble → vacío, y texto sigue igual.

## 0.22.1 — panel de administración: contraseña a mano y textos traducidos

- **Crear usuario con contraseña a mano**: en Administración → usuarios hay un
  campo nuevo, «Contraseña (opcional)». Si se deja vacío, el servidor genera una
  y la muestra una sola vez (como siempre). Si se pone, se usa esa y **no se
  devuelve en la respuesta** ni se manda por correo (ya la sabe quien la puso).
  Mínimo 8 caracteres, validado en el servidor.
- **Textos del panel de administración internacionalizados** (es / ca): roles de
  la tabla (Administrador / familiar), estados (activo / bloqueado), botones
  Bloquear/Activar, avisos de creación de usuario, estado del SMTP, correo de
  prueba, el prompt de edición de rol, el rol del perfil, el aviso de cuenta
  creada y el error de audio. Antes salían en español fijo.
- El placeholder de «Novedades» también se traduce.
- **3 pruebas nuevas** (73/73) para la clave a mano: se puede entrar con ella,
  una clave corta se rechaza con 400 y sin clave se sigue generando.

## 0.22.0 — DESPLEGADO EN PRODUCCIÓN (OuiHeberg, 16/11/2026)

- **SoundDS 0.22.0 en producción**: `https://soundds.duckdns.org` responde
  HTTP 200 y `{"ok":true,"version":"0.22.0","bd":"ok"}`. Proxy Manager y
  certificado de Let's Encrypt ya operativos.
- **Convivencia con SkateDS verificada**: SkateDS sigue en HTTP 200. El comando
  de arranque lo deja **en primer plano, igual que siempre**, y SoundDS corre en
  segundo plano con su propio supervisor, así que un fallo de SoundDS no puede
  tumbar SkateDS.
- **Administrador de producción comprobado**: se entra con `rol: "admin"`, la
  administración sin sesión se rechaza (401/403) y se han creado y borrado
  usuarios desde el panel de administración (permisos reales, no solo la
  pantalla).
- **Trampa del SFTP de OuiHeberg documentada**: lo que se sube a
  `/home/container/X` acaba en `/home/container/home/container/X` dentro del
  contenedor. SkateDS vive en `/home/container/skateds/`.
- **`despliegue/verificar-admin.sh`**: comprueba en producción, sin credenciales,
  servicio sano, acceso rechazando claves inválidas, roles cumpliéndose, datos
  privados no expuestos y certificado válido.
- **Rollback documentado y probado** (`despliegue/rollback/`): restaurar el
  comando de arranque original y reiniciar devuelve SkateDS a su estado exacto.

## 0.22.0 — administrador de producción sin secretos por el chat

- **`SOUNDDS_ADMIN_CLAVE`**: la clave del administrador de primer arranque la
  escribes **tú** en las variables de entorno del contenedor (panel). El
  servidor la usa para crear el administrador y **nunca la imprime ni la
  registra**: en la consola solo sale «administrador creado con la clave de
  SOUNDDS_ADMIN_CLAVE». Así nadie más que tú conoce la clave de administrador
  de producción, y no hace falta pasarla por ningún chat.
- **`SOUNDDS_ADMIN_USUARIO`** (por omisión `admin`): permite que el
  administrador se llame como quieras, no obligatoriamente `admin`.
- Si no se pone ninguna variable, el comportamiento es el de siempre: se
  genera una clave aleatoria y se muestra **una sola vez** por consola.
- **5 pruebas nuevas** (70/70): entrar con la clave puesta y rol `admin`
  comprobado contra una ruta de solo-administración; la clave no aparece en
  `usuarios.json` ni en la consola; con la clave mala no se entra; se puede
  cambiar el nombre del administrador; y sin variable se sigue generando y
  mostrando una vez.
- Documentado el procedimiento de **recuperación** del administrador sin borrar
  la base de datos (biblioteca, listas e historial intactos).
- Añadido `despliegue/verificar-admin.sh`: comprueba en producción, **sin
  necesidad de ninguna credencial**, que el acceso está protegido, que los
  roles se hacen cumplir y que la administración responde.

## 0.21.0 — preparación para OuiHeberg (Etapa 1 de la misión de despliegue)

- **Endpoint `/api/salud`** público (sin sesión) para supervisión y
  comprobaciones externas.
- **Cierre ordenado con SIGTERM** (lo envía Pterodactyl/OuiHeberg al parar).
- **yt-dlp empaquetado** en `motor/yt_dlp` (15 MB, licencia Unlicense): YouTube
  y SoundCloud funcionan en el servidor **sin pip ni descargas al arrancar**.
- **Cero dependencias**: `requirements.txt` documento que todo sale de la
  biblioteca estándar de Python 3.13.
- **Paquete de despliegue** en `despliegue/`: `inicio.sh` (arranca SkateDS
  **igual que ahora** y SoundDS además, con supervisión independiente),
  `comprobar.sh` (procesos, puertos, salud) y `LEEME-DESPLEGUE.md` con el
  procedimiento completo, el rollback y el puerto recomendado (**8210**).
- Medido: **9,1 MB de RAM en reposo**, `datos/` 2,2 MB.
- **Pruebas**: 65/65.
- **No se ha tocado producción de nada.** El despliegue espera autorización.

## 0.21.1 — preparación final para despliegue (Etapa 2 completada)

- **Scripts automatizados** de despliegue (`DEPLOYMENT-SCRIPT.sh`) y rollback
  (`ROLLBACK-SCRIPT.sh`) con soporte para dry-run.
- **Documentación completa** para el despliegue:
  - `despliegue/USER-ACTIONS.md`: Acciones manuales requeridas.
  - `despliegue/VERIFICATION-CHECKLIST.md`: Checklist de verificación.
  - `despliegue/PRODUCTION-DEPLOYMENT-GUIDE.md`: Guía completa del despliegue.
  - `docs/DEPLOYMENT.md`: Documentación oficial del despliegue en producción.
- **Mejoras en el lanzador**:
  - Detecta si SkateDS ya está activo y no lo duplica.
  - Supervisa servicios independientemente (un fallo no afecta al otro).
  - Maneja puertos ocupados sin arrancar a medias.
- **Pruebas de convivencia** locales exitosas:
  - SoundDS se reinicia automáticamente tras caída (< 10 s).
  - SkateDS permanece operativo SoundDS se detiene.
- **Listo para despliegue** en OuiHeberg con todos los recursos documentados.

## 0.20.3 — «Añadir a lista» y arreglos de raíz

## 0.18.0 — Tu música, cola editable y ranking externo (misiones 5, 6 y 7)

- **Vista «Tu música»** con tres paneles: *Últimas reproducciones* (portada,
  título, artista, fecha y hora, segundos escuchados), *Las más escuchadas*
  por cuenta, y *Las 10 de hoy* con el **ranking real de Deezer**, que es la
  única plataforma que lo da por una vía pública y gratuita (verificado).
- **Criterio de "reproducción contada"** (documentado): 60 segundos o el 60%
  de la duración, lo que sea mayor, para que un inicio de segundos no infle
  las estadísticas.
- **Siguiente canción** visible bajo el reproductor, con un toque para abrir
  la cola.
- **Cola editable**: ver, subir/bajar, quitar y abrir; la posición de lo que
  suena se mantiene al reordenar. *(Comprobado en el navegador integrado:
  reordenar y quitar cambian la lista de verdad.)*
- **Aleatorio de lo mío**: cola aleatoria solo con canciones que esta cuenta
  ya ha escuchado; si no hay historial, lo dice.
- **Importación de listas** (`/api/importar` + `motor/fuentes.importar_lista`):
  desde un enlace de lista pública de **Deezer** (verificado), desde **M3U**
  o desde **texto pegado** (una canción por línea). Devuelve SOLO metadatos;
  importar no guarda nada y no copia audio de nadie.
- **Pruebas**: 60/60 (nuevas: estadísticas, azar, top10, importación).

## 0.17.0 — historial, estadísticas, azar y top 10 (servidor)

## 0.15.0 — gestión completa de cuentas, descargas offline y letra a mano

- **Admin → Usuarios**: además de crear y bloquear, ahora se puede **editar**
  correo y rol (con la protecciónde que nadie se quite a sí mismo el rol de
  administrador), **generar una clave nueva** (se muestra una sola vez, y se
  manda por correo si la cuenta lo tiene) y **borrar una cuenta**, que se
  lleva sus favoritos, su historial, sus sesiones y sus listas pero **nunca**
  la biblioteca central.
- **Descargas offline** (`js/offline.js`, IndexedDB propia «soundds-descargas»):
  botón «Usar sin conexión» en el reproductor, descarga con porcentaje real,
  apartado **Descargas** en la biblioteca con el espacio ocupado y borrado por
  canción. Voluntario y independiente: escuchar no descarga, guardar no
  descarga, añadir a una lista no descarga. Borrar una descarga no toca la
  ficha. En un iPhone, si el sistema libera espacio, la canción se vuelve a
  bajar con un toque; la ficha nunca se pierde.
- **Poner la letra a mano**: ventana para pegar o escribir la letra con sus
  tiempos (LRC). Se guarda en el equipo y a partir de ahí ya no se busca en
  internet.
- **Pruebas**: 57/57.

## 0.10.0 — descargas offline (módulo) y listas verificado en navegador

SoundDS es una app independiente: no comparte usuarios, base de datos, sesiones
ni configuración con SkateDS. Este registro es solo de SoundDS.

## 0.9.0 — listas privadas y familiares

- **Listas sobre las fichas de la biblioteca**: las tablas ya existían, ahora
  tienen API e interfaz. `/api/listas`, `/api/lista`, `/api/lista-anadir`,
  `/api/lista-quitar`, `/api/lista-orden`, `/api/lista-renombrar`,
  `/api/lista-borrar`.
- **Privadas y familiares**: las tuyas solo las ves tú; las familiares las ve
  y las completa quien quiera (colaborativas), pero solo el dueño las borra,
  las renombra o las reordena.
- **Añadir a una lista NO descarga el audio ni copia la canción**: guarda una
  referencia. Quitar una canción de una lista NO borra su ficha; borrar una
  lista NO borra las canciones de la biblioteca.
- **Interfaz**: pestaña «Listas», crear con interruptor «Lista familiar»,
  abrir lista, quitar canción con la ✕ de la tarjeta y elegir canciones de la
  biblioteca en una ventana (que también cierra con Escape y clic fuera).
- **Pruebas**: 55/55 (nuevas: privacidad entre cuentas, familiares
  colaborativas, orden, validaciones, y que añadir/quitar no toca el audio).

## 0.8.0 — motor musical: buscar, oír al momento y biblioteca de referencias

**La regla de oro de esta versión: BUSCAR · REPRODUCIR · GUARDAR ·
DESCARGAR son cuatro operaciones independientes.**

- **Motor musical propio** (`motor/fuentes.py`), con proveedores que se
  añaden o se quitan tocando una lista:
  · **YouTube** (también SoundCloud y sitios compatibles) vía yt-dlp, el
    mismo motor que ya usa SkateDS en producción: audio COMPLETO. Uso
    privado y no comercial, por decisión del propietario.
  · **Deezer** e **iTunes**: catálogo real, metadatos y audición de 30 s.
  · **MusicBrainz**: base abierta de metadatos, sin clave.
  · **Internet Archive**: audio completo y legal (libre, CC, dominio público).
  · **local**: la música de la familia subida o copiada en `datos/musica`.
- **Buscar** (`POST /api/buscar`): lo de casa por delante (buscando por
  palabras, no por frase) y detrás las fuentes. Devuelve candidatos con su
  confianza; no reproduce nada y no guarda nada.
- **Reproducir al momento** (`POST /api/resolver`): cada canción se resuelve
  en el instante de reproducirla, porque las direcciones de estas fuentes
  caducan. Se prefiere `m4a/mp4` (Safari no reproduce WebM/Opus fiable),
  lección ya aprendida en SkateDS.
- **Paso de audio** (`/api/audio-remoto`): reenvía los rangos del navegador a
  la fuente, así la reproducción es progresiva de verdad (se puede avanzar y
  retroceder sin descargar el fichero) y la dirección real no sale al cliente.
  Con anti-SSRF: nunca alcanza la red interna.
- **Biblioteca de REFERENCIAS** (`POST /api/guardar`): guarda la ficha
  (título, artista, álbum, duración, carátula, fuentes, identificadores) y la
  referencia para volver a resolverla. **Ni un byte de audio**: comprobado en
  disco (`datos/musica` vacío tras guardar).
- **Sin duplicados**: si dos miembros encuentran la misma canción, se reusa la
  misma ficha (`fuente` + `id_externo`).
- **Interfaz**: el buscador muestra el origen de cada resultado («YouTube»,
  «Deezer», «En tu biblioteca»), con botón **Guardar** en los que no son de
  casa y el corazón de favoritos en los que sí. Reproducir un resultado no lo
  guarda ni lo descarga.
- **Identificación de enlaces**: pegar un enlace de YouTube/Spotify/etc. se
  reconoce y se busca por él.
- **Pruebas**: 51/51. Incluyen un **motor simulado** (sin red) para las rutas
  de buscar/resolver/guardar, y una prueba que analiza los módulos del frontal
  como módulos de verdad (`node --input-type=module --check`): una
  declaración repetida dejaba la app entera sin cargar sin un solo error
  visible.

**Comprobado en el navegador, con la app real y la red real:** buscar
«Viva la Vida Coldplay» devuelve 20 resultados con su origen; el primero se
pone a sonar entero (242 s de 242 s, barra avanzando, 0 errores de consola);
guardarlo crea la ficha con `archivo` vacío y `datos/musica` sigue vacío.

## 0.5.0 — «Seguid escuchando» y historial visible

- El progreso se guarda cada 15 segundos, al pausar (incluida la pantalla de
  bloqueo) y al salir; la vista de inicio muestra las últimas canciones con
  una línea de progreso sobre la carátula y el minuto por el que se sigue.
- Tocar una tarjeta de «seguid escuchando» reanuda justo donde se dejó.

## 0.4.0 — optimización para móvil

Comprobado en un iPhone 14 Pro emulado (390×844, táctil) con 87 elementos
interactivos medidos y cero objetivos táctiles por debajo del mínimo.

- **Objetivos táctiles**: todo lo que se toca mide al menos 44×44 px
  (los botones «mini» de admin y las líneas del karaoke, 40 px). El
  reproductor, la barra de progreso (16 px de alto, ya estaba), los enlaces
  de acceso, el ojito de «ver contraseña», las pestañas de admin y de la
  vista de escucha y el botón de cerrar llegan ahora a ese mínimo.
- **Corregido un fallo real**: los corazones de favorito de las tarjetas y
  de las filas no tenían ni una línea de CSS: salían como botones grises del
  sistema de 24×22 px, imposibles de acertar con el dedo. Ahora miden 44 px y
  se colorean en rojo cuando están activos.
- **Interruptor de «buscar letras en internet»**: era una casilla nativa de
  13 px. Ahora es un interruptor grande (54×34 px) con mando de 24 px; la
  casilla real se mantiene (invisible) para el lector de pantalla.
- **Zonas seguras del iPhone**: cabecera pegada arriba con relleno para el
  notch, pantalla de acceso y de escucha a pantalla completa con relleno para
  la barra de estado y el indicador de inicio, y el reproductor apilado justo
  encima de la barra de navegación (antes tapaba la esquina inferior).
- **Zoom de iOS**: todos los campos de texto ya usan 16 px, el mínimo que
  pide Safari para no dar un salto de pantalla al escribir.
- **Gestos**: `touch-action: manipulation` (adiós al retardo de 300 ms y al
  zoom de doble toque), sin «tirar para refrescar», sin selección de texto al
  mantener pulsado un control, y anillo de foco visible para teclado.
- **Tabla de usuarios de Admin**: se desplaza dentro de su propia caja en
  lugar de romper el panel en pantallas estrechas.
- **Pantalla en horizontal** (móvil apaisado) y **móviles pequeños** (≤360 px):
  la carátula manda la altura, la letra se queda con un tercio de pantalla y
  se reduce el relleno general.
- **Cabecera fija** arriba con fondo difuminado, para que el título y los
  botones no se vayan al hacer scroll.

## 0.3.0 — versión visible y vista de escucha

- Número de versión en un único sitio (`version.txt`): lo leen la API, la
  cabecera HTTP, el panel Admin y el pie de la ayuda.
- Vista de escucha con Carátula / Ecualizador / Karaoke, y además se cambia
  de vista tocando la carátula o el ecualizador (las pestañas se mantienen).
- En el karaoke, tocar una línea lleva la canción justo a ese punto.
- Letra: primero la del equipo (`datos/letras`), y si no está se busca una
  vez en lrclib.net por título, artista y duración, siempre que el interruptor
  de Admin lo permita; el resultado se guarda. Los tres temas de prueba son
  melodías generadas y se avisan como «letra de ejemplo».
- Paneles renombrados: **Configuración** (cuenta propia) y **Admin** (gestión),
  los dos con su botón ✕ Cerrar, Escape y clic fuera.

## 0.1.0 — arranque

Acceso con usuario y contraseña (PBKDF2-HMAC-SHA256, 200 000 iteraciones,
sal por usuario, cookie httpOnly de 30 días), registro, recuperación por
código de un solo uso, cambio de contraseña, Español/Català en toda la
interfaz, reproductor con la máquina de estados validada del laboratorio,
favoritos, historial, portada de reserva y panel de administración.