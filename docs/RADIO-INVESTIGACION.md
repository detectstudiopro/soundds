# Radios nacionales e internacionales — investigación y propuesta

Fecha: 8 de diciembre de 2026 (noche). **Nada de esto está construido**: es la
investigación para decidir cómo se hace. Objetivo: que se vea espectacular y
cueste 0 €.

---

## 1. La fuente de datos: comprobada, gratis y sin clave

**Radio Browser** (`https://de1.api.radio-browser.info/json/…`), la base de
datos comunitaria de emisoras. Comprobado el 08/12/2026 a las 23:00:

| Dato | Valor |
|---|---|
| Emisoras | **67.338** |
| Países | **235** |
| Idiomas | **630** |
| Etiquetas (géneros) | **12.183** |
| Rótas (deezer/comunidad/etc.) | no aplica |
| Coste | **0 €, sin clave, sin registro** |
| Licencia | datos abiertos de la comunidad |

Lo que devuelve cada emisora (verificado con emisoras españolas reales:
Cadena 100, LOS40, Cadena Dial, SER Madrid/Barcelona/Sevilla, COPE, esRadio,
Radio Marca, RNE Radio Nacional / Radio 3 / Radio 5, Catalunya Informació,
RAC1, Flaix FM, Canal Sur, Rock FM, Kiss FM):

```json
{
  "name": "Cadena 100", "url_resolved": "http://…/cadena100.mp3",
  "favicon": "https://…", "country": "Spain", "countrycode": "ES",
  "language": "spanish", "tags": "music", "codec": "MP3", "bitrate": 128,
  "votes": 45168, "clickcount": 346, "hls": 0
}
```

`url_resolved` es el stream directo (MP3/AAC): **lo puede reproducir el
navegador él solo**.

---

## 2. Coste real, por recurso

| Recurso | Coste |
|---|---|
| Servidor (buscar en el directorio) | 0 disco, 0 CPU de verdad (una petición JSON por búsqueda) |
| Mac de casa | **0** — no interviene |
| Audio | va **directo de la emisora al móvil**, no pasa por el servidor |
| Dinero | **0 €** |

---

## 3. Los dos peros honestos (ya medidos)

| Probleo | Dato | Qué hacer |
|---|---|---|
| Emisoras **solo en `http`** | 49 de las 200 primeras de España (25 %) | En una web `https` el navegador las bloquea. Opción A: enseñar solo las de `https`. Opción B: pasarlas por un proxy del servidor (consume ancho de banda del contenedor, 0 disco) |
| Emisoras **HLS** (`.m3u8`) | ~25 de 200 | Safari las oye; Chrome/Firefox necesitan `hls.js` (gratis, ~120 KB de CDN) |

---

## 4. Lo que hacen otros (y lo que podemos copiar)

Mirados el 08/12/2026 en GitHub:

| Proyecto | Qué tiene de bueno |
|---|---|
| **World Radio** (Vojislav77, PWA vanilla) | Usa **varios nodos** de Radio Browser y si uno falla pasa al siguiente — lo mismo que ya hacemos con las fuentes |
| **play-radio-web** (radiocombinator) | **100 % cliente**, cero servidor; temas por variables CSS con animaciones; la emisora y el tema van codificados en la URL, así se comparte lo que suena |
| **Radio Browser Plus** (Rust/Leptos) | **Reconexión resiliente** y, si la emisora está bloqueada por región, la **retransmite el servidor** marcándola con un punto morado en la tarjeta |

Ideas copiables y lo que ya tenemos nosotros:

| Idea | ¿Lo tenemos? |
|---|---|
| Buscador que entiende país y género escrito a mano («radios de jazz de Italia») | No, pero es solo texto |
| Varios nodos con respaldo | **Sí**, el patrón de `motor/fuentes.py` |
| Favoritas | **Sí**, ya existe Favoritos para canciones |
| Reconexión si se corta el stream | No, se añade |
| Punto morado cuando la retransmite el servidor | No, pero es un badge honesto de 1 línea |
| Emisora compartible por URL | No, se añade (query param) |

---

## 5. Lo que lo haría ESPECTACULAR (y está a nuestro alcance)

### 5.1 El «dial» de emisoras

Una emisora a pantalla casi completa: la portada grande, **desenfocada de
fondo**, y debajo **el visualizador de audio que ya tenemos**
(`js/medir-tempo.js` analiza el sonido de verdad). Se cambia de emisora
deslizando a izquierda y derecha, como la rueda de una radio de verdad.

*Coste: 0. Reutiliza lo que ya existe.*

### 5.2 «Lo que suena ahora», con su portada de verdad

Los streams de Shoutcast/Icecast mandan dentro del audio el título y el artista
que suenan («ICY metadata»). El navegador **no puede leerlo** por seguridad
entre dominios, así que haría falta un proxy pequeñín en el servidor (solo
metadatos, no audio).

Con ese «Artista — Título» nosotros **ya sabemos** buscar la portada y la
biografía (`motor/fotos_artista.py`: Deezer → Wikipedia → portada).
Es decir: la radio se vería como una canción más de la biblioteca, con su
carátula, su nombre y su historia.

*Coste: 0 €. Consumo: peticiones de metadatos ligeras.*

### 5.3 Escuchar por país

Radio Browser da país, idioma, etiquetas y hasta coordenadas. Una rejilla de
países con su bandera (emoji) y, al tocar, sus emisoras. Sin librerías de
mapas, sin coste.

### 5.4 «Sorpréndeme con una radio»

Botón que elige una emisora al azar de un país que no has oído nunca. Es la
misma filosofía que «Sorpréndeme» y encaja con el bloque **Descobrir**.

### 5.5 Marcas honestas

Igual que con las recomendaciones: si una emisora está caída, se dice; si la
retransmite el servidor, se marca. Nunca prometer una emisora que no suena.

---

## 6. Propuesta de construcción (por fases, cada una desplegable)

| Fase | Qué | Coste | Riesgo |
|---|---|---|---|
| **1** ✅ | Sección «Radios» en Experience («Descobrir»), agrupada por tipo, con logos | 0 | Hecho (2.2.2) |
| **2** ✅ | Audio por proxy para las emisoras sin candado + tolerancia a cortes del directorio | 0 | Hecho (2.2.2) |
| **3** | **Límite de escucha** y **favoritas** | 0 | Pendiente |
| **4** | El **dial** a pantalla completa con visualizador | 0 | Pendiente (CSS) |
| **5** | Proxy de metadatos ICY + portada en vivo + «Sorpréndeme con una radio» | 0 €, algo de CPU | Pendiente |

La fase 1 ya es útil y se ve bien. El dial (3) es lo que la hace espectacular
y se puede hacer **después**, sin romper nada de lo anterior.

---

## 7. Decisión que hay que tomar

1. **¿Solo https, o con proxy?** → solo https es más simple y no gasta ancho
   de banda del contenedor; con proxy suenan el 100 % de las emisoras.
2. **¿Dónde vive?** → propuesta: otra tarjeta más en el bloque **Descobrir**
   de Experience (junto a Sorpréndeme y Novedades), no en el menú «+», que ya
   está largo.
3. **¿HLS?** → con `hls.js` desde CDN (gratis) o se ocultan esas emisoras.