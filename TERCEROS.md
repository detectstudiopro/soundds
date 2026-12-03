# Material de otros que usa SoundDS

SoundDS es código propio, pero se apoya en cosas hechas por otras personas.
Aquí está qué es de quién, para que quede claro y para cumplir lo que pide
cada licencia.

## yt-dlp — el motor que baja el audio de YouTube

- **Qué es:** la herramienta que convierte un vídeo de YouTube en el audio que
  suena en SoundDS.
- **Licencia:** The Unlicense (dominio público). Se puede usar, modificar y
  redistribuir sin condiciones.
- **Dónde está:** `motor/yt_dlp/` (no se sube al repositorio: se copia al
  desplegar).
- **Origen:** <https://github.com/yt-dlp/yt-dlp>

**Aviso honesto:** bajar audio de YouTube puede ir contra las condiciones de
uso de YouTube. SoundDS es para uso familiar y privado, no es un servicio
público de streaming.

## Índice técnico de consulta (Awesome Music DSP / Awesome Audio DSP)

- **Qué es:** un índice de tutoriales y librerías de audio que se consultó
  para diseñar el análisis de sonido de SoundDS (FFT, huellas acústicas,
  espectros).
- **Licencia:** CC-BY-4.0, de Oli Larkin.
- **Qué exige:** que se cite al autor. La cita es esta línea.
- **Origen:** <https://github.com/olilarkin/awesome-music-dsp>

## Build Your Own X

- **Qué es:** índice de tutoriales (CC0) consultado para el motor de búsqueda
  y el servidor.
- **Licencia:** CC0 1.0 (dominio público, sin obligación de citar).
- **Origen:** <https://github.com/codecrafters-io/build-your-own-x>

## MusicBrainz

- **Qué es:** la base de datos libre de música que se consulta para los datos
  de artistas, las carátulas que faltan y la música parecida.
- **Licencia:** contenido abierto, CC-BY-SA y CC0 según el caso.
- **Qué exige:** citar a MusicBrainz y no saturarla de peticiones. SoundDS
  hace como máximo una consulta por segundo y, si no hay red, funciona igual
  con lo de casa.
- **Origen:** <https://musicbrainz.org>

## Sin código copiado

Ninguna de estas aporta código a SoundDS salvo yt-dlp, que es una herramienta
independiente. Lo demás se usó como documentación: las ideas están, el código
está escrito desde cero.
## Caveat — la letra escrita a mano de la etiqueta del cassette

- **Qué es:** la tipografía de la etiqueta del modo cassette (título y
  artista escritos a mano, ligados).
- **Autor:** Pablo Impallari (impallari.com).
- **Licencia:** SIL Open Font License 1.1 — se puede incrustar y redistribuir
  con el programa; solo exige no venderse la fuente sola y conservar este
  aviso.
- **Dónde está:** `fonts/Caveat-etiqueta.ttf` (recorte con lo básico y los
  acentos de español y catalán, hecho con fontTools sobre la fuente original
  variable).
- **Origen:** <https://github.com/google/fonts/tree/main/ofl/caveat>
