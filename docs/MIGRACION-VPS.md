# Migrar SoundDS, SkateDS y LibraryDS a una sola VPS

Runbook para pasar las tres aplicaciones del contenedor actual (OuiHeberg,
que las arranca todas juntas y las para juntas) a **una VPS con servicios
independientes**.

Ventaja práctica: un despliegue de SoundDS ya no tira SkateDS, y los
despliegues pasan a ser `git pull` + reinicio del servicio (sin subir 37 MB
por SFTP y sin reiniciar el contenedor a mano).

> **Estado:** documento de preparación. No ejecuta nada. Cada bloque de
> comandos está pensado para copiar y pegar en la VPS por SSH.

---

## 0. Antes de empezar: datos que hay que tener

| Dato | SoundDS | SkateDS | LibraryDS |
|---|---|---|---|
| Dominio | soundds.duckdns.org | skateds.duckdns.org | libraryds.duckdns.org |
| Puerto actual | 8210 | 8206 | ____ rellenar |
| Comando de arranque | `python3 servidor.py 8210` | ____ rellenar | ____ rellenar |
| Carpeta de datos | `datos/` (BD + música) | ____ | ____ |
| Tamaño de datos | ~1 MB (680 KB BD, 650 KB música) | ____ | ____ |
| Dependencias raras | ninguna (Python estándar + yt-dlp incluido) | ____ | ____ |

**SoundDS no necesita `pip install` de nada**: usa solo la biblioteca
estándar de Python 3 y lleva yt-dlp dentro de `motor/yt_dlp`.

También hacen falta:

1. IP de la VPS y acceso SSH (usuario + clave pública).
2. Sistema operativo (se asume Ubuntu 22.04/24.04 o Debian 12).
3. Token de DuckDNS para cambiar los dominios a la IP nueva.
4. Si LibraryDS usa modelos locales grandes, decidir RAM antes de elegir
   máquina (4 GB van justas con las tres; 8 GB van holgadas).

---

## 1. Preparar la VPS (una sola vez)

### 1.1 Usuario y cortafuegos

```bash
# Como root la primera vez:
adduser albert && usermod -aG sudo albert
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH      # 22
ufw allow 80/tcp       # HTTP, para que Let's Encrypt valide
ufw allow 443/tcp      # HTTPS
ufw enable
apt update && apt upgrade -y
```

### 1.2 Nginx y certificados

```bash
apt install -y nginx python3-certbot-nginx
systemctl enable --now nginx
```

---

## 2. Subir SoundDS

### 2.1 Copiar el código

Desde el Mac (o desde donde esté el repositorio):

```bash
# En la VPS:
sudo mkdir -p /srv/apps && sudo chown albert:albert /srv/apps
cd /srv/apps
git clone https://github.com/detectstudiopro/soundds.git
cd soundds
# Paquete de datos: copiar datos/ tal cual (contiene la BD y la música).
# Ver apartado 4 para la COPIA CONSISTENTE de la base de datos.
```

### 2.2 Servicio systemd

```ini
# /etc/systemd/system/soundds.service
[Unit]
Description=SoundDS (musica de la familia)
After=network.target

[Service]
Type=simple
User=albert
WorkingDirectory=/srv/apps/soundds
Environment=SOUNDDS_HOST=0.0.0.0
ExecStart=/usr/bin/python3 servidor.py 8210
Restart=always
RestartSec=3
# La biblioteca de música y los análisis son de disco: sin límite de CPU
Nice=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now soundds
sudo systemctl status soundds
curl -s http://127.0.0.1:8210/version.txt     # debe decir la versión
```

### 2.3 Nginx + HTTPS

```nginx
# /etc/nginx/sites-available/soundds
server {
    listen 80;
    server_name soundds.duckdns.org;
    location / {
        proxy_pass         http://127.0.0.1:8210;
        proxy_http_version 1.1;
        proxy_set_header   Host              $host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        # El audio en directo no debe quedarse en memoria de Nginx:
        proxy_buffering off;
        proxy_read_timeout 300s;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/soundds /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
# DuckDNS apuntando a la IP nueva (en el Mac o en un cron de la VPS):
curl -s "https://www.duckdns.org/update?domains=soundds&token=TOKEN&ip=IP_VPS"
# Cuando el dominio ya responda a la VPS:
sudo certbot --nginx -d soundds.duckdns.org
```

**Prueba antes de dar el salto:** abre `http://IP_VPS/version.txt` y
comprueba que responde. Si algo va mal, el DNS no se ha tocado todavía.

---

## 3. Añadir SkateDS y LibraryDS

Mismo patrón, cada uno con su servicio y su vhost:

| App | systemd | vhost | Puerto |
|---|---|---|---|
| SkateDS | `/etc/systemd/system/skateds.service` | `/etc/nginx/sites-available/skateds` | el que use hoy |
| LibraryDS | `/etc/systemd/system/libraryds.service` | `/etc/nginx/sites-available/libraryds` | el que use hoy |

> Rellenar con el comando de arranque real de cada una (apartado 0). Si una
> de ellas necesita `pip install`, crear antes su entorno virtual:
> `python3 -m venv /srv/apps/NOMBRE/.venv && .venv/bin/pip install -r requirements.txt`

Se migran **de una en una**: primero SoundDS (es la que más se toca), se
prueba una semana, luego las otras dos.

---

## 4. Copiar los datos sin romper nada (la BD)

**Nunca se copia un SQLite en caliente con `cp`.** Con la app parada o con
la copia consistente del propio SQLite:

```bash
# Desde el servidor viejo (o desde el Mac si la BD está aquí),
# con SoundDS PARADO para la copia:
sqlite3 /ruta/datos/soundds.db ".backup '/ruta/datos/soundds-backup.db'"

# Y se copia el fichero de la copia (no el original):
rsync -av /ruta/datos/ usuario@IP_VPS:/srv/apps/soundds/datos/
```

Qué hay que llevar de SoundDS (todo en `datos/`):

| Fichero | Para qué |
|---|---|
| `soundds.db` | base de datos: canciones, listas, usuarios |
| `musica/` | la música subida de la familia |
| `letras/` | las letras sincronizadas del karaoke |
| `config.json` | ajustes del panel de administración |
| `usuarios.json` | usuarios y contraseñas |

> El resto de ficheros de `datos/` (logs, copias viejas) no hace falta
> llevarlos: ocupan y no se usan.

### 4.1 Copias de seguridad automáticas

```bash
# /etc/cron.daily/soundds-backup
#!/bin/bash
set -u
DIA=$(date +%F)
cp /srv/apps/soundds/datos/soundds.db "$DIA.db" 2>/dev/null || true
sqlite3 /srv/apps/soundds/datos/soundds.db ".backup /var/backups/soundds-$DIA.db"
# Se guardan solo las 7 últimas: una sola copia, no acumular.
ls -1t /var/backups/soundds-*.db | tail -n +8 | xargs -r rm -f
```

Opcional: copia diaria al Mac con `rsync` (el disco del Mac está justo:
revisar `~/albertai-manteniment/estado_disco.txt` antes de bajarlas).

---

## 5. Comprobaciones después de migrar

- [ ] `systemctl status soundds` sin errores
- [ ] `https://soundds.duckdns.org/version.txt` da la versión esperada
- [ ] Se entra con usuario y contraseña
- [ ] Suena una canción y otra (karaoke y juegos)
- [ ] Una lista suena entera
- [ ] Los certificados se renuevan solos: `sudo certbot renew --dry-run`
- [ ] Copia de seguridad: `sudo /etc/cron.daily/soundds-backup` y comprobar el fichero
- [ ] SkateDS sigue donde estaba, sin tocar

## 6. Vuelta atrás (si algo se tuerce)

1. En DuckDNS, devolver el dominio a la IP antigua: tarda segundos.
2. SoundDS antiguo arranca con el contenedor de siempre.
3. No se borra nada de la VPS hasta tener una semana de buen funcionamiento.

## 7. Despliegues a partir de entonces

```bash
# En la VPS:
cd /srv/apps/soundds && git pull
sudo systemctl restart soundds
```

Se acabó subir el paquete por SFTP y reiniciar el contenedor a mano. El
camino de SFTP se deja escrito aquí como plan B:

```bash
# Plan B (desde el Mac), solo si git no llega:
cd soundds && bash despliegue/subir-por-sftp.sh --dry-run
```

## 8. Orden recomendado

1. VPS con LibraryDS (la monta tu proveedor) y Nginx puesto.
2. SoundDS encima, dominio cambiado, una semana de prueba.
3. SkateDS encima, dominio cambiado.
4. Copias automáticas funcionando.
5. Semana de margen → baja del contenedor antiguo.