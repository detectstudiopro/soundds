# SoundDS — Resumen del despliegue en OuiHeberg

**Versión:** 0.21.0  
**Fecha:** 16/11/2026  
**Estado:** Preparado para despliegue  
**Instancia:** OuiHeberg (a721612f) compartida con SkateDS

---

## Estado actual del despliegue

### ✅ Completado (preparación)
- [x] Versión 0.21.0 confirmada (commit 5b1b14f)
- [x] Backup local de datos (`~/backups_soundds/datos_unica_20261116`)
- [x] Paquete de despliegue completo y probado localmente
- [x] Scripts automatizados de despliegue y rollback
- [x] Documentación completa generada
- [x] Pruebas de convivencia con SkateDS exitosas

### ⏳ Pendiente (ejecución en producción)
- [ ] Configurar DuckDNS para `soundds.duckdns.org`
- [ ] Proporcionar acceso SSH al contenedor
- [ ] Configurar variables de entorno en OuiHeberg
- [ ] Cambiar comando de arranque
- [ ] Configurar Proxy Manager para HTTPS
- [ ] Reiniciar contenedor
- [ ] Verificar funcionalidad completa

---

## Acciones requeridas del usuario

### 1. Configuración DNS
- **Acción:** Configurar `soundds.duckdns.org` apuntando a `88.151.197.44`
- **Plataforma:** DuckDNS
- **Tiempo estimado:** 5 minutos

### 2. Proporcionar acceso
- **Acción:** Enviar credenciales SSH al agente
- **Requerido:** Host, usuario, contraseña/clave
- **Plataforma:** Panel de OuiHeberg
- **Tiempo estimado:** 2 minutos

### 3. Configuración del panel
- **Acción:** Modificar variables de entorno y comando de arranque
- **Variables:**
  ```
  SOUNDDS_HOST=0.0.0.0
  SOUNDDS_PUERTO=
  ```
- **Comando de arranque:** `bash /home/container/soundds/despliegue/inicio.sh`
- **Plataforma:** Panel de OuiHeberg
- **Tiempo estimado:** 5 minutos

### 4. Configuración Proxy Manager
- **Acción:** Crear nuevo host para `soundds.duckdns.org`
- **Backend:** `http://127.0.0.1:<puerto>`
- **SSL:** Let's Encrypt
- **Tiempo estimado:** 5 minutos

### 5. Reinicio y verificación
- **Acción:** Reiniciar contenedor y realizar pruebas
- **Plataforma:** Panel de OuiHeberg
- **Tiempo estimado:** 10 minutos

---

## Recursos del despliegue

### Scripts disponibles
- `DEPLOYMENT-SCRIPT.sh` - Despliegue automatizado
- `ROLLBACK-SCRIPT.sh` - Reversión automatizada
- `DIAGNOSTIC-CHECK.sh` - Diagnóstico de problemas
- `STATUS-CHECK.sh` - Verificación de estado
- `elegir-puerto.sh` - Selección de puerto alternativo

### Documentación
- `PRODUCTION-DEPLOYMENT-GUIDE.md` - Guía completa
- `USER-ACTIONS.md` - Acciones manuales
- `VERIFICATION-CHECKLIST.md` - Checklist de verificación
- `DEPLOYMENT.md` - Documentación oficial

---

## Parámetros técnicos

### Recursos estimados
- **RAM en reposo:** 9.1 MB
- **Tamaño del código:** ~1 MB
- **yt-dlp empaquetado:** 15 MB
- **Datos iniciales:** 2.2 MB
- **Margen de recursos:** Amplio (5 GiB RAM total)

### Puertos
- **SkateDS:** 8206 (fijo)
- **SoundDS:** 8210 (preferente) o alternativo (8215, 8220, 8225, 8901)

### Dominios
- **SkateDS:** `https://skateds.duckdns.org` (sin cambios)
- **SoundDS:** `https://soundds.duckdns.org` (nuevo)

---

## Pruebas realizadas

### Pruebas locales (completadas)
- [x] 65/65 pruebas unitarias superadas
- [x] Convivencia con SkateDS (detección y supervisión)
- [x] Recuperación automática tras caída
- [x] Selección de puertos alternativos
- [x] Endpoint de salud público

### Pruebas de producción (pendientes)
- [ ] Acceso HTTPS
- [ ] Funcionalidad completa
- [ ] Persistencia tras reinicio
- [ ] Recursos reales
- [ ] Múltiples usuarios

---

## Riesgos y consideraciones

### Riesgos bajos
- **Consumo de recursos:** Mínimo (9.1 MB RAM)
- **Impacto en SkateDS:** Nulo (procesos independientes)
- **Disco:** Crecerá con biblioteca de música

### Riesgos medios
- **Puertos ocupados:** Solución con script alternativo
- **Certificado HTTPS:** Requiere configuración manual
- **DNS propagación:** Puede tardar hasta 60 minutos

### Contingencias
- **Rollback inmediato:** Script disponible y probado
- **SkateDS protegido:** Ningún paso afecta a su funcionamiento
- **Backups:** Configuración y datos respaldados

---

## Próximos pasos

### Inmediatos (con autorización)
1. Ejecutar `DEPLOYMENT-SCRIPT.sh` en el contenedor
2. Realizar configuraciones manuales (DNS, Proxy Manager)
3. Reiniciar y verificar

### Post-despliegue
1. Realizar pruebas funcionales completas
2. Documentar resultados reales
3. Actualizar estado del proyecto
4. Continuar con desarrollo de funciones pendientes (Etapa 3)

---

## Contacto

Para consultas durante el despliegue:
- Consultar documentación adjunta
- Ejecutar scripts de diagnóstico
- Contactar al equipo de desarrollo con detalles específicos

---

**Última actualización:** 16/11/2026  
**Próxima acción:** Esperando credenciales SSH para iniciar despliegue