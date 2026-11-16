# SoundDS — Guía de despliegue en producción (OuiHeberg)

**Versión:** 0.22.0  
**Fecha:** 16/11/2026  
**Estado:** Preparado para despliegue

---

## Resumen ejecutivo

Este documento guía el despliegue de SoundDS v0.22.0 en la instancia OuiHeberg compartida con SkateDS. El despliegue crea una aplicación independiente con su propio proceso, puerto, datos y dominio, sin afectar a SkateDS existente.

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

## Administrador de SoundDS en producción (requisito de cierre)

SoundDS tiene **su propio administrador**, que no tiene nada que ver con el
usuario SFTP de OuiHeberg ni con SkateDS: es un usuario dentro de la base de
datos de SoundDS, con rol `admin`, y **no concede acceso al sistema operativo**.
Solo entra por la web, como cualquier otro usuario de la aplicación.

**Producción arranca con `datos/` nuevo**, no con el de casa: la clave de casa
(`XqjPVnI9fj8vQ`) no funciona allí.

### Crearlo sin que la clave pase por ningún chat (recomendado)

Panel de OuiHeberg → contenedor `a721612f` → **Startup → variables de entorno**:

| Variable | Valor | Para qué |
|---|---|---|
| `SOUNDDS_ADMIN_CLAVE` | la que tú escribas | clave del administrador la primera vez |
| `SOUNDDS_ADMIN_USUARIO` | `admin` (u otro nombre) | nombre del administrador |

Reglas importantes:

- Se usa **solo en el primer arranque**, cuando `datos/` está vacío. Después
  el administrador ya existe y la variable se ignora.
- El servidor **nunca la imprime ni la escribe en ningún registro**. En la
  consola aparece solo:
  `SoundDS — administrador creado con la clave de SOUNDDS_ADMIN_CLAVE`
  (sin el valor). Está comprobado por prueba automática.
- Se guarda como hash con sal (PBKDF2-HMAC-SHA256): en `usuarios.json` no hay
  ninguna clave en texto claro.
- **Después de la primera entrada, cambia la clave desde la app** (Perfil →
  cambiar clave) y guárdala en tu gestor de contraseñas. A partir de ahí puedes
  borrar la variable del panel si quieres (el administrador ya está creado).
- Longitud recomendada: 12 caracteres o más, con números y alguna mayúscula.

> Si prefieres no escribir ninguna clave en el panel, deja las dos variables
> vacías: el servidor genera una aleatoria y la muestra **una sola vez** en la
> consola del contenedor (panel → Console). Es igual de seguro, pero depende de
> que copies esa clave antes de reiniciar.

### Verificar que el acceso administrativo funciona (sin credenciales)

```bash
bash despliegue/verificar-admin.sh https://soundds.duckdns.org
```

Comprueba, **sin necesidad de saber ninguna contraseña**:

1. que el servicio está sano y publica la versión;
2. que entrar con una clave inválida se rechaza con 401 (el acceso por
   contraseña está activo);
3. que la administración sin sesión se rechaza con 401/403 (los roles se
   cumplen de verdad, no es una pantalla que se pueda colar);
4. que `datos/usuarios.json` y compañía no están expuestos;
5. que la aplicación carga por HTTPS y el certificado cubre el dominio.

Y lo que confirmas tú, con tu clave:

1. entras en `https://soundds.duckdns.org`;
2. aparece la zona de **ADMINISTRACIÓN** (usuarios, novedades, configuración);
3. cambias la clave desde la app;
4. `https://skateds.duckdns.org` sigue igual.

**No se da el despliegue por terminado hasta que entras con tu administrador.**

### Administrador perdido (sin perder los datos)

Si un día nadie puede entrar, se recrea el administrador **sin tocar la base de
datos**: biblioteca, listas e historial siguen intactos.

1. Parar SoundDS (sin tocar SkateDS):
   `kill $(cat /home/container/soundds/soundds.pid)`
2. Copia de seguridad de los datos:
   `cp -a /home/container/soundds/datos /home/container/backups_soundds/datos_antes_admin_$(date +%Y%m%d_%H%M%S)`
3. Borrar **solo** el administrador perdido de `datos/usuarios.json`, dejando
   el resto de usuarios y listas.
4. Poner `SOUNDDS_ADMIN_CLAVE` (o dejarla vacía para que genere una) y arrancar
   SoundDS: al no quedar usuarios, crea administrador nuevo.
5. Entrar con esa clave, cambiarla y devolver el rol de administrador a quien
   toque desde el panel de administración.

Si queda **algún** usuario con rol admin, entrar con él y crear otro desde
Administración → usuarios: ni hace falta tocar ficheros.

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
- **Versión:** 0.22.0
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