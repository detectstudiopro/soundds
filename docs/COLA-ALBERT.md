# COLA DE LO QUE ALBERT VA PASANDO — 01/12/2026

Albert va probando pantalla a pantalla. Aquí se anotan sus hallazgos y el
estado de cada uno, para no perder ninguno por el camino.

| # | Lo que dice Albert | Pantalla | Estado |
|---|---|---|---|
| 1 | «Les pestanyes canvien la vista… Al **ahí se corta**» | Escucha | ✅ ARREGLADO (1.6.9) — la caja no se podía desplazar |
| 2 | «No se si puedes forzar una simulación de pantalla bloqueada…» | General | ⏳ PENDIENTE — probar con `ended` bloqueado |
| 3 | «Se corta el círculo de arriba y tiene como saltos» | Escucha → Disco | ⏳ PENDIENTE — medir el aro |
| 4 | «La lava de abajo es indefinible. ¿No puedes crear imágenes?» | Escucha → Disco | ⏳ PENDIENTE — propuesta: imagen generada |
| 5 | «Todo, Popular, Tendencias y Novedades, ¿qué hacen? No veo cambios» | Inicio | ✅ ARREGLADO (1.6.9) — de 14 secciones solo 4 se filtraban |
| 8 | «Descobrir: no me pone nada que se vea, no se entiende si sonará al terminar o ya» | Escucha | ✅ ARREGLADO (1.6.9) — abre la cola con la lista |
| 9 | «En Ràdio d'aquest artista me dice "primer posa alguna cosa a sonar"» | Escucha | ✅ ARREGLADO (1.6.9) — coge semilla él solo |
| 10 | «El ▶ de una lista debería reproducir directa» | Listas | ✅ ARREGLADO (1.6.8) |
| 11 | «La lista no pasa a la siguiente con la pantalla bloqueada» | Listas | ✅ ARREGLADO (1.6.8) — respaldo + el grafo ya no se fuerza |

## Notas de trabajo

- **Novedad** ya no muestra los favoritos: muestra lo últimamente añadido a la
  biblioteca, que es lo que dice su nombre.
- **Memoria musical** y **Canta tú**, **Juego** y **Ambientes** pasaron a
  salir solo en «Todo».
- El service worker guardaba `app.js` en caché: para ver los cambios hay que
  desregistrarlo o recargar sin caché.
---

# REVISIÓN DE «↗ COMPARTIR» Y «⋯» (producción, 01/12/2026)

Comprobado con tu usuario real, con música sonando.

## ↗ Compartir (cabecera de la pantalla de escucha)

**Qué hace.** En el iPhone abre el Share sheet del sistema (AirDrop, Mensajes,
Mail, Notas…), que es lo que se veía en tu captura del 01/12. En el ordenador,
al no haber share sheet, copia el enlace al portapapeles y avisa.

**Qué manda.** Texto listo para enviar:
`Escolta <canción> de <artista> a SoundDS https://soundds.duckdns.org/?cancion=<id>`

**¿Sirve? Sí.** Verificado: el enlace se copió correcto y apunta a la canción
que sonaba.

**Limitación.** Quien reciba el enlace necesita cuenta en tu servidor para
oírla: es tu música privada, no un enlace público. Sin cuenta ve el acceso.

## ⋯ ( Más opciones ) y sus cinco opciones

| Opción | Qué hace | ¿Sirve? | Limitación encontrada |
|---|---|---|---|
| **Opcions** | Muestra u oculta los controles de abajo (ecualizador, ràdio, dormir, velocidad…) | **Sí** | Es un simple mostrar/ocultar |
| **Veure àlbum** | Abre la ficha del álbum con sus canciones | **No, hoy no** | **Ninguna de tus 110 canciones tiene álbum guardado**, así que siempre dice «no té àlbum» |
| **Veure artista** | Abre la ficha del artista: sus canciones en casa + biografía de la Wikipedia | **Sí** | Si el artista no está en la Wikipedia (pasa con los canales de letras, p. ej. «LyricHype»), solo sale lo de casa y un «no encontrado» |
| **Escoltar música semblant** | Monta una cola con canciones parecidas y la reproduce | **Sí, poco** | Busca solo en tu biblioteca («casa»), **no en Internet**. Con Ana Mena devolvió 2 canciones |
| **Coneix aquesta cançó** | Título, artista, duración, cuánto la has escuchado, medidas del sonido (energía, graves, medios, agudos, pulso) y más del artista | **Sí, le falta lo que pediste** | No trae historia, año ni anécdotas de Internet. Eso entra en 1.6.8/1.6.9 (resumen de la Wikipedia), ya subido al servidor |

## Lo que saco de aquí

1. **«Veure àlbum» no aporta nada ahora mismo.** No por el botón: porque no
   hay álbumes. O se guarda el álbum al importar, o se esconde el botón.
2. **«Escoltar música semblant» debería buscar también fuera**, como
   «Descobrir», o seguirá dando colas de dos canciones.
3. **«Coneix aquesta cançó» sí da datos interesantes** (las medidas del sonido
   son buenas), pero le falta la parte de Internet que pediste.

---

# LO QUE ALBERT PIDIÓN TRAS LA REVISIÓN DE «↗» Y «⋯»

| Petición | Estado |
|---|---|
| «¿No puede «Veure àlbum» buscar en Internet el álbum de la canción, mostrar sus datos y, al clicar, buscar esa canción en YouTube? Sé que es pedir mucho…» | ✅ HECHO (1.6.10) — `/api/album-de-cancion`, con límites (abajo) |
| «"Semblant" debería buscar fuera, como Descobrir, o seguirá dando colas de 2. Exacto, ¿lo podemos hacer?» | ✅ HECHO (1.6.10) — verificado: 30 canciones reales |
| «"Coneix aquesta cançó"… lo veo luego» | ⏳ Pendiente de que Albert lo mire |

## Límites conocidos (honestos, no ocultos)

**Del álbum desde la canción:**
- Con Els Catarres / Jenifer funciona: *Cançons 2011*, 13 pistas. ✅
- Con The Beatles / Here Comes the Sun devuelve un **recopilatorio de 54
  pistas** en vez de *Abbey Road*. La canción existe en las dos; mi filtro
  descarta recopilatorios declarados, pero ese no se declara como tal. Queda
  anotado para mejorarlo (consultar más ediciones o usar el `release-group`).
- Con Rosalía / Malamente **no encuentra nada**: la consulta de grabación no
  devuelve resultados útiles con esa combinación.
- **La portada del álbum sale vacía**: MusicBrainz da la portada por otra vía y
  no la he conectado.

**De «Semblant» fuera:**
- Depende de MusicBrainz o del top de Deezer. Si MusicBrainz no tiene
  relaciones para ese artista (pasa a menudo), cae al top del día, que es
  música de fuera pero no exactamente «parecida».
- Es lento: una consulta a MusicBrainz cada segundo y varias búsquedas. Puede
  tardar 5-15 segundos en dar la cola.

**Del modo Dalí:** a medias, documentado en el CHANGELOG de 1.6.10.

---

# RONDA DEL 01/12 (tarde): lo que Albert pidió sin poder mirar

Orden que dio: **1)** el Dalí, **2)** el álbum.

## 1) El DALÍ — sigue a medias, y lo digo claro

El motor (`js/derretir.js`) funciona **aislado**: la carátula se estira hacia
abajo, las franjas se mueven con distinto retardo, la aguja de las gotas cae.
Verificado con píxeles pintados de verdad (14127 de alpha sobre un lienzo).

**Pero no consigo verlo conectado a la app**, y la razón es concreta: el
navegador que tengo para probar **no pinta frames** (`visibilityState: visible`
pero `requestAnimationFrame` no dispara, y hasta los `setTimeout` quedan
pedidos sin ejecutarse). Así que no puedo afirmar que se vea, y no lo voy a dar
por bueno a ciegas.

Añadí un respaldo por temporizador al motor para que funcione incluso donde el
RAF no pinte. **Falta que Albert lo mire en su móvil**, que es donde de verdad
se verá.

## 2) El ÁLBUM — mejorado (1.6.11)

- «Malamente»: **causa encontrada**. MusicBrainz la titula *«MALAMENTE
  (Cap.1: Augurio)»*; mi comparación se quedaba en 0,33 y la descartaba. Ahora
  si todas las palabras de casa están dentro de las de fuera, cuenta como la
  misma (0,85). **Verificado: 0,85.**
- Recopilatorios: pasado de 54 pistas (*Alphabessential*) a 28
  (*1967-1970*). Sigue sin ser *Abbey Road*, pero voy acercándome: el rango se
  estrechó a 9-20 pistas para que los recopilatorios grandes no cuelen.
- Rosalía no puedo verificarla en local: MusicBrainz me corta por ritmo
  (muchas consultas seguidas). En producción, con margen real, debería ir.

## Lo que falta de verdad

- Que Albert mire el Dalí en su móvil (es la única prueba que vale).
- Confirmar Rosalía y The Beatles en producción.

---

# RONDA DEL 02→03/12/2026 (noche): 2.1.8

Dos cosas hechas, sin tocar nada del disco (las vistas quedan para mañana
con calma):

## 1) La cadena de respaldo de YouTube

A veces YouTube va lento o no da audio y la canción se quedaba en error.
Ahora, si falla o baja de 150 KB/s, se salta solo al siguiente eslabón:
YouTube (5 clientes) → SoundCloud → archive.org → audición 30 s de Deezer/iTunes
→ error. El usuario no se entera. Los adornos no pedidos siguen rechazándose.

## 2) El dúo de karaoke en dos móviles

Dos personas cantan la MISMA canción, cada una con SU MITAD de frases
(pares/impares), y el servidor junta las DOS notas en una sola: la misma
pantalla en los dos aparatos.

- Código de 5 letras para unirse (igual que «Amb els teus»).
- La hora de empezar la fija el SERVIDOR: los dos arrancan juntos.
- En la letra, las frases de la otra mitad se ven apagadas.
- Solo se puntúan las frases PROPIAS.

**Para probarlo:** los DOS móviles con la misma canción sonando → el anfitrión
pulsa «Dúo» (junto a «Jugar»), le da el código al otro → el otro se une →
los dos pulsan «listo» → empieza.

## Pendientes de esta noche

- **Llegará el correo provisional en español y catalán** al registrar a
  alguien: ¿llega bien a «Recibidos»? (2.1.7 + prueba de 1 destinatario)
- Mañana con calma: vistas del Disco (cubo/lava/rueda), medir el aro,
  lava con imagen generada.

---

# RONDA DEL 03/12/2026 (noche, parte 2): vistas del Disco, cassette, títulos

Pedido vista por vista (no tocar nada hasta el «esto es todo»):

| Vista | Veredicto de Albert |
|---|---|
| Caràtula fent-se fòn (Dalí) | pequeña → que llene; y **bug**: se colaban las bobinas del cassette |
| Cubo | «muy chulo pero se ve cortado» → detrás de la letra, aro fuera, todo en pantalla |
| Lava | 👌 perfecta |
| Roda del temps | 👌 perfecta |
| Cassette (pestaña) | descentrado + «que sea un cassette de verdad» |

Arreglado todo (2.1.10, preparado sin desplegar). Además, de esta noche:

- **Títulos sin adornos** de publicación (`(Official Video)`, `| Lyrics`,
  `[HD]`, `(Explicit)`…), con la regla de Albert: **no vale quitarlo todo entre
  paréntesis** —«La perla - Rosalia (ft. Aitana & others)» se queda entero—.
  Se quita un paréntesis solo si TODAS sus palabras son adornos.
- **Buscador en la Biblioteca** («con 200 canciones es inviable»): filtra por
  título/artista/álbum sobre lo que ya está cargado, sin acentos ni mayúsculas.
- **Código del dúo**: tocar el campo saltaba a la vista siguiente; ya no.
- **El cassette deja de ser pestaña** aparte: vive dentro de Disco.
- La etiqueta del cassette escribe el título y el artista **a mano** (Caveat,
  licencia libre, incrustada) y **no se desborda** con títulos largos.

Estado completo: `docs/ESTADO-20261203.md`.

---

# 03/12/2026 — investigación de motores alternativa (a petición de Albert)

Informe completo: `docs/INVESTIGACION-MOTORES-20261203.md`
Plan concreto de lo que haría falta: `docs/PLAN-MOTORES-RESPALDO-20261203.md`

Hallazgos que cambian cosas:

- **scdl NO es independiente** (su `pyproject.toml` declara `yt-dlp`); la pieza
  buena es **soundcloud-v2** (20 KB, puro Python, sin clave).
- **spotDL** tampoco (declara yt-dlp).
- **yt-dlp ya pide Node** (yt-dlp-ejs) para YouTube completo → **añadir Node al
  paquete mejora yt-dlp y hace casi gratis YouTube.js**.
- Alternativas independientes reales: **NewPipe Extractor** (JVM),
  **YouTube.js** (Node), **YoutubeExplode** (.NET), **soundcloud-v2** (Python).
- Orden propuesto: 1) Node + YouTube.js, 2) soundcloud-v2, 3) NewPipe Extractor.
  Ninguno obliga a tocar la imagen del contenedor (van en el paquete).

Pendiente de su visto bueno para empezar la Fase 1 EN LOCAL (sin desplegar).

---

# 11/12/2026 — PENDIENTE DE PREGUNTA DE ALBERT: cómo se autentica el FreeLLMAPI

**Frase de Albert:** «luego te quiero preguntar, recuerdalo y lo pones en la
cola: Es un proxy OpenAI-compatible con router (`model: auto`) y seguridad
bearer/apiKey. Veo cómo se autentica.»

**Lo que hay investigado ya** (por SFTP, sin tocar el servidor):

| Dato | Valor |
|---|---|
| Dónde vive | `/skateds/freellmapi/`, servidor `server/server.mjs` (4,9 MB, v0.4.1) |
| Quién lo arranca | `server/arrancar.mjs`, llamado por el lanzador de SkateDS |
| Escucha | `http://127.0.0.1:31415/v1` (FL_HOST 127.0.0.1, FL_PORT 31415 por defecto) |
| Endpoints | `/v1/chat/completions`, `/v1/models`, `/v1/completions`, `/v1/embeddings`, `/v1/images/generations`, `/v1/responses`, `/v1/messages`, `/v1/t/:token` (token por URL) |
| Router | `model: auto` (el de por omisión) elige proveedor libre disponible |
| Auth declarada | `bearerAuth` y `apiKeyAuth` (OpenAPI). `requireAuth()` acepta `Authorization: Bearer <token>` o la cabecera `x-dashboard-token` |
| Proveedores externos | los gestiona FreeLLMAPI (Groq, NVIDIA, FreeInference…): las claves van en SU base (`data/freeapi.db`, cifrada con ENCRYPTION_KEY) |

**Acordado:** las claves de los proveedores van SOLO en FreeLLMAPI. SoundDS se
limita a hablar con `http://127.0.0.1:31415/v1` y guardar SU clave (la de
SoundDS) en `datos/ia.json`, como la del correo. Ni una clave de proveedor en
SoundDS.

**Pendiente de Albert:**
1. Pasarme las claves que falten para meterlas en FreeLLMAPI.
2. La pregunta de cómo se autentica (la que anunció).
