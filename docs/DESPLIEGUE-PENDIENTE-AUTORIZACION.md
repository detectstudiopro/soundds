# Despliegue en producción — PENDIENTE DE AUTORIZACIÓN

Escrito el 22/11/2026. **Producción sigue en 0.23.1 y no se ha tocado.** El
paquete nuevo SÍ se ha subido por SFTP (verificado byte a byte), pero nadie lo
ha descomprimido todavía: falta saber qué orden de arranque tiene puesta la
instancia. No se ha cambiado DNS ni certificados y no se ha reiniciado nada.

## 1. Estado

Actualizado el 23/11/2026. **No se ha ejecutado nada de este documento.**
Producción sigue en 0.23.1 y no se ha tocado: no se ha subido por SFTP, no se
ha cambiado DNS, no se ha reiniciado nada y no se ha levantado la instancia
8951.

| | local | producción |
|---|---|---|
| versión | 0.25.8 (`version.txt`) | **0.23.1** (`/api/estado` lo confirma) |
| paquete | `despliegue/soundds-paquete.tar.gz` (3,6 MB, 1.130 ficheros) | el de 0.23.1 |
| paquete subido | **sí y verificado**: `/soundds/despliegue/`, 3 ficheros, todos coinciden byte a byte | — |
| ¿en marcha? | no | no |

**SHA-256 del paquete local** (verificar antes y después de subir):

```
ebde3051a00c6bed380ecb07c59a0473c2e8bb5b5bd82d4d2e41d0c96a3a742f
```

Comprobar en cualquier momento con:

```bash
shasum -a 256 despliegue/soundds-paquete.tar.gz
```

### El paquete se reconstruyó limpio el 23/11/2026

El anterior se había hecho con un `tar` que no excluía bastantes cosas y llevaba
**dentro diez ficheros `.backup-*` de código viejo** (`servidor.py.backup-*`,
`js/app.js.backup-*`, `index.html.backup-*`…), además de la carpeta
`despliegue/` completa. No eran un agujero de seguridad (no había ninguna
credencial dentro, y eso se ha comprobado), pero es código obsoleto camino de
producción y un problema de higiene: si hay que revisar qué corre en el
servidor, nadie debería encontrar cuatro versiones de `servidor.py`.

Ahora el paquete excluye, además de lo de siempre (`.git`, `datos/`, `audio`,
`__pycache__`, `*.pyc`), los `.backup-*`, `despliegue/`, `simulador/`,
`.pytest_cache`, `soundds.pid` y `tests/`.

**Comprobado de verdad**, no de palabra: extraído en una carpeta vacía,
arrancado en un puerto aparte (8977) y `/api/estado` ha contestado
`{"ok":true,...,"version":"0.25.1"}` sin un solo error en el arranque. La
carpeta `datos/` la crea él al empezar: en producción se queda con la que ya
exista, que es la de la familia.

## 1bis. Correo: credencial SMTP recibida y VERIFICADA (23/11/2026)

- Cuenta: `detect.studio.pro@gmail.com` (Gmail).
- **Contraseña de aplicación** (16 caracteres) recibida de Albert.
- Guardada en `datos/smtp.json`, que está **fuera de git y fuera del paquete
  de despliegue** (comprobado: `.gitignore` ignora `datos/`, y el tar del
  paquete no la contiene). Permisos ajustados a `600` (solo el dueño).
- **Verificada contra Gmail**: EHLO → STARTTLS → LOGIN correctos. No se ha
  enviado ningún correo.
- Configuración a usar: `smtp.gmail.com:587`, TLS, remitente la propia cuenta.
- **Sigue SIN activarse el envío real** hasta que Albert lo autorice y hasta
  que el despliegue esté aprobado: lo que falta es conectar esta credencial al
  código del servidor (leer `datos/smtp.json`) y probar un envío real a una
  dirección de prueba.

## 1bis. Correo: credencial SMTP recibida y VERIFICADA (23/11/2026)

- Cuenta: `detect.studio.pro@gmail.com` (Gmail).
- **Contraseña de aplicación** (16 caracteres) recibida de Albert.
- Guardada en `datos/smtp.json`, que está **fuera de git y fuera del paquete
  de despliegue** (comprobado: `.gitignore` ignora `datos/`, y el tar del
  paquete no la contiene). Permisos ajustados a `600` (solo el dueño).

### Verificaciones REALES, ejecutadas por Albert (no supuestas)

| Comprobación | Resultado |
|---|---|
| Login a Gmail (EHLO → STARTTLS → LOGIN) | **correcto** |
| `GET /api/admin/smtp` | devuelve host, usuario, `clave_puesta: true`, `listo: true` y **la clave NO sale** |
| `POST /api/admin/smtp-probar` | `conexión correcta, no se ha enviado nada` |

Configuración: `smtp.gmail.com:587`, TLS, remitente la propia cuenta.

### Lo único que falta para el envío real

**Autorización expresa de Albert.** El código ya está: los endpoints, la
interfaz en Administración y la prueba de conexión sin envío. Cuando lo
autorices, se marca el modo real y los avisos, novedades y campañas salen de
verdad. Hasta entonces todo sigue en modo **simulado** (se recorre el flujo
completo pero no se toca el SMTP).

## 1ter. Intento de subida del 23/11/2026: subió, pero NO se activó

Autorizado por Albert. Lo que pasó, para no volver a intentarlo a ciegas:

1. **La subida funcionó.** El servidor confirma los dos ficheros en
   `/home/container/`: `soundds-paquete.tar.gz` (3.760.183 bytes, coincide al
   byte con el local) y `soundds-lanzar.sh` (3.954 bytes). La huella del
   servidor se verificó antes de conectar.
2. **Pero producción sigue en 0.23.1**, no en 0.25.1. El paquete nuevo está
   en el disco y nadie lo ha descomprimido.
3. **La causa: el lanzador supone una estructura que el servidor no tiene.**
   `soundds-lanzar.sh` descomprime en `$RAIZ/soundds` y después ejecuta
   `$DIR/despliegue/inicio.sh`. Pero en `/home/container/` **no existe la
   carpeta `soundds/`**, y tampoco hay `servidor.py`: lo que se ve es solo
   `arrancar.sh`, `sw.js`, `version.txt`, `backups_soundds/` y lo que acabamos
   de subir. Es decir, el SoundDS que está corriendo **no vive en el sitio que
   este guion mira**.

### Lo que hace falta para cerrarlo (necesita el panel)

En OuiHeberg → Administración → Startup, dime:

- el **Startup Command** real que está puesto;
- las variables **`SOUNDDS_HOST`** y **`SOUNDDS_PUERTO`** (o las que sea);
- y, si se puede, la ruta donde corre el SoundDS actual.

Con esos tres datos se ajusta `lanzar.sh` (o se usa `arrancar.sh`, que es del
16/11 y puede ser el que esté funcionando de verdad) y se despliega de una
sola vez. **Mientras tanto no reinicies**: no ganaría nada, porque el paquete
nuevo seguiría sin descomprimirse.

### Dos correcciones al documento anterior

- La producción **no** está en 0.23.0: está en **0.23.1** (`/api/estado` lo
  dice). Se ha corregido en la tabla de arriba.
- Los `rename` de respaldo fallaron en el primer intento porque no había
  paquete anterior que mover: la carpeta `backups_soundds/` se creó nueva.
  Eso explica el aviso «¿primer despliegue?».

## 2. Copia recuperable (antes de tocar nada)

```
~/albertai-manteniment/backups-soundds/soundds-bloque11-0.24.14-20261122.tar.gz
```

3,8 MB, sin `datos/` de usuario. Sirve para volver al código de este estado
(bloque 12 cerrado) si hay que volver atrás por código.

## 3. Subida (cuando lo autorices)

Orden concreto, tal y como está descrito en `docs/DEPLOYMENT.md` y
`despliegue/subir-por-sftp.sh`:

1. **Copias en el servidor, antes de sobrescribir** (lo hace el propio guión):
   deja el paquete anterior en `backups_soundds/paquete-anterior.tar.gz`.
2. Subir dos ficheros: `soundds-paquete.tar.gz` y `soundds-lanzar.sh`
   (subida por SFTP; nunca toca SkateDS ni LibraryDS).
3. En el panel de OuiHeberg: mantener `Startup Command`
   `bash /home/container/soundds-lanzar.sh` y las variables `SOUNDDS_HOST`
   y `SOUNDDS_PUERTO` que ya estén puestas.
4. Reiniciar la instancia **solo cuando lo autorices**: es el único momento en
   que SoundDS deja de responder unos segundos.
5. Comprobar: `https://soundds.duckdns.org/api/estado` debe decir
   `"version":"0.25.1"`.

Importante: `datos/` (usuarios, biblioteca, listas) **no viaja en el paquete**:
los datos de producción se quedan donde están y la nueva versión lee esa misma
base (con las migraciones automáticas que ya lleva).

## 4. Reversión

- Si algo va mal y la instancia ya está reiniciada:
  1. Devolver el paquete anterior (`backups_soundds/paquete-anterior.tar.gz`)
     sustituyendo a `soundds-paquete.tar.gz`.
  2. Reiniciar de nuevo y confirmar `"version":"0.25.1"`.
- Los datos no se borran en ningún caso: ni el paquete ni la reversión tocan
  `datos/`.

## 5. Decisiones de Albert sobre el despliegue (22/11/2026)

- **Autorización de despliegue: DADA, pero condicionada a su aviso.**
  Albert despliega cuando él esté delante y me lo indique expresamente
  («cuando esté para poder desplegar, aunque continúes con Experience, me
  avisas»). Mientras ese aviso no llegue, **no se sube nada**.
- **Proveedor de correo: `detect.studio.pro@gmail.com`** (lo dice Albert).
  Hasta el despliegue NO se activa SMTP ni se guarda ninguna credencial:
  los datos se pondrán solo en el momento de desplegar, y solo los que hagan
  falta (host, puerto, usuario, TLS y la cuenta de envío). Nada de esto se
  guarda en el paquete ni en el repositorio.
- **Pruebas físicas**: Albert las hará **en producción** una vez desplegada
  (móvil Android + coche + capturas). No bloquean el despliegue.

## 6. Comprobaciones después de desplegar (lista rápida)

1. `/api/estado` → versión 0.25.1 y `bd: ok`.
2. Entrar con una cuenta normal y reproducir una canción de casa.
3. Crear una lista inteligente y una radio desde el móvil.
4. Entrar como administración y abrir Gráficas y una ficha de usuario.
5. Correo: sigue en modo simulado (no se ha activado SMTP).

## 6. Lo que NO se puede verificar sin ti

- Teléfono Android físico (pantalla bloqueada, 5 y 15 minutos) y coche
  (Android Auto): `docs/ANDROID-AUTO.md`, sección 7.
- Capturas de pantalla de todos los bloques (hacen falta permiso para levantar
  la instancia local).
- Incidencia #3 (carátula deformada): necesito la captura de Albert para
  reproducirla; no se da por resuelta.

## 7. Nota sobre la biblioteca técnica

Antes de programar funciones nuevas conviene consultar `~/biblioteca/`
(`python3 ~/biblioteca/indice-byox.py --proyecto soundds`). Para audio/DSP y
para el componente Android nativo (Media3/MediaLibrarySession) la biblioteca
**no cubre** la necesidad: la fuente seguiría siendo la documentación oficial
de Android. Queda anotado para no perder el tiempo buscando ahí.

## 4. La causa real, encontrada el 23/11/2026 (por SFTP, no supuesta)

El paquete se subía «bien» tres veces y SoundDS no se enteraba nunca. La causa:

**SoundDS vive en `/soundds/`, no en `/home/container/soundds`.**

`/home/container` es solo donde aterriza la cuenta de SFTP. La raíz real del
contenedor (`/`) contiene `soundds/`, `skateds/`, `app.py` y los lanzadores. El
lanzador que se había subido hacía `DIR="$RAIZ/soundds"`, que con la RAIZ por
omisión daba `/home/container/soundds`: una carpeta que **no existe**. Así que
no encontraba dónde descomprimir y salía con «ERROR: falta … tras la
extracción» sin haber tocado nada, mientras el paquete nuevo esperaba en el
sitio equivocado.

**Arreglado** (`despliegue/lanzar.sh`): la carpeta se deduce de la posición del
propio script (`/soundds/despliegue/lanzar.sh` → `/soundds`), que es el mismo
criterio que usa `inicio.sh` y el que funciona aquí; y el paquete se busca al
lado del script. Además los temporales ya no caen en la raíz, que puede ser de
solo lectura.

**Comprobado en local antes de subirlo**: en una carpeta de prueba, el lanzador
descomprime 1.109 ficheros, escribe la marca y no toca `datos/`.

**Estado actual**: paquete 0.25.8 (3.766.316 bytes), `lanzar.sh` y
`soundds-lanzar.sh` (5.678 bytes) en `/soundds/despliegue/`, los tres
verificados byte a byte contra el local.

### Lo único que falta, y es del panel

En OuiPanel → contenedor `a721612f` → **Startup**, el Startup Command tiene que
ser:

```
bash /soundds/despliegue/lanzar.sh
```

y luego reiniciar el contenedor. Si el panel ya apuntaba a ese `lanzar.sh`,
con solo reiniciar vale: el fichero roto ya está sustituido por el corregido.
