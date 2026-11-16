# SoundDS — Paquete de despliegue para OuiHeberg

Este directorio contiene todos los recursos necesarios para desplegar SoundDS v0.21.1 en una instancia OuiHeberg compartida con SkateDS.

---

## Contenido

- `inicio.sh` - Script de arranque que gestiona SoundDS y SkateDS
- `elegir-puerto.sh` - Selecciona un puerto libre para SoundDS
- `rollback.sh` - Script de reversión del despliegue
- `comprobar.sh` - Verifica el estado de los servicios
- `LEEME-DESPLEGUE.md` - Documentación general del despliegue
- `DEPLOYMENT-SCRIPT.sh` - Script principal de despliegue automatizado
- `ROLLBACK-SCRIPT.sh` - Script de reversión automatizado
- `USER-ACTIONS.md` - Acciones manuales requeridas
- `VERIFICATION-CHECKLIST.md` - Checklist de verificación
- `PRODUCTION-DEPLOYMENT-GUIDE.md` - Guía completa del despliegue

---

## Requisitos

- Instancia OuiHeberg con Python 3.13
- Acceso SSH al contenedor
- Panel de OuiHeberg para modificar variables de entorno
- Control sobre DuckDNS y Proxy Manager

---

## Despliegue rápido

1. **Configurar DuckDNS** para `soundds.duckdns.org`
2. **Ejecutar script de despliegue**:
   ```bash
   bash DEPLOYMENT-SCRIPT.sh
   ```
3. **Configurar Proxy Manager** para nuevo dominio
4. **Reiniciar contenedor** y verificar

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

**Versión:** 0.21.1  
**Fecha:** 16/11/2026