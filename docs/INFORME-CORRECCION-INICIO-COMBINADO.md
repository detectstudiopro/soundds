# Corrección del arranque combinado — 25/11/2026

Estado: **implementado y probado en local; subido y verificado por SHA-256.
NO ejecutado todavía en el contenedor** (sin reinicio, sin extracción en
producción, sin tocar el Startup Command).

## 1. Los dos errores del primer arranque

| Síntoma en consola | Causa raíz | Evidencia |
|---|---|---|
| `No such file or directory` al escribir `logs/soundds.log` | La redirección apuntaba a `$AQUI/../logs` = `/home/container/soundds/logs`, carpeta que no existe | `inicio.sh` usa `$RAIZ/logs` = `/home/container/logs` (es donde están `soundds.log` y `skateds.log` en producción); el listado del contenedor no tiene `soundds/logs` |
| «no se pudo descomprimir» + «versión no identificada» | **Consecuencia del anterior**: bash resuelve la redirección **antes** de ejecutar el comando. Al fallar la redirección, `tar` no se ejecutó nunca; sin extracción no había `version.txt` nuevo que comparar | Ejecución en local del script antiguo con `logs/` inexistente: mismo mensaje y `tar` sin efecto |

**No eran dos fallos independientes.** Crear `logs/` a mano habría desbloqueado
la extracción, pero dejando el log en un sitio distinto del que usa `inicio.sh`
(seguimiento partido en dos ficheros). Se corrigió la ruta, no el síntoma.

## 2. Qué se ha corregido (`despliegue/inicio-combinado.sh`)

1. **Registro**: mismo criterio que `inicio.sh` — `$RAIZ/logs` (por omisión
   `/home/container/logs`), con respaldo a `$AQUI/../logs` y a `/tmp`; si
   ninguno es escribible, se informa solo por consola **sin** romper el arranque.
2. **Extracción**: se captura el código de salida de `tar` y se informa
   (`paquete descomprimido…` / `ERROR: tar terminó con código N`).
3. **Protección de datos**: `--exclude='./datos' --exclude='./datos/*'` (y sus
   variantes sin `./`). `tar` no borra nada por sí solo y el paquete no contiene
   `datos/` real ni `audio/`, pero la exclusión lo deja garantizado.
4. **Versión del paquete**: se lee probando `./version.txt` y `version.txt`
   (el paquete usa `./version.txt`), sin espacios ni `\r` residuales.
5. **Arranque intacto**: `exec bash "$AQUI/inicio.sh"` — el `inicio.sh` que está
   en la misma carpeta que el script, verificado idéntico al desplegado
   (SHA-256 `fcd6cabb7389c528441422d8b6f15853d50a96ae91f9f268bb6b849e821641b2`),
   que arranca SkateDS en 8206 y SoundDS en 8210 con supervisión de ambos.

## 3. Pruebas en local (hechas, no simuladas)

Sandbox con la estructura real del contenedor y un paquete de prueba que
**incluye `./datos/soundds.db` a propósito**:

| Comprobación | Resultado |
|---|---|
| `bash -n` (sintaxis) | OK |
| Extracción del paquete | OK: `version.txt` 0.25.8 → 0.26.1, `servidor.py` y `css/` actualizados |
| `datos/soundds.db` del destino | **intacto** (`MARCA-DATOS-ORIGINAL`) |
| Log | creado en `$RAIZ/logs/soundds.log`; **no** se crea `soundds/logs` |
| Versión identificada | `0.26.1` |
| `inicio.sh` invocado | sí (stub ejecutado) |
| `RAIZ` no escribible (`/proc/nada`) | cae al respaldo, extrae igual y no rompe el arranque |

**No probado**: ejecución real en el contenedor, convivencia en vivo con
SkateDS y activación de la app 0.26.1.

## 4. Subida y verificación

| Dato | Valor |
|---|---|
| Ruta remota | `/soundds/despliegue/inicio-combinado.sh` |
| Tamaño remoto | 3.399 B |
| SHA-256 local | `9edf0008d6e87ad6c7f1118ee9dcb079330f61e6c0bca5f98dead2cff055d79b` |
| SHA-256 remoto (releído por SFTP) | `9edf0008d6e87ad6c7f1118ee9dcb079330f61e6c0bca5f98dead2cff055d79b` |
| Comparación | **coincide** |

## 5. Copias de seguridad del script remoto

En `~/albertai-manteniment/backups-soundds/arranque/`:

| Fichero | Bytes | SHA-256 |
|---|---|---|
| `inicio-combinado-remoto-ORIGINAL-2026-11-25.sh` (el que falló) | 2.091 | `c633425a7db4baa5d00a13ee4b8e3770fe4941081de618280088af91f05937d7` |
| `inicio-combinado-remoto-intermedio-2356B-2026-11-25.sh` (primer intento, solo logs) | 2.356 | `8e7be84d61768ca3c257557675a7f780c0d692733bd9afe149b326a564a9078c` |

El paquete `soundds-paquete.tar.gz` (0.26.1, 4.163.662 B, SHA-256
`ce05b403920f6f4881e10e34b1cf103c3262e7825b6071a9803c326c37860d49`) no se ha
tocado ni vuelto a extraer.

## 6. Lo que queda pendiente (requiere autorización de Albert)

1. Reiniciar el contenedor **una vez** (Startup Command ya correcto, no se
   cambia) para que el script corregido descomprima y active 0.26.1.
2. Tras el reinicio, comprobar: `http://127.0.0.1:8210/api/estado` →
   `"version": "0.26.1"`; `http://127.0.0.1:8206/api/estado` responde
   (SkateDS); `datos/` con el mismo contenido que antes.
3. Si algo falla: volver a `bash /soundds/despliegue/inicio.sh` y restaurar el
   script original desde la copia del punto 5.

Nada de esto se ha hecho: ni reinicio, ni extracción, ni cambio de Startup
Command, ni parada de procesos.
