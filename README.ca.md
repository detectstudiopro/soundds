# SoundDS — la vostra música

<a href="README.md"><img src="https://img.shields.io/badge/castellà-README.md-red" alt="Llegir en castellà"></a>

Aplicació de música per a la família: la vostra biblioteca, les vostres
llistes, karaoke amb puntuació, escoltar junts i música sense anuncis. Funciona
al mòbil, a l'ordinador i com a app instal·lada. **Prova gratuïta per temps
limitat, sense targeta i sense comptes al núvol.** (De les apps DS, només
PadelDS és gratuïta al 100 %; SoundDS, com SkateDS i LibraryDS, es prova
gratis durant un temps limitat.)

**Versió en producció: 5.0.29** (autoavanç: la segona cançó ja no entra muda, el fundido és factor que es restaura en canviar; «Anterior» sempre a la cançó anterior 5.0.28; botons iPhone/CarPlay perfectes segons Albert; Android Auto segueix ±10 amb 5.0.27, pendent la seva elecció temps+±10 o anterior/següent sense temps; veredicte CarPlay pendent. Anterior 5.0.24 finals sencers i crossfade apagat per defecte. Anterior 5.0.23 Android Auto, 5.0.22 «Carrusel de vidre»,
veredicte iPhone pendent: vegeu `docs/2026-12-29-CARRUSEL-VIDRIO.md`) (vegeu [CHANGELOG.md](CHANGELOG.md)).


- **Regla de vistes (Albert, 29/12/2026):** sempre que hi hagi més d'una cançó, selector Icones/Llista/Carrusel persistent; al carrusel lliscar només mira caràtules i la central reprodueix. Excepcions documentades a PENDIENTES (cua, descàrregues, vista general de llistes).

- **Idiomes:** castellà i català, amb separació d'usuaris.
- **Sense cost de serveis externs:** serveis públics gratuïts i sense clau.
  No cal registrar-se enlloc per fer-la servir.
- **Vostra:** s'instal·la al vostre servidor i les vostres dades es queden a
  casa.

---

## Què fa

| | |
|---|---|
| **Biblioteca** | les vostres cançons, els vostres àlbums, els vostres artistes, amb caràtules |
| **Llistes** | les vostres i les de cada un, sense barrejar-les |
| **Karaoke** | lletra sincronitzada paraula per paraula, i puntua com cantes |
| **Carrusel** | la cua com a targetes de vidre girant en 3D (5.0.11) |
| **Escoltar junts** | «Amb els teus»: una sala amb codi i tothom sent el mateix |
| **Mode festa** | cua col·laborativa: cadascun hi posa la seva des del seu mòbil |
| **Barreja de gustos** | una llista amb el que li agrada a cadascú |
| **Ràdio** | la cançó que sona i el que se li assembla, sense parar mai |
| **Automix** | fon una cançó amb la següent, sense silencis |
| **Què sona?** | reconeix una cançó entre les que ja has escoltat |
| **Enganxar un enllaç** | de YouTube, Deezer o Apple Music, i tries la bona |
| **Música semblant** | de MusicBrainz la idea, de casa les cançons |
| **Offline** | app instal·lable que funciona sense connexió |

I de regal: equalitzador de 10 bandes, color de la caràtula que teny l'app,
ona a la barra, anàlisi de la cançó, joc d'endevinar, historial i fites
musicals.

---

## Com s'instal·la

Cal **Python 3** i un servidor (o el teu propi ordinador). Res més: ni base de
dades a part, ni Node, ni dependències per instal·lar.

```bash
git clone https://github.com/EL-TEU-USUARI/soundds.git
cd soundds
python3 servidor.py 8901
```

Obre `http://localhost:8901`, crea el teu usuari i ja està. El primer cop
l'aplicació et dóna la clau d'administrador per la consola.

### Per deixar la lletra de les cançons

El karaoke funciona amb lletra en format LRC. També hi ha un sincronitzador
propi dins l'app: hi poses la lletra, li dónes al play i vas marcant els
temps.

---

## Preparar el motor de YouTube (opcional)

si vols que sonin cançons de YouTube, cal `yt-dlp`:

```bash
python3 -m pip install yt-dlp
```

**Avís honest:** baixar àudio de YouTube pot anar contre les condicions d'ús
de YouTube. SoundDS està pensada per a ús familiar i privat, no com a servei
públic de streaming.

---

## Privadesa

SoundDS ho desa tot al teu servidor: usuaris, claus (amb hash), historial,
llistes i lletres. **No en surt res.** No hi ha analítiques, no hi ha
galetes de seguiment i no s'envia res a cap servei extern llevat de:

- MusicBrainz, per a les dades d'artistes i caràtules que falten;
- iTunes, Deezer i el motor de YouTube, per llegir els enllaços que
  engantxes.

El reconeixement de cançons funciona **dins del teu aparell**: l'empremta
acústica es calcula al teu mòbil i es desa al teu mòvil.

---

## Tecnologia

Python pur (sense frameworks) per al servidor, SQLite per a les dades i
JavaScript per a l'aplicació. L'empremta acústica, la FFT i l'equalitzador
estan escrits a mà. Es pot llegir sencer.

```
servidor.py        el servidor i totes les rutes
motor/             fonts musicals (YouTube, Deezer, iTunes, MusicBrainz)
motor/enlaces.py   llegir enllaços de Spotify/YouTube/Deezer/Apple
js/                l'aplicació (app.js, i18n.js, karaoke, reconeix…)
tests/             la suite de proves (més de 280)
```

---

## Proves

```bash
python3 -m pytest tests/ -q          # les del servidor
node tests/test_reconocer.js         # i les del client, una a una
```

Les proves no depenen d'internet: hi ha un motor simulat perquè la suite
funcioni sempre igual.

---

## Llicència

[MIT](LICENSE): fes-la servir, canvia-la i comparteix-la com vulguis. El que
no és nostre està citat a [TERCEROS.md](TERCEROS.md).

Vols ajudar? Llegix [CONTRIBUTING.md](CONTRIBUTING.md). Els errors i les
idees s'obren a *Issues*.