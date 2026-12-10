# Instalar SoundDS en tu propio VPS — la guía real

Lo que se ha hecho de verdad en producción (OuiHeberg, con Docker), contado
para que otra persona pueda repetirlo. **No es teoría**: son los pasos que se
han dado para que `soundds.duckdns.org` funcione.

**Tiempo real**: entre 30 y 45 minutos si no hay lío con el dominio.
**Coste**: un VPS pequeño (1 GB de RAM basta) + un dominio. Nada más.

---

## 0 · Antes de empezar

| Qué | Para qué | Coste |
|---|---|---|
| Un VPS con Docker | Donde corre SoundDS | ~3-5 €/mes el más pequeño |
| Un dominio (o uno gratis de DuckDNS) | Para entrar con `https` | 0 € con DuckDNS |
| 45 minutos | — | — |

Requisitos del VPS: **1 GB de RAM**, 10 GB de disco y Docker instalado. Con
menos de 1 GB de RAM, yt-dlp se queda sin memoria al resolver canciones.

---

## 1 · Preparar el servidor

```bash
# entrar al VPS
ssh root@la-ip-de-tu-vps

# docker, si no viene
curl -fsSL https://get.docker.com | sh

# una carpeta para SoundDS
mkdir -p /soundds && cd /soundds
```

---

## 2 · El dominio con `https` (DuckDNS, gratis)

SoundDS necesita `https` por dos cosas: el micrófono («¿Qué suena?») y las
emisoras que emiten sin candado. Con `http` el navegador las bloquea.

1. Entra en [duckdns.org](https://duckdns.org), crea una cuenta y un dominio
   (por ejemplo `soundds`). Te queda `soundds.duckdns.org`.
2. Apunta ese dominio a la IP de tu VPS (en DuckDNS se pone a mano, o con el
   script que te dan).
3. Consigue el candado con Caddy, que lo hace solo:

```bash
# /soundds/docker-compose.yml (fragmento de Caddy)
#   Caddy pide y renueva el certificado él solo
caddy:
  image: caddy:2
  restart: unless-stopped
  ports:
    - "80:80"
    - "443:443"
  volumes:
    - ./Caddyfile:/etc/caddy/Caddyfile
    - ./caddy-data:/data
```

```text
# /soundds/Caddyfile
soundds.duckdns.org {
    reverse_proxy soundds:8901
}
```

Con eso, `https://soundds.duckdns.org` va al contenedor de SoundDS y el
candado se renueva solo cada mes.

> **Si no quieres Caddy**, vale cualquier proxy que termine el `https`
> (nginx + certbot, Traefik). Lo importante es que el contenedor de SoundDS
> esté detrás.

---

## 3 · El contenedor de SoundDS

La imagen se construye desde el repositorio:

```bash
cd /soundds
git clone https://github.com/detectstudiopro/soundds.git app
cd app
docker build -t soundds:local .
docker run -d --name soundds --restart unless-stopped \
  -p 127.0.0.1:8901:8901 \
  -v /soundds/datos:/app/datos \
  -v /soundds/audio:/app/audio \
  soundds:local
```

Dos volúmenes, y son los importantes:

| Volumen | Qué guarda | Si se pierde |
|---|---|---|
| `datos/` | la base de datos, las cuentas y las letras | se pierde todo (`soundds.db` está aquí) |
| `audio/` | la música subida | se pierde la biblioteca |

**Copia de seguridad** (una línea, y es consistente aunque la app esté
sonando):

```bash
sqlite3 /soundds/datos/soundds.db ".backup '/soundds/datos/copia.db'"
tar czf /soundds/datos/audio-$(date +%Y%m%d).tar.gz -C /soundds/audio .
```

Y una tarea que lo haga de noche, que para eso es un servidor.

---

## 4 · Subir una versión nueva

En este proyecto **nunca** se suben ficheros sueltos al contenedor: el
lanzador los pisa al reiniciar. Se sube **el paquete entero** y se reinicia:

```bash
# 1. en tu máquina, preparar el paquete y subirlo
bash despliegue/subir-por-sftp.sh

# 2. en el VPS, aplicarlo y reiniciar
docker restart soundds
```

Comprobar que ha subido bien:

```bash
curl -s https://soundds.duckdns.org/version.txt     # tiene que decir la nueva
curl -s https://soundds.duckdns.org/api/estado      # tiene que contestar JSON
```

---

## 5 · Los tres problemas que salen siempre

| Problema | Qué pasa | Arreglo |
|---|---|---|
| **Las cuentas no están en la base de datos** | `no such table: usuarios` | Las cuentas son un fichero JSON en `datos/`, no una tabla. No las busques en la BD |
| **Las emisoras sin candado no suenan** | El navegador bloquea `http` dentro de una web `https` | El servidor las pasa por `/api/radio/audio`: no hay que hacer nada, pero se sabe por si un día suenan por el servidor y va justo de ancho de banda |
| **YouTube estrangula la IP** | Las canciones suenan 30 segundos | Es del servidor, no de la app: yt-dlp al día lo arregla. Mientras tanto suena el adelanto y no se pierde ninguna canción |

---

## 6 · Primera puesta en marcha

1. Entra en `https://soundds.duckdns.org` y crea la primera cuenta (la primera
   es la de administrador).
2. Panel de administración → **Usuarios**: crea las cuentas de casa.
3. Panel → **Correo**: manda el de bienvenida (`docs/correo-bienvenida.md`) y,
   a quien lleve tiempo sin entrar, el de
   «todo lo que hace SoundDS» (`docs/correo-todo-lo-que-hace.md`).
4. Sube música (Panel → importar, o la pantalla de Buscar pegando enlaces).
5. A instalar el icono en los móviles: Chrome → ⋮ → «Añadir a pantalla de
   inicio»; iPhone → Safari → compartir → «Añadir a pantalla de inicio».

---

## Notas honestas

- **1 GB de RAM es el mínimo real.** Con 512 MB, el contenedor se reinicia
  solo cuando yt-dlp resuelve una lista grande.
- **El disco crece con la música**, no con el programa: el programa pesa poco.
- **Las pruebas del proyecto** (`tests/`) corren en cualquier máquina con
  Python 3.10+ y no hacen falta para producción: `bash tests/correr_suite.sh`.
- **Si algo se rompe**, `docs/PROBLEMAS-Y-SOLUCIONES.md` tiene 47 incidencias
  reales con su síntoma y su arreglo. Míralo antes de reinventar.