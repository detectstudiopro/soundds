# SoundDS — Checklist de verificación para despliegue en OuiHeberg

Usa esta lista para verificar cada paso del despliegue y asegurarte de que todo funciona correctamente.

---

## ✅ Pre-despliegue (hecho por el agente)

- [x] Versión confirmada: 0.21.1 (commit 1395e1a)
- [x] Backup local de datos: `~/backups_soundds/datos_unica_20261116`
- [x] Paquete de despliegue completo y probado
- [x] Scripts de inicio y rollback listos
- [x] Documentación actualizada

---

## 🔧 Configuración requerida (tú)

### DNS y Proxy Manager
- [x] **DuckDNS:** `soundds.duckdns.org` apunta a `88.151.197.44` (ya resuelve, comprobado 16/11/2026)
- [ ] **Proxy Manager:** Nuevo host configurado para `soundds.duckdns.org`
  - Backend: `http://127.0.0.1:8210`
  - SSL: Let's Encrypt
  - Force SSL: Activado
  - WebSockets: Activado
  - Estado actual: **no existe** (`https://soundds.duckdns.org` da error TLS)

### Variables de entorno (OuiHeberg Panel)
- [ ] `SOUNDDS_HOST=0.0.0.0`
- [ ] `SOUNDDS_PUERTO=` (vacío)

### Línea de arranque (OuiHeberg Panel)
- [ ] Cambiado a: `bash /home/container/soundds-lanzar.sh`

---

## 🚀 Despliegue (agente)

- [ ] Acceso SSH al contenedor verificado
- [ ] Puerto 8210 comprobado (o alternativo elegido)
- [ ] Acceso SFTP verificado (puerto 2022 abierto)
- [ ] `soundds-paquete.tar.gz` subido a `/home/container/`
- [ ] `soundds-lanzar.sh` subido a `/home/container/`
- [ ] SkateDS intacto: sin leer, sin mover, sin parar
- [ ] Startup Command cambiado a `bash /home/container/soundds-lanzar.sh`
- [ ] Variables `SOUNDDS_HOST=0.0.0.0` y `SOUNDDS_PUERTO=` puestas
- [ ] Contenedor reiniciado
- [ ] Clave de administrador del primer arranque **guardada**
- [ ] SoundDS responde dentro del contenedor (`http://127.0.0.1:8210/api/salud`)

---

## ✅ Verificación inicial (tú)

### Acceso básico
- [ ] `https://soundds.duckdns.org` carga correctamente
- [ ] `https://skateds.duckdns.org` sigue funcionando
- [ ] Certificado HTTPS válido (icono de candado en el navegador)

### Salud del servicio
- [ ] `https://soundds.duckdns.org/api/salud` devuelve: `{"ok":true,"version":"0.21.1","bd":"ok"}`

---

## 🎯 Funcionalidad completa (tú)

### Autenticación y usuarios
- [ ] Página de login aparece correctamente
- [ ] Login con admin funciona con la clave del primer arranque (del log del contenedor; no es la de casa)
- [ ] Crear nuevo usuario funciona
- [ ] Roles (admin, usuario, invitado) funcionan correctamente

### Búsqueda y reproducción
- [ ] Buscador aparece y es usable
- [ ] Búsqueda de canciones devuelve resultados
- [ ] Reproducción de canciones funciona (carátula, controles)
- [ ] Cambio de canción en la cola funciona
- [ ] Pausa/reanudar funciona
- [ ] Stop funciona

### Biblioteca y listas
- [ ] Biblioteca muestra canciones guardadas
- [ ] "Añadir a lista" funciona desde resultados y biblioteca
- [ ] Crear nueva lista funciona
- [ ] Listas privadas y familiares funcionan
- [ ] Editar listas (añadir/eliminar canciones) funciona

### Características avanzadas
- [ ] Importación de listas (Deezer/M3U/texto) funciona
- [ ] Historial de reproducción se actualiza
- [ ] Estadísticas se muestran correctamente
- [ ] Sistema de novedades aparece
- [ ] Carrusel en la página de inicio funciona

### Persistencia
- [ ] Cerrar y volver a abrir sesión mantiene los datos
- [ ] Reiniciar el contenedor no pierde datos
- [ ] Listas y biblioteca persisten después de reinicio

---

## 🔄 Pruebas de resistencia (tú)

### Caída y recuperación
- [ ] Matar proceso de SoundDS (`kill -9`) y verificar que se reinicia automáticamente
- [ ] Verificar que SkateDS no se ve afectado por la caída de SoundDS
- [ ] Volver a matar SoundDS varias veces para confirmar recuperación consistente

### Carga
- [ ] Probar con múltiples usuarios simultáneos
- [ ] Probar con muchas canciones en la cola
- [ ] Probar importación de listas grandes

---

## 📊 Recursos (agente)

- [ ] RAM utilizada por SoundDS en reposo: ______ MB
- [ ] RAM utilizada por SoundDS bajo carga: ______ MB
- [ ] Disco utilizado por SoundDS: ______ MB
- [ ] CPU utilizada por SoundDS: ______ %

---

## 🚨 Problemas comunes y soluciones

### Problema: SoundDS no arranca
- **Solución:** Revisar logs en `/home/container/logs/soundds.log`
- **Comando SSH:** `ssh $USER@$HOST "tail -n 50 /home/container/logs/soundds.log"`

### Problema: Puerto ocupado
- **Solución:** Ejecutar script de elección de puerto
- **Comando SSH:** `ssh $USER@$HOST "bash /home/container/soundds/despliegue/elegir-puerto.sh"`

### Problema: HTTPS no funciona
- **Solución:** Verificar configuración de Proxy Manager
- **Comprobar:** Certificado Let's Encrypt generado correctamente

### Problema: SkateDS no funciona
- **Solución:** Ejecutar rollback inmediatamente
- **Acción:** Restaurar arranque original y reiniciar contenedor

---

## 📝 Documentación final

Una vez completadas todas las verificaciones, el agente actualizará:
- [ ] `docs/DEPLOYMENT.md` con detalles del despliegue
- [ ] `docs/SOUNDDS-ESTADO.md` con estado actual del proyecto
- [ ] `CHANGELOG.md` con registro del despliegue v0.21.1

---

## ✅ Estado final

- [ ] SoundDS v0.21.1 operativo en HTTPS
- [ ] SkateDS funcionando sin interrupciones
- [ ] Todos los tests funcionales superados
- [ ] Documentación actualizada
- [ ] Procedimiento de rollback documentado y probado

**¡Felicidades! SoundDS está desplegado y listo para uso!** 🎉