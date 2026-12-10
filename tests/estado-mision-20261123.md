# Estado de la misión — 23/11/2026

Diagnóstico hecho antes de tocar nada, para saber qué existe de verdad y qué
falta. **No es una auditoría general**: es la comprobación mínima para
continuar.

## Lo que está terminado y probado

| Frente | Dónde está | Estado |
|---|---|---|
| Biblioteca, búsqueda, reproductor, cola | `js/app.js`, `servidor.py` | Funcional |
| Fichas de artista y de álbum + navegación | `js/app.js` (`abrirArtista`, `abrirAlbum`), `servidor.py` (`/api/artista`, `/api/album`) | Implementado, 13 pruebas OK |
| Enriquecimiento MusicBrainz | `servidor.py` (`/api/admin/biblioteca-enriquecer`) | Implementado, probado con fuente inyectada |
| Velocidad, tono, muestras de 10 s | `js/app.js`, `js/cola.js` | Implementado, 18 pruebas de la cola OK |
| Hitos y calendario (motor) | `motor/hitos.py`, `/api/experience/hitos`, `/api/experience/calendario` | Motor reescrito, pruebas sin ejecutar |
| Resumen Musical (mensual/anual, ADN, afinidades, evolución) | `servidor.py` (`/api/musica/resumen-mensual`, `/api/musica/resumen-anual`, `/api/wrapped`) | Funcional |
| Gráficas (6 SVG) y ficha de usuario Admin | `servidor.py`, `js/app.js` | Existen desde 0.24.5 |
| SMTP con credencial verificada y enmascarada | `servidor.py` (`smtp_leer`, `smtp_publico`, `/api/admin/smtp`, `/api/admin/smtp-probar`), `datos/smtp.json` | Verificado contra Gmail |
| OAuth con cuatro estados distinguidos | `servidor.py` (`oauth_estado`) | Backend hecho, front a medias |
| Campañas, segmentos, topes, antiduplicado | `servidor.py` | Funcional, 9 pruebas OK |
| Experiencia (fase 1) y memoria musical | `motor/memoria.py`, `motor/recomendador.py` | Funcional |

## Lo que falta, por bloque

| Bloque | Falta |
|---|---|
| **Rediseño visual** | El grueso. Ver diagnóstico del explorador: si las fichas y gráficas existen en `index.html`, el problema es que no se ven o están desconectadas de `irA`. |
| **Hitos/calendario** | Probar `motor/hitos.py` y conectar la vista «Hitos» a la navegación. |
| **Resumen Musical** | Icono propio (hoy usa barras de estadística), experiencia narrativa. |
| **Importación** | Aparcado por decisión de Albert. Limitación conocida: 118 de ~1.400 emisoras se cuelan. |
| **Backlog externo** | Last.fm (clave), importaciones Spotify/YT/Apple (registro de desarrollador), transcoding, WebGL, cola multidispositivo, AirPlay. |
| **Android Auto nativo** | Sin SDK de Android en este Mac. |
| **Envío real de correo** | Credencial lista y verificada; falta autorización expresa de Albert. |

## SMTP: estado que hay que conservar

- Credencial en `datos/smtp.json` (fuera de git, fuera del paquete, permisos 600).
- Endpoint que **nunca** devuelve la clave (`clave_puesta`).
- Prueba de conexión sin envío.
- Envío real **desactivado** hasta autorización.
- El bloque admin antiguo de SMTP está **identificado** (línea ~6049, inalcanzable). No se borra hasta confirmar que no afecta.