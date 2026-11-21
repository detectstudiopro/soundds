# SoundDS — registro de cambios

## 0.24.3 — Autenticación con Google y Microsoft (OAuth / OIDC)

### Autenticación externa
- Nuevo núcleo compartido `motor/auth_externo.py`: gestión de estado y nonce (anti-CSRF y anti-repetición), tabla `auth_identidades_externas`, vinculación/desvinculación de identidades externas, creación de cuentas SoundDS sin clave (solo proveedor externo), creación de sesión `soundds_sesion` y auditoría.
- Nuevo adaptador `motor/auth_google.py`: flujo `authorization_code` de Google, validación de `id_token` vía endpoint `tokeninfo` de Google, alcance mínimo `openid email profile`.
- Nuevo adaptador `motor/auth_microsoft.py`: flujo `authorization_code` de Microsoft Entra ID, validación criptográfica JWT RS256/EC256 con JWKS de Microsoft usando `cryptography`, tenant configurable (`MICROSOFT_TENANT_ID` o `common`).
- Nuevos endpoints en `servidor.py`:
  - Públicos: `/api/auth/google/iniciar`, `/api/auth/google/callback`, `/api/auth/microsoft/iniciar`, `/api/auth/microsoft/callback` (crean sesión `soundds_sesion`).
  - Con sesión: `/api/auth/metodos`, `/api/auth/vincular`, `/api/auth/desvincular`.
- Modelo de una sola cuenta por persona: las identidades externas se vinculan explícitamente; no se vincula automáticamente por correo coincidente (evita suplantaciones).
- Si faltan credenciales OAuth, el servidor arranca igual con usuario/contraseña (los adaptadores sin configurar no están disponibles).
- Migración aditiva e idempotente en SQLite (`auth_estados`, `auth_nonces`, `auth_identidades_externas`); no se pierden usuarios, sesiones ni datos existentes.

### Frontend
- `index.html`: botones «Continuar con Google» y «Continuar con Microsoft», separador «o», ocultables si no hay credenciales.
- `css/acceso.css`: estilos responsivos para botones de proveedores y separador.
- `js/i18n.js`: claves `acceso.o`, `acceso.google`, `acceso.microsoft`, `auth.entrado_ok`, `auth.error_proveedor`, `auth.google`, `auth.microsoft` en español y catalán.
- `js/app.js`: `configurarProveedoresExternos()` y `manejarResultadoAuthExterno()` con cableado en arranque.

### Seguridad y variables de entorno
- Variables: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `MICROSOFT_TENANT_ID` (opcional, por defecto `common`), `SOUNDDS_URL_BASE` (opcional).
- Cookies `soundds_sesion`: `HttpOnly`, `SameSite=Lax`, `Max-Age=30 días` (en producción añadir `Secure` con HTTPS).
- No se registran tokens ni secretos en la auditoría. Las credenciales solo viven en variables de entorno.
- Documentación completa en `docs/AUTHENTICACION_EXTERNA.md` (arquitectura, callbacks exactos, variables de entorno, pasos en Google Cloud Console y Microsoft Entra ID).

### Backend y base de datos
- `servidor.py`: imports de auth externa, variables globales (`NUCLEO_AUTH_EXTERNO`, `ADAPTADOR_GOOGLE`, `ADAPTADOR_MICROSOFT`), función `inicializar_auth_externo(base_url)`, llamada a inicialización en `main()`.
- `crear_usuario` permite clave vacía para usuarios solo de autenticación externa (no pueden entrar por el formulario tradicional).

### Pruebas
- `tests/test_auth_externo.py` (nuevo): 33 pruebas funcionales de Google y Microsoft con mocks (URLs de autorización, callbacks válidos, estado inválido, token caducado, audience incorrecta, error del proveedor, JWKS sin red, vinculación, desvinculación, métodos vinculados, login tradicional, registro, recuperación).
- `py_compile` y `node --check` pasan en todos los archivos.

## 0.24.2 — Experience integrado: ajustes de música, IA central y motor convencional

### Experience: ajustes y libertad musical
- Panel de ajustes rápido en Experience: «Más energía», «Más tranquila», «Cambiar un poco», «Menos repetida», «Más de mi estilo». Cada ajuste modula la puntuación del recomendador sin reiniciar la sesión.
- Petición de texto libre («más energía», «más tranquila», «cambia un poco»…): se interpreta con la IA central si está disponible; si no, responde el motor convencional.
- Los ajustes se aplican a la cola actual insertando canciones recomendadas justo después de la que suena, sin interrumpir la reproducción.
- Nunca se obliga a un género por actividad: la actividad orienta, el gusto del usuario manda.

### Integración con IA central (FreeLLMAPI / orquestador)
- Nueva capa `motor/ia_central.py`: cliente opcional que interpreta peticiones y devuelve una intención estructurada (actividad, energía, novedad, repetición, estilo, exclusiones, confianza).
- La IA nunca inventa canciones ni devuelve títulos inexistentes: solo devuelve intenciones que SoundDS valida antes de usar.
- Si la IA no está configurada, no responde, devuelve datos inválidos o agota cuota, se activa automáticamente el motor convencional. Experience nunca se detiene por culpa de la IA.
- Endpoint `POST /api/musica/recomendar` acepta `peticion` y devuelve `ia_usada` e `intencion`.

### Motor de recomendación
- `motor/recomendador.py` extiende `puntuacion_cancion` y `recomendar` con ajustes de Experience (energía, novedad, repetición, estilo, exclusiones).
- Pesos reajustados: afinidad del usuario (0.35), actividad (0.20), novedad (0.15), fiabilidad de fuente (0.10), referencia resoluble (0.05).
- Penalización de repeticiones recientes y diversidad de artistas mantendas.

### Frontend y diseño
- `index.html`: panel `experience-ajustes` con botones de ajuste rápido, entrada de texto libre y estado de la IA central.
- `css/experience.css`: estilos `.experience-ajustes`, `.ajuste-btn`, `.ajustes-rejilla`, `.ajuste-peticion`, responsive.
- `js/i18n.js`: claves `experience.ajuste.*` y `experience.ia*` en español y catalán.
- `js/app.js`: `pintarAjustes`, `aplicarAjuste`, `enviarPeticionIA`, `mapearAjusteIntencion`, controles conectados.

### Backend y base de datos
- `servidor.py`: endpoint `/api/musica/recomendar` integra IA central y ajustes rápidos con fallback automático al motor convencional.
- `motor/ia_central.py`: nuevo archivo (opcional, controlado por `SOUNDDS_IA_ENDPOINT`).

### Traducciones
- Español y catalán cubiertos para todos los elementos nuevos de Experience.

### Pruebas
- Sintaxis JS válida (`node --check` en i18n.js y app.js).
- Sintaxis Python válida (`py_compile` en servidor.py, recomendador.py, ia_central.py).
- `tests/test_resumen_musical.py`: 9 OK.
- `tests/test_servidor.py`: suite ejecutada.
- `tests/test_experience_ia.py` (nuevo): 15 pruebas funcionales de Experience + IA
  (capa IA central, recomendador con intenciones, integración servidor con
  fallback al motor convencional). Todas OK.

## 0.24.1 — Área de Administración amplia (separada del Resumen Musical personal)

### Vista de administración amplia (`data-vista="admin"`)
- Nueva sección de pantalla completa accesible desde la barra de navegación (`⚙️ Administración`), solo visible para usuarios con rol `admin`.
- Pestañas: Estado general, Recopilación de datos, Memoria musical, Resúmenes y privacidad, Diagnóstico.
- Estado general: versión, usuarios registrados, administradores, activos, bloqueados, motor de memoria.
- Recopilación de datos: eventos detallados, legado, canciones registradas, usuarios con escucha, eventos última semana, persistencia, eventos por tipo.
- Memoria musical: estado del motor MemoriaMusical y tabla agregada por usuario (sin historiales privados).
- Resúmenes y privacidad: usuarios con/sin datos, motor disponible, aviso de privacidad (agregado y seudonimizado).
- Diagnóstico: prueba de conexión con todas las APIs (memoria, resumen mensual/anual, estadísticas globales, reinicio de memoria).

### Backend y base de datos
- 4 nuevas rutas de administración (solo rol admin, vía `_solo_admin`):
  - `GET /api/admin/estado`: estado general del sistema.
  - `GET /api/admin/datos`: recopilación de datos y eventos.
  - `GET /api/admin/memoria-estado`: estado del motor de memoria por usuario.
  - `GET /api/admin/resumen-estado`: resúmenes y privacidad.
- Incluido `motor/memoria.py` en control de versiones.

### Frontend y diseño
- `index.html`: sección `data-vista="admin"` con pestañas dinámicas y paneles ocultables.
- `css/soundds.css`: estilos `.admin-*` (grid, tarjetas, tabla con scroll, pestañas, aviso de privacidad) y media queries para móvil (≤640px).
- `js/i18n.js`: claves `admin.*` y `nav.admin` en español y catalán.
- `js/app.js`: `irA('admin')`, `cargarAdminEstado/Datos/Memoria/Resumen`, `probarAPIsAdmin`, pestañas dinámicas, botón de nav oculto para no-admin.

### Privacidad
- Las estadísticas de administración son agregadas y seudonimizadas: no se exponen búsquedas privadas, canciones concretas de otros usuarios ni perfiles musicales individuales.
- El botón de administración solo se muestra a usuarios con rol `admin`; las APIs rechazan a no-admin con 403.

### Pruebas
- Login admin OK (200 en `/api/admin/estado`, `/api/admin/datos`, `/api/admin/memoria-estado`, `/api/admin/resumen-estado`).
- Usuario familiar recibe 403 en todas las rutas de administración (separación de acceso verificada).
- Usuario de prueba temporal creado y borrado sin dejar datos.
- `tests/test_resumen_musical.py`: 9 tests OK.
- `tests/test_servidor.py`: suite ejecutada (fallos preexistentes en traducciones `ayuda.importarArchivo`, no relacionados con este cambio).

## 0.24.0 — SoundDS Resumen Musical: memoria individual, resúmenes mensual/anual, ADN musical y estadísticas globales

### Resumen musical individual (Experience fase 3)
- Nueva sección `data-vista="resumen-musical"` dentro de Experience: acceso desde la barra de navegación (`📊 Resumen musical`) y desde la barra de Experience.
- Selector de periodo **mes / año** con tarjetas de métricas (minutos, canciones distintas, escuchas completas, descubrimientos).
- Top 10 canciones del mes / Top 20 del año con carátula, artista, álbum, veces y segundos.
- Top artistas con afinidad normalizada (0 a 100 %).
- «Cómo escuchaste»: escuchas completas, repeticiones y saltos tempranos.
- «Tus actividades»: escucha por ambiente de Experience con minutos.
- Evolución mensual del año en curso.
- «Tu ADN musical»: géneros, décadas y álbumes más fuertes.
- Botón **Reiniciar mi memoria musical**: borra `escucha_detalle`, `escucha_eventos`, `musica_preferencia_expresa` y `musica_busquedas` de la cuenta propia (requiere confirmación explícita). Solo afecta a quien lo pide.

### Backend y base de datos
- Nueva ruta `POST /api/musica/evento`: guarda evento detallado de escucha (duración, porcentaje, dispositivo, sesión, origen, actividad) respetando `captura_musica`.
- Nueva ruta `GET /api/musica/memoria`: perfil extendido calculado por `motor.memoria.MemoriaMusical` (mezcla eventos detallados y legacy de fase 2).
- Nueva ruta `POST /api/musica/preferencia`: corrección explícita de afinidades del usuario (artista/género/álbum).
- Nuevas rutas `POST /api/musica/resumen-mensual` y `POST /api/musica/resumen-anual`.
- Nueva ruta `POST /api/musica/memoria-reiniciar`: borrado total de la memoria de la cuenta propia.
- `GET /api/estadisticas-globales`: actividad general, rankings de canciones/artistas/géneros, búsquedas, actividades, abandonos/completas. Solo administrador, agregado y seudonimizado.
- Migraciones aditivas e idempotentes (`IF NOT EXISTS`): tablas `escucha_detalle`, `musica_resumen_mensual`, `musica_preferencia_expresa`, `estadisticas_diarias`.
- No se duplican archivos de audio: solo eventos, identificadores y metadatos.

### Frontend y diseño
- `js/app.js`: lógica de `pintarResumenMusical` y helpers (`pintarResumenCards`, `pintarTopCanciones`, `pintarTopArtistas`, `pintarComportamiento`, `pintarActividades`, `pintarEvolucion`, `pintarADN`, `resumenConectarBotones`).
- `css/soundds.css`: estilos propios de `.resumen-*` y `.adn-*`.
- `js/i18n.js`: claves `resumen.*`, `nav.resumen`, `nav.volver` en español y catalán.

### Privacidad
- `captura_musica` independiente de `experience_registro`: se activan por separado.
- Estadísticas globales agregadas y seudonimizadas, acceso limitado a roles de administrador.
- Reinicio de memoria borra todos los eventos y preferencias de la cuenta propia.

### Pruebas
- `tests/test_resumen_musical.py`: `PruebasResumenMusical` — memoria/perfil, preferencia expresa, resumen mensual, resumen anual, aislamiento sin sesión, reinicio de memoria, evento detallado, estadísticas globales solo admin.

## 0.23.2 — Captura musical general, perfil y recomendación propia (Experience fase 2)

### Captura musical general (consentimiento explícito)
- Nueva ruta `POST /api/musica/captura`: guarda eventos de escucha (inicio, fin, salto, repetición) con origen de la canción. Solo se registra si el usuario activa `captura_musica` en sus preferencias.
- Nueva ruta `POST /api/musica/busqueda`: registra búsquedas, resultados y selección para construir el perfil sin IA.
- Aislamiento por usuario: cada perfil se calcula solo con los eventos de ese usuario.
- `captura_musica` es independiente de `experience_registro`: se pueden activar por separado.

### Perfil musical y recomendación propia
- `motor/recomendador.py`: `PerfilMusical` construye afinidades de artista/género/álbum a partir de eventos reales de escucha; `Recomendador` puntúa canciones con contexto de actividad, novedad, diversidad y fiabilidad de fuente, sin IA obligatoria.
- Nuevas rutas `POST /api/musica/perfil` y `POST /api/musica/recomendar`.
- Umbral orientativo: 200 canciones distintas son una base útil, nunca un requisito.

### Base de datos
- Migraciones aditivas e idempotentes: `genero` en `canciones`, `origen` en `escucha_eventos`, tablas `musica_busquedas` y `musica_perfil`.
- No se duplican archivos de audio: solo eventos, identificadores y metadatos.

### Pruebas
- `PruebasCapturaGeneral`: consentimiento, eventos guardados/no guardados, búsquedas, aislamiento.
- `PruebasPerfilYRecomendador`: perfil calculable y recomendación devuelve lista.

## 0.23.1 — correos sin spam, barra de 6 y arreglos del día a día

### Correos (pedido al ver uno en el móvil)
- **El logo ya no queda más bajo que el nombre.** La marca iba en un `flex`,
  y Gmail (y casi todos los clientes) no entienden flexbox: la imagen se
  apoyaba en la línea base del texto. Ahora va en una tabla con
  `vertical-align:middle`, que es universal.
- **Cabecera de baja en un clic** (`List-Unsubscribe` + `List-Unsubscribe-Post`)
  con el enlace personal de cada cuenta: es la señal que usan Gmail y Outlook
  para no tratar un correo como spam. Antes no iba.
- **Cada cual ve su propia dirección en «Para»**, no la cuenta que envía.
- **`Reply-To`** a la cuenta que envía: si alguien contesta, contesta aquí.
- Los enlaces largos ya no se parten: el correo se manda con una política sin
  envoltorio, así que el enlace de baja llega entero.

### Barra de abajo: SEIS botones
- En el móvil y la tablet la barra lleva **Inicio · Buscar · Biblioteca ·
  Listas · Tu música · Experience**. Se probó con siete y el dueño lo vio
  apretado; se quitó «Favoritos», que se alcanza desde el bloque «Favoritos»
  de la pantalla de inicio. Medido a 390 px: cada botón ~65 px y la etiqueta
  más ancha ~58 px, sin cortes.
- En el escritorio no cambia nada: siguen los siete en la barra lateral.

### Pantalla de inicio, en cinco bloques
- Orden nuevo: **Seguir escuchando · Mi música · Mis listas · Favoritos ·
  Biblioteca**, cada uno con su «ver más». «Tu música» y «Favoritos» se
  alcanzan desde aquí.
- Se quitó el atajo `bib-accesos` que había sobre la Biblioteca (sobraba).

### Arreglos
- **La barra de «Terminar» de Experience ya no se queda en pantalla**: la
  clase ponía `display:flex` y el `[hidden]` del navegador no ganaba. Mismo
  arreglo que antes en la etiqueta del reproductor.
- **Importar listas de texto pegado con números** («1. Radio Futura - Escuela
  de Calor»): el número se quita antes de partir artista/título, así el
  artista sale «Radio Futura» y no «1. Radio Futura».
- **«Añadir a lista» permite crear una lista nueva aunque ya tengas listas**:
  el bloque de crear va siempre debajo de la lista, no solo cuando no hay
  ninguna.
- **La ventana de una lista respeta la vista de iconos/lista** y lleva su
  propio selector; la preferencia se guarda.

## 0.23.0 — SoundDS Experience (fase 1) y escritorio de verdad

Dos cosas grandes: la app deja de parecer un móvil estirado en el Mac, y
nace **Experience**, la pestaña de ambientes que desde el primer día guarda
los datos que harán falta para la fase 2 (memoria musical y Wrapped).

### Escritorio, tablet y móvil (sin romper nada)
- **Barra lateral a partir de 1024 px.** La barra de abajo se convierte en un
  menú vertical fijo a la izquierda (con la marca arriba), el contenido pasa a
  la zona ancha y las rejillas y listas usan VARIAS columnas. A partir de
  1600 px se ensancha un poco más.
- **Reproductor en barra ancha** abajo del todo, con la carátula, el título,
  los controles y la barra de progreso bien repartidos.
- **Vista de escucha con forma de ventana** en escritorio (no se estira de
  lado a lado) y la carátula centrada.
- **Tablet (768-1023)**: rejillas de tres columnas y listas a dos, sin perder
  la barra de abajo.
- **Móvil (por debajo de 1024)**: exactamente igual que siempre. La barra de
  abajo se queda en **cinco** sitios (Inicio · Buscar · Biblioteca · Listas ·
  Experience) para no saturarse; «Tu música» y «Favoritos» quedan como dos
  botones arriba de la Biblioteca, a un toque.

### Experience (fase 1)
- **Seis ambientes con fotografía realista**: Estudio, Deporte, Viaje, Relax,
  Fiesta y Concentración. Las fotos están generadas con IA (FLUX.2, gratuita)
  y viven en `img/experience/` (710 KB en total, optimizadas para web).
- **Botones grandes** con la foto, el nombre y una línea; el elegido se marca
  con el color de la casa y una marca de verificado.
- **Funcionan de verdad**: elegir un ambiente lo guarda en el servidor con la
  hora de inicio, se ve una barra de «estás en…» con «Escuchar ahora» y
  «Terminar», y **el reproductor muestra el ambiente activo** desde cualquier
  pestaña.
- **Cambiar de ambiente cierra el intervalo anterior** (nunca quedan dos
  abiertos) y también se cierra al salir de la app.

### Los datos de la fase 2, desde el primer día
- Tablas nuevas en la MISMA base de datos: `actividad_intervalos` (quién,
  qué ambiente, cuándo empieza y acaba) y `escucha_eventos` (canción,
  ambiente activo, segundos y tipo: inicio / fin / salto / repetición).
- El tiempo de escucha se calcula de los eventos (posición alcanzada), no se
  inventa: menos de 5 segundos no se cuenta.
- **Aislamiento por usuario comprobado** con pruebas: nadie ve ni toca los
  eventos de otro.
- **Persistencia real**: sobrevive al reinicio del servidor (comprobado con
  un servidor parado y vuelto a arrancar sobre los mismos datos).
- **Resumen honesto** en la pestaña: «minutos escuchados con X activado», que
  es lo que se puede demostrar, no lo que se supone.
- **Privacidad**: aviso en la pestaña y un ajuste en Configuración
  («Guardar mi actividad musical»). Si se dice que no, no se guarda nada y
  Experience sigue funcionando igual.

### Dos fallos de los correos que se ven en cuanto envías
- **Al escribir a varios, al administrador le llegaba una copia de cada
  mensaje.** El «Para» que se ve es la propia cuenta (para que el correo se
  reconozca), pero el SOBRE llevaba también esa dirección, así que Gmail
  entregaba una copia a quien envía. Ahora el sobre lleva solo a la gente de
  la copia oculta (igual que hace SkateDS): escribes a tres y te llegan tres
  a ellos, ninguna a ti.
- **El logo se veía dos veces** en los correos de novedades: la onda animada
  de la cabecera y además el GIF de debajo. Se queda solo el animado.

### Otras cosas de esta vuelta
- **El logo del correo ya no se ve dos veces** (la onda animada de la cabecera
  y el GIF pequeño de debajo): se queda solo el animado.
- 138 pruebas automáticas en verde (11 nuevas de Experience).

## 0.22.23 — los correos ya funcionan (y tres cosillas más de la familia)

Lo importante primero: **el correo no salía por un fallo nuestro, no de
Gmail**. El formulario de Administración guardaba el usuario como `usuario`
y el enviador lo buscaba como `user`: no lo encontraba, NO hacía login y
Gmail contestaba «530 5.7.0 Authentication Required» con cualquier
contraseña que se pusiera. Comparado con el código de LibraryDS y SkateDS,
que sí envían, y arreglado: ahora se leen las dos claves.

- **Corregido el envío de correos** (el de arriba). Es el mismo fallo que
  hacía que no llegaran ni los avisos masivos ni el de lista compartida.
- **Contraseña de aplicación sin sustos.** Google la muestra con espacios
  («abcd efgh ijkl mnop»): si se pega tal cual, Gmail la rechaza. Ahora se
  guardan sin espacios, venga como venga. La etiqueta y la ayuda del campo
  lo dicen claro y al guardar aparece «Datos guardados correctamente», con la
  confirmación de si la contraseña entró de verdad en el servidor.
- **El «Enviar correo de prueba» dice POR QUÉ falla** (ya venía de la
  0.22.22): con el fallo de este mensaje fue lo que permitió encontrarlo.
- **El logo del correo es el animado**, con su URL pública y completa
  (`https://soundds.duckdns.org/img/onda-logo.gif?v=…`): los programas de
  correo no muestran imágenes con ruta relativa ni incrustadas a ciegas.
- **Vista previa a la vista:** la ventana de vista previa se abría DETRÁS de
  la de correos y de la de Administración, así que el botón parecía no hacer
  nada. Ya va por encima de las dos.
- **Novedades en los dos idiomas.** El administrador puede escribir las
  novedades de cada versión en castellano y en catalán (selector nuevo en el
  panel); el correo y la ventana de correo cogen las del idioma que toque, y
  si ese idioma no está escrito se cae al castellano en vez de dejar el
  correo vacío.
- **La carátula se ve ENTERA.** En la vista de escucha se recortaba a
  cuadrado y las portadas de internet (16:9 o 4:3) salían cortadas. Ahora
  manda la proporción de la imagen, con un tope de alto para que quepa.
- **Icono de «Tu música» ajustado:** la onda de la marca se centra con los
  demás iconos de la barra en castellano y en catalán (en catalán la
  etiqueta va a dos líneas y desplazaba el icono).
- **128 pruebas en verde** (3 nuevas: el login con el usuario guardado, las
  novedades por idioma y la confirmación de que la vista previa no envía
  nada).

## 0.22.22 — los cinco avisos de la familia, arreglados

Cinco cosas que habéis visto en producción, todas con la misma raíz en
algunos casos:

- **«A uno» ya envía de verdad.** La ventana manda el NOMBRE de la persona y
  el servidor solo buscaba por identificador: no encontraba a nadie y
  respondía «ninguno de los elegidos tiene correo» aunque la tuviera. Ahora
  se resuelve por nombre (y por id, por si acaso). *Este era el motivo de
  «No envía correos. Aunque el usuario tenga correo, no lo envía».*
- **Todos los avisos van a TODOS los usuarios.** Regla nueva, decidida por
  el dueño de la casa: novedades, errores, reinicios programados o un
  mensaje sin plantilla llegan a todo el mundo con correo, sea cual sea su
  rol (si hay un problema del servidor o un reinicio, todos tienen que
  enterarse). Solo quedan fuera quien no tiene correo y quien se ha dado de
  baja. La única filtración es de CONTENIDO en «Novedades»: el mensaje
  llega **sin las viñetas de correcciones** (arreglos, código interno,
  cambios de programación). En la ventana hay una línea de ayuda que lo
  explica.
- **Los textos sin idioma se acaban.** `i18n.js` se servía de la caché del
  navegador: `app.js` lo importaba SIN versión mientras él sí la llevaba, así
  que en cada actualización seguía usando las traducciones viejas. Ahora los
  imports de `app.js` (`i18n.js`, `offline.js`, `SoundDSPlayer.js`) y el
  precache del service worker llevan `?v=` con la versión, `app.js` se sirve
  por el camino con sustitución de versión y las hojas `.css` pasan a
  `no-cache`. Se veían sin traducir en «Escribir a los usuarios» y en
  Configuración.
- **El motivo del fallo se escribe en el idioma de quien envía.** Mensajes
  nuevos en castellano y catalán (`_TEXTOS_ENVIO`), elegidos según el idioma
  del administrador, no siempre en español.
- **Ya no se ve un fondo detrás del logo.** El GIF de la onda llevaba una
  «tarjeta» oscura redondeada: se ha regenerado con fondo negro puro y el CSS
  usa `mix-blend-mode: screen`, así que el negro no se pinta y la onda queda
  flotando sobre el fondo de la página (acceso, cabecera y página de baja).
- **Los iconos del móvil se renuevan con la versión.** `favicon`,
  `apple-touch-icon` y los del manifiesto llevan `?v=` (y el manifiesto se
  sirve con la sustitución): cada actualización es una URL nueva y el
  sistema operativo se ve obligado a bajar el icono nuevo en lugar de
  quedarse con el de siempre.
- **El «Enviar correo de prueba» dice POR QUÉ falla.** Antes respondía solo
  `ok: false` y el motivo se quedaba en el registro del contenedor: imposible
  saber si era la contraseña, la red o el servidor. Ahora la respuesta lleva
  el motivo y se enseña en el aviso de la pantalla (sin la contraseña).

### Segunda tanda de esta misma versión (avisos de la familia del 19/11)

- **Se descargaba OTRA canción.** El botón «Usar sin conexión» miraba
  `biblioteca[indice]` en lugar de la canción que suena: con una cola que no
  es la biblioteca (una búsqueda, un aleatorio, una lista) descargaba la
  canción que estuviera en esa posición. Y `cancionSonando()` apartaba las
  canciones de internet porque no tienen id de base, así que volvía a caer
  en la de la biblioteca. Ahora baja la que suena, y las de internet se
  guardan con su propia clave (`fuente:id_externo`, la misma con la que las
  identifica el reproductor).
- **Tocar una canción descargada no hacía nada.** En «Baixades» las filas
  parecían pinchables pero no tenían acción. Ahora suenan desde el aparato
  (sin gastar datos y sin conexión), la cola pasa a ser las descargas y
  «siguiente»/«anterior» las recorren.
- **La pestaña «Baixades» no se marcaba.** La marca de la pestaña activa se
  pintaba después de volver de las descargas, así que el botón se quedaba
  sin marcar y no se sabía dónde se estaba. Cada descarga lleva además su
  marca de «ya está en el aparato».
- **Si una canción ya está descargada, suena desde el aparato** en vez de
  volver a pedir el audio por la red.
- **Botón «Vista previa» en los correos.** Abre el correo TAL CUAL saldría
  (mismo nombre puesto, mismo pie con su enlace de baja, mismo estilo de
  plantilla, HTML incluido) sin enviar nada a nadie. Se compone con el mismo
  ayudante que el envío real, así que lo que se ve es lo que se manda.
- **Formulario de SMTP preparado para contraseña de aplicación.** La
  etiqueta y la ayuda lo dicen claro (en Gmail no vale la contraseña de la
  cuenta) y al guardar aparece «Datos guardados correctamente», con la
  confirmación de si la contraseña de aplicación entró de verdad en el
  servidor.
- **Icono de marca en «Tu música».** La barra de abajo llevaba un emoji de
  gráfica que no decía nada de SoundDS: ahora lleva el logotipo animado de la
  casa (la onda de colores), del tamaño de la cabecera y alineado con los
  demás iconos en castellano y en catalán. El GIF se ha regenerado sobre
  fondo TRANSPARENTE (antes arrastraba una tarjeta) y su URL lleva `?v=`,
  como el resto de ficheros, para que se renueve al actualizar.
- **125 pruebas en verde** (3 nuevas de la vista previa y 2 de las
  descargas al aparato, con un IndexedDB de mentira en `tests/test_offline.js`).

## 0.22.21 — se va el verde: paleta violeta en toda la app

- **Acento nuevo** (`--acento: #8f74ff`, violeta del logo): todos los botones
  primarios, toggles, barras de progreso, favoritos y enlaces de acento pasan
  del verde tipo Spotify al violeta de la paleta de la onda. El texto sobre el
  botón es tinta violeta oscura (`#17093a`, contraste ≈5,4:1, cumple AA).
- **Derivados**: `--acento-osc` (títulos y pasar el ratón), `--acento-claro`,
  `--acento-oscuro`, el tinte del panel de novedades (`--novedad-de`) y los
  fondos de los favoritos, todos en violeta; el visualizador del reproductor
  (`js/app.js`) también.
- **Carátulas de reserva sin verde**: `img/sin-caratula.svg` ahora es el
  violeta de la marca (`#7c5cff → #1a1033`) y `img/caratula-t1.svg` pasa a
  rosa (`#ff5fa8 → #331024`); `t2` ya era violeta y `t3` naranja.
- Se quedan en verde los verdes **semánticos** de «todo correcto» (el
  laboratorio `lab/` y la página de pruebas de mediaSession): son de
  pass/fail, no de marca.
- `CHANGELOG.md`, `docs/SOUNDDS-ESTADO.md` al día; 115 pruebas en verde.

## 0.22.20 — correos con diseño nuevo y logo de onda en movimiento

- **Dos temas de correo sobre la misma estructura** (logo, texto aireado, pie
  de baja): «vivo» con fondo oscuro, GIF de onda de sonido animado y botón
  grande de degradado rosa→naranja con esquinas redondeadas y texto en
  mayúsculas; «sereno» con fondo claro, colores tranquilos y sin animaciones,
  para los avisos. El estilo lo decide la plantilla: novedades y lista
  compartida van «vivo», errores y reinicios «sereno».
- **El HTML se pinta del MISMO texto que se envía** (`_html_aviso`): si el
  administrador edita el cuerpo, lo que se ve en el correo cambia igual y nunca
  se contradicen. Todo el texto va escapado.
- **Plantillas nuevas en castellano y catalán**: novedades (se alimenta de las
  novedades de la última versión en viñetas), errores o caídas y reinicios
  programados, todas con el enlace y el pie de darse de baja.
- **Horas del reinicio en campos propios**: inicio, fin y zona horaria se
  rellenan en tres campos que se meten solos en el texto; si falta alguno se
  avisa antes de enviar. Solo se ven con esa plantilla.
- **Aviso al compartir una lista**: al guardar con quién está compartida se
  escribe solo a los recién llegados (a los que ya la tenían no se les repite),
  en su idioma y con su enlace de baja. Quien está de baja se excluye y quien
  no tiene correo se dice. La interfaz ya no comparte al marcar: hay un botón
  «Guardar y avisar por correo» por lista y aviso al cerrar con cambios sin
  guardar.
- **Nuevo logo de SoundDS**: se va el fondo verde con la onda blanca fija. Los
  iconos del sistema (favicon, instalar la app, mediaSession) ahora son la
  onda de cinco colores sobre fondo oscuro, y **el logo de la app se anima**
  (`img/onda-logo.gif`) junto al nombre, tanto en el acceso como en la
  cabecera y en la página de baja. El `theme_color` del manifiesto dejó de
  ser verde.
- **Pruebas**: 115 (eran 109), con la clase de correos ampliada a 22.

## 0.22.19 — bajas y reactivación de los avisos por correo

- **Enlace personal de baja en cada correo**: cada mensaje lleva al final su
  propio enlace (`correo-baja.html?token=…`), asociado a la cuenta que lo
  recibe. Como el enlace es personal, los correos ya no van en una copia
  común: se envían de uno en uno, que además era lo que pedía la privacidad.
- **Página pública de baja** (`correo-baja.html`): valida el token, pide
  confirmación y guarda el cambio. Abrir el enlace NO da de baja por sí solo
  (los escáneres de los proveedores de correo abren los enlaces solos), y si
  el token no vale lo dice en lugar de fingir una baja.
- **Persistencia real**: el estado vive en la ficha del usuario
  (`datos/usuarios.json`), que no se sobrescribe al desplegar. Sobrevive a
  reinicios, actualizaciones y despliegues.
- **Exclusión automática en los envíos**: antes de tocar el SMTP se descarta
  a quien está de baja, y el resumen distingue enviados, excluidos por baja,
  sin correo y fallos del servidor. El motivo del fallo se ve.
- **Tres vías de reactivación**: desde el propio enlace, desde Administración
  (nueva sección «Usuarios que no quieren recibir correos» con su botón) o
  cuando el usuario lo pida.
- **Auditoría** de cada baja y reactivación en la base de datos: cuándo,
  quién, acción y origen. Sin tokens en claro.
- **Seguridad**: tokens generados con el generador seguro, comparados con
  `compare_digest` (tarda lo mismo acierte o no), sin aparecer en los logs.
- **Corregido un fallo grave del envío**: `replace_header("Bcc", …)` revienta
  porque el mensaje sale sin esa cabecera. **Ningún correo enviado con copia
  oculta llegaba a salir nunca.** Ahora la cabecera se pone.
- **16 pruebas nuevas** (108 en total) más una prueba manual del recorrido
  completo: envío → enlace → GET que no baja → POST que sí baja → exclusión
  del siguiente envío → reactivación → token falso.


## 0.22.18 — los navegadores reciben la versión nueva (esta vez sí)

- **El service worker se guardaba a sí mismo en la caché**, así que el
  navegador pedía la versión nueva de `sw.js` y el propio service worker le
  respondía con la vieja: nunca se enteraba de que había una versión nueva y
  seguía sirviendo el JavaScript antiguo. Por eso se veían fallos ya
  corregidos: el error del apóstrofo, «Escribir a los usuarios» detrás de
  Admin y los textos sin traducir. Ahora `sw.js` sale siempre de la red.
- **Además, las rutas de los ficheros llevan la versión dentro**
  (`app.js?v=0.22.18`): aunque un navegador conserve una caché antigua, la
  dirección nueva no la conoce y la tiene que bajar. Comprobado en el
  servidor: `index.html` y `sw.js` salen con la versión escrita.
- **92 pruebas** en verde.


## 0.22.17 — los navegadores por fin reciben la versión nueva

- **El service worker llevaba tres versiones sin cambiar**, así que los
  navegadores nunca lo reinstalaban y seguían sirviendo el JavaScript antiguo
  de su caché. Por eso se veían fallos ya corregidos (los botones apilados, el
  error del apóstrofo…). Ahora el número de versión se escribe dentro de
  `sw.js` al servirlo: al cambiar la versión cambia el fichero, el navegador
  reinstala el service worker, vacía la caché vieja y baja el código nuevo.
  Comprobado: el fichero servido dice `VERSION = '0.22.17'`.
- **92 pruebas** en verde.


## 0.22.16 — el apóstrofo, los botones del móvil y el resolvedor

- **Las canciones catalanas no se podían reproducir ni guardar**: los atributos
  HTML van con comillas simples y un título como «Ja t'ho diré» cortaba el
  atributo, así que el JSON de dentro quedaba inválido. Los dos errores que se
  veían salían de ahí: «No se ha podido conectar con el servidor» al darle al
  play y «falta título o fuente» al darle a «Desar». Ahora `esc()` también
  escapa la comilla simple. Probado con apóstrofos, comillas, signos ¿¡,
  cirílico y símbolos.
- **Botones de la pantalla de bloqueo que se pueden elegir**: iOS solo muestra
  un juego de botones, y al añadir los de ±10 s desaparecieron «anterior» y
  «siguiente». En Configuración hay un desplegable para elegir cuáles salen
  (por omisión, canción anterior y siguiente). Los dos modos quedan probados.
- **Caché de resolución** (20 min): resolver cuesta segundos y memoria;
  repetir una canción ahora es inmediato y el servidor no se satura.
- **Reintento al reproducir**: si la petición se corta, se reintenta una vez
  antes de rendirse, y el mensaje final dice la verdad («no se ha podido poner
  esta canción») en lugar de «no se ha podido conectar con el servidor».
- **92 pruebas** en verde.


## 0.22.15 — controles del iPhone en la pantalla de bloqueo

- **Volvían a faltar «anterior» y «siguiente»** en los controles del iPhone con
  la pantalla bloqueada (los de ±10 s sí salían). La causa: la portada que se
  mandaba a la sesión multimedia era un **SVG** (las carátulas de prueba y las
  canciones sin carátula propia lo son), e iOS no carga SVG en MediaMetadata y
  descarta controles. Ahora se manda siempre una imagen de mapa de bits: la
  portada si ya lo es, y el icono de la app si no.
- Incluida una página de comprobación (`tests/test_mediasession.html`) para
  abrirla en el móvil y ver los controles de verdad. **Falta la validación en
  dispositivo físico**, que no se puede hacer desde aquí.
- **92 pruebas** en verde.

## 0.22.14 — la carátula y la letra ya son de la canción que suena

- **Al reproducir un resultado de búsqueda, la vista de escucha enseñaba otra
  canción**: `abrirEscucha()` leía `biblioteca[estado.indice]`, pero al
  reproducir desde una búsqueda el índice es de *esa* cola. Salía la portada y
  la letra de una canción distinta (a veces una que ya había sonado), y solo se
  corregía al saltar a la siguiente. Ahora se usa la canción que está sonando
  de verdad. Comprobado en el navegador: biblioteca → búsqueda → clic.
- **Batería del buscador ampliada a 55 consultas** (`tests/test_buscador_real.py`):
  signos de puntuación (¿…?, AC/DC, «+»), apóstrofos y comillas, números,
  palabras cortas, títulos genéricos y larguísimos, homónimos, tildes, ñ, ç, ø,
  diéresis, **cirílico, árabe y chino**, versiones live/remix/acoustic,
  colaboraciones (feat., con x), palabras pegadas y separadas, acrónimos y
  siglas, espacios dobles y mayúsculas raras. Todas devuelven canción completa.
- **92 pruebas** + 4 de la batería real, en verde.

## 0.22.13 — el buscador encuentra la canción entera

- **Cuando YouTube no contesta, la canción suena ENTERA**: se coge la mejor
  ficha del catálogo (Deezer/Apple) y se vuelve a preguntar a YouTube con el
  título, con «título artista» y con «artista - título», hasta que una dé
  resultado. El orden importa: con el artista delante hay consultas que se
  quedan a cero, y con el título solo se encuentran.
- Antes esas búsquedas se quedaban en el fragmento de 30 s de Deezer. Ahora
  «figa flawas» y «que no s'acabi de figa flawas» devuelven los videoclips
  oficiales enteros en las primeras posiciones.
- Los fragmentos de 30 s solo aparecen cuando no existe ninguna fuente que dé
  la canción completa.
- **92 pruebas** en verde.

## 0.22.12 — centro de comunicaciones y buscador

- **El botón «Escribir a los usuarios» no hacía nada**: la ventana de correo se
  abría **detrás** del panel de Administración (los dos con el mismo z-index, y
  Admin va después en el HTML). Se ve el clic, no la ventana. Corregido.
- **No se podía enviar a una sola persona**: la lista de usuarios solo aparecía
  en «a varios concretos», así que al elegir «a uno» no había a quien marcar.
  Ahora sale en los dos casos, con la pista adecuada y comportamiento de
  radio (marcar una desmarca las demás).
- **Idioma del correo**: selector de castellano / catalán que carga el asunto y
  el texto en ese idioma. **Las tres plantillas están completas en catalán**,
  no solo traducido el asunto.
- **`[Nombre del usuario]` con el nombre real**: lo pone el servidor al enviar.
  Como cada correo lleva un nombre distinto, esos envíos van **de uno en uno**
  en vez de en CCO; los demás siguen en CCO. Comprobado con envíos reales a
  direcciones de prueba.
- **Buscador**: cuando YouTube no devuelve nada, se usa la mejor ficha del
  catálogo para volver a preguntarle con «artista - título», así la canción
  suena **entera** en vez de quedarse en el fragmento de 30 s de Deezer. Los
  fragmentos solo aparecen si no hay nada que suene entero.
- **92 pruebas** + 3 envíos de correo reales verificados.

## 0.22.11 — privacidad en la búsqueda y motor de búsquedas

- **Privacidad (grabe)**: la búsqueda con dos o más palabras dejaba de filtrar
  por dueño (los `OR` iban fuera de paréntesis), así que se veían canciones de
  otros usuarios. Ahora cada uno ve solo lo suyo. **3 pruebas nuevas**.
- **Fugas de datos entre usuarios cerradas**: `biblioteca-ficha`, `lista-anadir`,
  `letra`, `resolver` y `lista-compartir` comprobaban mal la propiedad; se han
  corregido todas. **Prueba nueva de aislamiento completo** (biblioteca, listas,
  búsqueda, historial, estadísticas, aleatorio, favoritos y borrado).
- **Búsquedas mal ordenadas**: las canciones ya guardadas salían antes que la
  canción que se buscaba porque «lo de casa» iba siempre primero. Ahora todo se
  ordena junto por lo bien que encaja (frase completa, cobertura de palabras,
  suena-entera antes que fragmento). Lo de casa solo desempata. **Prueba de
  regresión incluida.**
- **«Ver más» perdía resultados**: el servidor cortaba en 40 y el resto
  desaparecía. Ahora llegan hasta 120 y pagina el frontal.
- **El minireproductor tapaba el final de la lista** (y con él el botón «Ver
  más»): la app reservaba 88 px pero el reproductor mide 122 px. Corregido.
- **Búsquedas que YouTube no devuelve**: cuando la API de YouTube contesta con
  cero resultados (filtra algunas consultas), ahora se ofrecen las canciones que
  sí están en el catálogo de Deezer o Apple, con su aviso de «solo 30 s», en vez
  de quedarse con una ficha que no suena. Antes «figa flawas» daba 1 resultado
  muerto; ahora da las canciones de verdad.
- **Desplegable de listas**: arreglado el botón de expandir (buscaba el elemento
  con `#` y fallaba, así que nunca se abría), añadidos «Poner la lista» y «Ver
  todas», y ventana propia para elegir el orden (normal / inverso / aleatorio)
  en lugar del `prompt` del navegador.
- **Errores corregidos por el camino**: `/api/entrar` no devolvía el `id` (por
  eso «Mis listas» salía siempre vacía y las listas no se marcaban como tuyas) y
  `lista-compartir` decía que estaba compartida con todo el mundo.
- **92 pruebas** (antes 91), todas en verde.

## 0.22.10 — privacidad, reproductor y despliegue

- **Privacidad entre usuarios**: cada uno ve solo su música, sus listas y lo que
  ha escuchado (biblioteca, búsqueda, historial, estadísticas y aleatorio).
- **Reproductor**: ya no se queda en blanco con la música sonando cuando una
  canción no se puede resolver; se para el sonido y se vuelve a mostrar la
  anterior. «Aleatorio de lo mío» funcionaba con error de fuente desconocida.
- **65 traducciones** que estaban fuera del objeto de idioma (Configuración,
  Música, Correo) ya se muestran traducidas.
- **Rediseño visual**: paleta estilo Spotify descafeinado.
- **Despliegue**: el lanzador remoto ya extrae el paquete cuando la versión
  cambia (antes no entraba nunca en una instalación existente).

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