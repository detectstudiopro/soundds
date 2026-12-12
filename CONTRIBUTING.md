# Cómo colaborar con SoundDS

SoundDS es un proyecto de casa, así que aquí no hay procesos raros: si algo
falla, se dice; si algo falta, se pide.

## La licencia de lo que aportes

SoundDS es **MIT**. Al mandar una mejora aceptas que tu aportación entre con
esa misma licencia, sin condiciones aparte. No hace falta que firmes ningún
papel: con mandar el pull request ya queda claro.

Dicho de otra forma: lo que entra es de todos, y todos pueden usarlo.

## Si encuentras un fallo

Abre un *Issue* con estas cuatro cosas, que son las que de verdad sirven para
arreglarlo:

1. **Qué hacías** — por ejemplo: «puse una canción y abrí el karaoke».
2. **Qué pasó** — «la letra se quedó congelada en la segunda línea».
3. **Qué esperabas** — «que avanzara con la canción».
4. **Dónde** — móvil u ordenador, y si la app estaba instalada o en una
   pestaña del navegador. En el iPhone algunas cosas no se pueden (el
   micrófono, por ejemplo) y es importante saberlo.

Si puedes, una captura de pantalla: vale más que mil palabras.

## Si quieres añadir algo

Antes de escribir código, abre un *Issue* con la idea. No para burocracia,
sino para no hacer trabajo que no vale: SoundDS tiene una regla clara, **nunca
inventa datos**. Si algo no se sabe, se dice que no se sabe.

## Quién decide

Este es un proyecto de casa y **la última palabra la tiene quien lo mantiene**.
Un pull request puede quedar en espera semanas, o puede que se acepte con
cambios, o que no entre. No es un desprecio: es que cada línea que entra hay
que mantenerla durante años. Si proponéis algo y os digo que no, os lo
explicaré.

## Lo que más falta

Dicho en serio, que no es por quedar bien:

- **Traducciones a más idiomas.** Ahora hay castellano y catalán. Con que
  alguien añada gallego, euskera, francés o portugués, ya gana todo el mundo.
- **Pruebas en aparatos raros.** Android TV, coche, pantallas pequeñas,
  navegadores antiguos. Si algo falla allí, aquí no se ve.
- **Accesibilidad.** Que funcione con lector de pantalla y sin ratón.
- **Documentación.** Cómo se instala en un servidor de verdad, cómo se monta
  un karaoke, cómo se recupera una copia de seguridad.

## Si la función habla con un servicio de fuera

SoundDS depende de servicios públicos y gratuitos (Deezer, iTunes, MusicBrainz,
YouTube, Shazam). Cada vez que alguien añade uno, se siguen estas seis. Están
escritas después de una noche entera depurando un fallo que se podía haber
evitado en diez minutos:

1. **Los valores del protocolo se copian tal cuales.** Frecuencia de muestreo,
   formato, URL, cabeceras, parámetros. Si algo se «mejora», se pregunta antes.
   (Cambiar 16 000 Hz por 44 100 Hz hizo que no reconociera ni una canción.)
2. **Los errores se distinguen.** «No lo encuentro», «el servicio no contesta» y
   «me has mandado un dato ilegible» son tres cosas distintas. Si no, nadie
   puede arreglar nada.
3. **Se prueba con datos reales.** Un tono sintético no demuestra que un
   reconocedor funcione; una canción de verdad, sí.
4. **Se registra la respuesta cruda** cuando algo va mal, para poder leerla
   después.
5. **El JS se comprueba de las dos formas:** `node --check fichero.js` y
   `node --input-type=module --check < fichero.js`. La segunda es la estricta,
   y es la que carga de verdad.
6. **El botón se abre en el navegador y se mira.** Que el servidor responda bien
   no es tenerlo hecho: puede estar en una pantalla que nadie abre.

La historia completa está en `docs/LECCIONES-INTEGRACIONES.md`.

## Las reglas del código

- **Nada de dependencias nuevas** si se puede escribir a mano. SoundDS usa
  Python puro y JavaScript sin frameworks a propósito.
- **Nada de servicios de pago ni de claves.** Si una función necesita una
  clave de API, no entra.
- **Todo cambio lleva su prueba.** Las pruebas están en `tests/` y la suite
  entera tiene que seguir en verde.
- **Los dos idiomas siempre.** Si añades un texto, va en castellano y en
  catalán, con los mismos huecos (`{artista}`, `{codigo}`…).
- **Nada sale del aparato** sin que la persona lo pida.

## Cómo enviar el cambio

```bash
git checkout -b arreglo-lo-que-sea
# … el cambio y su prueba …
python3 -m pytest tests/ -q
git commit -m "explicar en una línea qué cambia"
```

Un *commit* por cosa, con un mensaje que se entienda sin abrir el diff.