# Comentaris nous del locutor — mode grup (generats i integrats)

Albert, 24/12/2026: «Potser més comentaris pel locutor de SoundDS TV».
Frases noves per als moments del mode grup que avui reutilitzen
`correcte` / `fallo` / `record`. Els noms dels jugadors no es poden
dir (són dinàmics); el nom ja surt en gran a pantalla.

| Fitxer | Català | Castellano |
|---|---|---|
| `torn_seguent` | Següent torn. A veure qui s'hi posa ara. | Siguiente turno. A ver quién se pone ahora. |
| `torn_ultim` | Últim torn d'aquest joc. Tot o res. | Último turno de este juego. Todo o nada. |
| `encert_1` | Correcte! Això sí que és tenir orella. | ¡Correcto! Eso sí que es tener oído. |
| `encert_2` | Molt bé! Punt directe al marcador. | ¡Muy bien! Punto directo al marcador. |
| `encert_3` | Exacte! Ni jo ho hauria dit tan ràpid. | ¡Exacto! Ni yo lo habría dicho tan rápido. |
| `ratxa_grup` | Quina ratxa! Els altres comencen a tremolar. | ¡Qué racha! Los demás empiezan a temblar. |
| `error_1` | Ui, no. Aquesta resta punts. | Uy, no. Esta resta puntos. |
| `error_2` | Fallada! El marcador no perdona. | ¡Fallada! El marcador no perdona. |
| `error_3` | Gairebé, però no. Punts fora. | Casi, pero no. Puntos fuera. |
| `empat` | Empat al capdamunt. Això s'escalfa. | Empate en lo alto. Esto se calienta. |
| `lider` | Nou líder! Canvi de rei a la pista. | ¡Nuevo líder! Cambio de rey en la pista. |
| `guanyador_joc` | Tenim guanyador d'aquest joc. Enhorabona! | Tenemos ganador de este juego. ¡Enhorabuena! |
| `seguent_joc` | Següent joc. Tothom a zero, a tornar-hi. | Siguiente juego. Todos a cero, otra vez. |
| `guanyador_final` | I el guanyador final és... Enhorabona, campió! | Y el ganador final es... ¡Enhorabuena, campeón! |
| `revanja` | Revanja? Els perdedors segur que sí. | ¿Revancha? Los perdedores seguro que sí. |

## Previsió de crèdits ElevenLabs

- 15 frases × 2 idiomes = 30 clips.
- Caràcters: català 551 + castellà 573 = **1.124 caràcters**.
- A ~1 crèdit/caràcter: **~1.124 crèdits**, més reserva per a
  correccions (una passada sencera de repetició: +1.124).
- **Sostre proposat: 2.300 crèdits.** Saldo registrat 19/12/2026:
  3.341 (verificar abans de generar; no s'ha generat res).
- Pilot primer: `guanyador_final` ca+es (93 caràcters), escoltar i
  aprovar abans de la resta.

## Generació (24/12/2026)

- Pilot `guanyador_final` ca+es aprovat per Albert («Bé»): 45 crèdits.
- Resta (14 × 2) generada amb sostre de 1.200: **411 crèdits**
  (v3 cobra ~0,5/caràcter). Saldo: 3.142 → **2.731**.
- Clips a `tv/voz/ca|es/*.m4a` amb el silenci del pack (0,35 s
  davant, 0,6 s darrere) i frases a `tv/voz/generar_voz.py`.
- Enganxats a `tv.js`: encerts/errors roten, ratxa, notícia de
  líder/empat/últim torn en cadena, guanyador de joc → següent joc,
  guanyador final → revanja.
