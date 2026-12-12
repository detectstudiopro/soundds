# Despliegue en producción — 27/11/2026

SoundDS pasó de **0.26.3** (lo que corría de verdad) a **0.26.17**. SkateDS
(8206) no se tocó en ningún momento: sigue respondiendo 200.

## Resumen

| | |
|---|---|
| Versión anterior (en ejecución) | 0.26.3 |
| Versión anterior (ficheros en disco) | 0.26.4 |
| Versión nueva | **0.26.17** |
| Horas | 0.26.15 ≈ 10:10 · 0.26.16 ≈ 14:15 · 0.26.17 ≈ 15:40 (reinicios hechos por Albert desde el panel) |
| Método | SFTP (puerto 2022): paquete + los ficheros que cambian, copiados sobre `/soundds/` |
| SkateDS | intacto (HTTP 200 comprobado antes y después de cada reinicio) |
| Datos | intactos: 8 usuarios (2 admin), 3 listas, 46 canciones, 12 letras |

## Copias de seguridad

- `~/backups_soundds/prod-20261127-0.26.3/` — copia completa de los datos de
  producción tomada **antes** de instalar nada: `soundds.db` + `.wal` +
  `.shm`, `usuarios.json`, `consentimientos.json`, `smtp.json`, las 12 letras
  y `RESTAURAR.md` con el procedimiento paso a paso y el SHA-256 de cada
  fichero (`sha256.txt`, verificado).
- En el servidor queda también el paquete anterior en
  `/soundds/despliegue/backups_soundds/paquete-anterior.tar.gz` (lo renombra
  el script de subida antes de sobrescribir).
- En este equipo están todos los paquetes anteriores
  (`despliegue/soundds-paquete-0.26.*.tar.gz`), así que volver a una versión
  anterior es cuestión de subir sus ficheros.

## Verificación hecha

| Comprobación | Resultado |
|---|---|
| `GET /api/salud` | `{"ok": true, "version": "0.26.17", "bd": "ok"}` |
| HTML servido | HTTP 200, `app.js?v=0.26.17` |
| Endpoints sin sesión (`/api/listas`, `/api/perfil`, `/api/usuarios`, `/api/admin/estado`) | 401, no 500 |
| Estáticos (`/`, `js/app.js`, `js/i18n.js`, `css/soundds.css`, `manifest`) | 200 |
| SkateDS | HTTP 200 |
| Datos de usuarios | 8 cuentas, mismas que antes (admin, albert + 6 pro) |
| Letras | 12 ficheros, mismos tamaños |
| Suite de pruebas | 471 en verde (`tests/correr_suite.sh`, un proceso por fichero) |
| Hashes de los ficheros subidos | idénticos a los locales (comprobado descargándolos de vuelta) |

## Incidencia pendiente de comprobar por Albert

Las comprobaciones con sesión (entrar, reproducir, crear listas, importar,
«Preparar propuestas») no las puedo hacer yo: **no tengo la clave de
administrador de producción** y el servidor solo admite SFTP, sin shell.
Albert las hizo en su navegador durante la revisión y dio el visto bueno a
cada versión.

## Notas

- El reinicio **no** lo puedo ejecutar: no hay SSH (`exec request failed on
  channel 0`), solo SFTP. Lo pulsa Albert desde el panel.
- Los paquetes nunca llevan `datos/`, base de datos, audio ni credenciales.
---

# Etapa 1.x — arrancada el 28/11/2026

**Estado:** la base visual y la experiencia de inicio ya están en producción
(0.26.26 → 0.26.29, pendientes de UN reinicio). SkateDS intacto.

## Lo que ya funciona

| Pieza | Dónde está |
|---|---|
| Sistema de diseño (tokens, componentes) | `css/soundds-1x.css` |
| Inicio 1.x con datos reales | `#inicio-1x` + `pintarInicio1x()` en `js/app.js` |
| LAVA real (WebGL, 3 vistas, clic para cambiar) | `js/lava-gl.js` (con `js/lava.js` de reserva) |
| Biblioteca, Favoritos, Tu música, Listas, Buscador, Experiencia, Resumen, Hitos, fichas de artista/álbum | hojas nuevas de `css/soundds-1x.css` |

## Cómo se prueba

```bash
SOUNDDS_DATOS=/tmp/vista-local SOUNDDS_HOST=127.0.0.1 \
SOUNDDS_ADMIN_CLAVE='Albert-2026' python3 servidor.py 8990
```

## Reglas que se siguen respetando

- Producción no se toca sin la autorización de Albert.
- SkateDS y LibraryDS, intactos.
- Presupuesto 0 €: WebGL a pelo, sin librerías ni servicios de pago.
- La pantalla bloqueada y CarPlay no se tocan.
- Los datos existentes (usuarios, listas, biblioteca, historial) no se migran
  ni se borran.
