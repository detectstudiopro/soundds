# SoundDS — Próximos pasos para el despliegue (Etapa 2)

**Fecha:** 16/11/2026  
**Estado:** Preparado para ejecutar despliegue  
**Versión:** 0.21.1

---

## Resumen ejecutivo

La preparación técnica para el despliegue de SoundDS en OuiHeberg está **completada**. Todos los recursos, scripts y documentación necesarios están listos. El despliegue real requiere solo:

1. **Credenciales SSH** al contenedor
2. **Configuración manual** de DNS y Proxy Manager
3. **Reinicio del contenedor**

---

## Acciones inmediatas requeridas

### 1. Proporcionar acceso SSH (necesario ahora)
- **Qué se necesita:**
  - Host/IP del servidor (ej: `ssh-panel.ouiheberg.com`)
  - Usuario de SSH
  - Contraseña o clave privada (si usas clave, proporciona el contenido del archivo `.pem`)
- **Cómo enviarlo:** Envía estos datos de forma segura al agente
- **Tiempo estimado:** 2 minutos

### 2. Configuración manual (tú)
- **DuckDNS:** Configurar `soundds.duckdns.org` → `88.151.197.44`
- **Proxy Manager:** Nuevo host para `soundds.duckdns.org` con SSL
- **Variables de entorno:** `SOUNDDS_HOST=0.0.0.0`, `SOUNDDS_PUERTO=`
- **Comando de arranque:** `bash /home/container/soundds/despliegue/inicio.sh`
- **Tiempo estimado:** 15 minutos

### 3. Reinicio y verificación (tú)
- **Reiniciar contenedor** mediante panel de OuiHeberg
- **Probar acceso** HTTPS a SoundDS
- **Verificar** que SkateDS sigue funcionando
- **Tiempo estimado:** 10 minutos

---

## Flujo de trabajo esperado

1. **Tú proporcionas** las credenciales SSH
2. **Agente ejecuta** `DEPLOYMENT-SCRIPT.sh` (5-10 minutos)
3. **Tú configuras** DNS y Proxy Manager (15 minutos)
4. **Tú reinicias** el contenedor (2 minutos)
5. **Ambos verifican** el despliegue (10 minutos)
6. **Total:** ~30-40 minutos

---

## Scripts disponibles para el agente

Una recibidas las credenciales, el agente ejecutará:

### DEPLOYMENT-SCRIPT.sh
- Verifica acceso al contenedor
- Comprueba puerto 8210 (o elige alternativo)
- Transfiere archivos a `/home/container/soundds/`
- Configura variables de entorno
- Cambia comando de arranque
- Realiza verificaciones básicas

### ROLLBACK-SCRIPT.sh
- Detiene SoundDS
- Restaura arranque original
- Elimina configuración
- Verifica SkateDS

### DIAGNOSTIC-CHECK.sh y STATUS-CHECK.sh
- Verifican estado del despliegue
- Detectan problemas comunes
- Proporcionan información para solución

---

## Documentación para ti

### Acciones manuales
- `USER-ACTIONS.md` - Detalla cada paso que necesitas realizar
- `VERIFICATION-CHECKLIST.md` - Lista para verificar cada función

### Guías completas
- `PRODUCTION-DEPLOYMENT-GUIDE.md` - Guía completa del despliegue
- `DEPLOYMENT.md` - Documentación oficial del despliegue en producción

### Referencia rápida
- `DEPLOYMENT-SUMMARY.md` - Resumen de todo el despliegue
- `README.md` - Resumen del paquete de despliegue

---

## Qué esperar después del despliegue

### Inmediatamente después del reinicio
- SoundDS debería estar accesible en `http://<puerto>` (local)
- SkateDS debería seguir funcionando en `http://127.0.0.1:8206`
- Los logs deberían mostrar ambos servicios activos

### Después de configurar HTTPS
- SoundDS accesible en `https://soundds.duckdns.org`
- Certificado válido (icono de candado en navegador)
- Todas las funciones deberían trabajar sobre HTTPS

### Pruebas recomendadas
1. Login con admin y la clave generada en el primer arranque (está en el log
   del contenedor; no es la de casa)
2. Búsqueda y reproducción de una canción
3. Creación de una lista privada
4. Verificación de persistencia tras reinicio
5. Prueba de caída y recuperación (matar proceso de SoundDS)

---

## Posibles problemas y soluciones

### Problema común: Puerto ocupado
- **Solución:** El script `elegir-puerto.sh` automáticamente probará alternativas
- **Verificación:** `ss -ltn | grep 8210` o puerto elegido

### Problema común: HTTPS no funciona
- **Solución:** Verificar configuración de Proxy Manager y esperar a Let's Encrypt
- **Verificación:** `curl -k -s https://soundds.duckdns.org/api/salud`

### Problema grave: SkateDS no funciona
- **Solución:** Ejecutar `ROLLBACK-SCRIPT.sh` inmediatamente
- **Verificación:** `curl -s http://127.0.0.1:8206/`

---

## Soporte durante el despliegue

Si encuentras problemas:
1. Consulta la documentación adjunta
2. Ejecuta scripts de diagnóstico disponibles
3. Comunica el problema específico con detalles

El agente estará disponible para:
- Ejecutar scripts de despliegue
- Realizar verificaciones técnicas
- Ayudar con solución de problemas
- Documentar resultados

---

## Conclusión

**¡SoundDS está listo para desplegarse!** 🚀

Con las credenciales SSH, el agente ejecutará todo el despliegue técnico. Tu participación se limita a las configuraciones manuales de DNS y Proxy Manager, y al reinicio final.

Una vez desplegado, SoundDS v0.21.1 estará operativo en OuiHeberg, listo para uso y continuará evolucionando con las mejoras pendientes.

---

**Próximo paso:** Proporcionar credenciales SSH al agente para iniciar el despliegue.