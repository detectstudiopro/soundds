# Copia de seguridad antes del rediseño visual — cómo recuperar

Estado del que se parte: **SoundDS local 0.25.0**, con los cambios de la noche
del 23/11/2026 sin comitear (SMTP con credencial verificada, OAuth con cuatro
estados, motor de hitos reescrito, importador de listas con el filtro de
emisoras).

## Recuperar el estado anterior

```
cd /Users/albertruiz/MusicDetectStudio/soundds
tar -xzf ~/albertai-manteniment/backups-soundds/soundds-pre-bloques13-0.25.0-20261122.tar.gz --exclude='.git' --exclude='audio' --exclude='datos' --exclude='__pycache__' --exclude='*.pyc' --exclude='simulador' --exclude='despliegue/soundds-paquete.tar.gz' .
```

Eso devuelve el código al estado anterior a este bloque. Los **datos no se
tocan**: `datos/` queda excluido a propósito, para no llevarse por delante
usuarios, biblioteca, historial ni la credencial SMTP.

## Comprobar que la copia es recuperable

```
tar -tzf ~/albertai-manteniment/backups-soundds/soundds-pre-bloques13-0.25.0-20261122.tar.gz | wc -l
tar -tzf ~/albertai-manteniment/backups-soundds/soundds-pre-bloques13-0.25.0-20261122.tar.gz | grep -E "servidor.py|js/app.js|index.html|version.txt"
```

Debe listar ~1.000 entradas y aparecer los cuatro ficheros.

## Lo que NUNCA se restaura desde la copia

- `datos/` (usuarios, biblioteca, historial, memoria, `smtp.json`).
- `.git/`.
- `simulador/datos-sim/` (desechable por diseño).