# SoundDS — Acciones manuales requeridas para el despliegue (Etapa 2)

Este documento detalla las acciones que **tú (el usuario)** necesitarás realizar para completar el despliegue de SoundDS en OuiHeberg. El acceso al contenedor es **solo SFTP** (puerto 2022): deja ficheros, pero no ejecuta ni descomprime. Por eso el agente sube dos ficheros y el resto lo autorizas tú en el panel.

---

## 1. Antes de ejecutar el despliegue

### 1.1 Configurar DuckDNS — YA ESTÁ HECHO
- **Estado:** `soundds.duckdns.org` ya resuelve a `88.151.197.44`
  (comprobado el 16/11/2026: `host soundds.duckdns.org`).
- **Verificación por si quieres repetirla:** `ping soundds.duckdns.org`.
- **Nada que hacer aquí.**

### 1.2 Preparar acceso al contenedor
- **Lo que hay:** SFTP en `gm08-dc04.ouiheberg.com:2022`, usuario
  `f5suqrs7.a721612f`. Contraseña: la de tu cuenta OuiPanel.
- **Lo que necesita el agente:** que autorices **una** de estas dos cosas:
  - **(A)** que te pida la contraseña de OuiPanel y la use una sola vez para
    subir (no se guarda en ficheros, código, logs ni documentación), o
  - **(B, más segura y para siempre)** que autorices una clave pública tuya en
    el servidor; a partir de ahí el agente conecta sin contraseña.
- **Cómo (opción B):** en tu terminal del Mac,
  `ssh-copy-id -p 2022 tu-clave.pub f5suqrs7.a721612f@gm08-dc04.ouiheberg.com`
  (si tu gestor SFTP solo permite subir ficheros, se hace añadiendo la clave a
  `~/.ssh/authorized_keys` por SFTP).

---

## 2. Durante el despliegue

### 2.0 Lo que hace el agente (sin que tú tengas que estar)
```bash
bash despliegue/subir-por-sftp.sh --dry-run   # te enseña qué subiría
bash despliegue/subir-por-sftp.sh             # sube
```
Sube exactamente dos ficheros y **no toca SkateDS**:

| Fichero | Destino |
|---|---|
| `soundds-paquete.tar.gz` (21 MB) | `/home/container/soundds-paquete.tar.gz` |
| `soundds-lanzar.sh` | `/home/container/soundds-lanzar.sh` |

Si en el servidor ya había una versión anterior, la deja en
`backups_soundds/` (solo una) y sube la nueva.

### 2.1 Configurar variables de entorno (OuiHeberg Panel)
- **Acción:** Configurar las siguientes variables en la pestaña "Startup" del contenedor:
  ```
  SOUNDDS_HOST=0.0.0.0
  SOUNDDS_ADMIN_CLAVE=     # la clave de administrador de SoundDS (la escribes tú)
  SOUNDDS_ADMIN_USUARIO=   # admin, u otro nombre si lo prefieres
  SOUNDDS_PUERTO=          # Dejar vacío (el script usará 8210 o elegirá otro)
  ```
- **Por qué `SOUNDDS_ADMIN_CLAVE`:** producción arranca con `datos/` nuevo, así
  que el administrador se crea en el primer arranque. Si pones tu clave aquí, el
  servidor la usa y **nunca la imprime ni la registra**: nadie más que tú
  conoce la clave de administrador. Si la dejas vacía, genera una aleatoria y la
  muestra una sola vez en la consola.
- **Cómo:** 
  1. En el panel de OuiHeberg, selecciona el contenedor.
  2. Ve a la pestaña "Startup".
  3. Añade/edita las variables de entorno.
  4. Guarda los cambios.

### 2.2 Cambiar línea de arranque (OuiHeberg Panel)
- **Acción:** Cambiar el comando de arranque del contenedor
- **Nuevo comando:** 
  ```
  bash /home/container/soundds-lanzar.sh
  ```
- **Por qué ese y no el antiguo:** el paquete llega comprimido (SFTP no
  descomprime) y `soundds-lanzar.sh` es quien lo abre y después llama a
  `despliegue/inicio.sh`, que arranca SkateDS igual que ahora y SoundDS además.
- **Cómo:**
  1. En la misma pestaña "Startup", busca el campo "Startup Command".
  2. Reemplaza el contenido actual con el nuevo comando.
  3. Guarda los cambios.

### 2.3 Configurar Proxy Manager
- **Acción:** Configurar un nuevo host en Proxy Manager para `soundds.duckdns.org`
- **Pasos:**
  1. En el panel de OuiHeberg, ve a "Proxy Manager".
  2. Crea una nueva conexión:
     - **Domain Names:** `soundds.duckdns.org`
     - **Scheme:** `http`
     - **Forward Hostname / IP:** `127.0.0.1`
     - **Forward Port:** `8210` (o el puerto que acabe usando SoundDS)
     - **SSL Certificate:** "Request a new SSL Certificate"
     - **Force SSL:** Activado
     - **WebSockets Support:** Activado
  3. Guarda la configuración.
  4. Espera a que Let's Encrypt genere el certificado (puede tardar 1-2 minutos).
  5. **No toques** `skateds.duckdns.org` ni su configuración.

> **Haz esto DESPUÉS de reiniciar** el contenedor (§3.1), cuando SoundDS ya
> esté escuchando en el 8210. Si se pide el certificado antes, Let's Encrypt
> puede no validar. Estado actual: este host **todavía no existe**
> (`https://soundds.duckdns.org` da error TLS y en HTTP llano un 404).

---

## 3. Después del despliegue

### 3.1 Reiniciar el contenedor
- **Acción:** Reiniciar el contenedor de OuiHeberg
- **Cómo:** 
  1. En el panel de OuiHeberg, selecciona el contenedor.
  2. Haz clic en "Restart" o ejecuta el comando apropiado.
  3. Espera a que se reinicie completamente (1-2 minutos).

### 3.2 Verificar el despliegue
- **Acción:** Realizar pruebas manuales
- **Pruebas básicas:**
  1. Abre `https://soundds.duckdns.org` en tu navegador.
  2. Inicia sesión con tu usuario administrador:
     - **Si pusiste `SOUNDDS_ADMIN_CLAVE`** (§2.1): entras con el usuario de
       `SOUNDDS_ADMIN_USUARIO` (`admin` salvo que lo cambiaras) y **la clave
       que tú escribiste en el panel**.
     - **Si la dejaste vacía:** el servidor generó una clave aleatoria en el
       primer arranque y la mostró **una sola vez** en la consola del
       contenedor (panel → Console), en un bloque como este:

       ```
       ==============================================================
         SoundDS — usuario administrador creado
         usuario: admin
         clave:   <la que salga en tu log>
         Guárdala: no se volverá a mostrar. Cámbiala al entrar.
       ==============================================================
       ```

     En ningún caso es la clave de casa (`XqjPVnI9fj8vQ`): producción arranca
     con `datos/` nuevo. Si pierdes la clave, hay procedimiento de recuperación
     en PRODUCTION-DEPLOYMENT-GUIDE.md § «Administrador perdido».
  3. Comprueba que aparece la zona de **ADMINISTRACIÓN** (usuarios, novedades,
     configuración). Si no aparece, el rol no es admin: revisa
     `SOUNDDS_ADMIN_USUARIO`.
  4. Cámbiala la clave desde la propia app (Perfil → cambiar clave) y guárdala
     en tu gestor de contraseñas.
  5. Verifica que `https://skateds.duckdns.org` sigue funcionando.
  6. Prueba buscar y reproducir una canción.
  7. Crea una lista privada y añade una canción.
  8. Cierra sesión y vuelve a entrar para verificar persistencia.

### 3.2bis Comprobación automática (la ejecuto yo, no necesita tu clave)
```bash
bash despliegue/verificar-admin.sh https://soundds.duckdns.org
```
Verifica que el servicio está sano, que entrar con clave inválida se rechaza con
401, que la administración sin sesión se rechaza (los roles se cumplen) y que
los datos privados no están expuestos.

### 3.3 Documentar resultados
- **Acción:** Comunicar al agente los resultados de tus pruebas
- **Qué informar:**
  - ¿Todo funcionó correctamente?
  - ¿Hubo algún error o problema inesperado?
  - ¿Qué puerto se usó finalmente (8210 u otro)?
  - ¿El consumo de recursos parece normal?

---

## 4. En caso de problemas

### 4.1 Rollback
- **Acción:** Si el despliegue falla, ejecuta el procedimiento de rollback
- **Cómo:**
  1. Detén SoundDS manualmente (si está activo).
  2. Restaura la línea de arranque original: `/usr/local/bin/python /home/container/app.py`
  3. Reinicia el contenedor.
  4. Verifica que SkateDS sigue funcionando.
- **Script de rollback:** El agente proporcionará un script que automatiza estos pasos.

### 4.2 Solución de problemas comunes
- **Problema:** SoundDS no arranca
  - **Solución:** Revisar los logs en `/home/container/logs/soundds.log`
- **Problema:** El puerto está ocupado
  - **Solución:** Ejecutar `bash /home/container/soundds/despliegue/elegir-puerto.sh`
- **Problema:** HTTPS no funciona
  - **Solución:** Verificar configuración de Proxy Manager y esperar a que Let's Encrypt complete

---

## 5. Notas importantes

- **No toques SkateDS:** Ninguna de estas acciones debe afectar a SkateDS.
- **Realiza copias de seguridad:** Antes de cambios importantes, haz copias de seguridad de configuraciones.
- **Documenta todo:** Registra cualquier cambio o problema para referencia futura.
- **Comunica con el agente:** Si encuentras bloqueos que no puedes resolver, informa al agente con detalles específicos.

---

## 6. Timeline esperado

1. **Preparación (tú):** 5-10 minutos (DuckDNS, acceso SSH)
2. **Despliegue (agente):** 5-10 minutos (transferencia, configuración)
3. **Configuración (tú):** 5-10 minutos (variables, Proxy Manager)
4. **Reinicio (tú):** 1-2 minutos
5. **Verificación (tú):** 5-10 minutos (pruebas manuales)
6. **Total:** ~20-40 minutos

**El agente te guiará paso a paso y ejecutará todas las tareas técnicas automatizables.**