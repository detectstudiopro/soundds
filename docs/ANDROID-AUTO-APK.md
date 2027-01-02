# SoundDS Android APK + Android Auto (5.0.30, 02/01/2027)

Albert: «Crea la apk d'android pero assegura't q està tot correcte i
incorpora tots els botons q m'has dit q es poden veure a pantalla
complerta» + auditoria quirúrgica 100% en diverses versions Android.

## Què és

APK nativa 0 € d'instal·lació directa (sense Play Store), versió
1.0.0, `pro.detectstudio.soundds`, minSdk 26 (Android 8), target 34.
Android Auto a pantalla completa com una app de música: caràtula
gran, anterior/següent, play/pausa, línia i temps JUNTS, MAI ±10
com a botons principals, i botons extra repetir (no/llista/aquesta),
aleatori, m'agrada, cua i llista. Cua navegable i cançons tocables
des del cotxe; seek arrossegant la línia.

## Arquitectura (una sola font d'àudio)

La web SoundDS continua sonant dins una WebView (mateix reproductor,
mateixa cua, mateix autoavanç 5.0.29). El natiu NO té reproductor:
`SoundService` (MediaBrowserServiceCompat + MediaSessionCompat,
`automotive_app_desc` media) publica l'estat que la web li envia pel
pont `window.SoundDSAndroid.onState(json)` (títol, artista, àlbum,
caràtula, durada real, posició, playing, repeat, shuffle, liked,
cua, índex, nom de llista) i les ordres del cotxe tornen a la web
(`window.__sounddsAuto.command`) cridant les mateixes funcions de
sempre: `anterior()`, `siguiente()`, `cicloRepetir()`,
`marcarFavorito()`, `abrirCola()`, `mover(i)`, `player.seekTo()`.
Mai doble àudio. Fora de l'APK no hi ha pont: iPhone/CarPlay i
navegador intactes. Servei en primer pla mediaPlayback + notificació
amb anterior/play-pausa/següent; focus d'àudio: trucada pausa i
reprèn només si sonava; ducking en avisos curts. En segon pla la
WebView no es pausa (la música segueix amb el cotxe).

Temps correctes: durada de `duracionSesionReal` (la mateixa que
l'app/CarPlay), posició visible retallada a [0, durada], publicada
en canvis i correcció cada segon; el natiu extrapola i mai publica
posició enrere dins la mateixa cançó sonant (monotònica), llevat de
seek explícit o canvi de cançó.

## Compilació

Codi a `android/` del repo. Sense Gradle al sandbox (Java no té
sortida de xarxa; dependències baixades amb curl): `android/build-apk.sh`
fa aapt2 compile/link, javac, d8, zipalign i apksigner (v2+v3).
Dependències: androidx.media 1.7.0, androidx.core 1.13.1 i les seves.
Clau de signatura fora del repo (`soundds-android/soundds-release.keystore`
al workspace de Muse; si es perd, cal desinstal·lar i reinstal·lar).

## Auditoria feta (02/01/2027)

- **Matriu versions**: sense KVM no hi ha emulador viable aquí
  (x86_64 sense acceleració, RAM justa). En lloc seu: fonts compilades
  contra android.jar d'API 26/29/31/33/34 — totes OK després de
  corregir `POST_NOTIFICATIONS` com a literal (API <33). APK badging,
  manifest (MediaBrowserService, automotive meta-data,
  foregroundServiceType mediaPlayback), signatura v2/v3 verificades.
- **Àudio real a Chromium** (harness amb el pont real extret d'app.js
  i cançons de to de 6/5/4 s): sona de veritat (RMS analyser 0,089),
  durada real 6,00 s, posició monotònica 1,20→2,96 sense salts,
  temps a ritme real (avanç 1,76 s), seek precís a 4,5 s, cançó NO
  tallada (ended a 6,0/6 s), autoavanç: la segona sona sola (RMS
  0,088) i reseteja posició/durada. 23/23 OK.
- **Tots els botons**: pausa (temps aturat), play, següent, anterior
  (mai reinicia), repetir tota→una, aleatori, m'agrada, cua, llista
  i tocar cançó de la cua — tots funcionen i es publiquen.
- **Xarxa tallada**: el pont segueix publicant estat sense penjar-se.
- **Unitari natiu** PlayerState 14/14: extrapolació, clamp, monotonia,
  seek enrere permès, reset en canvi de cançó, JSON dolent no peta.
- **Web**: test_5030 7/7 + suite sencera (veure CHANGELOG).

## Pendent de veritat (Estela/cotxe, no disfressat)

- Instal·lar l'APK a l'Android d'Estela, activar apps desconegudes a
  Android Auto si cal, i provar al cotxe: pantalla completa, tots els
  botons, línia i temps sense salts, cançons senceres i autoavanç.
- Bloqueig de pantalla, segon pla llarg, trucada entrant, rotació i
  xarxa lenta/tallada en cotxe real: lògica implementada (focus,
  foreground, configChanges), veredicte pendent en aparell real.
- Si Android Auto no mostra l'app: mode desenvolupador d'Android
  Auto → «Apps desconegudes» activat (veure README d'instal·lació
  lliurat amb l'APK).
