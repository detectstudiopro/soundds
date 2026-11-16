# SoundDS — Próximos pasos para el despliegue (Etapa 2)

**Fecha:** 16/11/2026
**Estado:** paquete probado y verificado; falta solo lo que requiere el panel
**Versión:** 0.22.0 (commit 3890cb1)

---

## Resumen ejecutivo

Todo lo que se podía preparar y **verificar de verdad**, está hecho: el paquete
de 21 MB está construido y **arranca solo** desde una carpeta vacía; el
arranque de producción está **simulado entero** (extracción, no duplicar
SkateDS, recuperación en 7 s, no volver a extraer).

Lo que queda **no lo puedo hacer con SFTP**, porque SFTP solo deja ficheros:
no ejecuta ni descomprime. Son tres cosas, y las tres las haces tú en el panel.

---

## Estado real de cada pieza (comprobado, no supuesto)

| Pieza | Estado |
|---|---|
| Paquete `soundds-paquete.tar.gz` (21 MB, 1.103 ficheros) | ✅ construido y **arrancado** desde carpeta vacía → `0.22.0`, `datos/` creado solo |
| `soundds-lanzar.sh` (arranca y extrae) | ✅ probado en simulación completa de producción |
| No duplicar SkateDS si ya responde en 8206 | ✅ probado (en este Mac hay un SkateDS real en el 8206 y no se duplicó) |
| Recuperación de SoundDS tras `kill -9` | ✅ **7 s**, SkateDS 200 en todo momento |
| DNS `soundds.duckdns.org` → `88.151.197.44` | ✅ **ya resuelve** (este paso ya estaba hecho) |
| Puerto SFTP 2022 | ✅ abierto |
| `https://skateds.duckdns.org` | ✅ HTTP 200 (proxy compartido vivo) |
| **Host de Proxy Manager para SoundDS** | ❌ **no existe**: `https://soundds.duckdns.org` da error TLS y en HTTP llano 404 |
| **Startup Command del contenedor** | ❌ sin cambiar (sigue siendo el de SkateDS) |
| SoundDS en producción | ❌ no arrancado (ni un fichero subido todavía) |

---

## Lo que queda, por quién

### 1. Yo — subir el paquete por SFTP (necesito acceso)

```
bash despliegue/subir-por-sftp.sh --dry-run     # ver exactamente qué haría
SOUNDDS_SFTP_CLAVE='...' bash despliegue/subir-por-sftp.sh
```

Sube dos ficheros, verifica tamaños y deja una copia anterior en
`backups_soundds/`. **No toca SkateDS.**

> La contraseña de OuiPanel no me la has pasado. Si prefieres no dármela, la
> alternativa es que autorices una clave pública tuya en el servidor (un
> comando que ejecutas tú en tu terminal) y a partir de ahí conecto sin
> contraseña nunca más. Cualquiera de las dos vale.

### 2. Tú — configurar el arranque (2 minutos)

Panel → contenedor `a721612f` → **Startup**:

- Variables:
  - `SOUNDDS_HOST=0.0.0.0`
  - `SOUNDDS_ADMIN_CLAVE=` → **la clave de administrador de SoundDS, la
    escribes tú**. El servidor la usa en el primer arranque y **nunca la
    imprime ni la registra**: nadie más que tú la conoce.
  - `SOUNDDS_ADMIN_USUARIO=` → `admin` (u otro nombre)
  - `SOUNDDS_PUERTO=` (vacío → 8210)
- **Startup Command**, cambiar de:
  `/usr/local/bin/python /home/container/app.py`
  a:
  `bash /home/container/soundds-lanzar.sh`
- **Reiniciar** el contenedor.
- Si dejaste `SOUNDDS_ADMIN_CLAVE` vacía, **guarda la clave aleatoria** que
  saldrá una sola vez en la consola.

### 3. Tú — crear el host en Proxy Manager (5 minutos)

Nueva conexión:

| Campo | Valor |
|---|---|
| Domain Names | `soundds.duckdns.org` |
| Scheme | `http` |
| Forward Hostname / IP | `127.0.0.1` |
| Forward Port | `8210` (o el que acabe usando SoundDS) |
| SSL Certificate | Request a new SSL Certificate (Let's Encrypt) |
| Force SSL | activado |
| WebSockets Support | activado |

**No tocar** `skateds.duckdns.org` ni su configuración.

### 4. Los dos — verificar

- `curl -s https://soundds.duckdns.org/api/salud` → `{"ok":true,"version":"0.22.0","bd":"ok"}`
- `https://skateds.duckdns.org` sigue a HTTP 200.
- Entrar con el administrador, crear tu usuario propio, entrar con el tuyo y
  borrar el administrador temporal.
- **No se da por terminado** hasta que entras en producción con tu usuario.

---

## Por qué el orden importa

El Proxy Manager apunta al puerto **8210**. Si se crea el host **antes** de que
SoundDS escuche ahí, Let's Encrypt puede fallar al validar. Orden seguro:

1. subir paquete → 2. cambiar arranque y reiniciar (SoundDS escucha) →
3. comprobar `http://127.0.0.1:8210/api/salud` dentro del contenedor →
4. crear el host y el certificado.

---

## Si algo se tuerce

| Síntoma | Qué hacer |
|---|---|
| SkateDS no responde | Dejar el Startup Command como estaba y reiniciar. Nada de SoundDS vive dentro de SkateDS |
| SoundDS no arranca | Revisar `/home/container/logs/soundds.log`; comprobar que el puerto no esté ocupado |
| Puerto ocupado | `SOUNDDS_PUERTO=8215` (o ejecutar `elegir-puerto.sh`) y cambiar el Forward Port del proxy |
| HTTPS con error de certificado | Esperar a Let's Encrypt; si persiste, revisar que el DNS resuelva a `88.151.197.44` |
| Perdí la clave de admin | PRODUCTION-DEPLOYMENT-GUIDE.md § «Clave de administrador perdida» |

---

## Después del despliegue

Con SoundDS en producción, el trabajo continúa en local (Etapa 3): rediseño
visual completo y las funciones pendientes (color dinámico, muestra de 10 s,
velocidad/tono, fichas de artista/álbum, cola multidispositivo, listas
inteligentes, radio, Last.fm, MusicBrainz, importar de Spotify/YT Music/Apple
Music, audio con pantalla bloqueada y AirPlay).