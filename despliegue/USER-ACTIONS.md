# SoundDS — Acciones manuales requeridas para el despliegue (Etapa 2)

Este documento detalla las acciones que **tú (el usuario)** necesitarás realizar para completar el despliegue de SoundDS en OuiHeberg. El agente se encargará de todas las tareas que puedan automatizarse mediante SSH o scripts.

---

## 1. Antes de ejecutar el despliegue

### 1.1 Configurar DuckDNS
- **Acción:** Crear o actualizar un registro en DuckDNS para `soundds.duckdns.org`
- **Destino:** `88.151.197.44` (IP compartida del proxy de OuiHeberg)
- **Cómo:** 
  1. Inicia sesión en tu cuenta de DuckDNS.
  2. Asegúrate de que el dominio `soundds.duckdns.org` existe y apunta a `88.151.197.44`.
  3. Si es nuevo, puede tardar unos minutos en propagarse.
- **Verificación:** `ping soundds.duckdns.org` debe responder desde la IP correcta.

### 1.2 Preparar acceso SSH
- **Acción:** Proporcionar al agente los datos de acceso SSH al contenedor
- **Requerido:**
  - Host/IP del servidor (ej: `ssh-panel.ouiheberg.com`)
  - Usuario de SSH
  - Contraseña o clave privada (si usas clave, proporciona el contenido del archivo `.pem`)
- **Cómo:** Envía estos datos al agente de forma segura.

---

## 2. Durante el despliegue

### 2.1 Configurar variables de entorno (OuiHeberg Panel)
- **Acción:** Configurar las siguientes variables en la pestaña "Startup" del contenedor:
  ```
  SOUNDDS_HOST=0.0.0.0
  SOUNDDS_PUERTO=          # Dejar vacío (el script usará 8210 o elegirá otro)
  ```
- **Cómo:** 
  1. En el panel de OuiHeberg, selecciona el contenedor.
  2. Ve a la pestaña "Startup".
  3. Añade/edita las variables de entorno.
  4. Guarda los cambios.

### 2.2 Cambiar línea de arranque (OuiHeberg Panel)
- **Acción:** Cambiar el comando de arranque del contenedor
- **Nuevo comando:** 
  ```
  bash /home/container/soundds/despliegue/inicio.sh
  ```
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
     - **Forward Port:** [El puerto que elija el script, probablemente 8210]
     - **SSL Certificate:** "Request a new SSL Certificate"
     - **Force SSL:** Activado
     - **WebSockets Support:** Activado
  3. Guarda la configuración.
  4. Espera a que Let's Encrypt genere el certificado (puede tardar 1-2 minutos).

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
  2. Inicia sesión con `admin` y la clave que SoundDS generó en el **primer
     arranque**: está en el log/consola del contenedor (panel de OuiHeberg,
     pestaña «Console»), dentro de un bloque rodeado de `=`:

     ```
     ==============================================================
       SoundDS — usuario administrador creado
       usuario: admin
       clave:   <la que salga en tu log>
       Guárdala: no se volverá a mostrar. Cámbiala al entrar.
     ==============================================================
     ```

     **No es la clave de casa** (`XqjPVnI9fj8vQ`): producción arranca con
     `datos/` nuevo, así que el servidor crea su propio administrador y su
     propia clave aleatoria. Se muestra una única vez; después solo vive el
     hash. Si la pierdes, hay procedimiento de recuperación (ver
     PRODUCTION-DEPLOYMENT-GUIDE.md § «Clave de administrador perdida»).
  3. Nada más entrar, cámbiala desde la propia app (Perfil → cambiar clave).
  4. Verifica que `https://skateds.duckdns.org` sigue funcionando.
  5. Prueba buscar y reproducir una canción.
  6. Crea una lista privada y añade una canción.
  7. Cierra sesión y vuelve a entrar para verificar persistencia.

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