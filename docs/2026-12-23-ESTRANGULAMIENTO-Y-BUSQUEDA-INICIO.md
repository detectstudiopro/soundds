# Estrangulamiento de YouTube, la Pi de casa y buscar desde el Inicio

23/12/2026. Albert trasladó las dos quejas de quienes usan Spotify a
diario: (1) el tiempo desde que se pulsa play hasta que suena la canción
es demasiado largo; (2) al entrar, «¿Qué te apetece escuchar?» no dejaba
escribir allí: saltaba a la pestaña Buscar y en el móvil el foco quedaba
abajo, tras scroll. Su hipótesis sobre (1) era correcta: el tiempo se
perdía probando antes de ir a la Pi.

Este documento existe para que quien se encuentre esta situación sepa por
dónde tirar sin redescubrirlo todo.

## El recorrido completo

```
Cerca → prem play → la VPS prova YouTube → estrangulament
      → la Pi resol des de casa (IP residencial) → l'àudio torna
      a la VPS → al mòbil
```

Spotify no tiene este problema porque tiene los ficheros y las licencias:
sirve su propio archivo. SoundDS pide permiso a YouTube en cada
resolución, y YouTube estrangula las IP de centro de datos.

## Diagnóstico medido (23/12/2026)

La secuencia vieja (`motor/fuentes.py`): clientes de YouTube uno tras otro
—`android_vr → tv → mweb → android → web → normal`— y solo cuando todo el
bucle fallaba se caía a la cadena de respaldo, donde la Pi va primera.
Solo había un corte anticipado: 2 rechazos 403 en la prueba de velocidad.
Si el cliente respondía «format is not available» (síntoma típico de IP
estrangulada), no cortaba: seguía probando los demás, incluidos los
lentos `tv`/`mweb` (~12 s por el reto JS).

Medido en frío con IP estrangulada: **12,9 s, 25,9 s y 29,2 s** hasta
tener dirección vía respaldo. `android_vr` solo: 5,6 s estrangulado
(~1,3 s sano en producción). Cada cliente que daba dirección pagaba
además la prueba de velocidad de 96 KB (1,5–7,4 s extra medidos).

La memoria de estrangulamiento exigía **3 fallos completos en 10 min**
para marcar la IP y duraba **5 min**: las primeras canciones pagaban el
bucle entero cada una y, pasados los 5 min, se volvía a probar YouTube y
se repagaba. La caché de resoluciones duraba 20 min; en caliente era
0,000 s, pero en frío o pasado el TTL se repagaba todo.

El cuadro del Inicio no era un campo: era un `div` con un `span`
(`js/inicio-v3.js`). Al tocarlo navegaba a la pestaña Buscar y hacía
focus en el campo real a los 250 ms, abajo en el móvil.

## Por qué no sirven las salidas obvias

- **Una segunda VPS**: es IP de centro de datos, igual que la primera.
  YouTube la estrangulará igual; solo se gana el tiempo hasta que la
  marque. No es 0 € tampoco.
- **VPN gratuita**: IP de centro de datos, lenta y con límites. YouTube
  la estrangula igual o peor. La VPN/proxy con salida residencial sí
  funcionaría, pero es de pago (por GB) y con muchos usuarios sube.
- **Resolver en el dispositivo del usuario**: el móvil de cada uno es IP
  residencial (casa o datos), como si abriera la app de YouTube. Pero en
  web el navegador no puede hacer lo que hace yt-dlp; haría falta app o
  extensión instalada. En iPhone web es imposible, y la app nativa cuesta
  dinero (Apple Developer + entitlement CarPlay), contra la norma de la
  casa: todo a 0 €.
- **Otra casa con una Pi**: sí serviría (residencial, 0 € si alguien la
  pone). Es la vía de crecimiento si un día la Pi de Albert no basta.
- **Cookies/cuenta de YouTube en la VPS**: frágil y arriesgado para la
  cuenta. Descartado.

La Pi funciona porque es residencial: «Ei, que sóc de casa», YouTube abre
la puerta, se coge la canción, se envía al usuario y la Pi vuelve a estar
tranquila. La carga es ese momento, no todo el rato.

## Carga de la Pi, en concreto

- **Servir el audio**: casi nada. 30 usuarios a la vez ≈ 4 Mbps de subida
  de casa (a ~128 kbps por canción). La Pi lo aguanta.
- **Resolver**: ese es el pico. Cada resolución es un proceso que tarda
  segundos y come CPU. 50 picando a la vez: cola, Home Assistant lento
  esos segundos (una luz tarda en encenderse), la app de casa lenta.
  La domótica nunca debe estar en riesgo.
- Por eso la solución lleva cola con límite hacia la Pi, caché delante
  (la mayoría no llega a la Pi) y la VPS probando primero cuando no está
  estrangulada.

## Solución aplicada (4.7.6, local; producción tras ver capturas)

1. **Corte al primer señal claro** (`motor/fuentes.py`): 403 al medir
   velocidad, «format is not available»/403 del cliente bueno (el
   primero: `android_vr` o el último que funcionó) o velocidad del
   cliente bueno por debajo del mínimo cortan el bucle y van directos a
   la Pi/respaldo. El error de yt-dlp ya no se traga: viaja en
   `{"_error": ...}` para poder clasificarlo. Un vídeo privado/borrado
   NO marca estrangulamiento.
2. **Memoria de 30 minutos**: una señal clara marca la VPS estrangulada
   30 min al instante. Dentro de la ventana: caché primero y, si no,
   directo a la Pi. Pasados los 30 min, una canción vuelve a probar la
   VPS (~5 s si sigue estrangulada, 1–2 s si ya no) y renueva la ventana
   si hace falta. Un éxito local limpia la marca.
3. **Caché larga mientras la dirección viva**: hasta 4 h si la dirección
   lleva caducidad conocida (googlevideo, también dentro del
   `/audio?url=` de la casa), 1 h si no. Nunca se sirve una dirección
   caducada (`url_vencida`, con margen). Solo se guardan direcciones
   (texto), no audio: 500 entradas no pesan; al llenarse salen las 100
   más viejas, no toda la caché. Dedupe en vuelo: la misma canción
   pedida por varias personas a la vez se resuelve una sola vez.
4. **Cola hacia la Pi** (`servidor.py`): máximo 3 resoluciones
   simultáneas (`CASA_MAX_SIMULTANEAS`); quien espera más de 12 s en cola
   sigue por la cadena de respaldo (SoundCloud/archive.org) en vez de
   tumbar la Pi.
5. **Buscar desde el Inicio** (`js/inicio-v3.js`, puentes en `js/app.js`):
   input real en «¿Qué te apetece escuchar?», resultados debajo allí
   mismo, tocar para oír con la misma lógica de la pestaña Buscar
   (incluida la versión entera). Sin navegar a otra pestaña y sin scroll:
   verificado a 390×844 con foco en el campo y `scrollY = 0`.

No se tocó: MediaSession/lock/CarPlay (app.js único dueño, posición solo
en play/pause/seek), vistas del disco 4.7.5, repetir ni la espera sin
cobertura.

## Cifras antes / después

| Caso | Antes | Después |
|---|---|---|
| Primera canción, IP estrangulada | 12,9 / 25,9 / 29,2 s medidos | ~5,6 s (solo cliente bueno) + Pi |
| Siguientes dentro de la ventana | bucle entero hasta 3 fallos; memoria 5 min | directo Pi/caché, 0 s de bucle; ventana 30 min |
| Canción ya pedida | caché 20 min, luego repagar | caché hasta 4 h mientras la dirección viva; en caliente ~0 ms |
| 10 personas, misma canción a la vez | 10 resoluciones | 1 resolución (dedupe) |
| 50 picando a la Pi | sin límite | máx. 3 a la vez, cola 12 s, resto por respaldo |
| Buscar al entrar | salto a pestaña + scroll al foco | escribir y resultados en el Inicio, sin scroll |

Simulación con los retardos medidos (escala 1:100): bucle viejo 29,6 s,
nuevo 5,6 s la primera y 0,00 s la segunda dentro de la ventana.

## Tests

- `tests/test_estrangulamiento.py`: corte al primer cliente (formato no
  disponible, 403, velocidad), marca 30 min, dentro de la ventana no se
  vuelve a yt-dlp, vídeo privado no marca, éxito limpia, caché de 2 h,
  dedupe 10→1.
- `tests/test_cola_casa.py`: máximo 3 simultáneas hacia la Pi.
- `tests/test_buscar_inicio.js`: campo real, sin navegar a Buscar,
  resultados en el Inicio, puentes presentes.
- `tests/rapid.sh` entero en verde (incluye MediaSession, espera sin
  cobertura, vistas del disco y precarga).

Pendiente de Albert: ver capturas
(`~/workspace/proactivity/soundds-cerca-velocitat/`), subir a producción
y su prueba real en iPhone (primera canción con la VPS estrangulada,
buscar desde el Inicio con el teclado abierto).
