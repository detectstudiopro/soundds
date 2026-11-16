# SoundDS — Documentación del despliegue en producción

**Versión:** 0.22.0  
**Fecha:** 16/11/2026  
**Estado:** Preparado para despliegue  
**Instancia:** OuiHeberg (a721612f) compartida con SkateDS

---

## Resumen

Este documento detalla el despliegue de SoundDS v0.22.0 en la instancia OuiHeberg. SoundDS se ejecuta como aplicación independiente junto a SkateDS, compartiendo recursos pero con procesos, puertos, datos y configuración completamente separados.

- **Dominio:** `https://soundds.duckdns.org`
- **Puerto interno:** 8210 (o alternativo)
- **Directorio:** `/home/container/soundds/`
- **Arranque:** Supervisado por script `inicio.sh`

---

## Arquitectura de despliegue

### Componentes
```
┌─────────────────────────────────────────────────────────────┐
│                     Instancia OuiHeberg                    │
│  ┌─────────────────────┐    ┌─────────────────────────┐   │
│  │      SkateDS        │    │        SoundDS         │   │
│  │                     │    │                         │   │
│  │ - Proceso: Python   │    │ - Proceso: Python       │   │
│  │ - Puerto: 8206     │    │ - Puerto: 8210          │   │
│  │ - Datos: /app/      │    │ - Datos: /soundds/datos/│   │
│  │ - Dominio: skateds  │    │ - Dominio: soundds      │   │
│  │                     │    │                         │   │
│  └─────────────────────┘    └─────────────────────────┘   │
│           │                           │                    │
│           │                           │                    │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              Proxy Manager (OuiPanel)                   │   │
│  │ - skateds.duckdns.org → 127.0.0.1:8206                 │   │
│  │ - soundds.duckdns.org → 127.0.0.1:8210                 │   │
│  └─────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

### Convivencia
- **Procesos independientes:** Un fallo de SoundDS no afecta a SkateDS
- **Recursos compartidos:** RAM y CPU compartidos (4 vCPU, 5 GiB RAM)
- **Datos separados:** Bases de datos y usuarios independientes
- **Logs separados:** `/home/container/logs/skateds.log` y `/home/container/logs/soundds.log`

---

## Despliegue técnico

### Requisitos del servidor
- **Python 3.13:** Disponible en imagen `ghcr.io/parkervcp/yolks:python_3.13`
- **Dependencias:** Ninguna externa (todo en biblioteca estándar)
- **yt-dlp:** Empaquetado en `motor/yt_dlp/` (15 MB, licencia Unlicense)
- **Almacenamiento:** Datos en `/home/container/soundds/datos/`

### Arranque y supervisión
```bash
# Script de arranque
bash /home/container/soundds/despliegue/inicio.sh

# Variables de entorno
SOUNDDS_HOST=0.0.0.0
SOUNDDS_PUERTO=          # vacío para usar puerto.txt o 8210
```

### Características técnicas
- **Escucha en 0.0.0.0:** Permite acceso desde proxy
- **SIGTERM:** Cierre ordenado al recibir señal de Pterodactyl
- **Supervisión automática:** Recuperación tras caídas
- **Endpoint de salud:** `/api/salud` para monitorización

---

## Configuración de dominio y HTTPS

### DNS (DuckDNS)
- **Dominio:** `soundds.duckdns.org`
- **IP:** `88.151.197.44` (proxy compartido de OuiHeberg)
- **Propagación:** 0-60 minutos

### Proxy Manager (OuiPanel)
- **Configuración:**
  - Dominio: `soundds.duckdns.org`
  - Backend: `http://127.0.0.1:<puerto>`
  - SSL: Let's Encrypt
  - Force SSL: Activado
  - WebSockets: Activado

### Verificación HTTPS
```bash
curl -k -s https://soundds.duckdns.org/api/salud
# Esperado: {"ok":true,"version":"0.22.0","bd":"ok"}
```

---

## Procedimiento de despliegue

### Paso 1: Preparación
1. ~~Configurar DuckDNS~~ → **ya está**: `soundds.duckdns.org` resuelve a
   `88.151.197.44` (comprobado el 16/11/2026).
2. Acceso al contenedor: **solo SFTP** (`gm08-dc04.ouiheberg.com:2022`,
   usuario `f5suqrs7.a721612f`). SFTP deja ficheros: no ejecuta ni descomprime.
3. Backup local de los datos de SoundDS: `~/backups_soundds/datos_unica_20261116`.

### Paso 2: Transferencia (por SFTP, dos ficheros)

```bash
bash despliegue/subir-por-sftp.sh --dry-run   # ver qué haría, sin subir nada
bash despliegue/subir-por-sftp.sh             # subir
```

Sube, y nada más:

| Fichero local | Destino |
|---|---|
| `soundds-paquete.tar.gz` (21 MB, 1.103 ficheros, sin `datos/` ni `.git`) | `/home/container/soundds-paquete.tar.gz` |
| `despliegue/lanzar.sh` | `/home/container/soundds-lanzar.sh` |

Deja una copia anterior en `backups_soundds/` y verifica el tamaño subido.
**No lee, no mueve y no para SkateDS.**

> El paquete se genera con:
> `tar -czf soundds-paquete.tar.gz -T lista.txt` (lista sin `.git`, `datos/`,
> `__pycache__`, `.DS_Store`). Está **probado arrancando** desde una carpeta
> vacía: crea su `datos/` y responde `{"ok":true,"version":"0.22.0","bd":"ok"}`.

### Paso 3: Configuración (panel de OuiHeberg → Startup)
1. Variables: `SOUNDDS_HOST=0.0.0.0` · `SOUNDDS_PUERTO=` (vacío → 8210).
2. Startup Command, de `/usr/local/bin/python /home/container/app.py` a
   `bash /home/container/soundds-lanzar.sh`.
   Ese script descomprime el paquete (solo la primera vez) y delega en
   `despliegue/inicio.sh`, que arranca SkateDS igual que ahora y SoundDS además.
3. Proxy Manager: host nuevo para `soundds.duckdns.org` → `http://127.0.0.1:8210`
   con Let's Encrypt, Force SSL y Websockets activados. **No tocar**
   `skateds.duckdns.org`.

### Paso 4: Reinicio y verificación
1. Reiniciar contenedor.
2. **Guardar la clave de administrador** que se imprime una sola vez en la
   consola (producción arranca con `datos/` nuevo: no es la de casa).
3. Verificar salud de ambos servicios y realizar pruebas funcionales.
4. Comprobar que `https://skateds.duckdns.org` sigue respondiendo 200.

---

## Verificación funcional

### Pruebas mínimas
- [ ] Acceso HTTPS a SoundDS
- [ ] Login con admin usando la clave del **primer arranque** (ver «Clave de
      administrador en producción» más abajo: NO es la de casa)
- [ ] Búsqueda y reproducción de canciones
- [ ] Creación de listas privadas
- [ ] SkateDS sigue funcionando

### Pruebas completas
- [ ] Todas las funciones descritas en VERIFICATION-CHECKLIST.md
- [ ] Persistencia tras reinicio
- [ ] Recuperación tras caídas
- [ ] Múltiples usuarios simultáneos

---

## Monitoreo y mantenimiento

### Endpoints de salud
```bash
# SoundDS
curl -s https://soundds.duckdns.org/api/salud

# SkateDS (ejemplo, ruta puede variar)
curl -s https://skateds.duckdns.org/api/estado
```

### Logs
```bash
# SoundDS
tail -f /home/container/logs/soundds.log

# SkateDS
tail -f /home/container/logs/skateds.log
```

### Recursos
```bash
# Procesos activos
ps aux | grep python

# Puertos abiertos
ss -ltn | grep -E "8206|8210"

# Uso de RAM
free -h
```

---

## Recuperación y rollback

### Script de rollback
```bash
# Ejecutar en el contenedor
bash /home/container/soundds/despliegue/rollback.sh
```

### Pasos manuales de rollback
1. Detener SoundDS: `kill -9 $(cat /home/container/soundds/soundds.pid)`
2. Restaurar arranque original: `/usr/local/bin/python /home/container/app.py`
3. Reiniciar contenedor
4. Verificar SkateDS

### Copias de seguridad
- **Configuración:** `/home/container/backups_soundds/`
- **Datos de SoundDS:** `/home/container/soundds/datos/` (opcionalmente respaldado)

---

## Estado actual del proyecto

### Versión 0.22.0
- **Funcionalidades implementadas:**
  - Autenticación y roles con aislamiento por usuario
  - Búsqueda y reproducción streaming
  - Biblioteca y listas privadas/familiares
  - Importación de listas (Deezer, M3U, texto)
  - Historial y estadísticas
  - Sistema de novedades
  - Carrusel en página de inicio
  - Reproducción con carátula, ecualizador y karaoke

- **Pruebas:** 65/65 superadas localmente

### Pendientes
- Rediseño visual completo
- Color dinámico
- Muestras de 10 segundos
- Control de velocidad y tono
- Fichas de artista y álbum
- Cola multidispositivo
- Listas inteligentes
- Radio por internet
- Integración Last.fm
- Importación desde Spotify/YouTube Music/Apple Music
- Audio con pantalla bloqueada
- AirPlay

---

## Documentación relacionada

- [despliegue/ETAPA2-DESPLEGUE.md](../despliegue/ETAPA2-DESPLEGUE.md) - Registro del despliegue
- [despliegue/USER-ACTIONS.md](../despliegue/USER-ACTIONS.md) - Acciones manuales requeridas
- [despliegue/VERIFICATION-CHECKLIST.md](../despliegue/VERIFICATION-CHECKLIST.md) - Lista de verificación
- [despliegue/PRODUCTION-DEPLOYMENT-GUIDE.md](../despliegue/PRODUCTION-DEPLOYMENT-GUIDE.md) - Guía completa
- [CHANGELOG.md](../CHANGELOG.md) - Registro de cambios
- [INVESTIGACION.md](../INVESTIGACION.md) - Investigación de funciones

---

## Soporte

Para problemas durante o después del despliegue:
1. Revisar logs de ambos servicios
2. Consultar checklist de verificación
3. Ejecutar scripts de diagnóstico
4. Contactar con el equipo de desarrollo con detalles específicos del error

---

**Última actualización:** 16/11/2026  
**Próximos pasos:** Continuar con desarrollo de funciones pendientes (Etapa 3)