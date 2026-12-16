Asunto: URGENTE — Servicio SoundDS caído y SFTP inaccesible (contenedor a721612f)

Para: contact@ouiheberg.com
CC: (tu correo)
Prioridad: URGENTE — servicio en producción caído

---

Hola,

Les escribo porque mi servicio **SoundDS** está caído desde esta mañana y no
consigo acceder ni por web ni por SFTP. Les pido, por favor, revisión urgente.

**Datos del servicio**

| Dato | Valor |
|---|---|
| Panel / contenedor | ID **a721612f** |
| Dominio | soundds.duckdns.org |
| IP pública del servicio web | 88.151.197.44 |
| Usuario SFTP | f5suqrs7.a721612f |
| Servidor SFTP | gm08-dc04.ouiheberg.com (puerto **2022**), IP 172.252.236.193 |

**Qué ocurre (16/12/2026, desde las ~09:40 CET)**

1. **Web caída.** `http://soundds.duckdns.org/version.txt` responde un **301**
   (servidor `openresty`, o sea el proxy está vivo), pero al seguir a
   `https://` la conexión **se queda colgada**: el saludo TLS se completa
   (certificado `CN=soundds.duckdns.org`, TLS 1.3) y después **no llega nunca
   la respuesta HTTP**. Timeout a los 15–20 s. Es decir: el proxy está en pie
   y el contenedor de detrás no contesta.
2. **SFTP cerrado.** `gm08-dc04.ouiheberg.com:2022` no acepta conexión
   (*connection timed out*). Probados también los puertos **22** y **2222**
   contra 172.252.236.193: los tres cerrados.
3. **`ssh-keyscan` tampoco obtiene la clave del servidor** (respuesta vacía),
   cuando antes funcionaba sin problema.

**Qué he comprobado para descartar mi lado**

- Mi conexión a Internet funciona: `https://api.github.com` responde **200**.
- Su web corporativa `ouiheberg.com` carga correctamente.
- La ruta hasta sus servidores llega bien: el trazado hacia 88.151.197.44
  termina en sus routers (`globalsecurelayer`, `as62000`), sin cortes en mi red.
- **No he cambiado nada** en el contenedor: el último despliegue correcto se
  hizo esta madrugada y funcionaba. El fallo aparece sin tocarlo.

**Qué necesito**

1. Confirmar el **estado del contenedor a721612f** (parado, reiniciando,
   suspendido o migrado).
2. **Arrancarlo** si está detenido, o indicarme si hay un incidente en el nodo.
3. Confirmar que el **servidor SFTP (gm08-dc04:2022)** vuelve a estar
   accesible: necesito subir una actualización pendiente del servicio.

Quedo pendiente de su respuesta. Si necesitan alguna prueba adicional
(trazados, capturas de los timeouts, horarios exactos), se la envío enseguida.

Muchas gracias por la rapidez.

Un saludo,
Albert Ruiz
SoundDS — soundds.duckdns.org
