# Procedimiento definitivo de activación (pásame esto a Albert)

**Estado al 25/11/2026:**
- Paquete 0.26.1 subido a SFTP (verificado, SHA-256 `ce05b403920f6f4881e10e34b1cf103c3262e7825b6071a9803c326c37860d49`).
- Backup del arranque anterior en `~/albertruiz/albertai-manteniment/backups-soundds/arranque/`.
- Aún NO puedo leer ni subir a SFTP con las credenciales que tengo (Pedro__), y se pide a Albert que active con su gestión SFTP.

## ✅ódo en cuenta

1. `despliegue/inicio-combinado.sh` preparado y validado en shell (Syntaxis + descomprime paquete).
2. Paquete 0.26.1 en SFTP en `/soundds/despliegue/soundds-paquete.tar.gz`.

## ⏳ Para Albert — tres cosas:

1. **Confirma el Startup Command** en el panel de OuiHeberg:
   ```
   bash /soundds/despliegue/inicio-combinado.sh
   ```
2. **Pon inicio-combinado.sh a /soundds/despliegue/ en SFTP** si es rápido:
   (puedes usar `rsync -e ssh -P 2022` o el upload de tu gestión SFTP, no tengo acceso a SFTP ahora mismo).
3. **Reinicia el contenedor una vez** y verifica:
   - `curl http://127.0.0.1:8210/api/estado` → `"version": "0.26.1"`
   - `curl -m 5 http://127.0.0.1:8206/api/estado` → debe responder (SkateDS)

Sino haces los 3 pasos, está preparado el activador.
