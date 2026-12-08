# soundds-audio — analizador de audio (BPM y tonalidad)

Binario propio, en **Rust y sin ninguna dependencia** (solo la biblioteca
estándar), que mide el **tempo (BPM)** y la **tonalidad** de una canción. Es la
base del AutoMix: ordenar la cola para que el tempo no salte y fundir las
canciones que encajan.

## Para qué

Los reproductores que revisamos (Wavora, Tsuki…) hacen la mezcla por BPM y
tonalidad. Eso es cálculo «bestia» (espectros, envolvente de onsets,
autocorrelación, cromas, perfiles de tonalidad). En Rust vuela; hecho una vez
por canción y guardado, no se nota.

La idea es de esos proyectos; **el código está escrito desde cero** (su
licencia es GPL-3.0 y esto no deriva de ellos).

## Cómo se compila

```bash
cd motor/soundds-audio
cargo build --release        # el binario queda en target/release/soundds-audio
```

Para que SoundDS lo use desde el Mac también se copia a `utilidades/bin/`
(el puente Python lo busca en los dos sitios).

## Cómo se usa

```bash
soundds-audio --sr 22050 < audio.pcm > analisis.json
```

- **Entrada**: PCM `f32` mono *little-endian* por la entrada estándar.
- **Salida**: JSON con `bpm`, `confianza_bpm`, `tonalidad`, `modo`,
  `confianza_tono`, `segundos`, `muestras`.
- `SOUNDDS_AUDIO_DEBUG=1` escribe la curva de autocorrelación por la salida de
  error (para afinar el algoritmo).

El binario **no decodifica formatos**: quien lo llama le da PCM ya decodificado
(ffmpeg, el navegador…). Ver `motor/soundds_audio.py`, que es el puente desde
Python y sabe leer WAV.

## Qué mide y cómo

| Medida | Método |
|---|---|
| BPM | Envolvente de onsets (flujo espectral positivo) + autocorrelación, con interpolación parabólica y corrección de octava (si al doble de velocidad la correlación sigue siendo alta, la buena es la rápida) |
| Tonalidad | Croma (12 clases de altura) correlacionado con los perfiles de Krumhansl-Schmuckler |

## Verificado

| Prueba | Resultado |
|---|---|
| Clics de 60, 70, 90, 100, 110, 120, 128, 140, 150, 174, 185 BPM | 11 de 11 dentro del ±3 % |
| Acorde de Do mayor sostenido | tonalidad `C` mayor |
| Silencio | `bpm: null` (no inventa nada) |
| WAV real por el puente Python | 128,3 BPM sobre una pista de 128 |

## Limitación conocida

Para analizar una canción hace falta su audio **decodificado**. En el Mac se
analizan los ficheros locales (WAV); las canciones de YouTube habría que
descargarlas antes, y eso no se hace a la ligera. El servidor de producción es
Linux: el binario compilado aquí es de macOS, habría que compilarlo para Linux
(`rustup target add x86_64-unknown-linux-gnu`) con su herramienta de enlazado.