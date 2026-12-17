# Resolvedor de casa — diagnóstico y qué verificar

> Objetivo: saber si el resolvedor está **bien conectado** y por qué algunas
> canciones se «estrangulan» o se paran. Revisado sobre el código de SoundDS
> (`motor/fuentes.py`, `servidor.py`). No se ha tocado producción.

## 1. Cómo debería funcionar (3 piezas)

1. **En casa** corre `utilidades/resolvedor-casa.py --token <TOKEN>` (puerto 8787),
   expuesto por un túnel de **cloudflared** a una URL `https://…trycloudflare.com`
   (o dominio fijo).
2. **En el servidor** está guardada esa configuración (config de SoundDS):
   - `resolvedor_casa_url`  = la URL del túnel
   - `resolvedor_casa_token` = el MISMO token que se pasó al resolvedor de casa
   - `resolvedor_casa_clave` = clave con la que el administrador autoriza el cambio
3. Al arrancar, `servidor.py` lee esas claves y, si hay URL+token, enchufa
   `fuentes.CASA_DISPONIBLE`. La **cadena de respaldo** (`fuentes._cadena_de_respaldo`)
   pregunta **al resolvedor de casa PRIMERO**, antes que SoundCloud / archive.org /
   audición de 30 s.

## 2. Qué verificar (copiar y pegar)

### A) En casa, ¿está vivo el resolvedor?
```bash
curl -s http://127.0.0.1:8787/salud
# debe responder {"ok": true, "servicio": "resolvedor-casa", ...}
```
Si no responde: el programa no está corriendo. Arrancar:
```bash
python3 utilidades/resolvedor-casa.py --token PON-UN-TOKEN-LARGO-DE-32-O-MAS
```
`TOKEN` debe tener **32+ caracteres** (si no, el programa se niega a arrancar).

### B) El túnel cloudflared apunta a ESE resolvedor
```bash
curl -s https://<URL-DEL-TUNEL>/salud
# debe ser EL MISMO json de arriba
```
⚠️ **Causa muy típica de fallo:** los *quick tunnels* de cloudflared **cambian de
URL cada vez que se reinician**. Si reiniciaste cloudflared, la URL nueva hay que
volver a guardarla en el servidor (`resolvedor_casa_url`); si no, el servidor
sigue llamando a la URL vieja y todo falla.

### C) En el servidor, ¿está guardada la config?
Comprobar que `resolvedor_casa_url` y `resolvedor_casa_token` **no están vacíos** y
que el token coincide con el de casa. (Quedan en la config de SoundDS; se ajustan
desde la ruta de administración que pide URL + token + clave.)

**Regla de oro:** el token del servidor y el del resolvedor deben ser **idénticos**.
Si no, el resolvedor contesta `token no válido` (403) y no resuelve nada.

## 3. El hallazgo importante (por qué se para alguna canción)

En tu propio código (`fuentes.py`, líneas ~1549-1551 y ~936-943) está medido:

> *"las direcciones de la casa vienen **firmadas para la IP de casa** y el servidor
> **no las puede pedir (403 garantizado; medido el 14/12/2026)**".*

Traducción: YouTube firma la URL del audio **para la IP que la pidió**. Como el
resuelto se hace **en casa**, esa URL solo funciona **desde casa**; cuando el
**servidor** (otra IP) intenta bajar esos bytes, YouTube responde **403**. El proxy
lo detecta, tira esa resolución y **vuelve a resolver sin casa** (`sin_casa`).

**Consecuencia honesta:** el resolvedor «solo resuelve la URL» sirve de poco si
luego los bytes los baja el servidor: para esas pistas acabarás en 403 y caerás a
SoundCloud / archive.org / audición de 30 s. Si lo que quieres es **audio completo
descargado por el servidor**, hace falta que **la descarga también ocurra en casa**.

Opciones (a valorar, no tocan disponibilidad):
- **(a) Recomendada)** Que el resolvedor de casa también **descargue** («/descargar»)
  y el servidor tire de ahí (relé por el túnel). Ahí la IP residencial sí cubre todo.
- **(b)** Aceptar el reparto actual: YouTube cuando no estrangula, y si no,
  SoundCloud/archive (audio completo legal) o audición de 30 s. Ya funciona «sin
  que el usuario se entere», pero algunas canciones no dan el archivo completo.

## 4. Relación con el VPS

Nada de esto lo arregla un VPS: el VPS es **otra IP de datacentro**, que YouTube
estrangula igual o peor. El resolvedor de casa (IP residencial) es el enfoque
correcto y **viaja contigo** a donde muevas el servidor.

## 5. Resumen de comprobaciones (para cuando vuelvas)

- [ ] `curl 127.0.0.1:8787/salud` en casa responde ok.
- [ ] `curl https://<túnel>/salud` responde ok (¡misma URL que en el servidor!).
- [ ] Servidor: `resolvedor_casa_url` + `resolvedor_casa_token` NO vacíos y token idéntico.
- [ ] Entender que las URLs de casa pueden dar **403 en el servidor** (hallazgo §3).
---

## 7. Supuestos operativos (18/12/2026) — qué hacer en cada caso

**Regla general:** el sistema se auto-repara. El script de la Pi (`arrancar-pi.sh`,
servicio s6 de HA) vigila el túnel, abre uno nuevo si muere y **anuncia la URL nueva
al servidor solo** (`POST /api/resolver-casa-auto`, 3 reintentos). Acción manual
solo en los fallos raros.

### Diagnóstico rápido (30 segundos, desde cualquier sitio de la casa)
```bash
curl -s --max-time 6 http://192.168.0.58:8787/salud
```
- `{"ok":true, "resoluciones":N, "total":M}` con números que crecen → Supuesto 1.
- No responde → Supuesto 3 (servicio caído en la Pi).
- Responde pero la música igual se estrangula → Supuesto 2 o 4 (URL/token mal emparejados).

### Supuesto 1 — Todo bien (95% del tiempo)
**Ves:** canciones sin tirones; las resoluciones suben. **Acción: NADA.**

### Supuesto 2 — El túnel cambió de URL (reinicio de la Pi, actualización de HA)
**Ves:** estrangulamiento a partir de un momento dado.
**Por detrás:** cloudflared crea URL nueva y el script se la anuncia solo al servidor.
**Acción:** espera 1-2 min y prueba otra canción. Si sigue:
1. `tail /config/resolvedor/tunel.log` (en la Pi, SSH root@192.168.0.58) → copia la URL del túnel.
2. Admin → Sistema → Resolvedor de casa → pega esa URL + guarda.
(Solo hace falta a mano si el auto-anuncio falló, p. ej. servidor caído en los 3 reintentos.)

### Supuesto 3 — Servicio caído en la Pi (HA actualizó el addon y borró Python/s6)
**Ves:** `/salud` no responde; "motor de resolución no disponible".
**Acción (SSH root@192.168.0.58):**
```bash
ls /etc/services.d/resolvedor 2>/dev/null || {
  mkdir -p /etc/services.d/resolvedor
  printf '#!/usr/bin/with-contenv bash\nexec /bin/bash /config/resolvedor/arrancar-pi.sh\n' \
    > /etc/services.d/resolvedor/run
  chmod +x /etc/services.d/resolvedor/run
}
# El script reinstala Python solo (apk add python3). Reinicia la Pi si quieres forzar.
```

### Supuesto 4 — Token/clave no coinciden
**Ves:** "token no válido" en el panel o el resolvedor se queja de sesión.
**Acción:** el TOKEN debe ser idéntico en 2 sitios:
- Pi: `/config/resolvedor/casa.env` (SSH root@192.168.0.58)
- Servidor: Admin → Sistema → Resolvedor de casa (token)
Igálalos y guarda. (Fallo típico tras cambios manuales.)

### Supuesto 5 — YouTube estrangula TAMBIÉN la IP residencial (raro)
**Ves:** estrangulamiento aun con la Pi sana y resolviendo.
**Qué es:** YouTube apretó contra la IP de casa (no depende de nuestra arquitectura).
**Acción:** nada inmediato; la cadena de fallback (SoundCloud, archive.org, audición
30 s) sigue cubriendo. A largo plazo se valoraría relay propio — decisión aparte.

### Datos de conexión rápidos
- Pi: `ssh root@192.168.0.58` (clave `mds_rpi` del Mac; HA OS con addon SSH)
- Resolvedor en la Pi: `/config/resolvedor/` (arrancar-pi.sh, casa.env, cloudflared, tunel.log)
- Salud local Pi: `http://192.168.0.58:8787/salud`
- Servidor VPS: config en `/srv/apps/soundds/datos/config.json` (claves `resolvedor_casa_url/token`)
