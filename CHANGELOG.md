# SoundDS — registro de cambios

SoundDS es una app independiente: no comparte usuarios, base de datos, sesiones
ni configuración con SkateDS. Este registro es solo de SoundDS.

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