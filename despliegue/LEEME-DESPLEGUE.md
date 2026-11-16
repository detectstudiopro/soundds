# SoundDS — despliegue en OuiHeberg (instancia `a721612f`, compartida con SkateDS)

**Estado: preparado localmente (Etapa 1). Nada se ha tocado en producción.**
El despliegue (Etapa 2) se ejecuta solo con autorización expresa.

---

## 1. Qué se ha preparado y por qué

| Pieza | Archivo | Para qué |
|---|---|---|
| Servidor que escucha en `0.0.0.0` | `servidor.py` (`SOUNDDS_HOST`) | que entre el proxy de OuiHeberg |
| Puerto por variable de entorno | `servidor.py` (argv) + `inicio.sh` (`SOUNDDS_PUERTO`) | no ir a código para cambiarlo |
| **yt-dlp empaquetado** | `motor/yt_dlp/` (15 MB, Unlicense) | YouTube/SoundCloud **sin necesidad de pip ni internet al arrancar** |
| Cero dependencias | `requirements.txt` | la imagen `yolks:python_3.13` ya trae todo lo demás |
| Endpoint de salud | `/api/salud` | supervisión y comprobaciones |
| Cierre ordenado | SIGTERM en `servidor.py` | Pterodactyl lo envía al parar |
| Lanzador de los dos servicios | `despliegue/inicio.sh` | SkateDS se arranca **igual que ahora** y SoundDS además |
| Comprobaciones | `despliegue/comprobar.sh` | ver procesos, puertos y salud |

## 2. Puerto recomendado: **8210**

- SkateDS conserva el **8206** (no se toca).
- 8210 está en la misma franja, es fácil de recordar y no es un puerto de uso
  habitual. **Antes de arrancar hay que confirmarlo en el servidor** con
  `ss -ltn | grep 8210` (si estuviera ocupado, `SOUNDDS_PUERTO=8215`).

## 3. Recursos (medidos en local, no estimados)

| Medición | Valor |
|---|---|
| SoundDS en reposo | **9,1 MB de RAM** |
| Dependencias | ninguna fuera de la stdlib |
| Tamaño del código | ≈1 MB (+15 MB de yt-dlp empaquetado) |
| `datos/` actual | 2,2 MB (crece con la música y las letras) |
| ffmpeg | **no hace falta**: se reproduce la dirección de audio directa (m4a) |

Con 5 GiB de RAM y 15 GiB de disco de la instancia, y el consumo histórico de
SkateDS (~239 MiB de RAM, ~727 MiB de disco), el margen es amplio. El límite
real estará en el **disco si se sube mucha música** (una biblioteca grande de
mp3 ocupa gigas): se mide y se avisa antes de llenarlo.

## 4. Cómo se convive con SkateDS

- **SkateDS se arranca exactamente igual**: `/usr/local/bin/python /home/container/app.py`.
- SoundDS es otro proceso, otro puerto, otra carpeta (`/home/container/soundds/`),
  otra base de datos (`soundds/datos/soundds.db`), otros usuarios y sesiones.
- Si SoundDS se cae, el lanzador lo levanta; **SkateDS no se entera**.
- Si SoundDS consume CPU de más, SkateDS sigue teniendo sus 4 vCPU compartidos
  y su proceso propio.

## 5. Dominio y HTTPS (se configura en la Etapa 2, con autorización)

1. Tú creas el registro `soundds` en DuckDNS apuntando a `88.151.197.44`.
2. En **Proxy Manager** (OuiPanel): conexión nueva → `soundds.duckdns.org` →
   `http://127.0.0.1:8210` (el puerto elegido), SSL con **Let's Encrypt**,
   `Force SSL` y `Websockets Support` **activado**.
3. Comprobar `https://soundds.duckdns.org/api/salud` y que
   `https://skateds.duckdns.org` sigue igual.

> SoundDS **no necesita WebSocket** para funcionar (usa HTTP y audio con
> rangos), pero se activa por si más adelante se añade tiempo real.

## 6. Procedimiento de despliegue (Etapa 2)

1. Backup de `app.py`, configuración y proxy de SkateDS.
2. Copiar `soundds/` (con `motor/yt_dlp` incluido, **sin** `datos/`) a
   `/home/container/soundds/`.
3. Poner el puerto en la variable `SOUNDDS_PUERTO` del panel.
4. Cambiar el arranque a `bash /home/container/soundds/despliegue/inicio.sh`.
5. Reiniciar el contenedor (solo cuando lo autorices).
6. `bash despliegue/comprobar.sh` → ver los dos procesos y la salud.
7. Configurar Proxy Manager + Let's Encrypt.
8. Pruebas de producción (login, biblioteca, listas, búsqueda, cola…).
9. Comprobar SkateDS.

## 7. Recuperación y rollback

- **De SoundDS:** parar su proceso y borrar `/home/container/soundds`
  (sus datos se respaldan aparte). Devolver el arranque a
  `/usr/local/bin/python /home/container/app.py`. **SkateDS no se toca en
  ningún momento.**
- **De SkateDS:** sus copias y su arranque original quedan intactos; no hay
  nada de SoundDS dentro de su proceso.
- Copia de seguridad local del estado actual: `~/backups_soundds/datos_unica_20261116`.

## 8. Clasificación para la beta

**A. Imprescindible (ya está):** autenticación y roles, aislamiento por
usuario, persistencia en SQLite, arranque propio, puerto propio, escucha en
`0.0.0.0`, cierre ordenado, salud, cero dependencias, supervisor.

**B. Después de la beta:** rediseño visual completo, color dinámico, muestras
de 10 s, velocidad/tono, fichas de artista/álbum, cola multidispositivo, listas
inteligentes, radio, Last.fm (credenciales), MusicBrainz, importar de
Spotify/YouTube Music/Apple Music (credenciales), audio con pantalla bloqueada
y AirPlay.


## 9. Comprobaciones hechas en local (16/11/2026, antes de la Etapa 2)

| Comprobación | Resultado |
|---|---|
| SkateDS real (puerto 8206) ya levantado por otra instancia | El lanzador **lo detecta y no arranca otro**: se supervisa el que hay |
| Matar SoundDS con `kill -9` | Se levanta solo en < 10 s y **SkateDS sigue respondiendo 200** |
| Puerto ocupado | SoundDS **no arranca a medias**: avisa y deja SkateDS intacto |
| `elegir-puerto.sh` | Escoge el primero libre de 8210/8215/8220/8225/8901 y lo guarda en `puerto.txt` |
| Cierre con SIGTERM al lanzador | Para los dos servicios de forma ordenada |
| Backup de `datos/` | 10 ficheros, base legible con todas las tablas |
| `/api/salud` | Público y sin secretos: `{"ok":true,"version":"0.21.0","bd":"ok"}` |

**Pendiente de comprobar en el servidor (Etapa 2):** que 8210 esté libre
(`ss -ltn | grep 8210`) — si no, `bash despliegue/elegir-puerto.sh`.
