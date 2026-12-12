# Lecciones: cómo no volver a pasar lo de «¿Qué suena?»

La noche del 30 de noviembre de 2026 montamos el reconocimiento de canciones y
tardamos horas en dar con por qué no funcionaba. No fue un bug difícil: fue
**cuatro decisiones mal tomadas por ir demasiado rápido**. Este documento existe
para que no se repitan, ni aquí ni en la próxima función que dependa de un
servicio de fuera.

---

## Lo que pasó, en corto

Montamos «¿Qué suena?» con una librería de terceros (ShazamAPI). La adaptamos,
la probamos con un tono sintético, los tests del servidor salieron verdes, y
dimos por bueno. **No funcionaba.** Albert lo probó con dos canciones conocidas
y ninguna reconocía.

Costó dos horas encontrar que había **dos** fallos, no uno.

---

## Las cuatro lecciones

### 1. Al adaptar código de otro, NO cambies lo que no entiendes

La librería original normalizaba el audio a **16 000 Hz**. Al quitarle la
dependencia de `pydub` (porque arrastra ffmpeg) reescribí también esa parte y
puse **44 100 Hz**, que me parecía «mejor calidad». Es el valor que usa el
algoritmo; cambiarlo rompe todo.

**Regla:** cuando toques código ajeno, **los números, las URLs, las cabeceras y
los parámetros se copian TAL CUAL** aunque parezcan mejorables. Si algo sobra,
se quita; si algo se puede «mejorar», se pregunta antes.

### 2. Un «no hay resultado» nunca debe esconder un error

Mi función hacía esto:

```python
try:
    datos = shazam.reconocer(wav_bytes)
except Exception:
    return None          # <- aquí se fue una hora de depuración
```

Un 404 de la URL mal puesta y un «Shazam no encuentra nada» devolvían lo mismo:
`None`. El mensaje que veía Albert era *«No la reconozco»*, que era mentira en
el primer caso.

**Regla:** los errores se registran en el log (`logging.warning`) y la API
devuelve **errores distintos** para casos distintos. Si algo falla
inesperadamente, que se note.

### 3. Prueba con datos REALES, no con datos de mentira

Mis pruebas usaban un tono sintético de 440 Hz. Con eso, «no reconoce» el
resultado correcto… y también el incorrecto. No valía para nada.

El audio real (bajado por el proxy de nuestro servidor) enseñó la verdad en un
minuto: 12 primeros segundos → nada; desde el segundo 30 → la canción.

**Regla:** si la función depende de una señal del mundo real (audio, imagen,
vídeo, texto natural), los datos de mentira **no valen** para darla por buena.
Hay que conseguir aunque sea un par de ejemplos reales.

### 4. Los primeros segundos de una canción no son la canción

Lo segundo que fallaba: cogíamos los 12 primeros segundos, y el principio de un
tema suele ser intro, silencio o respiración. Shazam no tiene nada que comparar.

**Regla:** cuando se analice un medio temporal, **no se empiece por el
principio**. Se toma un porcentaje interior (nosotros usamos el 25 %) y se
avisa de que el resultado depende de lo que se haya grabado.

---

## Cómo se depura la próxima vez (el rodeo que no hay que repetir)

Nos costó más encontrar **cómo mirar** que encontrar el fallo:

| Problema | Cómo se resolvió |
|---|---|
| No puedo distinguir «no reconoce» de «ni contesta» | imprimir la respuesta cruda (status + cuerpo) |
| No puedo decodificar un MP3 en el Mac | usar el **proxy de audio de nuestro servidor** (`/api/audio-remoto`): devuelve el audio de nuestro propio origen, y el navegador lo decodifica |
| No puedo traer un fichero del navegador al Mac | subirlo con un endpoint que ya existe (`/api/admin/subir-audio`) y bajarlo por **SFTP** |
| `node --check` dice que está bien y no lo está | `node --check` analiza como *script*; **`node --input-type=module --check`** analiza como módulo (modo estricto), que es como se carga de verdad |

Esa última descubierta es la más barata de aplicar y la que más veces nos habría
ahorrado: **se comprueban las dos formas**.

---

## La lista de comprobación para la próxima función con servicio externo

Antes de dar por buena una función que habla con un servicio de fuera:

1. **¿He leído la especificación y copiado los valores exactos?** (frecuencia de
   muestreo, formato, URL, cabeceras, parámetros). Si cambié algo, ¿por qué?
2. **¿Distinguen mis respuestas los casos?** (no encontrado / servicio caído /
   petición mal hecha / datos ilegibles).
3. **¿Lo he probado con datos reales?** Aunque sean dos o tres ejemplos.
4. **¿Está registrado lo que sale del servicio?** (log con la respuesta cruda
   cuando algo va mal).
5. **¿Los tests comprueban las dos sintaxis de JS** (script y módulo) si toco
   `js/`?
6. **¿La prueba mira también la PANTALLA, no solo el servidor?** Una función
   puede tener el servidor perfecto y el botón en un sitio donde nadie lo ve.

---

## Y una que no es de servicios externos, pero pasó el mismo día

El botón de «Invitaciones» lo puse en el **panel de administración amplio**, que
nadie abre, en vez de la **ventana modal**, que es la que se usa. Las pruebas
del servidor estaban todas en verde. Nadie probó el botón.

**Regla:** si añades una pantalla o un botón, **ábrelo en el navegador y
míralo**. Lo de «el servidor responde bien» no es tenerlo hecho.