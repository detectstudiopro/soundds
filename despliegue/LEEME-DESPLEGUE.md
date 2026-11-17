# SoundDS — despliegue en OuiHeberg (instancia `a721612f`, compartida con SkateDS)

**Estado (17/11/2026): ✅ SOUNDDS 0.22.6 DESPLEGADO Y VERIFICADO EN PRODUCCIÓN.**

Comprobado tras el despliegue: `/api/salud` → `0.22.6`, búsqueda solo con
canciones completas, `/api/usuarios` y `/api/importar-a-lista` operativos, y
SkateDS en HTTP 200. El comando de arranque extrae el paquete en **cada**
reinicio, así que las siguientes versiones se aplican al reiniciar.

- `https://soundds.duckdns.org` → HTTP 200, `{"ok":true,"version":"0.22.0","bd":"ok"}`
- Administrador creado y comprobado: entra con rol `admin` y permisos reales.
- `https://skateds.duckdns.org` → HTTP 200, intacto.

## ⚠️ La trampa del SFTP de OuiHeberg (leer antes de subir nada)

**Lo que se sube por SFTP a `/home/container/X` acaba en
`/home/container/home/container/X` dentro del contenedor.**

El SFTP y el gestor de archivos del panel comparten esa visión; el proceso que
corre dentro del contenedor ve la ruta real. Por eso el paquete hay que
buscarlo en las dos rutas, que es lo que hace el comando de arranque (§6.2).
Consecuencias prácticas:

- SkateDS **no** vive en `/home/container/`: vive en `/home/container/skateds/`.
  Sus ficheros (`app.py` de la raíz es solo un lanzador) nunca estuvieron en
  peligro por las subidas a la raíz.
- Si algo "no aparece" tras subirlo, casi siempre es esto.

## 1. Cómo se desplegó al final

Comando de arranque del contenedor (panel → Configuración → Modificar el
comando de inicio). SkateDS se arranca **en primer plano, igual que siempre**, y
SoundDS en segundo plano con su propio supervisor:

```bash
mkdir -p /home/container/logs /home/container/soundds
if [ ! -f /home/container/soundds/servidor.py ]; then
  for p in /home/container/home/container/soundds-paquete.tar.gz \
           /home/container/soundds-paquete.tar.gz; do
    if [ -f "$p" ]; then tar -xzf "$p" -C /home/container/soundds; break; fi
  done
fi
SOUNDDS_HOST=0.0.0.0 SOUNDDS_ADMIN_CLAVE=<la temporal> SOUNDDS_ADMIN_USUARIO=admin \
  bash -c 'while :; do /usr/local/bin/python /home/container/soundds/servidor.py 8210 \
           >>/home/container/logs/soundds.log 2>&1; sleep 3; done' &
/usr/local/bin/python /home/container/app.py
```

Por qué así y no con `soundds-lanzar.sh`: el lanzador propio hacía la
extracción en un temporal y luego un `mv`, que fue lo que falló y dejó ficheros
suertos. Con `tar` directo al destino y SkateDS en primer plano, un fallo de
SoundDS no puede tumbar SkateDS.

## 2. Rollback (volver a como estaba hoy)

1. Panel → Configuración → Modificar el comando de inicio.
2. Pegar el comando original (guardado en
   `despliegue/rollback/comando-arranque-original.txt`).
3. Reiniciar el contenedor.
4. SkateDS arranca exactamente como antes. SoundDS deja de escuchar.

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
| **Arranque con auto-extracción** | `despliegue/lanzar.sh` | con SFTP no se puede descomprimir: el contenedor abre el paquete él solo |
| **Subida por SFTP** | `despliegue/subir-por-sftp.sh` | sube 2 ficheros con verificación de tamaño y sin guardar contraseñas |
| Comprobaciones | `despliegue/comprobar.sh`, `STATUS-CHECK.sh` | ver procesos, puertos y salud |
| Paquete listo para subir | `soundds-paquete.tar.gz` (21 MB) | generado y **probado arrancando** desde una carpeta vacía |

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

**Lo que se tiene del contenedor: solo SFTP (puerto 2022).** SFTP deja
ficheros: no ejecuta ni descomprime. Por eso el despliegue se ha diseñado para
necesitar lo mínimo posible del servidor: **subir dos ficheros** y que sea el
propio contenedor quien abra el paquete al arrancar.

### 6.1 Subida (la hago yo, por SFTP)

```
soundds-paquete.tar.gz   →  /home/container/soundds-paquete.tar.gz   (21 MB)
soundds-lanzar.sh        →  /home/container/soundds-lanzar.sh
```

Con `bash despliegue/subir-por-sftp.sh` (tiene `--dry-run`; la contraseña, si
hace falta, se pasa por variable de entorno y no se guarda en ningún sitio).
Antes de sobrescribir deja **una** copia anterior en `backups_soundds/`.
**SkateDS no se lee, no se mueve y no se para.**

### 6.2 Arranque (lo autorizas tú, en el panel)

1. Panel → contenedor `a721612f` → **Startup**.
2. Variables: `SOUNDDS_HOST=0.0.0.0` y `SOUNDDS_PUERTO=` (vacío → 8210).
3. **Startup Command**, de:
   `/usr/local/bin/python /home/container/app.py`
   a:
   `bash /home/container/soundds-lanzar.sh`
4. **Reiniciar el contenedor.** Al arrancar, `soundds-lanzar.sh` descomprime el
   paquete en `/home/container/soundds/` (solo la primera vez) y ejecuta
   `despliegue/inicio.sh`, que arranca SkateDS **igual que ahora** y SoundDS
   además.
5. En la consola saldrá la clave de administrador **una sola vez**: guardarla
   (ver PRODUCTION-DEPLOYMENT-GUIDE.md § «Clave de administrador en producción»).

### 6.3 Después

6. `bash despliegue/comprobar.sh` (o `STATUS-CHECK.sh`) → procesos y salud.
7. Configurar **Proxy Manager** + Let's Encrypt para `soundds.duckdns.org`.
8. Pruebas de producción (login, biblioteca, listas, búsqueda, cola…).
9. Comprobar SkateDS.

> **Nota sobre el arranque:** como Pterodactyl solo ejecuta un comando de
> arranque, es el lanzador quien levanta los dos servicios. Si en el puerto
> 8206 ya responde SkateDS, **no lo arranca por duplicado**: se limita a
> supervisarlo. Ese comportamiento está probado (tabla de §9).

## 7. Recuperación y rollback

- **De SoundDS:** parar su proceso y borrar `/home/container/soundds`
  (sus datos se respaldan aparte). Devolver el arranque a
  `/usr/local/bin/python /home/container/app.py`. **SkateDS no se toca en
  ningún momento.**
- **De SkateDS:** sus copias y su arranque original quedan intactos; no hay
  nada de SoundDS dentro de su proceso.
- **Rápido y sin tocar SkateDS:** dejar el Startup Command como estaba y
  borrar `/home/container/soundds-paquete.tar.gz` y `soundds-lanzar.sh`.
  SkateDS arranca solo con su comando de siempre.
- Copia de seguridad local del estado actual: `~/backups_soundds/datos_unica_20261116`.
- `ROLLBACK-SCRIPT.sh` y `despliegue/rollback.sh` cubren el caso con acceso de
  shell; con SFTP solo, el rollback lo haces tú desde el panel (está descrito
  paso a paso en USER-ACTIONS.md § 4).

## 8. Clasificación para la beta

**A. Imprescindible (ya está):** autenticación y roles, aislamiento por
usuario, persistencia en SQLite, arranque propio, puerto propio, escucha en
`0.0.0.0`, cierre ordenado, salud, cero dependencias, supervisor.

**B. Después de la beta:** rediseño visual completo, color dinámico, muestras
de 10 s, velocidad/tono, fichas de artista/álbum, cola multidispositivo, listas
inteligentes, radio, Last.fm (credenciales), MusicBrainz, importar de
Spotify/YouTube Music/Apple Music (credenciales), audio con pantalla bloqueada
y AirPlay.


## 9. Comprobaciones hechas (16/11/2026, antes de la Etapa 2)

### 9.1 En local, de verdad (ejecutadas, no supuestas)

| Comprobación | Resultado |
|---|---|
| SkateDS real (puerto 8206) ya levantado por otra instancia | El lanzador **lo detecta y no arranca otro**: se supervisa el que hay |
| Matar SoundDS con `kill -9` | Se levanta solo en < 10 s y **SkateDS sigue respondiendo 200** |
| Medido en la simulación completa | recuperación en **7 s**, PID nuevo, SkateDS 200 en todo momento |
| Puerto ocupado | SoundDS **no arranca a medias**: avisa y deja SkateDS intacto |
| `elegir-puerto.sh` | Escoge el primero libre de 8210/8215/8220/8225/8901 y lo guarda en `puerto.txt` |
| Cierre con SIGTERM al lanzador | Para los dos servicios de forma ordenada |
| Backup de `datos/` | 10 ficheros, base legible con todas las tablas |
| `/api/salud` | Público y sin secretos: `{"ok":true,"version":"0.22.0","bd":"ok"}` |
| **Paquete de subida** (21 MB, 1.103 ficheros, sin `.git` ni `datos/`) | Extraído en una carpeta vacía **arranca solo** y responde `0.22.0` |
| **Simulación del arranque de producción** (paquete + `soundds-lanzar.sh`, con un SkateDS vivo en el 8206) | Extrae 1.112 ficheros, **no duplica SkateDS**, SoundDS sano en el 8210 y `datos/` nuevo |
| Rearrancar el lanzador sobre lo ya instalado | **No vuelve a descomprimir** (no pisa la instalación ni los datos) |
| Clave de administrador en un arranque limpio | Se genera aleatoria y se muestra **una sola vez**: documentado el procedimiento |

### 9.2 En el servidor, de verdad (comprobado por red, sin tocar nada)

| Comprobación | Resultado |
|---|---|
| Puerto SFTP 2022 de `gm08-dc04.ouiheberg.com` | **abierto** |
| `soundds.duckdns.org` en DNS | **ya resuelve a `88.151.197.44`** (el paso de DNS ya está hecho) |
| `https://skateds.duckdns.org` | **HTTP 200** → el proxy compartido está vivo |
| `https://soundds.duckdns.org` | **error TLS `unrecognized name`** y en HTTP llano **404** → **falta crear el host en Proxy Manager** (acción tuya, §5) |
| Autenticación por clave en el servidor | Mis claves no están autorizadas (`Permission denied (password,publickey)`) |

> **Consecuencia práctica:** con lo que hay ahora mismo, subir el paquete por
> SFTP **no basta** para que SoundDS se vea desde internet. Hacen falta dos
> cosas que solo se pueden hacer desde el panel: cambiar el Startup Command y
> crear el host en Proxy Manager. Ambas están descritas paso a paso y **las
> dos requieren tu autorización**; ninguna toca SkateDS si se siguen tal cual.

**Pendiente de comprobar en el servidor (Etapa 2):** que 8210 esté libre
(`ss -ltn | grep 8210`) — si no, `bash despliegue/elegir-puerto.sh`.
