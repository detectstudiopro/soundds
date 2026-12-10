# COLA DE MEJORAS DE SoundDS — 29/11/2026

Orden acordado con Albert: **de difícil a fácil**, saltando la 4 y la 5
(de momento, quedan en cola). Al final de todo: **dar formato al correo para
los usuarios** con todo lo que hace la app. No olvidarlo.

---

## Orden de trabajo

| # | Mejora | Dificultad | Qué es |
|---|---|---|---|
| **1** | **Escuchar juntos** | difícil | Dos móviles de la casa suenan la misma canción al mismo segundo. Hace falta sincronizar relojes y corregir el retraso de cada aparato. |
| **2** | **Reconocimiento de canciones** | difícil | La app escucha lo que suena en la habitación y dice qué es. Subir de nivel el `identificar` que ya hay. |
| **3** | **Buscador unificado** | difícil | Pegas un enlace de Spotify / YouTube / Deezer y sale la canción, con **varias alternativas** si la coincidencia es dudosa, para que elija la persona. |
| **6** | **Cola colaborativa (modo fiesta)** | media | Los demás añaden canciones a la cola desde su móvil con un enlace, sin entrar en la app. |
| **7** | **Automix (cruce entre canciones)** | media | Que no se corte el silencio entre canción y canción: se funden. Si encima caza el compás, entra en el momento justo. |
| **8** | **Mezcla de gustos** | media | Dos perfiles → una lista conjunta con lo que os gusta a los dos. `memoria.py` ya tiene los datos. |
| **9** | **Radio infinita** | media | Se acaba la lista y la app sigue sola encontrando canciones parecidas. `recomendador.py` ya existe. |
| **10** | **Color dinámico de la carátula** | fácil | La interfaz se tiñe con los colores de la portada de la canción que suena. |
| **11** | **Ola para arrastrar** | fácil | En vez de la barra fina de progreso, la onda de la canción para buscar un momento de un vistazo. |
| **12** | **Letras palabra por palabra** | fácil | El karaoke actual, pero marcando cada **palabra** en su segundo exacto. |

### En cola (más adelante)

| # | Mejora | Por qué está aparte |
|---|---|---|
| **4** | Sincronizar la biblioteca entre dispositivos sin nube | Compleja, y con servidor propio pierde sentido |
| **5** | ALAC dentro del navegador (WASM) | Vistoso, poca diferencia práctica |

---

## Dónde van (decisión de Albert, 29/11/2026)

**Sección nueva en el «+», la primera de todas, llamada «Amb els teus» / «Con
los tuyos»** — para lo SOCIAL, que es lo que no tiene casa todavía.

| Función | Dónde va |
|---|---|
| Escuchar juntos | **Amb els teus** |
| Cola colaborativa (modo fiesta) | **Amb els teus** |
| Mezcla de gustos | **Amb els teus** |
| Radio infinita | dentro de **Radio** (ya existe la sección) |
| Reconocimiento de canciones (Shazam) | dentro de **Buscar** (ya está como «identificar») |
| Buscador unificado | dentro de **Buscar** |
| Automix, color de la carátula, ola para arrastrar, letras palabra | **en ningún sitio**: simplemente están |

**Descartado llamarla «Experiències»:** en catalán es la misma palabra que
«Experience» (experiència). Dos secciones con el mismo nombre confunden.
Y lo de Shazam no es una experiencia: es una herramienta, va donde ya vive.

Los ambientes de ahora (estudio, fiesta, relax, viaje, deporte, concentración)
se quedan en «Experience» como están.

---

## HECHO (con prueba propia y desplegado)

| # | Mejora | Paquete | Prueba |
|---|---|---|---|
| 1 | Escuchar juntos («Amb els teus») | 0.26.60 | test_junts_cliente.js + 3 en servidor |
| 10 | Color de la portada | 0.26.62 | test_color_portada.js |
| 11 | Ola en la barra | 0.26.62 | test_ola.js |
| 12 | Letra palabra por palabra | 0.26.62 | test_letra_palabras.js |
| 9 | Radio infinita | 0.26.62 | 2 en servidor |
| 8 | Mezcla de gustos | 0.26.62 | 7 en servidor |
| 6 | Modo fiesta (cola colaborativa) | 0.26.63 | 2 en servidor |
| 7 | Automix (funde las canciones) | 0.26.63 | test_automix.js |
| 3 | Pegar un enlace + alternativas | 0.26.64 | test_enlace_cliente.js + 5 en servidor |
| 2 | «¿Qué suena?» (reconoce entre lo tuyo) | 0.26.65..68 | test_reconocer.js |
| 13 | Carátula detrás de la letra del karaoke | 0.26.70 | test_karaoke_fondo.js |
| 14 | Ver álbum / Ver artista / Música parecida | 0.26.70 | 5 en servidor |

Nuevos ficheros: `motor/enlaces.py` (enlaces sin clave), `js/reconocer.js`
(huella acústica), `js/color-portada.js` (color de la portada).

## En cola (las que apartaste)

| # | Mejora | Nota |
|---|---|---|
| 4 | Sincronizar biblioteca sin nube | con servidor propio pierde sentido |
| 5 | ALAC en el navegador (WASM) | poca diferencia práctica |

## HECHO (ronda de diciembre: 1.6.0)

| # | Función | Qué es | Prueba |
|---|---|---|---|
| 1 | **DJ de casa** | la voz del navegador presenta cada canción | 3 en servidor |
| 2 | **Modo cassette** | bobinas, cinta y VU que se mueve con el sonido | css + js |
| 3 | **Comentarios** | libro de visitas por canción | 3 en servidor |
| 4 | **Panel familiar** | cuánto escucha cada uno, sin espiar | 1 en servidor |
| 5 | **Sintonizar** | oír lo que oye otro, en el mismo punto | 2 en servidor |
| 6 | **Cápsula del tiempo** | listas que no se abren hasta su fecha | 3 en servidor |
| 7 | **Banda sonora de un año** | lo que había en casa ese año | 2 en servidor |
| 8 | **Biografía del artista** | Wikipedia en la ficha | 2 en servidor |
| 9 | **Dormir** | temporizador con cuenta atrás | js |
| 10 | **Compartir** | canción con texto ya escrito | js |

## EN STANDBY (a petición de Albert)

| # | Función | Nota |
|---|---|---|
| — | **Modo niños / filtro de explícito** | apartado por Albert; falta lista de explícito |
| — | ~~Dúo de karaoke~~ | **HECHO (2.1.8)** — dos móviles, cada uno con su mitad de frases |
| — | Portada animada (vídeo de fondo en el karaoke) | gris, como el audio de YouTube |
| — | Letra traducida | el traductor público falla: no se promete |

## QUEDA PARA LA SIGUIENTE RONDA (si apetece)

- **Shahid**: ~~quitar el extractor de yt-dlp vendorizado~~ → **HECHO**
  (commit `2cf5cda`, repo privado; ya viajaba en el paquete 1.6.1 y en
  GitHub). Los 1749 extractores quedaron después de borrarlo.
- Widgets de pantalla de inicio (iOS/Android): las PWA no pueden.
- Modificador de velocidad ya existe; falta ecualizador por género.

## Ronda del 8-9 de diciembre de 2026 (2.1.81 → 2.2.17)

Las cinco funciones para que la app sea «top», y cuatro ideas de ytm-rs:

| # | Función | Paquete | Prueba |
|---|---|---|---|
| 1 | «Sorpréndeme» con el motivo honesto | 2.1.82 | 3 en servidor |
| 2 | Radios nacionales e internacionales (con proxy para las sin candado) | 2.2.1…2.2.7 | 34 en `test_radio_browser.py` |
| 3 | Radio de la casa (cola compartida, no stream) | 2.2.11 | 3 en servidor |
| 4 | **Emisoras por artista** (desde la ficha del artista) | 2.2.16 | `test_radio_browser.py` |
| 5 | **«El teu any en 30 segons»** (el año en una pantalla) | 2.2.16 | `test_any_30s.py` (6) |
| 6 | Banda sonora de un año, buscando en TODAS las fuentes | 2.2.15 | servidor |
| 7 | Muro de la casa (descubrimientos semanales) | 2.2.13 | servidor |
| — | De ytm-rs: caja de filtrar la lista de emisoras | 2.2.17 | `test_desfase_y_ab.js` |
| — | De ytm-rs: desfase de la letra (±0,5 s, por canción) | 2.2.17 | ídem |
| — | De ytm-rs: repetir un trozo (A-B) | 2.2.17 | ídem |

### Lo que se MIRO de ytm-rs y NO se cogió (y por qué)

| Función de ytm-rs | Por qué no |
|---|---|
| App nativa en Rust | Somos web + servidor Python: reconstruir en Rust no cabe |
| Cuenta de YouTube Music (InnerTube) | Depender de una cuenta y cumplimiento: nuestro modelo es 0 € y sin cuentas |
| 30 temas visuales | El diseño v3 es deliberado: no queremos skines |
| Descargas etiquetadas (.m4a/.opus) | Ya tenemos descargas; etiquetar archivos no aporta al familiar |

Nada se copió de su código (GPL-3.0): solo las ideas.

### Cerrado también (09/12/2026, de madrugada)

| Idea | Dónde quedó |
|---|---|
| **Salto de década** | **HECHO (2.2.19)**: en Experience, décadas de los 70 a los 2020, con lo de casa y lo de tus artistas de entonces |
| Banda sonora de un año | Ya venía; se le puso el filtro de «canción de verdad» (nada de remixes) |
| Capturas de pantalla | `docs/capturas/` (3 capturas reales + cómo actualizarlas) |
| Página pública de presentación | `presentacion.html` y `presentacion.ca.html`, puestas al día |
| Guía de instalación en un VPS | `docs/INSTALACION-VPS.md` |
| El correo con todo lo que hace la app | `docs/correo-todo-lo-que-hace.md` (TAREA FINAL cerrada) |

### Queda para más adelante (los dos tocan el motor de audio)

- **Saltar el silencio del final** de una canción: si los últimos segundos van
  por debajo del umbral, pasar a la siguiente. Se necesita el analizador y
  cuidar que no se cuele un silencio de verdad dentro de la canción.
- **Crossfade que empieza donde ACABA la música** (detectar el fundido final),
  en vez de un cruce a tiempo fijo: es el automix de ytm-rs.
- **Widget de pantalla de inicio** (iOS/Android): las PWA no pueden. Cuando el
  usuario pregunte, se explica y se ofrece el «El teu any en 30 segons» como
  pantalla rápida, que es lo más cercano que se puede hacer desde la web.

---

## TAREA FINAL — no olvidar

**Dar formato al correo para los usuarios** con todo lo que hace la app, cuando
estén hechas las mejoras de arriba. Formato: asunto + texto + qué se aprecia en
la versión. Contenido ya redactado por el asistente el 29/11/2026 (está en la
conversación de ese día, sección «Lo que hace SoundDS hoy»): cuenta, entrar,
reproducir, pantalla bloqueada/coche, karaoke, ecualizador, lava, sin conexión,
radio, DJ, buscar, pegar enlace, identificar, recomendaciones, perfil musical,
seguir escuchando, listas, favoritos, descargas, resumen musical, hitos y
calendario, ambientes, adivina la canción, panel de administración, correos a
usuarios, novedades, app instalable, catalán y castellano.

---

## Nota de la noche del 29/11/2026

Producción quedó en la **0.26.59**. Los ficheros se despliegan **por paquete**
(`despliegue/subir-por-sftp.sh` + reinicio del contenedor), **nunca suelto**:
sueltos los pisa el lanzador al reiniciar.
## IDEAS NUEVAS — propuestas para Albert (diciembre 2026)

Sacadas de lo que hace la comunidad (Spotify Wrapped, Discover Weekly, Release
Radar, Tastebreakers, Last.fm, ListenBrainz, Bandcamp). Todas a 0 €.

### Para "frescura" (lo que más te interesa)

| Idea | Qué es | Coste | Dificultad |
|---|---|---|---|
| **Radar semanal** | una lista que se RENUEVA cada lunes: lo de la comunidad + tops + géneros que no has tocado nunca | 0 € | fácil |
| **"Nunca has oído a…"** | de cada artista que escuchas, la canción suya MENOS escuchada por ti (o ninguna): destapa joyas escondidas | 0 € | media |
| **Callejón sin salida** | si llevas 3 canciones seguidas del mismo artista, salta a otra cosa: rompe el bucle | 0 € | fácil |
| **Salto de década** | una lista por década: lo de los 80, 90, 2000… que no tienes | 0 € | media |

### Para el karaoke y las letras

| Idea | Qué es | Coste |
|---|---|---|
| **Puntuación guardada por canción** | tu mejor nota en cada canción, y un ranking familiar | 0 € |
| **Dúo** | dos personas cantan la misma canción cada una su mitad, y se comparan | 0 € |
| **Letra que se ilumina con el pulso** | la palabra se enciende justo cuando la cantas (ya hay afinador) | 0 € |

### Para la familia

| Idea | Qué es |
|---|---|
| **"Lo que escucháis juntos"** | canciones que dos personas de casa han escuchado el mismo día: la banda sonora de la familia |
| **Cumpleaños musicales** | la canción que más sonaba el día que naciste (o te registraste) |
| **Banda sonora del mes** | una lista automática con lo más escuchado, para escuchar en coche |

### Para el proyecto público (GitHub)

| Idea | Qué es |
|---|---|
| **Página pública de presentación** | un `index.html` estático (no la app) para que quien llegue sepa qué es. Es lo único que Google puede indexar |
| **Capturas de pantalla** | hacen más que cualquier texto en el README |
| **Guía de instalación en un VPS** | los pasos reales, que es lo que más se pide en los Issues de proyectos así |

**Mi recomendación,** en este orden: 1) Radar semanal, 2) Nunca has oído a…,
3) capturas + página pública. Las tres dan frescura de verdad y cuestan 0 €.

## EN COLA — SEGURIDAD: credenciales de tercero en yt-dlp vendorizado

Pedido por Albert (30/11/2026). **Sin hacer todavía.**

`motor/yt_dlp/extractor/shahid.py` lleva credenciales AWS de un tercero
incrustadas en `_call_api` (las mismas que tenía SkateDS).

Mide del 30/11/2026:

- extractores en total: **1751**
- El fichero está y **sí viaja en el paquete** que se sube a OuiHeberg.
- **No** está en el repo público: `.gitignore` excluye `motor/yt_dlp/`.

Sitios a tocar (comprobado con grep; **no** son los de SkateDS, aquí van con
`extractor/` delante):

1. borrar `motor/yt_dlp/extractor/shahid.py`
2. `motor/yt_dlp/extractor/_extractors.py`: el bloque
   `from .shahid import ( ShahidIE, ShahidShowIE, )`
3. `motor/yt_dlp/extractor/lazy_extractors.py`: las clases `ShahidBaseIE`,
   `ShahidIE`, `ShahidShowIE` y las entradas del diccionario gigante de una
   sola línea
4. `motor/yt_dlp/extractors.py`: **no existe** en SoundDS (sí en SkateDS):
   nada que hacer
5. borrar `motor/yt_dlp/extractor/__pycache__` para no dejar bytecode obsoleto

Comprobación obligatoria antes y después:

    ANTES: PYTHONPATH=motor python3 -c "from yt_dlp.extractor import gen_extractor_classes; print(len(gen_extractor_classes()))"   → 1751
    DESPUÉS: el número debe ser exactamente 2 menos (1749), Shahid ausente, y
    una URL de shahid.mbc.net solo la debe reclamar GenericIE.
    Además: python3 -c "import servidor; print('ok')" y arrancar la app.

**No comitear sin preguntar a Albert.** Está desplegado en OuiHeberg: al
subirlo hay que desplegar el paquete entero.


## TAREA VIGÍA — revisar la alarma del motor de resolución

Pedido por Albert (02/12/2026): «guarda en algún sitio que cada X tiempo
comprobemos el tema del estrangulamiento y si hay versiones nuevas. Que nos
suene una alarma (ficticia)».

**Ya está hecho** (2.1.4): la tarjeta «Motor de resolución» del panel de
administración se pone roja cuando yt-dlp se queda atrás de la publicada o
cuando YouTube estrangula la IP (3+ fallos en una hora).

**Lo que hay que hacer cuando suene, en este orden:**
1. Mirar la tarjeta en el panel → dice si es versión vieja, estrangulamiento o
   las dos cosas.
2. Si es versión vieja: bajar la última de yt-dlp y subir paquete (así se hizo
   la 2.1.4).
3. Si es estrangulamiento: mientras tanto las canciones suenan 30 segundos
   (Deezer/iTunes); el arreglo de raíz es el mismo, yt-dlp al día.

**Cada cuánto:** la versión se consulta sola cada 12 h; la revisión humana, con
que se mire el panel una vez al mes basta.
