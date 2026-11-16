# SoundDS — Paquete de despliegue para OuiHeberg

Este directorio contiene todos los recursos necesarios para desplegar SoundDS v0.22.0 en una instancia OuiHeberg compartida con SkateDS.

---

## Contenido

- `inicio.sh` - Script de arranque que gestiona SoundDS y SkateDS
- `lanzar.sh` - Arranque con auto-extracción (para cuando solo hay SFTP)
- `subir-por-sftp.sh` - **Sube el paquete por SFTP** con `--dry-run`
- `elegir-puerto.sh` - Selecciona un puerto libre para SoundDS
- `rollback.sh` - Script de reversión del despliegue
- `comprobar.sh` - Verifica el estado de los servicios
- `LEEME-DESPLEGUE.md` - Documentación general del despliegue
- `DEPLOYMENT-SCRIPT.sh` - Script de despliegue para cuando haya shell (SSH)
- `ROLLBACK-SCRIPT.sh` - Script de reversión automatizado
- `DIAGNOSTIC-CHECK.sh` / `STATUS-CHECK.sh` - Diagnóstico y estado
- `USER-ACTIONS.md` - Acciones manuales requeridas
- `VERIFICATION-CHECKLIST.md` - Checklist de verificación
- `PRODUCTION-DEPLOYMENT-GUIDE.md` - Guía completa del despliegue
- `NEXT-STEPS.md` - Estado real y lo que falta, por quién

---

## Requisitos

- Instancia OuiHeberg con Python 3.13
- Acceso SSH al contenedor
- Panel de OuiHeberg para modificar variables de entorno
- Control sobre DuckDNS y Proxy Manager

---

## Despliegue rápido

**El acceso al contenedor es solo SFTP** (puerto 2022), así que:

1. ~~Configurar DuckDNS~~ → **ya está hecho**: `soundds.duckdns.org` ya
   resuelve a `88.151.197.44`.
2. **Subir el paquete** (2 ficheros, sin tocar SkateDS):
   ```bash
   bash subir-por-sftp.sh --dry-run     # ver qué haría
   bash subir-por-sftp.sh               # subir de verdad
   ```
3. **Tú autorizas el arranque** (panel → Startup): cambiar el Startup Command a
   `bash /home/container/soundds-lanzar.sh` y reiniciar.
4. **Crear el host en Proxy Manager** para `soundds.duckdns.org` → `127.0.0.1:8210`.
5. Verificar `https://soundds.duckdns.org/api/salud`.

Detalle completo en `NEXT-STEPS.md` y `PRODUCTION-DEPLOYMENT-GUIDE.md`.

---

## Documentación completa

Consultar:
- `PRODUCTION-DEPLOYMENT-GUIDE.md` - Guía completa del despliegue
- `USER-ACTIONS.md` - Acciones manuales requeridas
- `VERIFICATION-CHECKLIST.md` - Lista de verificación

---

## Soporte

Para problemas durante el despliegue, consultar:
1. Logs en `/home/container/logs/`
2. Documentación adjunta
3. Scripts de diagnóstico disponibles

---

**Versión:** 0.22.0  
**Fecha:** 16/11/2026