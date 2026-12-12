# Procedimiento SFTP corregido (25/11/2026)

## Lo que funcionaba y lo que no

| Método | Resultado | Motivo |
|---|---|---|
| `sftp -b -` (batch) | ❌ Permission denied | En modo batch ssh no pide contraseña: el servidor rechaza sin más |
| `sftp` con stdin (sin -b) | ⚠️ Pide contraseña por /dev/tty | Solo funciona con una persona delante |
| **`expect`** | ✅ **Funciona** | Contesta a «password:» y envía las órdenes al prompt `sftp> ` |

**Regla aprendida:** NUNCA `sftp -b`. `expect` es la vía para subidas automáticas.

## Comando para subir un fichero (probado el 25/11/2026)

```bash
export SOUNDDS_SFTP_CLAVE='...'     # desde ~/.soundds-despliegue/sftp.conf
LOTE=$(mktemp -t subir)
echo 'put "/ruta/local" /soundds/despliegue/fichero' > "$LOTE"
echo 'ls -l /soundds/despliegue/' >> "$LOTE"
echo 'get /soundds/despliegue/fichero /tmp/fichero-remoto' >> "$LOTE"
echo bye >> "$LOTE"
SOUNDDS_LOTE="$LOTE" expect - <<'E'
  log_user 1
  set timeout 300
  spawn -noecho sftp -P 2022 -o PubkeyAuthentication=no \
       -o StrictHostKeyChecking=accept-new -o NumberOfPasswordPrompts=1 \
       f5suqrs7.a721612f@gm08-dc04.ouiheberg.com
  expect -re "(?i)password:" { send -- "$env(SOUNDDS_SFTP_CLAVE)\r" }
  set fp [open "$env(SOUNDDS_LOTE)" r]
  foreach o [split [read $fp] "\n"] {
    if {$o eq ""} continue
    expect {
      -re "sftp> " { send -- "$o\r" }
      timeout { puts "TIMEOUT-EN-ORDEN: $o"; exit 1 }
      eof     { exit 0 }
    }
  }
  close $fp
  expect eof
E
shasum -a 256 /tmp/fichero-remoto       # verificar SIEMPRE el hash
```

La clave se pasa por variable de entorno exportada (`expect` no lee el shell).

## Verificaciones hechas en esta subida (25/11/2026)

| Fichero remoto | SHA-256 remoto | SHA-256 local/esperado | Estado |
|---|---|---|---|
| `/soundds/despliegue/inicio-combinado.sh` (2091 B) | `c633425a7db4baa5d00a13ee4b8e3770fe4941081de618280088af91f05937d7` | igual local | ✅ |
| `/soundds/despliegue/soundds-paquete.tar.gz` (4163662 B) | `ce05b403920f6f4881e10e34b1cf103c3262e7825b6071a9803c326c37860d49` | igual al registrado | ✅ |

## Lo que NO puedo hacer desde aquí

- Cambiar el **Startup Command** del panel de OuiHeberg.
- **Reiniciar** el contenedor: no tengo SSH al servidor (el puerto 22 no responde, solo 2022/SFTP).

Ambas cosas las hace Albert en el panel.

## Estado para Albert

1. `/soundds/despliegue/inicio-combinado.sh` SUBIDO y verificado.
2. `/soundds/despliegue/soundds-paquete.tar.gz` verificado (0.26.1).
3. Startup Command actual en el panel: el que haya (no lo toco).
4. Falta que Albert: (a) ponga `bash /soundds/despliegue/inicio-combinado.sh` en el panel, (b) reinicie una vez.