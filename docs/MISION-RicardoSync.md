# MISIÓN (cola persistente) — Investigar RicardoSync e integrar en SoundDS

Recibida: 29/11/2026. Estado: **EN CURSO**.

Autorización del usuario: el creador confirmó que sus proyectos son open source y
podemos usarlos. Aun así hay que revisar licencia por licencia y cumplir lo que
toque (atribución, avisos, etc.).

## Alcance autorizado
Investigar, copiar, adaptar, desarrollar y **probar en LOCAL** (SoundDS).
**NO desplegar en producción** (ni OuiHeberg, ni SkateDS, ni LibraryDS, ni DNS,
niProxy Manager, ni reinicios). Autorización de despliegue es aparte.

## Reglas duras
- 0 €: nada de servicios de pago ni APIs de cuota.
- Nada de telemetría, tracking, claves incrustadas ni credenciales.
- No romper: separación de usuarios, persistencia, historial, listas, es/ca.
- Cada cambio: estado Git, copia + SHA-256, rollback documentado.
- No eliminar pruebas para poner la suite en verde.
- Versionado 1.xx.xx del proyecto.

## Paso 1 en curso (lo que ha pedido Albert primero)
**Cómo hace RicardoSync el minirreproductor** (Media Session, pantalla de
bloqueo, Isla Dinámica, background playback). Es exactamente la pieza que a
SoundDS se le resiste en iPhone.

## Prompt original completo
Está en el mensaje del usuario de esta conversación (29/11/2026). Resumen de
los bloques: investigación del perfil GitHub completo de RicardoSync; proyectos
musicales prioritarios (Apolo-Music, ytm-rs, TTS-Audio); comparación con
SoundDS; implementación real de todo lo aprovechable; flujo de identificación
por enlace de Spotify con alternativas cuando la coincidencia es ambigua;
licencias y atribución; seguridad y privacidad; 0 €; recursos limitados;
ejecución autónoma; pruebas; versionado; informe final obligatorio.

## Registro de avance
(se va rellenando aquí para que no se pierda al cerrar la sesión)

| Fecha | Qué |
|---|---|
| 29/11/2026 | Misión registrada. Paso 1 iniciado: minireproductor. |