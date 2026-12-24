# Compartir enllaç i còpia temporal sense cobertura (4.8.1, local)

Albert, 24/12/2026: compartir enllaç cap a SoundDS i còpia temporal al
dispositiu per sense cobertura, sense fitxers repartibles. Condició dura:
no trencar res ni alentir cerca fins que sona; si en estrangulament
empitjora molt, aturar aquella part.

## Què ja hi havia

- Enganxar enllaç a Cercar (`/api/enlace`, `motor/enlaces.py`): Spotify,
  Deezer, Apple Music i YouTube llegits, candidats per triar.
- Descàrregues offline a IndexedDB, límit 300 cançons / 3 GB / 30 MB per
  cançó, espai mostrat, esborrar una a una, i `sonarFicha` ja sonava des
  del dispositiu si la cançó hi era.

## Què s'ha afegit

1. **Share target Android** al manifest (GET, paràmetres propis). Al
   entrar, s'extreu la primera adreça del text compartit, es neteja la
   barra i es llegeix com enganxat a mà. A iPhone no hi ha share target
   web: s'enganxa a Cercar.
2. **TikTok** al lector d'enllaços: yt-dlp primer; si no, oEmbed només si
   el títol porta la marca «♬ cançó - artista». Sense marca, no s'inventa.
3. **Guardar a la meva biblioteca** des del candidat de l'enllaç, sense
   haver de sonar-la.
4. **Preparar la meva biblioteca / la cua actual**: còpia temporal una a
   una, amb progrés i botó de parar. Límit clar a pantalla (300 / 3 GB),
   esborrable una a una o tot de cop. El xip «Baixades» ara es veu sempre:
   amagat amb zero descàrregues, ningú arribava a preparar.
5. **Fora l'exportació**: la còpia ja no surt com a fitxer ni es comparteix.
   Viu dins de SoundDS, en aquest dispositiu.

## No competir amb la tocada (estrangulament)

La Pi té cua de 3 resolucions. Una preparació en paral·lel ocuparia llocs
i la primera cançó pagaria un torn sencer de Pi (~3,2 s mesurats el
24/12). Per això la preparació:

- va **una a una**, mai en paral·lel;
- **no comença** cap cançó mentre alguna cosa es resol o es precarrega la
  següent (`_esperarCalma`);
- **s'avorta a l'acte** si la persona toca una cançó (`sonarFicha` avorta
  el controlador; la cançó torna a la cua de preparació).

Escenari estrangulat, amb xifres mesurades el 24/12 (ruta primera cançó
≈5,2 s: extracció 1,35 + velocitat 403 0,34 + Pi 3,20 + primer àudio 0,30):

| Escenari | Primera cançó |
|---|---|
| Sense preparar | ~5,2 s |
| 3 preparacions en paral·lel sense fre | ~8,4 s (+1 torn de Pi) |
| Preparar amb fre + avortament (4.8.1) | ~5,2 s |

És simulació amb entrades mesurades, no mesura en producció: la prova
real és a l'iPhone d'Albert, preparant mentre toca la primera cançó.

## Temps abans/després (mateixes cançons, aquesta màquina)

Cerca + resolució, IP d'aquesta màquina també estrangulada, sense Pi
configurada aquí. El camí de cerca/resolució no s'ha tocat
(`motor/fuentes.py` fora del diff); la variació és de YouTube.

| Cançó | Abans | Després |
|---|---|---|
| Coldplay – Viva la Vida | 14,86 s | 20,46 s (403 android_vr) |
| Adele – Skyfall | 10,71 s | 6,58 s |
| Queen – Bohemian Rhapsody | 8,94 s | 7,28 s |
| **Mediana** | **10,71 s** | **7,28 s** |

## Verificat

- `tests/rapid.sh` sencer en verd, inclosos `test_media_session.js`,
  `test_primera_cancion.js`, `test_espera_cobertura.js` i els nous
  `test_compartir_sin_cobertura.js` / `test_enlaces_tiktok.py`.
- Paritat ca/es de les claus noves; claus d'exportar fora en els dos.
- En local amb servidor real: enllaç de Spotify compartit per paràmetres
  llegit sol («He llegit: Coldplay - Yellow», candidats i botó Guardar).
- Captures a `~/workspace/proactivity/soundds-compartir-sense-cobertura/`.

Pendent: sí d'Albert per pujar; prova Android real del menú de compartir
(cal PWA instal·lada i manifest nou) i iPhone preparant + primera cançó.
