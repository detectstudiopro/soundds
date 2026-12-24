# Melomaniac + Tamplay aplicats a SoundDS (24/12/2026, v4.7.8 local)

Albert va preguntar si servia https://github.com/Brimx/Melomaniac (GPL:
només idees, codi propi) i va aprovar també la idea de Tamplay de saltar
la intro. Sense pujar a producció.

## 1. Importar llistes per enllaç

Spotify i YouTube/YouTube Music **ja existien** (importador universal,
casament amb la cerca existent i informe de no trobades). El forat era
Apple Music, declarat impossible perquè la seva API oficial demana token
de desenvolupador de pagament. La pàgina pública de la llista sí que es
deixa llegir sense clau (JSON `serialized-server-data`), igual que
l'embed de Spotify: nou adaptador `motor/plataformas/apple.py`.

Mesurat en viu des d'aquesta màquina (24/12/2026):

| Plataforma | Llista | Temps | Cançons |
|---|---|---|---|
| Spotify | Today's Top Hits | 1,3 s | 50 |
| YouTube Music | Popular Music Videos | ~5 s | 182 |
| Apple Music | Today's Hits | 1,1 s | 50 |

Apple torna títol, artista, àlbum, duració, caràtula i id; llista privada
o enllaç dolent expliquen el motiu en es/ca, mai una llista inventada.
Captures mòbil 390×844 a `~/workspace/proactivity/soundds-importar-apple/`
(01 enllaç enganxat, 02 llista llegida amb les primeres cançons).

## 2. Client de reserva ios_producer

Mesurat aquí, 3 cançons, extracció + mesura de velocitat:

| Cançó | android_vr | ios_producer |
|---|---|---|
| Rick Astley | 4,28 s, 403 al mesurar | 2,80 s, 603 KB/s |
| Alan Walker — Faded | 2,55 s, 403 al mesurar | 3,18 s, 589 KB/s |
| Despacito | 2,27 s, 498 KB/s | 3,00 s, 456 KB/s |

android_vr entregava l'adreça però estrangulada en 2 de 3; ios_producer
va sonar en 3 de 3. Ara és el segon client: davant una senyal clara
d'estrangulament es prova **una vegada** abans de tallar cap a la Pi; si
també falla, es talla igual i la IP queda marcada 30 minuts. Si funciona,
queda com a últim client bo i la següent cançó el prova primer.

## 3. Saltar intro/sponsor (SponsorBlock)

`motor/sponsorblock.py` + `POST /api/segmentos`: segments
intro/sponsor/selfpromo de sponsor.ajay.app (gratis, sense clau),
cacheats 6 h, 404 = sense segments, fallada de xarxa = llista buida (la
música mai espera). El client els demana **després** d'arrancar, comença
després de la intro si encara hi és i salta durant la reproducció.
Capítols del vídeo: si un capítol es diu «Intro», també se salta.
Interruptor «Saltar intro i anuncis» a la pantalla d'escolta, preferència
guardada a l'aparell (`soundds.saltarIntro`), per defecte encès.

Verificat en viu: vídeo amb intro 0–4,2 s i sponsor 1105,85–1133 s
llegits en 0,80 s; cançó sense segments, llista buida en 0,67 s.

## Verificació

`tests/rapid.sh` sencer en verd (inclou MediaSession, vistes, espera sense
cobertura i els tests nous `test_plataformas`, `test_sponsorblock`,
`test_saltar_intro`, `test_estrangulamiento` actualitzat). Producció
intacta: pendent el sí d'Albert i la seva prova a l'iPhone.
