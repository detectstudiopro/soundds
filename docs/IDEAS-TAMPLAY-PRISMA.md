# Ideas de TamPlay y Prisma — para aplicar (10/12/2026)

Dos reproductores que Albert encontró y me pidió analizar:

- **TamPlay**: https://tamplay.patriciotamez2.workers.dev/ (Android + PC)
- **Prisma**: https://89-117-147-65.sslip.io/app/ (Android + Windows + Linux)

Son apps nativas (nosotros web), así que lo aprovechable son las ideas, no el
código. **Albert dijo: «guárdalo todo porque lo vamos a aplicar».**

---

## Por aplicar, en el orden acordado

| # | Función | De dónde | Cómo la haríamos aquí | Coste |
|---|---|---|---|---|
| 1 | **Modo Mix inteligente**: elegir la siguiente canción por TEMPO (el más cercano al que suena) y encajar el cruce al golpe, ajustando la velocidad sin cambiar el tono | Prisma | ya medimos el tempo (`js/medir-tempo.js`) y el automix funde: falta elegir por cercanía de BPM y usar `playbackRate` + `preservesPitch` en el cruce | medio |
| 2 | **Tema Camaleón**: la app se tiñe con el color dominante de la portada de lo que suena | TamPlay | ya tenemos `js/color-portada.js` (sacar el color) y el sistema de temas (`css/temas.css`): el tema camaleón redefiniría `--acento` con el color de la portada | bajo |
| 3 | **«No es esta letra»**: un toque al lado de la letra y no se vuelve a poner en esa canción | TamPlay | marcar en la BD (o localStorage) la canción con `letra_bloqueada = 1`; el buscador de letras la salta | bajo |
| 4 | **Compartir versos**: elegir hasta 5 líneas de la letra → imagen con la portada, para WhatsApp | TamPlay | ya tenemos el lienzo del Wrapped (`wrapped-video.js`) y el «Compartir» con texto: juntar las dos piezas | medio |
| 5 | **Volumen equilibrado**: todas las canciones suenan parecido de fuerte | TamPlay | GainNode en el grafo de WebAudio que ya existe para el analizador; objetivo por RMS de la canción anterior | medio |
| 6 | **Votar para saltar** en la radio de la casa y en la fiesta: quien está en la cola vota y con suficientes votos salta | Prisma | las salas ya tienen oyentes conectados: falta un mensaje «voto saltar» y el recuento | bajo |
| 7 | **Chips de género en Buscar**: regional, corridos, cumbia… tocando se arma la lista y va creciendo | Prisma | los géneros ya están (`canciones.genero`) y Vibraciones los agrupa: falta la fila de chips | bajo |

---

## Ya teníamos (nada que hacer)

| Idea de ellos | Lo nuestro |
|---|---|
| «Tu 2026» con artistas, canciones y minutos, para compartir | El teu any en 30 segons + el any musical, con vídeo |
| Traer playlists de Spotify con un enlace | Importador universal |
| Letras sincronizadas + pantalla completa | Karaoke con puntuación y letra palabra por palabra |
| Ecualizador con presets por género | Ecualizador de 10 bandas por canción |
| Cola y listas | Listas, favoritos y cola |
| Sin conexión | Descargas |
| Pantalla de bloqueo | publicarMediaSession |
| Sorpréndeme | Sorpréndeme con el motivo honesto |

## No se pueden (web)

| Idea | Por qué no |
|---|---|
| Widget del color de la portada en la pantalla de inicio | las PWA no pueden poner widgets |
| Aplicación nativa para el coche (Android Auto) | documented: ANDROID-AUTO.md — vía WebAPK limitado |
| Camaleón del icono de la app | el icono de una PWA no cambia |

## Otras ideas que salieron al mirarlos

- **Hi-Res**: etiquetar las canciones de 24 bits con su sello «Hi-Res» y que el
  ecualizador avise de que no aplica igual. Poco impacto, barato.
- **Ver y cambiar el altavoz de salida** desde el reproductor: `setSinkId`
  funciona en Chrome; en el iPhone no. Nicho.
- **Descarga inteligente**: lo que escuchas completo se baja solo con WiFi,
  tú eliges cuántas (100/200/300/500). Nosotros: favoritos y «seguir
  escuchando» ya tienen descarga manual. Interesante, pero hay que pensar la
  cuota de disco del móvil.
- **Quitar la intro del vídeo** (empezar donde empieza la música): con el
  analizador, si los primeros segundos van por debajo del umbral, empezar ahí
  y guardar el punto. Arriesgado: puede falsos positivos. Más adelante.
- **Salas que se ven solas en la misma WiFi**: descubrimiento automático. En
  un contenedor Docker es complicado (red puente) y no hay broadcast fiable.

---

Fuente: análisis hecho el 10/12/2026 con las webs de ambos proyectos (sin el
código). Cualquier cosa de aquí arriba es una idea: las que entran se
deciden con Albert antes de programarlas.