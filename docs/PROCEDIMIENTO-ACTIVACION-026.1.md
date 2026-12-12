# Procedimiento de activación de SoundDS 0.26.1 (SkateDS intacto)

**Fecha:** 24-25/11/2026 · **Estado previo:** Paquete 0.26.1 subido y verificado (SHA-256
`ce05b403920f6f4881e10e34b1cf103c3262e7825b6071a9803c326c37860d49`). Producción en 0.25.8.

## Comando definitivo para colocar en Startup Command

```
bash /soundds/despliegue/inicio-combinado.sh
```

Por qué es correcto:

1. **Descomprime el paquete** que está junto a él (`soundds-paquete.tar.gz`) sin tocar `datos/`
   ni SkateDS —extiende el comportamiento de `lanzar.sh` a la totalidad del arranque.
2. **Arranca SkateDS exactamente igual que siempre**: `/usr/local/bin/python $RAIZ/app.py` en 8206,
   con supervisión. Si ya está corriendo, no lo arranca de nuevo (lo mismo que hoy).
3. **Arranca SoundDS** en el puerto 8210, con supervisión.

## Procedimiento paso a paso (un solo reinicio)

1. **Copia de seguridad automática:** en tu forma de hacerlo, sigue las instrucciones de
   [docs/INFORME-FINAL-IMPORTADOR.md](INFORME-FINAL-IMPORTADOR.md)
   (backup verificable en `~/albertai-manteniment/backups-soundds/`).
2. **Pon en el panel de OuiHeberg (Startup Command):**
   ```
   bash /soundds/despliegue/inicio-combinado.sh
   ```
3. **Cambia el archivo en el servidor** (si eres tú con permiso SFTP, igual:
   `put inicio-combinado.sh /soundds/despliegue/inicio-combinado.sh`).
4. **REINICIA el contenedor una sola vez** en el panel de OuiHeberg.
5. **Verifica ambos servicios**:
   - SoundDS: `curl -s http://127.0.0.1:8210/api/estado` → debe decir `"version": "0.26.1"`.
   - SkateDS: `curl -s -m 5 http://127.0.0.1:8206/api/estado` (o el endpoint que uses) → debe responder.
6. Si no contestan, revisa los logs: `/home/container/logs/soundds.log` y `/home/container/logs/skateds.log`.

## Descargas de backups realizados

| Artefacto | Ubicación |
|---|---|
| Paquete 0.26.1 | `~/albertruiz/albertai-manteniment/backups-soundds/soundds-importador-universal-0.26.1-20261124.tar.gz` |
| SHA-256 del paquete | `ce05b403920f6f4881e10e34b1cf103c3262e7825b6071a9803c326c37860d49` |
| Arranque anterior (inicio.sh) | `~/albertruiz/albertai-manteniment/backups-soundds/arranque/inicio-backup-2026-11-25.sh` |
| Arranque anterior (lanzar.sh) | `~/albertruiz/albertai-manteniment/backups-soundds/arranque/lanzar-backup-2026-11-25.sh` |
| Recuperación si algo falla: volver a Backup 1 y poner en el panel: `bash /soundds/despliegue/inicio.sh` |
