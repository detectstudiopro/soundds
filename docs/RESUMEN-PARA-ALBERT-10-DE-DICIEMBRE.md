# Resumen de la noche — para Albert (10 de diciembre de 2026)

**Un solo paso hace falta de tu parte: reiniciar el contenedor.** Con eso se
activa todo lo de abajo, que ya está subido y comprobado.

---

## Lo que se cerró anoche

| Versión | Qué |
|---|---|
| **2.2.15** | La banda sonora de un año busca en **todas** las fuentes (YouTube, Deezer, iTunes, MusicBrainz, Archive) y solo trae canciones **de ese año**. Antes salían artistas que no habían nacido |
| **2.2.16** | **Emisoras por artista** (desde la ficha del artista) y **«El teu any en 30 segons»** (el año en una pantalla, con números grandes y botón para compartir) |
| **2.2.17** | De ytm-rs: **caja de filtrar** la lista de emisoras, **desfase de la letra** (±0,5 s, se recuerda por canción) y **repetir un trozo (A-B)** para ensayar el estribillo |
| **2.2.18** | **Radios de todo el mundo** (selector España/Mundo, 1.000 emisoras de 100 países) + guía de instalación en un VPS + el correo con todo lo que hace la app + la página pública en catalán |
| **2.2.19** | **«Salto de década»**: la música de una época que no tienes (70s a 2020s), y fuera remixes e instrumentales |
| **2.2.20** | Si MusicBrainz va estricto, se espera y se reintenta: las listas ya no se quedan vacías sin motivo |

## Cómo se ve

| Dónde | Qué verás |
|---|---|
| Experience | «Salto de década» 🕹️ y «El teu any en 30 segons» ⚡ |
| Radios | España / **Món** arriba, y la **caja de filtrar** encima de la lista |
| Ficha de un artista | Botón «Emisoras de este artista» 📻 |
| Karaoke | Los botones **− / +** al lado de «Dúo» (desfase de la letra) |
| Pantalla de escucha | **Repetir un trozo**: marcas A y B y da vueltas |
| Banda sonora de un año | Busca también fuera y solo trae canciones de ese año |

## Lo que se ha mirado de ytm-rs y NO se ha cogido

App nativa en Rust (somos web), cuenta de YouTube Music (depender de una
cuenta), 30 temas visuales (nuestro diseño es deliberado) y descargas
etiquetadas (no aportan al familiar). Nada se copió de su código (GPL-3.0):
solo las ideas.

## Estado

| | |
|---|---|
| Pruebas | **104 en verde, 0 en rojo** (55 ficheros) |
| Commits | 6 (`85fadbc` → `939884d`), git limpio |
| Producción | el paquete está subido y verificado; **se activa al reiniciar el contenedor** |
| SkateDS | no se ha tocado |

## Lo que queda para más adelante (apuntado, no urgente)

- Widget de pantalla de inicio: las apps web no pueden hacerlo. Lo más
  cercano es «El teu any en 30 segons», que ya está.
- Crossfade que empiece donde acaba la música (detectar el fundido final).
- Saltar el silencio del final de una canción.

Todo está escrito en `docs/PROBLEMAS-Y-SOLUCIONES.md` (49 incidencias con su
síntoma y su arreglo) y en `docs/COLA-MEJORAS.md`.