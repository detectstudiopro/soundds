# Despliegue 2.2.28 — hecho el 11/12/2026 a la 1:20

## Lo subido
- Paquete `soundds-paquete.tar.gz` (30 MB, 5096 ficheros, versión **2.2.28**)
  y lanzador, en `/soundds/despliegue/` por SFTP.
- **Producción sigue en 2.2.24 hasta reiniciar el contenedor** (verificado con
  `/api/estado`: `version: 2.2.24`). El paquete ya está allí; solo falta el
  reinicio.

## Cómo se comprobó (todo medido, no supuesto)
| Comprobación | Resultado |
|---|---|
| Suite completa (`SKIP_RED=1 bash tests/correr_suite.sh`) | **57 ficheros, 108 verdes, 0 rojos** |
| Suite de texturas nueva (`node tests/test_texturas_temas.js`) | 17/17 OK |
| `node --input-type=module --check` en app.js/i18n.js/buscar-v3.js | compilan |
| `python3 -m py_compile servidor.py` | compila |
| Paquete antes de subir: versión dentro, sin `js/nieve.js`, con `js/cielo.js` | correcto |
| App real en Chrome headless: tema classic y modernista, Tema 1 sonando | sin excepciones, aviso oculto |
| Portada, `/api/estado` tras subir | 200 |

## Los dos fallos que salieron probando (y quedaron documentados)
1. `temaAlEntrar()` llamaba a `nieveArrancar()` (función borrada en 2.2.23):
   la app entraba a medias y **no sonaba nada**. → `cieloArrancar()` + los
   errores de `entrar()` ya no se tragan.
2. `"nombre is not defined"` rompía el Inicio 1.x con el aviso rojo en
   pantalla. → variable declarada en `pintarInicio1x()`.

Capturas: `docs/capturas/app-classic.png`, `app-modernista.png`,
`textura-*-render.png`.

## Lo que FALTA (mañana)
- Reiniciar el contenedor en OuiPanel (entonces entra 2.2.28).
- Ronda siguiente: compartir versos → volumen equilibrado → votar para saltar
  → Modo Mix por tempo (la grande).
