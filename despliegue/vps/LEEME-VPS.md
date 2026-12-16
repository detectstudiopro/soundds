# Desplegar SoundDS en la VPS (Time4VPS, Debian 12)

Guía corta para `root@80.209.230.124`. La pieza crítica (FreeLLMAPI
compartido, puerto 31415) **ya corre en la VPS** — SoundDS NO lleva el suyo.

## 1. Código

```bash
mkdir -p /srv/apps && chown albert:albert /srv/apps
sudo -u albert git clone https://github.com/detectstudiopro/soundds.git /srv/apps/soundds
cd /srv/apps/soundds
git log --oneline -1        # debe decir 4.3.23 (o superior)
```

> SoundDS usa SOLO la biblioteca estándar de Python 3 y lleva yt-dlp
> dentro de `motor/yt_dlp`: no hay `pip install` de nada. (Sí que hace
> falta `python3-venv`/`libgl1` si el sistema está pelado, pero ya están.)

## 2. Datos (la parte que NO viene del repo)

```bash
# Con la app PARADA en el servidor viejo, copia CONSISTENTE (nunca cp):
sqlite3 /soundds/datos/soundds.db ".backup '/tmp/soundds-backup.db'"

# Copiar al VPS (desde el Mac o desde donde sea):
rsync -av /tmp/soundds-backup.db    root@80.209.230.124:/srv/apps/soundds/datos/soundds.db
rsync -av /soundds/datos/musica/    root@80.209.230.124:/srv/apps/soundds/datos/musica/
rsync -av /soundds/datos/letras/    root@80.209.230.124:/srv/apps/soundds/datos/letras/
rsync -av /soundds/datos/config.json root@80.209.230.124:/srv/apps/soundds/datos/
rsync -av /soundds/datos/usuarios.json root@80.209.230.124:/srv/apps/soundds/datos/

# Dueño y permisos (el servicio corre como albert):
chown -R albert:albert /srv/apps/soundds/datos
```

~1 MB en total. Nada de vídeo, nada de descargas — el audio de YouTube se
resuelve al vuelo y se sirve como proxy, no se guarda.

## 3. Servicio y Nginx

Los ficheros están en el repo, `despliegue/vps/`:

```bash
cp /srv/apps/soundds/despliegue/vps/soundds.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now soundds
curl -s http://127.0.0.1:8210/version.txt     # debe decir 4.3.23

cp /srv/apps/soundds/despliegue/vps/nginx-soundds.conf /etc/nginx/sites-available/soundds
ln -sf /etc/nginx/sites-available/soundds /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx
```

## 4. Config de IA (lo que conecta con el router compartido)

En `datos/config.json` de la VPS, la IA apunta al compartido. **OJO: con
`/v1` al final** — el router expone la API de los proveedores bajo esa
ruta; sin ella las llamadas IA devuelven 404 aunque el ping esté bien:

```json
{
  "ia": {
    "freellmapi_url": "http://127.0.0.1:31415/v1",
    "freellmapi_token_ruta": "/srv/freellmapi-datos/freellmapi.token"
  }
}
```

## 5. DNS y HTTPS (SOLO cuando 1-4 funcionen)

```bash
# DuckDNS apuntando a la VPS:
curl "https://www.duckdns.org/update?domains=soundds&token=TOKEN&ip=80.209.230.124"
# Certificado:
certbot --nginx -d soundds.duckdns.org
```

## 6. LA VERIFICACIÓN QUE NO SE SALTA NADIE

Con la sesión de la familia en la tele o el navegador:

1. Entrar con usuario y contraseña.
2. **Reproducir una canción real.** Que suene de verdad.
3. Abrir un juego y responder una ronda.
4. Karaoke → elegir canción → que la letra baje.

Un `curl` al ping del router NO valida nada: la prueba real es esa.

## 7. Vuelta atrás

En DuckDNS devolver el dominio a la IP de OuiHeberg (segundos) — el
servidor viejo sigue intacto hasta una semana después del cambio.

## 8. Despliegues a partir de entonces

```bash
cd /srv/apps/soundds && git pull && systemctl restart soundds
```
