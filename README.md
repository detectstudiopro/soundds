# SoundDS — vuestra música

<a href="README.ca.md"><img src="https://img.shields.io/badge/català-README.ca.md-yellow" alt="Llegir en català"></a>

Aplicación de música para la familia: tu biblioteca, tus listas, karaoke con
puntuación, escuchar juntos y música sin anuncios. Funciona en el móvil, en el
ordenador y como app instalada. **Prueba gratuita por tiempo limitado, sin
tarjeta y sin cuentas en la nube.** (De las apps DS, solo PadelDS es gratis
al 100 %; SoundDS, como SkateDS y LibraryDS, se prueba gratis durante un
tiempo limitado.)

**Versión en producción: 5.0.29** (autoavance: la segunda canción ya no entra muda, el fundido es factor que se restaura al cambiar; «Anterior» siempre a la canción anterior 5.0.28; botones iPhone/CarPlay perfectos según Albert; Android Auto sigue ±10 con 5.0.27, pendiente su elección tiempo+±10 o anterior/siguiente sin tiempo; veredicto CarPlay pendiente. Anterior 5.0.24 finales enteros y crossfade apagado por defecto. Anterior 5.0.23 Android Auto, 5.0.22 «Carrusel de vidrio»,
veredicto iPhone pendiente: ver `docs/2026-12-29-CARRUSEL-VIDRIO.md`) (ver [CHANGELOG.md](CHANGELOG.md)).


- **Regla de vistas (Albert, 29/12/2026):** siempre que haya más de una canción, selector Iconos/Lista/Carrusel persistente; en carrusel deslizar solo mira carátulas y la central reproduce. Excepciones documentadas en PENDIENTES (cola, descargas, vista general de listas).

- **Idiomas:** castellano y catalán, con separación de usuarios.
- **Sin coste de servicios externos:** servicios públicos gratuitos y sin
  clave. No hace falta registrarse en ningún sitio para usarla.
- **Tuya:** se instala en tu propio servidor y tus datos se quedan en tu casa.

---

## Qué hace

| | |
|---|---|
| **Biblioteca** | tus canciones, tus álbumes, tus artistas, con carátulas |
| **Listas** | las tuyas y las de cada uno, sin mezclarlas |
| **Karaoke** | letra sincronizada palabra por palabra, y puntúa cómo cantas |
| **Carrusel** | la cola como tarjetas de vidrio girando en 3D (5.0.11) |
| **Escuchar juntos** | «Amb els teus»: una sala con código y todos oís lo mismo |
| **Modo fiesta** | cola colaborativa: cada uno pone la suya desde su móvil |
| **Mezcla de gustos** | una lista con lo que le gusta a cada cual |
| **Radio** | la canción que suena y lo que se le parece, sin parar nunca |
| **Automix** | funde una canción con la siguiente, sin silencios |
| **¿Qué suena?** | reconoce una canción entre las que ya has escuchado |
| **Pegar un enlace** | de YouTube, Deezer o Apple Music, y eliges la buena |
| **Música parecida** | de MusicBrainz la idea, de casa las canciones |
| **Offline** | app instalable que funciona sin conexión |

Y de propina: ecualizador de 10 bandas, color de la portada que tiñe la app,
ola en la barra, análisis de la canción, juego de adivinar, historial y hitos
musicales.

---

## Cómo se instala

Necesitas **Python 3** y un servidor (o tu propio ordenador). Nada más: ni
base de datos aparte, ni Node, ni dependencias que instalar.

```bash
git clone https://github.com/TU-USUARIO/soundds.git
cd soundds
python3 servidor.py 8901
```

Abre `http://localhost:8901`, crea tu usuario y ya está. La primera vez la
aplicación te da la clave del administrador por la consola.

### Para dejar la letra de las canciones

El karaoke funciona con letra en formato LRC. También hay un sincronizador
propio dentro de la app: pones la letra, le das al play y vas marcando los
tiempos.

---

## Preparar el motor de YouTube (opcional)

Si quieres que suenen canciones de YouTube, hace falta `yt-dlp`:

```bash
python3 -m pip install yt-dlp
```

**Aviso honesto:** bajar audio de YouTube puede ir contra las condiciones de
uso de YouTube. SoundDS está pensada para uso familiar y privado, no como
servicio público de streaming.

---

## Privacidad

SoundDS guarda todo en tu servidor: usuarios, claves (con hash), historial,
listas y letras. **Nada sale de ahí.** No hay analíticas, no hay cookies de
seguimiento y no se manda nada a ningún servicio externo salvo:

- MusicBrainz, para los datos de artistas y carátulas que faltan;
- iTunes, Deezer y el motor de YouTube, para leer los enlaces que pegas.

El reconocimiento de canciones funciona **dentro de tu aparato**: la huella
acústica se calcula en tu móvil y se guarda en tu móvil.

---

## Tecnología

Python puro (sin frameworks) para el servidor, SQLite para los datos y
JavaScript para la aplicación. La huella acústica, la FFT y el ecualizador
están escritos a mano. Se puede leer entero.

```
servidor.py        el servidor y todas las rutas
motor/             fuentes musicales (YouTube, Deezer, iTunes, MusicBrainz)
motor/enlaces.py   leer enlaces de Spotify/YouTube/Deezer/Apple
js/                la aplicación (app.js, i18n.js, karaoke, reconocer…)
tests/             la suite de pruebas (más de 280)
```

---

## Pruebas

```bash
python3 -m pytest tests/ -q          # las del servidor
node tests/test_reconocer.js         # y las del cliente, una a una
```

Las pruebas no dependen de internet: hay un motor simulado para que la suite
funcione siempre igual.

---

## Licencia

[MIT](LICENSE): úsala, cámbiala y compártela como quieras. Lo que no es nuestro
está citado en [TERCEROS.md](TERCEROS.md).

¿Quieres ayudar? Lee [CONTRIBUTING.md](CONTRIBUTING.md). Los fallos y las ideas
se abren en *Issues*.