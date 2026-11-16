# SoundDS — Guía de despliegue en producción (OuiHeberg)

**Versión:** 0.21.1  
**Fecha:** 16/11/2026  
**Estado:** Preparado para despliegue

---

## Resumen ejecutivo

Este documento guía el despliegue de SoundDS v0.21.1 en la instancia OuiHeberg compartida con SkateDS. El despliegue crea una aplicación independiente con su propio proceso, puerto, datos y dominio, sin afectar a SkateDS existente.

- **Objetivo:** SoundDS accesible en `https://soundds.duckdns.org`
- **Puerto preferente:** 8210 (alternativas: 8215, 8220, 8225, 8901)
- **Directorio:** `/home/container/soundds/`
- **Dominio:** `soundds.duckdns.org` (requiere configuración manual)

---

## Requisitos previos

### Acceso necesario
- **SSH al contenedor:** Host, usuario y contraseña/clave
- **Panel de OuiHeberg:** Acceso para modificar variables de entorno y comandos de arranque
- **DuckDNS:** Control sobre el registro `soundds.duckdns.org`
- **Proxy Manager:** Acceso para configurar nuevo dominio

### Recursos disponibles
- **Instancia:** a721612f (UUID: a721612f-88db-4569-bc9d-02f9ed7a4993)
- **Nodo:** GAME08-DC04
- **Recursos:** 5 GiB RAM, 15 GiB disco, 4 vCPU
- **Imagen Docker:** ghcr.io/parkervcp/yolks:python_3.13

---

## Flujo de despliegue

### Fase 1: Preparación (tú)
1. ~~**Configurar DuckDNS**~~ → **ya está hecho**: `soundds.duckdns.org`
   resuelve a `88.151.197.44` (verificado el 16/11/2026).
2. **Proporcionar acceso**: la instancia da **solo SFTP**
   (`gm08-dc04.ouiheberg.com:2022`, usuario `f5suqrs7.a721612f`), que deja
   ficheros pero no ejecuta. Para el resto, acceso al panel de OuiHeberg.

### Fase 2: Despliegue (agente, por SFTP)
1. **Verificar entorno** (solo lectura, ya hecho)
   - Puerto 2022 abierto; DNS correcto; `skateds.duckdns.org` responde 200
   - `soundds.duckdns.org` da error TLS: **falta el host de Proxy Manager**
2. **Transferir dos ficheros** con `bash despliegue/subir-por-sftp.sh`
   - `soundds-paquete.tar.gz` → `/home/container/`
   - `soundds-lanzar.sh` → `/home/container/`
   - No se copia `datos/`: producción arranca con el suyo propio.
3. **Arranque**: lo autorizas tú en el panel (Fase 2b). El script
   `soundds-lanzar.sh` descomprime el paquete y delega en
   `despliegue/inicio.sh`, que arranca SkateDS igual que ahora y SoundDS además.
4. **Verificar**: `bash despliegue/comprobar.sh` (procesos, puertos, salud).

### Fase 2b: Arranque (tú, en el panel — requiere autorización)
- Variables: `SOUNDDS_HOST=0.0.0.0` · `SOUNDDS_PUERTO=` (vacío → 8210)
- Startup Command: `bash /home/container/soundds-lanzar.sh`
- Reiniciar el contenedor y **guardar la clave de administrador** que se
  imprime una sola vez en la consola.

### Fase 3: Configuración pública (tú)
1. **Configurar Proxy Manager**
   - Nuevo host para `soundds.duckdns.org`
   - Backend `http://127.0.0.1:8210`
   - SSL con Let's Encrypt
   - **Después** de que SoundDS escuche: así Let's Encrypt valida sin problemas

2. **Verificar acceso**
   - `curl -s https://soundds.duckdns.org/api/salud`
   - Realizar pruebas funcionales

---

## Scripts proporcionados

### 1. DEPLOYMENT-SCRIPT.sh
Script principal de despliegue:
- Verificaciones previas
- Transferencia de archivos
- Configuración de entorno
- Reinicio del contenedor
- Verificaciones post-despliegue

Uso:
```bash
bash DEPLOYMENT-SCRIPT.sh [dry-run]
```

### 2. ROLLBACK-SCRIPT.sh
Script de reversión:
- Detiene SoundDS
- Restaura arranque original
- Elimina configuración
- Verifica SkateDS

Uso:
```bash
bash ROLLBACK-SCRIPT.sh [dry-run]
```

### 3. elegir-puerto.sh
Script de selección de puerto:
- Prueba puertos en orden: 8210, 8215, 8220, 8225, 8901
- Guarda puerto elegido en `puerto.txt`

### 4. subir-por-sftp.sh — EL QUE SE USA CON SFTP
Subida del paquete sin acceso de shell:
- Sube **dos ficheros** (`soundds-paquete.tar.gz` y `soundds-lanzar.sh`)
- Deja una copia anterior en `backups_soundds/`
- Verifica el tamaño remoto contra el local
- La contraseña se pasa por variable de entorno; **no se guarda en ningún sitio**
- Tiene `--dry-run`

Uso:
```bash
bash subir-por-sftp.sh --dry-run
SOUNDDS_SFTP_CLAVE='...' bash subir-por-sftp.sh
```

### 5. soundds-lanzar.sh — el Startup Command del panel
- Descomprime el paquete **solo la primera vez** (nunca sobre una instalación
  ya hecha, para no pisar datos)
- Delega en `despliegue/inicio.sh`
- Si algo falla, deja SkateDS intacto y lo cuenta en `logs/soundds.log`

### 6. comprobar.sh / STATUS-CHECK.sh
Scripts de verificación:
- Muestran procesos activos
- Verifican puertos abiertos
- Comprueban salud de servicios

---

## Acciones manuales requeridas

### 1. Configuración DNS (DuckDNS) — YA ESTÁ HECHA
- **Dominio:** `soundds.duckdns.org`
- **IP:** `88.151.197.44`
- **Estado:** resuelve correctamente (verificado el 16/11/2026). Nada que hacer.

### 2. Configuración Proxy Manager
- **Dominio:** `soundds.duckdns.org`
- **Backend:** `http://127.0.0.1:<puerto>`
- **SSL:** Let's Encrypt
- **Force SSL:** Activado
- **WebSockets:** Activado

### 3. Variables de entorno (OuiHeberg Panel)
```
SOUNDDS_HOST=0.0.0.0
SOUNDDS_PUERTO=
```

### 4. Comando de arranque (OuiHeberg Panel)
```
bash /home/container/soundds-lanzar.sh
```
(`soundds-lanzar.sh` abre el paquete y llama a `despliegue/inicio.sh`, que es
quien arranca los dos servicios.)

### 5. Reinicio de contenedor
- Ejecutar mediante panel de OuiHeberg
- Esperar 1-2 minutos para completar
- **Guardar la clave de administrador** que se imprime una sola vez en la consola

### 6. Orden recomendado

1. Subir el paquete por SFTP
2. Cambiar el Startup Command y **reiniciar** → SoundDS escucha en el 8210
3. Comprobar la salud dentro del contenedor
4. **Entonces** crear el host de Proxy Manager y pedir el certificado

> Crear el host antes de que SoundDS escuche puede hacer fallar la validación
> de Let's Encrypt.

---

## Verificación funcional

### Pruebas mínimas requeridas
1. Acceso HTTPS a SoundDS
2. Login con admin y la clave del primer arranque (no es la de casa)
3. Búsqueda y reproducción de una canción
4. Creación de una lista privada
5. Verificación de que SkateDS sigue funcionando

### Pruebas completas (recomendado)
- Todas las funciones descritas en VERIFICATION-CHECKLIST.md
- Pruebas de persistencia tras reinicio
- Pruebas de caída y recuperación

---

## Monitoreo y mantenimiento

### Logs
- **SoundDS:** `/home/container/logs/soundds.log`
- **SkateDS:** `/home/container/logs/skateds.log`

### Supervisión
- **Salud:** `https://soundds.duckdns.org/api/salud`
- **Procesos:** `ps aux | grep python`
- **Puertos:** `ss -ltn | grep 8210` (o puerto usado)

### Recursos
- **RAM:** ~9 MB en reposo (medido localmente)
- **Disco:** Crecerá con biblioteca de música y letras
- **CPU:** Mínimo, solo durante operaciones de búsqueda

---

## Clave de administrador en producción (leer antes de la primera entrada)

**Producción arranca con `datos/` nuevo**, no con el de casa. La primera vez
que el servidor no encuentra ningún usuario, crea `admin` con una clave
**aleatoria** y la imprime **una sola vez** en la consola (`servidor.py`).
Después solo se guarda el hash: no hay forma de volver a leerla.

Dónde buscarla: panel de OuiHeberg → contenedor `a721612f` → pestaña
**Console** (o el registro de arranque). Aparece en un bloque como este:

```
==============================================================
  SoundDS — usuario administrador creado
  usuario: admin
  clave:   <clave aleatoria de 14 caracteres>
  Guárdala: no se volverá a mostrar. Cámbiala al entrar.
==============================================================
```

Consecuencias prácticas:

- La clave de casa (`XqjPVnI9fj8vQ`) **no funciona** en producción. Es
  deliberate: cada instancia tiene su propio administrador y su propio secreto.
- Nada más entrar, cámbiala desde la app (Perfil → cambiar clave) y guárdala
  en tu gestor de contraseñas.
- Como la consola del panel guarda el histórico, **no la borres ni reinicies
  el contenedor sin haberla copiado**.

### Clave de administrador perdida

Si se perdió y ya no hay nadie que pueda entrar, el procedimiento seguro es
recrear el administrador con los datos intactos:

1. Parar SoundDS (sin tocar SkateDS): `kill $(cat /home/container/soundds/soundds.pid)`.
2. Copia de seguridad de los datos: `cp -a /home/container/soundds/datos /home/container/backups_soundds/datos_antes_admin_$(date +%Y%m%d_%H%M%S)`.
3. Borrar **solo** el administrador perdido de `datos/usuarios.json`
   (dejando el resto de usuarios y listas intactos).
4. Arrancar SoundDS: al no quedar usuarios, generará administrador y clave
   nuevos, y los mostrará en la consola.
5. Entrar con esa clave, cambiarla y restaurar desde el panel de administración
   los roles de los demás usuarios.

**No es necesario borrar la base de datos**: biblioteca, listas e historial
siguen en `datos/soundds.db`.

---

## Solución de problemas

### Problemas comunes
1. **SoundDS no arranca**
   - Revisar logs: `tail -n 50 /home/container/logs/soundds.log`
   - Verificar puerto: `ss -ltn | grep <puerto>`
   - Probar puerto alternativo: `bash /home/container/soundds/despliegue/elegir-puerto.sh`

2. **HTTPS no funciona**
   - Verificar certificado en Proxy Manager
   - Comprobar que DuckDNS ha propagado
   - Revisar configuración de Force SSL

3. **No recuerdo la clave de administrador**
   - Ver la sección «Clave de administrador perdida» de esta misma guía.

4. **SkateDS no funciona**
   - Ejecutar rollback inmediatamente
   - Restaurar arranque original: `/usr/local/bin/python /home/container/app.py`
   - Reiniciar contenedor

### Recuperación
- **Rollback:** `bash ROLLBACK-SCRIPT.sh`
- **Backup de datos:** `/home/container/backups_soundds/`
- **Backup de configuración:** Realizado antes de despliegue

---

## Documentación adicional

### Archivos generados
- `despliegue/ETAPA2-DESPLEGUE.md`: Registro del despliegue
- `despliegue/USER-ACTIONS.md`: Acciones manuales requeridas
- `despliegue/VERIFICATION-CHECKLIST.md`: Lista de verificación
- `docs/DEPLOYMENT.md`: Documentación del despliegue en producción

### Estado del proyecto
- **Versión:** 0.21.1
- **Funcionalidades:** Autenticación, reproducción, listas, importación, novedades
- **Pendientes:** Rediseño visual, funciones avanzadas, optimizaciones móviles

---

## Contacto y soporte

Para problemas durante el despliegue:
1. Consultar los logs de ambos servicios
2. Verificar checklist de verificación
3. Ejecutar scripts de diagnóstico
4. Contactar al agente con detalles específicos del error

---

**¡Listo para despliegue!** 🚀

Una vez completados los pasos manuales, el agente ejecutará el despliegue automático y guiará la verificación final.