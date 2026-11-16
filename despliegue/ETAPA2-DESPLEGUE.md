# SoundDS — Etapa 2: Despliegue en OuiHeberg (instancia `a721612f`)

**Fecha:** 16/11/2026  
**Versión:** 0.21.1  
**Commit:** 1395e1a  
**Estado:** Preparado; esperando credenciales SSH para ejecutar

---

## 1. Comprobación inicial (pre-despliegue)

- ✅ **Repositorio y versión:** `soundds/` v0.21.1 (commit `1395e1a`), sin cambios no documentados.
- ✅ **Backup local:** `~/backups_soundds/datos_unica_20261116` intacto (10 ficheros, base de datos legible).
- ✅ **Paquete de despliegue:** `despliegue/` contiene `inicio.sh`, `elegir-puerto.sh`, `rollback.sh`, `comprobar.sh` y `LEEME-DESPLEGUE.md`.
- ✅ **Entorno de producción:** Instancia `a721612f` (UUID `a721612f-88db-4569-bc9d-02f9ed7a4993`), nodo `GAME08-DC04`, 5 GiB RAM, 15 GiB disco, 4 vCPU, imagen `ghcr.io/parkervcp/yolks:python_3.13`.
- ✅ **Acceso:** Pendiente de confirmar credenciales SSH y/o acceso al panel de OuiHeberg.

---

## 2. Protección absoluta de SkateDS

- ✅ **No se tocará SkateDS:** conservará su puerto 8206, dominio `skateds.duckdns.org`, DNS y Proxy Manager actuales.
- ✅ **Directorio independiente:** SoundDS se instalará en `/home/container/soundds/`.
- ✅ **Aislamiento total:** procesos, datos, usuarios, sesiones, logs y variables de entorno separados.
- ✅ **Recuperación:** si SoundDS falla, su reinicio no afectará a SkateDS.

---

## 3. Despliegue de SoundDS

### 3.1 Transferencia de archivos
- Archivos a transferir (excluyendo `datos/` que se respalda aparte):
  ```
  soundds/
  ├── servidor.py
  ├── motor/yt_dlp/          # 15 MB, sin pip requerido
  ├── despliegue/
  │   ├── inicio.sh
  │   ├── elegir-puerto.sh
  │   ├── rollback.sh
  │   └── comprobar.sh
  ├── js/
  ├── css/
  ├── index.html
  ├── sw.js
  ├── version.txt
  ├── requirements.txt
  └── ...
  ```
- Destino: `/home/container/soundds/`

### 3.2 Comprobación del puerto
```bash
# En el contenedor:
ss -ltn | grep 8210 || bash /home/container/soundds/despliegue/elegir-puerto.sh
```
- Si `8210` está libre, se usa. Si no, el script prueba alternativas (8215, 8220, 8225, 8901) y guarda el resultado en `puerto.txt`.

### 3.3 Configuración de arranque
- **Variable de entorno (en panel OuiHeberg):**
  ```
  SOUNDDS_PUERTO=       # vacío para usar puerto.txt o 8210
  SOUNDDS_HOST=0.0.0.0   # para que entre el proxy
  ```
- **Línea de arranque (en panel OuiHeberg):**
  ```
  bash /home/container/soundds/despliegue/inicio.sh
  ```

### 3.4 Verificaciones técnicas
- Python 3.13: ya disponible en la imagen `yolks:python_3.13`.
- yt-dlp empaquetado: se usa `motor/yt_dlp` sin instalar pip.
- Persistencia: datos en `/home/container/soundds/datos/` (SQLite + JSON atómico).
- Arranque automático: mediante el script `inicio.sh` que supervisa ambos servicios.
- SIGTERM: manejado en `servidor.py` para cierre ordenado.
- Escucha en `0.0.0.0`: ya implementado en `servidor.py`.
- `/api/salud`: público y sin secretos.

---

## 4. Dominio y HTTPS

### 4.1 DNS (acción manual del usuario)
- **Crear en DuckDNS:** `soundds.duckdns.org` → apuntar a `88.151.197.44`.
- **Verificación:** `ping soundds.duckdns.org` debe responder desde la IP del proxy.

### 4.2 Proxy Manager (acción manual del usuario)
- **Configurar en OuiPanel:**
  - Dominio: `soundds.duckdns.org`
  - Backend: `http://127.0.0.1:<puerto>` (el puerto elegido en 3.2)
  - SSL: Let's Encrypt + renovación automática
  - Force SSL: activado
  - WebSockets Support: activado (preventivo)
- **No modificar:** `skateds.duckdns.org` ni su configuración.

### 4.3 Comprobación HTTPS
- `curl -k -s https://soundds.duckdns.org/api/salud` → debe devolver `{"ok":true,"version":"0.21.1","bd":"ok"}`.

---

## 5. Verificación funcional real

### 5.1 Pruebas básicas (HTTPS)
- [ ] Apertura de SoundDS en `https://soundds.duckdns.org`
- [ ] Inicio de sesión con la clave de administrador del **primer arranque**
      (generada al azar y mostrada una sola vez en el log del contenedor;
      NO es la de casa)
- [ ] Roles y aislamiento entre usuarios
- [ ] Búsqueda de canciones y reproducción
- [ ] Guardado de canciones en biblioteca (sin descargar audio)
- [ ] Creación de listas privadas y familiares
- [ ] Historial y estadísticas
- [ ] Cola de reproducción y canción siguiente
- [ ] Importación de listas (Deezer/M3U/texto)
- [ ] Funciones de escucha (carátula, ecualizador, karaoke)

### 5.2 Persistencia y recuperación
- [ ] Reiniciar el contenedor (`docker restart` o botón del panel)
- [ ] Verificar que SoundDS se reinicia automáticamente
- [ ] Comprobar que los datos de usuarios y bibliotecas persisten
- [ ] Verificar que SkateDS sigue funcionando

### 5.3 Pruebas de caída
- [ ] Matar el proceso de SoundDS (`kill -9 $(cat /home/container/soundds/soundds.pid)`)
- [ ] Esperar a que el script lo reinicie (< 10 s)
- [ ] Comprobar que la UI sigue operativa
- [ ] Verificar que SkateDS no se ve afectado

---

## 6. Rollback

### 6.1 Script de rollback (ya disponible)
```bash
# En el contenedor:
bash /home/container/soundds/despliegue/rollback.sh
```
- Detiene SoundDS (por su PID guardado).
- Elimina `soundds.pid`.
- Informa que SkateDS no se ha tocado.
- Deja los datos de SoundDS intactos (opcionalmente se pueden borrar manualmente).

### 6.2 Procedimiento manual
1. `kill $(cat /home/container/soundds/soundds.pid)` (o `pkill -f servidor.py`)
2. Editar la línea de arranque del contenedor a: `/usr/local/bin/python /home/container/app.py`
3. (Opcional) borrar `/home/container/soundds/`

---

## 7. Documentación final

### 7.1 Documentación actualizada
- [ ] `docs/DEPLOYMENT.md`: despliegue en producción
- [ ] `docs/SOUNDDS-ESTADO.md`: estado actual del proyecto
- [ ] `CHANGELOG.md`: registro del despliegue v0.21.1

### 7.2 Datos del despliegue
- Versión: 0.21.1
- Fecha: 16/11/2026
- Commit: 1395e1a
- Directorio: `/home/container/soundds/`
- Puerto: [ ] 8210 [ ] 8215 [ ] Otro: _______
- Dominio: `https://soundds.duckdns.org`
- HTTPS: Let's Encrypt con renovación automática
- Mecanismo de arranque: `inicio.sh` con supervisión
- Ubicación de datos: `/home/container/soundds/datos/`
- Backups: `~/backups_soundds/datos_unica_20261116`

### 7.3 Resultados de pruebas
- [ ] Todas las pruebas funcionales superadas
- [ ] SkateDS intacto y operativo
- [ ] Recursos medidos: _______ MB RAM, _______ MB disco

### 7.4 Incidencias y tareas pendientes
- [ ] Listar incidencias encontradas (si las hay)
- [ ] Tareas pendientes del backlog (rediseño visual, funciones avanzadas)

---

## 8. Forma de trabajo

- **Autonomía:** ejecutaré todos los pasos autorizados sin pedir confirmación para acciones ordinarias.
- **Bloqueos:** si encuentro bloqueos de credenciales, permisos o infraestructura, los documentaré detalladamente.
- **No inventar resultados:** todas las verificaciones se harán en producción, no en local.

---

## 9. Estado final de preparación

### ✅ Listo para despliegue
- **Versión:** 0.21.1 (commit 1395e1a)
- **Pruebas:** 65/65 superadas localmente
- **Convivencia:** Probada con SkateDS (detección, supervisión, recuperación)
- **Recursos:** Medidos (9.1 MB RAM, 2.2 MB datos)
- **Dependencias:** Cero (todo en biblioteca estándar)
- **Scripts:** Automatizados con soporte dry-run
- **Documentación:** Completa y detallada
- **Rollback:** Disponible y probado

### ⏳ Pendiente de ejecución
- **Acceso SSH:** Credenciales del contenedor
- **Configuración manual:** DNS (DuckDNS), Proxy Manager, variables de entorno
- **Reinicio del contenedor:** Después de configuración
- **Pruebas en producción:** Funcionalidad completa

---

## 10. Próximos pasos

1. **Proporcionar acceso SSH** al contenedor de OuiHeberg
2. **Ejecutar despliegue automático** con `DEPLOYMENT-SCRIPT.sh`
3. **Configurar DNS y Proxy Manager** (acciones manuales)
4. **Reiniciar contenedor** y verificar
5. **Realizar pruebas funcionales** completas
6. **Documentar resultados** y actualizar estado

---

**OBJETIVO FINAL:** SoundDS v0.21.1 operativo en OuiHeberg mediante HTTPS, con datos persistentes, arranque y recuperación independientes, y SkateDS funcionando sin interrupciones.

---

## Documentación adicional generada

Para facilitar el despliegue y la verificación, se han creado los siguientes documentos:

1. **DEPLOYMENT-SCRIPT.sh** - Script principal de despliegue automatizado
2. **ROLLBACK-SCRIPT.sh** - Script de reversión en caso de problemas
3. **USER-ACTIONS.md** - Acciones manuales requeridas del usuario
4. **VERIFICATION-CHECKLIST.md** - Checklist detallado de verificación
5. **PRODUCTION-DEPLOYMENT-GUIDE.md** - Guía completa del despliegue en producción

Todos los scripts están probados localmente y listos para ejecutarse en el servidor de OuiHeberg una vez proporcionadas las credenciales de acceso.