# OpenTubeX — estudi per a SoundDS (26/12/2026)

Repo estudiat: OpenTubeX/OpenTubeX, branca `development`, v0.39.1,
commit d9a97ad (26/12/2026). Llicència AGPL-3.0-or-later: idees sí,
copiar codi a SoundDS no sense assumir AGPL.

## Com resol YouTube sense compte

Tres vies, en aquest ordre pràctic:

1. **Client visionOS primer** (`src/renderer/helpers/api/local.js`,
   `requestVisionOsStreams`): POST directe a
   `youtubei/v1/player` amb context VISIONOS i un `visitorData` emès
   per YouTube (`youtubei/v1/visitor_id`), un per vídeo, pre-escalfat
   en segon pla perquè el primer clic no pagui el round-trip.
   Els streams directes no necessiten PO token ni player script ni
   SABR. Timeout 5 s, head-start 1,5 s abans de demanar metadades WEB.
   Cache 10 min / 8 vídeos. Si googlevideo refusa: 1 vídeo = només
   aquell 30 min; 2 vídeos = tot apagat 30 min.
   Parany conegut: experiment `fexp=52227522` — streams que tallen
   als ~60 s sense PO token; s'assigna per visitorData, així que
   reintenten UNA vegada amb visitor nou.
2. **WEB + PO token BotGuard** (`bgutils-js` ^4.0.3, youtubei.js
   ^18.3.0): token lligat al vídeo, SABR (`googlevideo` ^5.2.0).
   Token "attested" = ≤120 caràcters; si és més llarg, YouTube dona
   ~1 minut i talla; re-mint fins a 3 vegades
   (`src/main/attestedPoToken.js`). BotGuard només fiava 1 de cada
   5-10 execucions (desembre 2026, comentari a SabrSchemePlugin).
   WEB_EMBEDDED de reserva per age-gate amb el mateix PO token.
3. **yt-dlp de reserva** (`src/ytDlpArguments.js`): si HTTP 429 i cap
   format (només storyboards), UN reintent amb
   `player_client=web_embedded,ios_producer`. Sense cookies:
   ios_producer es salta si hi ha cookies. Amb compte + HLS:
   `default,web_safari`.

Sense compte = sessió Innertube local generada, sense cache de sessió
(anti-tracking), `credentials:'omit'` al web. El compte TV OAuth és
opcional i només quan YouTube demana login.

## Throttling

No hi ha màgia anti-throttling: la IP residencial de l'usuari fa la
feina. El que sí fan bé:
- Tallar aviat: visionOS 5 s timeout, no esperar la via lenta.
- Memòria de refusos amb caducitat (10 min direct player, 30 min
  visionOS) i escalada per nombre de vídeos, no per un sol fall.
- Un sol reintent 429 amb clients alternatius, marcat perquè ningú
  més reintenti.
- Pre-escalfar visitorData i prefetch en hover.

SoundDS ja fa l'equivalent per a IP de datacenter: tall a la primera
senyal, memòria 30 min, Pi residencial. OpenTubeX no té res que
substitueixi la Pi.

## Proves aquí (IP estrangulada, com la VPS; 26/12/2026)

Mateixes 2 cançons, yt-dlp de SoundDS, bestaudio:

| Cançó | Client | Extracció | Probe 128 KB |
|---|---|---|---|
| Viva La Vida | android_vr | 2,18 s | 403 |
| Viva La Vida | visionos | 3,03 s | 206, 1,47 s |
| Viva La Vida | web_embedded,ios_producer | 5,50 s | 206, 0,76 s |
| Tu Calorro | android_vr | 2,04 s | 403 |
| Tu Calorro | visionos | 2,62 s | 206, 2,09 s |
| Tu Calorro | web_embedded,ios_producer | 5,69 s | 206, 7,51 s |

Rangs inici/mig/final: visionos 206 a tot arreu (16-126 KB/s,
format 251 Opus/WebM ~130 kbps); ios_producer 206 a tot arreu
(51-193 KB/s, format 140 m4a). visionos no és més ràpid que
ios_producer i l'Opus és pitjor per a iPhone. yt-dlp ja porta el
client `visionos` de sèrie; afegir-lo a la cadena és una línia.

## Silencis

`useSilenceSkipping.js`: segon pipeline d'àudio ocult a 4× alimentat
amb els segments que Shaka ja ha baixat (look-ahead real, no
accelerar el que sona). Analyser FFT 4096, llindar dinàmic
(percentil 15 de l'historial +3 dB, entre -60 i -30), histèresi
3 dB, pics -25 dB audible / -35 dB veu, silenci mínim 0,7 s,
salt mínim 0,25 s, padding final 0,15 s. Salta amb seek directe al
final conegut del silenci.

**Desactivat a iOS**: "WebKit media-source audio produces zero
analysis samples on iOS" — exactament el fallo que va tallar les
cançons de l'Estela a SoundDS 5.0.1. Confirma que l'analyser en
viu a iPhone no és fiable; no reintroduir tall per silenci així.

## Aprofitable per a SoundDS (0 €)

1. **visionos com a segona reserva abans de la Pi** (després de
   ios_producer): una línia a CLIENTES_YOUTUBE + prova A/B en
   producció. Guany esperat: petit, només quan ios_producer també
   doni 403/429. Cal filtrar format m4a o acceptar Opus només si el
   proxy el serveix bé a iPhone.
2. **web_embedded en el reintent 429**: avui la cadena no el té;
   OpenTubeX el fa servir precisament contra rate-limit. Provar
   `web_embedded` sol (sense ios_producer, que ja provem) com a
   últim client abans de la Pi.
3. **Escalada de refusos per vídeos**: 1 fall no apaga la via,
   2 sí, amb caducitat. Refinament menor de la memòria actual.
4. **No** PO token/BotGuard a la VPS: necessita navegador real,
   fiabilitat 1/5-1/10, i la Pi ja resol millor.
5. **No** salt de silencis amb analyser a iPhone. Si es vol:
   detecció al servidor sobre l'àudio ja baixat (ffmpeg
   silencedetect) i marques de salt, mai en viu al client iOS.
   Trivial/baixa prioritat per a música.

Albert, 26/12/2026: «Posa-ho». Implementat en local com a 5.0.4
(1+2: visionos segona reserva, web_embedded últim client abans de la
Pi, 429 com a senyal clara; en sa cap reserva es paga). Sense pujar
encara en el moment d'aquesta nota; falta el veredicte en producció.
