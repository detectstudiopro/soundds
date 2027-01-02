# SoundDS — registro de cambios
## 5.0.30 - APK Android nativa + Android Auto pantalla completa (02/01/2027)
Albert aprova crear l'APK («incorpora tots els botons q es poden
veure a pantalla complerta») amb auditoria quirúrgica. La ruta
PWA/WebAPK estava esgotada (Estela ja PWA i seguia ±10). Nova APK
1.0.0 0 € instal·lació directa (codi a `android/`, detall a
`docs/ANDROID-AUTO-APK.md`): Android Auto pantalla completa,
caràtula gran, anterior/següent, play/pausa, línia i temps junts,
MAI ±10, botons extra repetir/aleatori/m'agrada/cua/llista, cua
navegable i seek a la línia. Una sola font d'àudio: la web sona
dins WebView i el natiu (MediaBrowserServiceCompat) només publica
estat i torna ordres a les mateixes funcions de sempre pel pont
`window.SoundDSAndroid` (nou a app.js, només dins l'APK).
iPhone/CarPlay intactes. Auditoria: fonts compilades contra API
26/29/31/33/34 (sense KVM no hi ha emulador viable aquí), àudio
real a Chromium 23/23 (sona RMS, durada/posició monotònica sense
salts, seek precís, final sencer, autoavanç segona sona sola, tots
els botons, xarxa tallada), unitari natiu 14/14, test_5030 7/7.
Pendent veredicte Estela/cotxe: pantalla completa i botons en
cotxe real, bloqueig, trucada, rotació, xarxa lenta.
## 5.0.29 - Autoavance: la segunda canción ya no entra muda (02/01/2027, en producción; veredicte CarPlay pendent)
Albert, vídeo y corrección por voz: la primera canción suena y al
pasar automáticamente a la segunda queda sin audio corriendo
minutos («Volverá» a 2:24 muda); tirar atrás/reiniciar la hace
sonar. Causa: el fundido de final/automix bajaba el volumen
ESCRIBIÉNDOLO como volumen de la persona (`volPoner(0,06)` dejaba
`_volPuro=0,06`) y la restauración dependía de que la rampa rAF
acabara; en segundo plano/CarPlay la rampa se congela y la
siguiente heredaba el mute. Ahora el fundido es un factor
(`_fundidoFactor`) que compone dentro de `volPoner()` sin tocar el
volumen de la persona, y `fundidoReset()` lo restaura siempre al
entrar canción nueva (sonarFicha, reproducir, emptied cancelando
la rampa congelada y red de seguridad en playing). La vigía de
silencio digital medido vale ahora para todo origen, no solo
copias locales: una de red muda corriendo se re-resuelve en el
mismo punto. Anterior/siguiente/tiempo intactos (5.0.28: anterior
siempre a la canción anterior). Botones iPhone/CarPlay perfectos
según Albert. Android Auto SIN TOCAR: sigue ±10 con 5.0.27 en su
coche; pendiente la elección de Albert entre tiempo+línea con
±10 o anterior/siguiente sin tiempo. Ruta PWA/WebAPK agotada:
Estela ya la tiene instalada en Android y sigue ±10; alternativa
solo con su aprobación: app nativa/APK. Regresión:
tests/test_5029_autoavance_sonando.js. Builder-testat; veredicte
CarPlay pendent: cambio automático a la segunda sonando solo.
## 5.0.28 - «Anterior» siempre a la canción anterior (02/01/2027, en producción; veredicte CarPlay pendent)
Albert, vídeo CarPlay: «Volverá» de Dani Martín a 2:24, pulsa
anterior y vuelve a 0:03 de la misma canción; línea/tiempo y
anterior/siguiente se veían correctos. Causa: el comportamiento
«como Spotify» del 22/12/2026 —si la canción llevaba más de 3 s,
«anterior» la reiniciaba—. Albert lo corrige: «anterior» es la
canción anterior de la cola SIEMPRE, lleve lo que lleve sonando,
nunca reinicia la actual. Misma función `anterior()` en app.js
(único dueño MediaSession) para el botón de la app y
`previoustrack` (CarPlay/Android Auto/bloqueo); `nexttrack` sigue
con `siguiente`. En la primera envuelve a la última; con una sola
canción, anterior es ella misma. iOS/CarPlay seekto/posición y
Android Auto seekto a null (5.0.27) intactos. Regresión:
tests/test_anterior.js reescrito (caso 2:24 incluido). Builder-
testat; veredicte CarPlay d'Albert pendent: anterior a mitad de
canción salta a la anterior.
## 5.0.27 - Android Auto: seekto també a null, temps publicat (01/01/2027, en producció; veredicte cotxe pendent)
Albert, foto del cotxe amb 5.0.26: «Segueix igual» — ±10 i barra
ondulada sense temps. La combinació comunitat (posició + seekto +
prev/next) no ha funcionat al seu Android Auto. Variant següent: a
Android seekto també a null a totes les rutes (publicar, playing,
pont crossfade), seekbackward/seekforward a null sempre, només
previoustrack/nexttrack com a joc direccional registrat en darrer
lloc, i setPositionState continua publicat amb durada/posició
perquè el temps corri. iOS/CarPlay conserva seekto i posició;
finals sencers 5.0.24 intactes. Regressió:
tests/test_5027_android_seekto_null.js. Builder-testat; validació
cotxe: targeta amb anterior/següent (no ±10) i temps corrent.
## 5.0.26 - Android Auto: temps/barra I anterior/següent (01/01/2027, en producció; veredicte cotxe pendent)
Albert: «clar que vull el temps i també el endavant i darrera» i demana
buscar a la comunitat/GitHub. Trobat: el ±10 el crea el parell
seekbackward/seekforward registrat (amb els dos parells, Chrome Android
tria seek al compacte; issue Chrome Android), no la posició publicada.
Combinació dels reproductors web (web.dev Media Session): posició
publicada (setPositionState amb durada/posició) + seekto (barra
arrossegable) + previoustrack/nexttrack, seek± a null sempre i
anterior/següent registrats en darrer lloc. Es restaura el temps a
Android (retirat a 5.0.25), seekto torna a Android, pont crossfade
reassert amb retard per si Chrome re-lliga la sessió al segon element,
ràdio neteja posició (directe sense final). CarPlay i finals sencers
5.0.24 intactes. Regressió: tests/test_5026_android_temps_i_botons.js.
Builder-testat; veredicte cotxe Albert/Estela pendent: temps corrent +
anterior/següent sense ±10. Si Chrome encara imposa ±10 per omissió
amb element seekable, és límit de plataforma web/PWA i l'opció triable
quedaria documentada aquí.
## 5.0.25 - Android Auto: anterior/siguiente, sin ±10 (01/01/2027, en producción; veredicte cotxe pendent)
Albert confirma 5.0.24: ya no se cortan las canciones, pero Android Auto
seguía enseñando +10/-10. Causa: publicar posición/duración
(`setPositionState`) marca el medio como «seekable» para Chrome y Android
Auto elige los botones ±10 en vez de anterior/siguiente, aunque los
handlers seekbackward/seekforward/seekto estén a null en todas las rutas
(principal, puente crossfade, radio, playing). Ahora en Android NO se
publica posición (`setPositionState(null)` en publicarMediaSession y
publicarPosicionSistema) y anterior/siguiente se registran en último
lugar tras borrar seek. Compromiso documentado: se pierde la barra de
progreso en coche/pantalla de bloqueo Android; dentro de la app sigue
igual. iOS/CarPlay intacto (posición y duración como 5.0.20/5.0.24),
finales enteros 5.0.24 intactos. Regresión:
tests/test_5025_android_sense_seek.js (9 aserciones); suite SKIP_RED=1:
165 en verde, 0 en rojo. Builder-testado; veredicto coche Albert/Estela
pendiente: anterior/siguiente sin ±10.
## 5.0.24 - Finales enteros y Android Auto sin ±10 del puente (01/01/2027, en producción; veredicte cotxe pendent)
Albert: «SoundDS torna a tallar les cançons, abans que acabin i continua
sent +10 i -10 a Android». Causes al codi: (1) el final de cançó
(fundido de 3 s y salto a la siguiente) se decidía con la duración de la
FICHA del catálogo (`duracionFiable`); si la ficha es más corta que el
audio real, se saltaba antes de que acabara. Ahora el final se decide
con la duración REAL del elemento (`duracionFinReal`), y solo si esa
duración es absurda contra la ficha (>1,5×, estimación inflada del
fragmentado) manda la ficha. (2) El AUTOMIX (crossfade) venía ACTIVO a
3 s por defecto para todo el mundo sin haberlo elegido: fundía el final
de cada canción y su segundo elemento de audio (el puente), al sonar,
hacía que Chrome repusiera sus acciones seek ±10 por omisión en Android
Auto en vez de anterior/siguiente, pese al arreglo 5.0.23. Ahora el
fundido nace APAGADO y solo se enciende si se elige en Configuración;
y si se elige, al sonar el puente se borran los seek y se republica la
sesión de la canción principal. Sin tocar MediaSession (único dueño
app.js), llamada 5.0.21, memoria 5.0.22 ni tarjeta 5.0.23. Regresión:
tests/test_5024_tall_i_android.js (15 aserciones) y test_automix.js
actualizado (enciende el fundido a mano, como quien lo elige).
Pendiente: veredicto de Albert/Estela en el coche (anterior/siguiente,
sin ±10) y finales enteros en iPhone/Android.
## 5.0.23 - Android Auto: anterior/siguiente y tarjeta al día (01/01/2027, en producción; veredicte cotxe pendent)
Albert, foto d'Android Auto: «No es pot veure en pantalla completa com
CarPlay. No hi ha endavant i enrera sinó el +10 i −10. Poses una llista,
busques una altra cançó, sona però la pantalla es queda així» — sonava
«Tramuntana» (Guitarricadelafuente) i la targeta deia «Confia en mi / Ai
tunes Roberto tablas». El ±10 ja l'havia reportat Estela el 24/12/2026.
Causes al codi: (1) `seekbackward`/`seekforward` només es borraven si una
versió anterior els havia registrat en aquella sessió (`_juego ===
'saltos'`, que ja ningú posa), així que en sessió nova Chrome conservava
les seves accions ±10 per omissió i Android Auto es quedava amb aquest
joc en comptes d'anterior/siguiente, tot i que `nexttrack`/
`previoustrack` sí que es registraven; a més es registrava `seekto` i es
publicava `setQueue` amb la cua BUIDA, que diu al sistema «zero
cançons». (2) La metadata de la cançó nova es publicava en pausa —abans
de resoldre i en seleccionar, quan el reproductor encara no està en
PLAYING— i en arrencar només es canviava `playbackState`: Chrome/Android
Auto no refrescava la targeta. Arreglo sense trencar res: seek ±10
borrats SEMPRE (cada publicació i en sonar), en Android fora també
`seekto` (la barra es segueix publicant; dins l'app ±10 i barra igual;
es perd només arrossegar la barra des de bloqueig/cotxe a Android), fora
el `setQueue` buit, i en sonar de debò (`playing`) es republica la
metadata sencera en estat playing si el que sona no és l'últim publicat
així (mateixa cançó tras buffering: no es toca, sense parpelleig a
CarPlay; mai damunt una trucada, 5.0.21 intacta). La ràdio també borra
anterior/siguiente/seek en publicar-se i en tornar a una cançó es
republica la seva metadata. Pantalla completa: límit de plataforma —
SoundDS és web/PWA i Android Auto només li dona la targeta de mitjans de
Chrome al costat de Maps (Coolwalk decideix el layout; tocar la targeta
l'expandeix dins Android Auto, però no hi ha plantilla de pantalla
completa per a una web; això demanaria app nativa amb
MediaBrowserService, sense OK d'Albert no es fa). Caràtula gran ja es
publica (512). Tests nous `tests/test_5023_android_auto.js` (15
assercions: seqüència llista→cerca→sona en Android i iPhone) i
`test_media_session.js` posat al dia i tornat a la suite; suite sencera
sense xarxa 163 en verd, 0 en vermell. Pendent:
veredicte d'Albert/Estela al cotxe — anterior/siguiente a la targeta,
targeta que canvia en posar una cançó des de la cerca mentre sona una
llista, i que CarPlay/iPhone segueixen com abans.
```novedades-es
correcciones:
- Android Auto: botones de canción anterior/siguiente en vez de -10/+10, y la tarjeta enseña la canción que suena
```
```novedades-ca
correccions:
- Android Auto: botons de cançó anterior/següent en comptes de −10/+10, i la targeta ensenya la cançó que sona
```
## 5.0.22 - Cançó de memòria corrent sense so (31/12/2026, en producción; veredicte iPhone pendent)
Albert: «Corre i no reprodueix i és una cançó q havia escoltat fa una
estona» — «Cadillac solitario» de Loquillo, 0:22/3:35, pausa a la
vista i cap so. La vigia de silenci de la 5.0.19 només caçava
`readyState < 2` o durada absurda contra la fitxa, i aquesta còpia
tenia durada correcta i dades: se li escapava. A més la detecció de
MP4 fragmentat només mirava la marca major (`ftypdash/iso5/iso6`):
un fragmentat amb marca major `mp42/isom` i `dash/iso5/iso6` entre
les marques COMPATIBLES, o amb caixes `moof/mfra`, es guardava i es
servia mut en blob. Arreglo sense trencar res: (1) `esAudioFragmentado`
llegeix la capçalera `ftyp` sencera (major + compatibles
dash/iso5/iso6/msdh/msix) i recorre les caixes de primer nivell dels
primers 64 KB buscant `moof/mfra`; (2) guardar memòria, precarregar i
descargar rebutgen el fragmentat amb aquesta detecció central, i al
llegir la còpia mala es borra i es resol de xarxa (camí existent);
(3) vigia de silenci DIGITAL mesurat: si l'analitzador ja muntat mesura
rms ~0 durant 4 s amb la posició avançant, volum posat i sense
fundits/son/joc/trucada, la còpia es tracta com a fallo, es borra i es
re-resol de xarxa en el mateix punt (una intro fluixa no és silenci
digital); (4) el graf WebAudio suspès/interromput —element corrent
sense so a l'iPhone— es desperta mentre sona, mai damunt una trucada
ni amb la pantalla apagada a Android amb còpia captureStream.
MediaSession segueix amb un sol propietari, sense element silenciós
nou. Test `tests/test_5022_memoria_muda.js` (15 assercions, lògica
real de detecció amb caixes construïdes); asserció de la 5.0.18
actualitzada a la detecció central; suite sense xarxa 161 en verd,
0 en vermell. Pendent: Albert repeteix
«Cadillac solitario» a l'iPhone i confirma que sona; si la còpia era
d'un altre format mut sense analitzador muntat, quedarà documentat.
```novedades-es
correcciones:
- Una canción ya escuchada ya no corre en silencio: suena o se vuelve a buscar
```
```novedades-ca
correccions:
- Una cançó ja escoltada ja no corre en silenci: sona o es torna a buscar
```
## 5.0.21 - Trucada al cotxe: la música no parava i en penjar no reprenia (31/12/2026, en producción; veredicte iPhone/CarPlay pendent)
Albert, al cotxe amb CarPlay: «Escolto música, em truquen i no es
para la música. L'haig de parar a mà i quan acaba la trucada haig de
tornar a donar al play». Causes: ningú escoltava la interrupció del
sistema (`navigator.audioSession` «interrupted»/«active», els
AudioContext «interrupted», ni la pausa que el sistema imposa a
l'element), la vigía de cobertura resucitava la cançó pausada als
~8 s damunt la trucada, el despertar del silenci lluitava per
l'àudio, i la pausa a mà esborrava la intenció de sonar, així que en
penjar res no reprenia. Arreglo: interrupció = pausa automàtica
conservant `_quiereSonar`, cap vigía/despertar resucita mentre duri,
i en tornar la sessió a «active» (o un context que estava
«interrupted» torna a «running») reprèn sola on anava. La pausa a mà
segueix manant i cancel·la la reanudació. Les pauses nostres es
marquen (`pausaNuestra`) per no confondre-les amb les del sistema
(son, jocs, karaoke). MediaSession segueix amb un sol propietari,
sense element silenciós en bucle. Test
`tests/test_5021_trucada_carplay.js` (12 assercions, lògica real amb
stubs); suite sense xarxa 160 en verd, 0 en vermell (el
`test_pantalla_bloqueada` ja donava 1 FALLA a la 5.0.20, sense canvi).
Pendent: Albert confirma al cotxe que en trucar la música para sola
i en penjar reprèn sola; si Safari no mana cap senyal d'interrupció
a la PWA bloquejada, quedarà documentat com a límit.
```novedades-es
correcciones:
- Si te llaman en el coche, la música se para y sigue al colgar
```
```novedades-ca
correccions:
- Si et truquen al cotxe, la música es para i segueix en penjar
```
## 5.0.20 - CarPlay: duración de 8 minutos para una canción de 4:03 (30/12/2026, en producción; veredicto iPhone/CarPlay pendiente)
Albert envió dos fotos: app 0:23/4:03, CarPlay 0:40/-7:25 (total
~8:05) para «Viva la Vida». Causa: la app (`duracionFiable`) ya
mandaba la ficha (243 s) contra la estimación inflada de Safari,
pero la sesión del sistema (`duracionSesionReal`, pantalla de
bloqueo/CarPlay) hacía lo contrario: si ficha y audio diferían
mucho, devolvía `audio.duration` (~485 s). Arreglo asimétrico, la
misma regla en app y coche: estimación mucho mayor que la ficha =
manda la ficha; audio mucho menor (acaba antes, caso 28/12) = manda
el audio. Además la posición de la sesión usa `posicionVisible()`
(la de la app) y se republica en `playing` (al sonar de verdad),
porque iOS extrapola desde la posición publicada y publicarla en
`play` antes de cargar adelantaba CarPlay. Sin tocar reproducción,
MediaSession sigue con un solo dueño y sin publicar en `timeupdate`.
Test `tests/test_5020_carplay_duracion.js` (243/485->243,
462/320->320). Pendiente: Albert confirma en el coche que
«Viva la Vida» marca 4:03 y la posición coincide con la app.
```novedades-es
correcciones:
- En el coche, la duración y la posición coinciden con la app
```
```novedades-ca
correccions:
- Al cotxe, la durada i la posició coincideixen amb l'app
```
## 5.0.19 - «Viva la Vida» muda otra vez y duración que crecía sola (29/12/2026, en producción; veredicto iPhone pendiente)
La 5.0.18 no bastó. Logs VPS 13:34 CET: Albert cargó la 5.0.18 de
verdad (assets `?v=5.0.18`), buscó «Coldplay viva la vida», tocó el
primer resultado y la canción salió otra vez de la memoria del aparato
(sin petición de audio a la red): 0:35/7:11 en silencio. El
`cliente-fallo` NotSupportedError no llegó hasta las 13:35:36, cuando
el reintento resolvió de red (206) y ya sonó, pero con la duración
creciendo sola: 7:11 → 8:04 en un minuto, posición 1:21, cuando la
canción dura 243 s (ficha) / 242,16 s (audio medido: 3.919.945 bytes,
`ftypdash`, volumedetect media −21,7 dB, pico −7,7 dB: el audio es
real y suena; el fallo es del cliente). Causa: la 5.0.18 dejó de
GUARDAR MP4 fragmentado, pero la copia vieja ya guardada se seguía
sirviendo al LEER; Safari la «reproduce» muda con el tiempo corriendo
y estima la duración del fragmentado creciendo mientras suena.
Arreglo: `leerMemoria`/`leerDescarga` validan la cabecera
(`ftypdash/iso5/iso6`) y borran la copia mala para resolver de red;
vigía de silencio: copia local que a los 3,5 s no tiene datos
(readyState < 2) o declara una duración absurda contra la ficha se
trata como fallo y se re-resuelve sin memoria; duración: si la
estimación de Safari se aparta de la ficha (>12 % arriba o <15 %
abajo) manda la ficha (243 s estables) y las correcciones al alza ya
no se aceptan. Test `tests/test_5019_viva_duracion.js`. Pendiente:
Albert repite «Viva la Vida» en el iPhone y confirma sonido con
0:xx/4:03 estable.
```novedades-es
correcciones:
- Las canciones repetidas suenan y el tiempo ya no crece solo
```
```novedades-ca
correccions:
- Les cançons repetides sonen i el temps ja no creix sol
```
## 5.0.18 - «Viva la Vida» de memoria no sonaba (29/12/2026, en producción; veredicto iPhone pendiente)
Albert puso «Viva la Vida» de Coldplay como ayer y no sonó: tiempo
corriendo en silencio y el reproductor acabó enseñando «Volver a
Disfrutar» de El Canto del Loco. Logs VPS 13:12 CET: la canción salió
de la memoria automática del aparato (sin petición de audio a la red),
Safari dio `NotSupportedError` y el reintento volvió a caer en el mismo
blob muerto, así que saltó a la siguiente de la cola. Causa: el audio
de YouTube es MP4 fragmentado (`ftypdash`, comprobado resolviendo dos
veces en producción: 206, audio/mp4, 3.919.945 bytes); por rangos
suena, pero guardado como blob Safari lo rechaza. Arreglo: no se
guarda MP4 fragmentado ni blob incompleto en la memoria (ni en la
precarga); si una copia del aparato falla, se borra y se re-resuelve
de red sin pasar otra vez por la memoria, sin saltar a otra canción;
copia corrupta al leer se descarta; el tiempo ya no extrapola con
error de audio. Pendiente: Albert repite «Viva la Vida» en el iPhone
(la copia mala se borra sola y suena de red) y confirma que suena.
```novedades-es
correcciones:
- Las canciones repetidas que no sonaban ahora suenan
```
```novedades-ca
correccions:
- Les cançons repetides que no sonaven ara sonen
```
## 5.0.17 - Los 16 puntos del vídeo de Albert (29/12/2026, en producción; veredicto iPhone pendiente)
Albert envió un vídeo de pantalla y confirmó: todo lo visto se arregla
antes que el reel de Flow. Puntos 5-20: nieve discreta (sin capas sobre
buscador/botones, sin muñeco tapando el saludo, copos suaves detrás);
inicio con selector Iconos/Lista/Carrusel y sin ayuda repetida bajo cada
carrusel; búsqueda de inicio y de Cercar como vista limpia sin mezclar
el contenido de debajo; vista Iconos de búsqueda arreglada (el selector
ya no es una columna gigante dentro de la rejilla); géneros con selector
y nombres enteros; Cercar con el buscador una vez arriba; reproductor
mini legible, siguiente etiquetada («Después: …») y tiempo que no vuelve
a 0:00 mientras suena; lista personalizada duplicada es/ca mostrada una
sola vez en el idioma activo y controles de lista con etiqueta;
«Tu música» sin ayuda repetida; Biblioteca con Descargas fuera del
selector, pestaña Listas en carrusel mostrando listas y Artistas sin
selector engañoso y con espacio entre nombres; panel familiar solo en
su pantalla (estaba huérfano fuera de toda vista y salía en todas);
Análisis con valores estables (media reciente; pulso solo si dos medidas
coinciden y entre 50-180, nunca un 195 suelto como cierto) y cajas sin
solapar; ecualizador con bandas logarítmicas (antes media pantalla en
puntos); letra/karaoke sin letra con estado digno y sin barra huérfana;
vista Disco que se queda en la elegida y se recuerda; resultados de
búsqueda sin duplicados ni artistas falsos de canal («7clouds»,
«Dan Music»). Sin tocar búsqueda→sonido, lock screen/MediaSession ni
CarPlay. Pendiente: veredicto de Albert en iPhone real, punto por punto.
```novedades-es
correcciones:
- Nieve discreta, carrusel con selector en inicio y búsqueda limpia
- Reproductor legible y análisis sin números falsos
```
```novedades-ca
correccions:
- Neu discreta, carrusel amb selector a l'inici i cerca neta
- Reproductor llegible i anàlisi sense números falsos
```
## 5.0.16 - Error de letra por palabras y marca de la que suena (29/12/2026, en producción; veredicto iPhone pendiente)
Albert, iPhone 12:04: aviso rojo «ReferenceError: Can't find variable:
l en app.js:17197» con el carrusel abierto. Causa: en
letraMarcarPalabra() la variable `l` era del primer bucle y se usaba en
el segundo, fuera de ámbito; saltaba en cada timeupdate con letra por
palabras cargada. Arreglo: se lee la línea de letraPalabras[k] en el
propio bucle. Además, en el carrusel de escucha la canción que suena
se distingue siempre mientras se navega (⏸/▶ y borde verde, sea
central o lateral); la central mirada que no suena lleva ▶. Al tocar
la central, cabecera y central coinciden (modelo 5.0.14).
Pendiente: veredicto de Albert en iPhone real (sin aviso rojo al abrir
carrusel, deslizar y tocar la central).
```novedades-es
correcciones:
- Fuera el aviso rojo de error al escuchar con el carrusel abierto
- En el carrusel se ve siempre qué canción está sonando
```
```novedades-ca
correccions:
- Fora l'avís vermell d'error en escoltar amb el carrusel obert
- Al carrusel es veu sempre quina cançó està sonant
```
## 5.0.15 - Carrusel en todas las pantallas con canciones (29/12/2026, en producción; veredicto iPhone pendiente)
Alcance completo pedido por Albert: selector de vista con tres opciones
—Iconos (rejilla), Lista y Carrusel— persistente (localStorage +
preferencia de cuenta) y con paridad ca/es en: pantalla de inicio
(sección Carrusel de carátulas), Biblioteca, Favoritos, lista abierta,
resultados de búsqueda y «Tu música» (recientes, más escuchadas y
top 10) y Descubrir/Sorpréndeme. REGLA GENERAL (Albert, 29/12/2026):
siempre que haya más de una canción, selector Iconos/Lista/Carrusel;
en carrusel, deslizar/tocar laterales solo mira carátulas sin
reproducir ni resolver nada; tocar la central reproduce esa canción
(en búsqueda y top 10, por el camino de siempre oirResultado, con la
cola de resultados). «+ Llista» sigue en cada resultado de búsqueda en
cualquier vista (en carrusel va en la tarjeta central que se mira,
junto a Guardar). Componente único coverflowMontar reutilizado en
todas partes, incluido el inicio v3.
Excepciones documentadas («pero no trenquis res»): la Cola (reordenar/
quitar es su función y el carrusel lo escondería), Descargas (gestión:
preparar/borrar) y la vista general de listas quedan como están hasta
hacerlas sin riesgo; ver PENDIENTES.
Veredicto de Albert en iPhone real pendiente.
```novedades-es
mejoras:
- Vista Carrusel de carátulas en inicio, biblioteca, listas, búsqueda y Tu música: desliza para mirar, toca la del centro para que suene
- Selector Iconos / Lista / Carrusel que se recuerda
```
```novedades-ca
millores:
- Vista Carrusel de caràtules a inici, biblioteca, llistes, cerca i La teva música: llisca per mirar, toca la del centre perquè soni
- Selector Icones / Llista / Carrusel que es recorda
```
## 5.0.14 - Carrusel: navegar no reproduce (29/12/2026, en producción; veredicto iPhone pendiente)
Decisión de Albert tras la 5.0.13: el problema del carrusel es que cada
cambio busca/resuelve la canción y tarda, y eso lo rompe. Nuevo modelo:
deslizar o tocar laterales SOLO mueve las carátulas, sin reproducir ni
resolver nada; la que suena sigue sonando y la cabecera no cambia. La
canción solo cambia y suena al tocar la tarjeta central; si la central
ya es la que suena, play/pausa como antes. Al entrar en la pestaña el
carrusel se centra en la que suena. Textos de ayuda ca/es actualizados.
Se mantiene lo de la 5.0.13: decoración de Reyes pequeña que no tapa,
generación anti-carrera en sonarFicha, salto por error con tope y
cabecera sincronizada al confirmar.
Pendiente: veredicto de Albert en iPhone real.
```novedades-es
mejoras:
- En el Carrusel ahora navegas por las carátulas sin parar la música; la canción cambia solo al tocar la del centro
```
```novedades-ca
millores:
- Al Carrusel ara navegues per les caràtules sense parar la música; la cançó canvia només en tocar la del centre
```
## 5.0.13 - Cadena de canciones, cabecera y decoración (29/12/2026, en producción; veredicto iPhone pendiente)
Vídeo de Albert («Varies coses i cap bona») tras la 5.0.12:
1) Decoración de Reyes gigante tapando Inicio: los SVG no tenían tamaño
propio y, sin el CSS aplicado, el navegador los pintaba a tamaño por
defecto. Arreglo: width/height cerrados en cada SVG (estrella 40px,
camellos 48/42/36px, muñeco 76px), escena con overflow hidden y
pointer-events none siempre.
2) Cadena de canciones muertas al cambiar desde el carrusel: no había
guarda de generación — una resolución o reintento viejo podía terminar
después que el cambio nuevo, resucitar la canción anterior y romper la
cadena; el swipe además disparaba también el click de la tarjeta (doble
cambio por gesto), y un fallo de resolución dejaba la canción muerta sin
saltar. Arreglo: generación en sonarFicha (solo la última manda, tras
cada await), reintento cancelado si ya se cambió de canción, click
suprimido tras swipe y salto por error con tope de 3 (se olvida al
sonar algo).
3) Cabecera y carrusel desajustados: la cabecera solo se actualizaba al
resolver bien y la central ya era la nueva. Arreglo: título, artista,
reproductor y carrusel se pintan con la canción nueva desde el primer
momento, también mientras se resuelve o si falla.
Reproductor, lock screen/MediaSession y búsqueda intactos; sin textos
nuevos (paridad ca/es intacta). Tests: test_carrusel.js ampliado (36/36),
suite completa sin red en verde.
Pendiente: veredicto de Albert en iPhone real (decoración pequeña que no
tapa, varias canciones seguidas desde el carrusel sonando, central =
cabecera siempre).
```novedades-es
correcciones:
- Cambiar de canción desde el Carrusel ya no rompe la reproducción
- La cabecera y la tarjeta central dicen siempre la misma canción
- La decoración de Reyes ya no tapa la pantalla de inicio
```
```novedades-ca
correccions:
- Canviar de cançó des del Carrusel ja no trenca la reproducció
- La capçalera i la targeta central diuen sempre la mateixa cançó
- La decoració de Reis ja no tapa la pantalla d'inici
```
## 5.0.12 - Carrusel visible y reintento sin caché (29/12/2026, en producción; veredicto iPhone pendiente)
Dos fallos vistos por Albert en iPhone real minutos después de la 5.0.11:
1) Carrusel vacío: panel verde, solo la parte baja del SOUNDDS recortado.
Causas: escena con alto mínimo 340px + ayuda en un panel de ~280px,
centrada con overflow hidden (recorte por arriba y abajo), y tarjetas con
preserve-3d + backdrop-filter, que WebKit en iOS deja de pintar. Arreglo:
escena que cabe en el panel, SOUNDDS entero arriba, tarjetas centradas en
vertical, vidrio translúcido sin backdrop-filter, sin translateZ, panel
con más alto (46dvh) y central visible también con cola de una canción.
2) «Me Vuelves Puto Loco» (Dani Martin) desde el hero de inicio no sonaba
y quedaba en 0:00. Causas: el hero lanzaba sonarFicha sin poner cola, así
que el salto por error no tenía siguiente y el carrusel no tenía qué
pintar; y el reintento tras fallo de audio resolvía desde la caché del
servidor, que devolvía la misma dirección muerta. Arreglo: sonarFicha
sincroniza la cola para todos los caminos (en cola se respeta, en
biblioteca la cola es la biblioteca, si no cola de una) y el reintento
fuerza re-resolución sin caché en cliente y servidor (ficha.forzar).
Reproductor, lock screen/MediaSession y búsqueda intactos; paridad ca/es
(sin textos nuevos). Tests: test_carrusel.js y test_resolver_cache.py
ampliados, suite completa sin red en verde.
Pendiente: veredicto de Albert en iPhone real (carrusel visible con
central y laterales; la canción de Dani Martin suena o salta a la
siguiente).
```novedades-es
correcciones:
- El Carrusel ya se ve en el iPhone: tarjeta central y laterales
- Si una canción falla, se reintenta de verdad y se salta a la siguiente
```
```novedades-ca
correccions:
- El Carrusel ja es veu a l'iPhone: targeta central i laterals
- Si una cançó falla, es reintenta de debò i se salta a la següent
```

## 5.0.11 - Carrusel coverflow de vidrio (29/12/2026, en producción; veredicto iPhone pendiente)
Vista nueva «Carrusel» en la pantalla de escucha, aprobada por Albert
tras una prueba interactiva: la canción que suena en el centro, grande
y recta; las vecinas de la cola a los lados, giradas en 3D (rotateY) y
más pequeñas; tarjetas de vidrio (backdrop-filter con fallback) y
SOUNDDS gigante semitransparente detrás. Deslizar o tocar una lateral
cambia de canción por mover() (el camino de siempre); tocar la central
reproduce/pausa como esc-play. Vista añadida: no sustituye carátula ni
vistas del disco. Reproductor, lock screen/MediaSession, búsqueda y
resolución de audio intactos; paridad ca/es. Lógica pura en
js/carrusel.js, tests en tests/test_carrusel.js (24/24), suite completa
sin red en verde. Detalle docs/2026-12-29-CARRUSEL-VIDRIO.md.
Desplegada a producción el 29/12/2026 con el OK de Albert.
Pendiente: su veredicto en iPhone real.
```novedades-es
funciones:
- Nueva vista Carrusel: la cola como tarjetas de vidrio girando en 3D
mejoras:
- Desliza o toca una tarjeta lateral para cambiar de canción
```
```novedades-ca
funcions:
- Nova vista Carrusel: la cua com a targetes de vidre girant en 3D
millores:
- Llisca o toca una targeta lateral per canviar de cançó
```

## 5.0.10 - Duración/progreso/CarPlay (28/12/2026)
Barra ya no queda fija con duración estimada (5:20/7:42): corrección
grande se acepta, audio real manda si ficha difiere mucho, watchdog
500 ms repinta si iOS congela currentTime, ended publica final=duración
(nunca cero en CarPlay). Detalle docs/2026-12-28-DURACION-PROGRESO-CARPLAY.md.
Pendiente veredicto Albert iPhone/CarPlay.
```novedades-es
correcciones:
- Barra de progreso y CarPlay ya no se quedan fijos ni a cero
```
```novedades-ca
correccions:
- Barra de progrés i CarPlay ja no es queden fixos ni a zero
```

## 5.0.9 - Memoria automática de canciones, 500 MB (28/12/2026)

«Memòria de cançons automàtica» activada por defecto para todo el mundo y
desactivable expresamente en Configuración (ca/es): puede ocupar hasta
500 MB en el dispositivo; si se desactiva, las canciones pueden tardar
más en reproducirse y la memoria automática se borra. Almacén IndexedDB
separado de las descargas manuales (la evicción LRU nunca las toca),
clave canónica ISRC cuando existe, canción entera guardada en segundo
plano 15 s después de arrancar (o sin red extra si ya venía precargada),
respetando sin conexión y ahorro de datos; cuota iOS con evicción de la
mitad vieja y un solo reintento. Tiempos locales medidos, sin hipótesis:
base antes del cambio mediana 301,71 ms (resolver simulado 300 ms),
primera con memoria 301,75 ms, repetición desde memoria 1,08 ms.
Detalle en `docs/2026-12-28-MEMORIA-AUTOMATICA.md`; falta veredicto real
de Albert en iPhone (primera igual, repetición casi al instante).

```novedades-es
funciones:
- Memoria automática de canciones: al repetirlas suenan casi al instante
mejoras:
- Hasta 500 MB en el dispositivo, desactivable en Configuración
correcciones:
- La primera reproducción no se ralentiza por guardar la canción
```
```novedades-ca
funcions:
- Memòria de cançons automàtica: en repetir-les sonen gairebé a l’instant
millores:
- Fins a 500 MB en el dispositiu, desactivable a Configuració
correccions:
- La primera reproducció no es relanteix per desar la cançó
```

## 5.0.8 - Cadena de metadatos Deezer -> iTunes -> MusicBrainz (28/12/2026)

Verificado en la VPS que Deezer responde a su IP (HTTP 200, 239 ms;
20/20 estilos reconocidos con ISRC y portada, media 208 ms) y que la
búsqueda «Viva la Vida Coldplay» sale enriquecida y suena como antes.
Además, si Deezer falla/tarda/no reconoce, la búsqueda prueba iTunes
Search y después MusicBrainz: una sola intentada por proveedor,
timeouts cortos, plazo total acotado, circuito independiente por
proveedor y cache de consulta; sin reintentos ni bucles. Solo
metadatos, sin claves; audio, reproductor, lock screen y CarPlay
intactos. Límite documentado: MusicBrainz responde lento/inestable
desde la IP de la VPS (503/timeouts), queda como último recurso con
circuito. Detalle y estrés VPS/local en
`docs/2026-12-28-DEEZER-METADATOS-ESTRES.md`.

```novedades-es
funciones:
- Si Deezer falla, la búsqueda reconoce la canción con iTunes o MusicBrainz
mejoras:
- Metadatos oficiales verificados en producción
correcciones:
- Ningún proveedor de metadatos puede bloquear la búsqueda
```
```novedades-ca
funcions:
- Si Deezer falla, la cerca reconeix la cançó amb iTunes o MusicBrainz
millores:
- Metadades oficials verificades en producció
correccions:
- Cap proveïdor de metadades pot bloquejar la cerca
```

## 5.0.7 - Deezer como cerebro de metadatos, sin claves (28/12/2026)

Spotify exige Premium al propietario de la app de desarrollador y la casa
es 0 €: el reconocedor principal pasa a la API pública de Deezer, sin
claves ni cuenta. Solo metadatos (título limpio, artista, álbum, duración,
portada, explícita, ISRC); el audio no cambia y nunca se descarga audio de
Deezer. Adaptador aislado `motor/deezer_metadatos.py`, interruptor
`SOUNDDS_DEEZER_METADATOS=0`, cache 24 h, confianza mínima, deduplicación
por ISRC y versiones marcadas sin ocultarlas. Una sola intentada, timeout
corto, sin reintentos ni bucles: si Deezer falla/tarda, búsqueda actual
exacta a la primera. Estrés local y límites en
`docs/2026-12-28-DEEZER-METADATOS-ESTRES.md` (Deezer devuelve 403 a la IP
de la máquina de pruebas; falta verificar respuesta desde la VPS y el
veredicto real de Albert).

```novedades-es
funciones:
- Búsqueda con metadatos oficiales de Deezer, sin claves
mejoras:
- Menos duplicados y versiones marcadas
correcciones:
- Si Deezer falla, la búsqueda sigue como siempre sin esperar
```
```novedades-ca
funcions:
- Cerca amb metadades oficials de Deezer, sense claus
millores:
- Menys duplicats i versions marcades
correccions:
- Si Deezer falla, la cerca continua com sempre sense esperar
```

## 5.0.6 - Spotify como cerebro de metadatos (28/12/2026)

La búsqueda puede consultar Spotify Web API (Client Credentials) solo para
reconocer el track oficial: título limpio, artista, álbum, duración, portada,
año, explícita e ISRC. El audio no cambia y sigue resolviéndose como siempre;
no se toca reproductor, lock screen ni CarPlay, y nunca se descarga audio de
Spotify. Adaptador aislado `motor/spotify_metadatos.py`, claves solo en
`SPOTIFY_CLIENT_ID`/`SPOTIFY_CLIENT_SECRET` del servidor, interruptor
`SOUNDDS_SPOTIFY_METADATOS=0`, cache 24 h, confianza mínima, deduplicación por
ISRC y versiones cover/karaoke/directo/remix/acústica marcadas sin ocultarlas.
Una sola intentada, timeout corto, sin reintentos ni bucles: sin claves o si
Spotify falla/tarda, búsqueda actual exacta. Importador Spotify ampliado a
enlaces track/album además de playlist. Pruebas mock y estrés local en
`docs/2026-12-28-SPOTIFY-METADATOS-ESTRES.md`; falta crear la app/claves y el
veredicto real de Albert.

```novedades-es
funciones:
- Búsqueda con metadatos oficiales cuando Spotify está configurado
mejoras:
- Menos duplicados y versiones marcadas
correcciones:
- Si Spotify falla, la búsqueda sigue como siempre sin esperar
```
```novedades-ca
funcions:
- Cerca amb metadades oficials quan Spotify està configurat
millores:
- Menys duplicats i versions marcades
correccions:
- Si Spotify falla, la cerca continua com sempre sense esperar
```

## 5.0.5 - «Pagar» preparat (27/12/2026, sense pujar encara)

Botó «Pagar» (ca/es) al perfil, sota «Fer-me Pro (15 €/any)», cap a un
Payment Link placeholder (`PAYMENT_LINK_PRO` buit al servidor): amagat
fins que el coordinador creï el producte «SoundDS Pro» (15 €/any) i
ompli el link; llavors porta `client_reference_id`+`prefilled_email`.
Flux de sol·licitud manual intacte. Detall i activació per webhook
(pendent) a `docs/PAGAMENTS.md`. Problema documentat: la presentació
diu «0 €» mentre existeix el Pro de 15 € — text a decidir per Albert.

## 5.0.4 - «Dues reserves més abans de la Pi»

Estudi d'OpenTubeX (26/12/2026) i «Posa-ho» d'Albert: quan YouTube
estrangula la IP de la VPS, abans d'anar a la Pi es proven ara tres
reserves en ordre, ios_producer → visionos → web_embedded. visionos
es va mesurar aquí amb la IP estrangulada (extracció 2,6-3,0 s i
rangs 206 on android_vr donava 403; el format m4a continua primer si
n'hi ha) i web_embedded és l'últim client abans de la Pi, el reintent
contra 429 d'OpenTubeX; el 429 passa a ser senyal clara
d'estrangulament. En sa no canvia res: android_vr sona a la primera i
no es paga cap reserva. Si les tres reserves donen senyal clara, tall
a la Pi i marca de 30 minuts com fins ara, sense provar els clients
lents. Guany esperat petit (1-3 s en alguns casos), no substitueix la
Pi. Informe: docs/2026-12-26-OPENTUBEX.md.

```novedades-es
funciones:
- Dos clientes de reserva más antes de pedir ayuda a casa
mejoras:
- Cuando YouTube estrangula el servidor, más puertas antes de la Pi
correcciones:
- El 429 de YouTube ya se reconoce como estrangulamiento
```
```novedades-ca
funcions:
- Dos clients de reserva més abans de demanar ajuda a casa
millores:
- Quan YouTube estrangula el servidor, més portes abans de la Pi
correccions:
- El 429 de YouTube ja es reconeix com a estrangulament
```

## 5.0.3 - «Què sona: micròfon iPhone i Notes de Veu»

Foto d'Albert (25/12/2026): «Què sona?» a l'iPhone deia que no podia fer
servir el micròfon i enviava a «Ajustos → SoundDS → Micròfon», que no és
el camí d'una web app. La causa era que aquesta pantalla feia un
getUserMedia directe i convertia qualsevol error en el mateix avís,
mentre que el karaoke ja tenia la seqüència que funciona a iOS. Ara
«Què sona» pausa la cançó pròpia, suspèn el seu context i usa la mateixa
escala de permís del karaoke (sessió play-and-record, ajustos fins i
després àudio a seques, spoken-audio si existeix); el context de gravació
s'espera que corri, el micròfon no sona per l'altaveu (guany zero) i no
s'envia silenci si iOS no entrega mostres. Els errors diuen el camí real:
a Safari, «aA» → Ajustos del lloc web → Micròfon → Permet; a la web app
de la pantalla d'inici, tancar-la del tot i acceptar el permís en
tornar-la a obrir. L'alternativa queda escrita al panell: Notes de Veu,
10-12 segons, Compartir → Desa a Fitxers i triar la gravació; una
gravació curta s'envia sencera, sense retallar-li un quart. Ca/es.

```novedades-es
funciones:
- «¿Qué suena?» usa el micrófono del iPhone con la secuencia del karaoke
mejoras:
- La alternativa de Notas de Voz queda explicada en el panel
correcciones:
- El error de micrófono ya dice el ajuste correcto de Safari o de la web app
```
```novedades-ca
funcions:
- «Què sona?» fa servir el micròfon de l'iPhone amb la seqüència del karaoke
millores:
- L'alternativa de Notes de Veu queda explicada al panell
correccions:
- L'error de micròfon ja diu l'ajust correcte de Safari o de la web app
```

## 5.0.2 - «+ Llista a cada resultat de cerca»

Albert (25/12/2026): «Quan cerco una cançó a cerca de soundds, no se
com afegir-la a una llista». El botó era un ≡ petit sense text, i a la
cerca de l'Inici ni existia. Ara cada resultat de Cercar porta una
píndola evident «+ Llista» / «+ Lista» (40 px, text llegible) i cada
resultat de la cerca de l'Inici el mateix botó a la dreta; tocar-lo no
posa la cançó a sonar, obre el menú «Afegir a una llista» amb les
llistes existents i crear-ne una de nova (si la cançó no és a la
biblioteca, primer se'n desa la fitxa, com fins ara). Ca/es complets.
TV webOS (foto 25/12): el presentador tapava l'opció esquerra, el
rànquing la dreta i els noms sortien «J...»; a pantalles <=1400px es
reserven les dues columnes, presentador més petit i noms sencers.

```novedades-es
funciones:
- Añadir a una lista directamente desde cualquier resultado de búsqueda
mejoras:
- Cada resultado de búsqueda lleva «+ Lista», también en el Inicio
correcciones:
- El botón de añadir ya no es un símbolo pequeño sin texto
```
```novedades-ca
funcions:
- Afegir a una llista directament des de qualsevol resultat de cerca
millores:
- Cada resultat de cerca porta «+ Llista», també a l'Inici
correccions:
- El botó d'afegir ja no és un símbol petit sense text
```

## 5.0.1 - «Cap cançó tallada, i sense cobertura no s'atura»

Correcció (Albert, 24/12/2026 nit): les cançons es tallaven uns 13 s
abans d'acabar (7 finals d'Estela en una tarda). Era el silenci final
per analitzador: l'analitzador muntat per la normalització no hi sentia
senyal i el codi ho llegia com a silenci. Retirat del tot; cap cançó
es talla per silenci. L'«outro» marcat de SponsorBlock queda només
opt-in, apagat per defecte (també per a qui el tenia encès sense
tocar-lo), amb textos ca/es que ho diuen. Més endavant ja es mirarà si
es torna a posar i com.

Sense cobertura (els 4 punts de la nota): des de la còpia al dispositiu
també es precarrega la següent; en aleatori es baixa sencer, una a una,
l'àudio de les tres candidates (màxim tres, estalvi de dades
respectat); en tornar la xarxa la precarga es completa si la baixada
havia fallat; i si la cançó actual s'encalla sense cobertura i la que
ve ja és sencera a l'aparell, es passa a ella en comptes d'esperar.
Android Auto d'Estela (+/- en comptes de següent/anterior) queda a la
cua.

```novedades-es
funciones:
- En aleatorio, las tres candidatas se preparan enteras en el aparato
mejoras:
- Al volver la cobertura, la precarga de la siguiente se completa sola
correcciones:
- Ninguna canción se corta antes de acabar: fuera el silencio final
- Sin cobertura la música no para si la siguiente ya está en el aparato
```
```novedades-ca
funcions:
- En aleatori, les tres candidates es preparen senceres a l'aparell
millores:
- En tornar la cobertura, la precarga de la següent es completa sola
correccions:
- Cap cançó es talla abans d'acabar: fora el silenci final
- Sense cobertura la música no s'atura si la següent ja és a l'aparell
```

## 5.0.0 - «Joc en grup a la tele»

Mode sol i mode grup als jocs de la TV (Albert, 24/12/2026). En grup:
2/3/4/5/6 jugadors, cadascú amb el seu nom, torn que passa a cada
ronda i rànquing sempre en pantalla al marge dret, sense desplaçar el
joc centrat. Torneig pels 9 jocs amb encert (cançó, artista, dècada,
anunci, línia següent, llista, original, llampec i bingo; ruleta i
karaoke no tenen encert i queden fora): primer a completar 5.000
punts guanya el joc, i en acabar tots els jocs, guanyador final amb
el nom en gran, confeti i We Are The Champions cercada i sonada com
la resta de cançons, sense descarregar res. Opció de tornar a jugar
amb els mateixos jugadors. En fallar es resten punts a tots els jocs,
també en sol: −50 (−100 al llampec, meitat del valor a l'anunci,
−25 al bingo). Fletxes del comandament a totes les pantalles noves,
ca/es. El presentador ja no desapareix a webOS (Albert: «No es veu el
personatge del locutor i abans es veia»): si el 3D no pinta
(importmap/CDN/WebGL), es veu la seva imatge 2D, mai buit. Un joc
sense material en grup salta al següent en comptes de bloquejar el
torneig. El locutor té 15 comentaris nous de grup en català i
castellà (torns, encerts i errors que roten, ratxa, empat, nou líder,
guanyador de joc i final, següent joc i revanja), generats amb les
mateixes veus del pack després d'un pilot aprovat per Albert.
El grup es manté en canviar de joc a mà: noms, punts, victòries i
torn es conserven sense tornar a preguntar sol o grup, amb botó
clar «Sortir del grup · Joc sol» per tornar a sol. A dalt, entre el
títol SoundDS i Cercar, una sola línia amb el mode triat:
«Sol · X punts» o «Grup · Podi: A X · B X · C X» amb els 3 primers
ordenats i els noms complets; si no cap, es mou com el ticker de
notícies, marquesina suau amb pausa llegible a cada volta, sense
desbordar a 1280; sense joc amb mode triat, no hi posa res.
Botó «Restablir joc» amb confirmació en dos tocs: esborra grup,
punts i torn i torna a triar sol/grup, per jugar amb un altre grup
sense acabar la partida.

```novedades-es
funciones:
- Juego en grupo en la tele: 2 a 6 jugadores, turnos y ranking
- Torneo por los 9 juegos: primero a 5.000 puntos gana cada juego
- Ganador final con confeti y We Are The Champions
- El presentador comenta el juego en grupo: turnos, líder y ganador
mejoras:
- Si fallas, restan puntos en todos los juegos
correcciones:
- El presentador se ve siempre en la tele, también sin 3D
- El grupo se mantiene al cambiar de juego a mano
- Arriba se ve el modo: solo con tus puntos o el podio del grupo
```
```novedades-ca
funcions:
- Joc en grup a la tele: de 2 a 6 jugadors, torns i rànquing
- Torneig pels 9 jocs: primer a 5.000 punts guanya cada joc
- Guanyador final amb confeti i We Are The Champions
- El presentador comenta el joc en grup: torns, líder i guanyador
millores:
- Si falles, resten punts a tots els jocs
correccions:
- El presentador es veu sempre a la tele, també sense 3D
- El grup es manté en canviar de joc a mà
- A dalt es veu el mode: sol amb els teus punts o el podi del grup
```

## 4.8.4 - «La tele, centrada»

Joc i login de la TV centrats de veritat (webOS d'Albert, 24/12/2026:
«No està centrat»). Fora el padding-left de 410px que reservava la
columna del presentador i desplaçava tot el joc a la dreta — a webOS el
3D no es pinta i la columna quedava buida. Ara marges simètrics a totes
les pantalles de joc (#juego-tv compartit), amplades dins del
contenidor, presentador proporcional al marge sense tapar res, plató
amagat fins que el model es veu de veritat i login centrat amb els
botons apilats. Igual a FireTV. ca/es sense canvis de text.
Endevina l'anunci: la pista ja no es perd als segons ni depèn d'un
blur continu que webOS no pintava: mosaic canvas que s'aclareix en
6 passos visibles (punts), sense filter, i la imatge queda nítida
fins a respondre o sortir. Com més s'aclareix, menys punts: valor
possible en directe sobre la imatge, 300→250→200→150→100→50.
Fletxes del comandament a TOTA la TV (Albert, 24/12/2026: a l'inici
només es veia el punter i les fletxes no passaven): moviment espacial
2D a inici, pestanyes, targetes de jocs, cercar, llistes, reproductor,
ajustos, login i karaoke (keyCode webOS/FireTV), OK tria, focus ben
visible amb anell blanc+daurat; sense ratolí del comandament. En camps
de text, esquerra/dreta mouen el cursor i amunt/avall canvien.
A webOS, a més: keydown i keyup (la primera fletxa canvia el Magic
Remote de punter a 5-way i el sistema se la pot menjar), focus inicial
automàtic en entrar i en canviar de mode, i el punter quiet sobre una
opció ja no roba el focus que han mogut les fletxes.
Bingo musical: en equivocar-se ja no es queda aturat (Albert,
24/12/2026): la cel·la fallada es marca en vermell amb ✗, es diu
quina era i se segueix amb la següent cançó sense repetir la
revelada; la cel·la no queda bloquejada. De pas, la primera cel·la
del cartró també es pot marcar (actual=0 es llegia com «sense cançó»).

```novedades-es
funciones: Nada nuevo
mejoras: Nada nuevo
correcciones:
- La tele ya se ve centrada: juego y entrada
- Adivina el anuncio: la imagen se aclara por pasos y se queda
- Cuanto más se aclara, menos puntos: valor en directo
- Flechas del mando en toda la tele: inicio, pestañas, juegos, buscar, listas, reproductor y ajustes
- Bingo musical: si te equivocas, marca el error y sigue la siguiente canción
```
```novedades-ca
funcions: Res de nou
millores: Res de nou
correccions:
- La tele ja es veu centrada: joc i entrada
- Endevina l'anunci: la imatge s'aclareix per passos i es queda
- Com més s'aclareix, menys punts: valor en directe
- Fletxes del comandament a tota la tele: inici, pestanyes, jocs, cercar, llistes, reproductor i ajustos
- Bingo musical: si t'equivoques, marca l'error i segueix la següent cançó
```

## 4.8.3 - «Entrar a la tele amb codi»

La tele mostra un codi de 6 dígits («Entrar amb codi») i des del mòbil,
ja dins de SoundDS, s'aprova a /tv-codi.html. Sense teclejar la
contrasenya amb el comandament. Codi d'un sol ús, 10 minuts, ca/es.

```novedades-es
mejoras:
- Entrar en la tele con un código desde el móvil
```
```novedades-ca
millores:
- Entrar a la tele amb un codi des del mòbil
```

## 4.8.2 - «Ull a la contrasenya de la tele»

Login TV (webOS, 24/12/2026): ull per mostrar/amagar la contrasenya,
accessible amb comandament, ca/es; l'usuari ja no distingeix majúscules
ni espais del teclat de la tele; el bloqueig per massa intents ara es
diu clar amb els minuts, no «incorrectes»; anti doble enviament.
Principal: ull existent amb aria ca/es.

```novedades-es
mejoras:
- Ojo para ver la contraseña en la tele
```
```novedades-ca
millores:
- Ull per veure la contrasenya a la tele
```

## 4.8.1 - «Comparte el enlace y escucha sin cobertura»

Compartir hacia SoundDS (24/12/2026): en Android, SoundDS aparece en el
menú de compartir (share target) y el enlace se lee como pegado a mano;
en iPhone se pega en Buscar, como ya se podía. Ahora también TikTok, y
la canción elegida se puede guardar en la biblioteca sin sonar. Copia
temporal para sin cobertura: preparar la biblioteca o la cola actual,
una a una, dentro de SoundDS y en el dispositivo, con límite claro
(300 canciones / 3 GB), borrable canción a canción o todo de golpe.
Ya no se saca como fichero: no se reparte. La preparación nunca compite
con la canción tocada: espera calma y se aborta al tocar otra, para no
ocupar la cola de la Pi en estrangulamiento.

```novedades-es
mejoras:
- Preparar sin cobertura nunca retrasa la canción que tocas
funciones:
- Comparte un enlace a SoundDS desde otra app (Android)
- Guardar en tu biblioteca la canción de un enlace, también TikTok
- Preparar tu biblioteca para escuchar sin cobertura
correcciones:
- La copia sin cobertura ya no sale como fichero
```

```novedades-ca
millores:
- Preparar sense cobertura mai retarda la cançó que toques
funcions:
- Comparteix un enllaç a SoundDS des d'una altra app (Android)
- Guardar a la teva biblioteca la cançó d'un enllaç, també TikTok
- Preparar la teva biblioteca per escoltar sense cobertura
correccions:
- La còpia sense cobertura ja no surt com a fitxer
```

## 4.8.0 - «Como Aeri: álbum, sin explícitas y a cantar»

Ideas de Aeri (ytm-rs), código propio (24/12/2026). La versión de álbum
(audio oficial / canal Topic) manda sobre el vídeo en la búsqueda y, si la
cuenta lo pide, también al resolver una ficha guardada: misma canción,
duración casada, y si no existe suena el vídeo de siempre. Esconder
explícitas según la marca del catálogo (Deezer/Apple/título), en búsqueda
y cola. Silencio final: «outro» de SponsorBlock y, con el analizador ya
montado, 2 s de casi nada en los últimos 15 s hacen entrar la siguiente.
Bajar la voz por cancelación del canal central, con aviso de que con el
grafo puesto bloquear puede cortar. Reproductor mini compacto y tema
claro «Aire» (ya había 13 temas, normalización de volumen y repetir A-B;
el A-B ahora se limpia al cambiar de canción). Shazam verificado en vivo
con un fragmento real: Viva La Vida, Coldplay.

```novedades-es
mejoras:
- Suena la versión de álbum, sin escena de vídeo
- El silencio del final ya no se espera
funciones:
- Esconder canciones explícitas
- Bajar la voz para cantar tú
- Reproductor mini y tema claro Aire
correcciones:
- Repetir un trozo A-B ya no sigue en la canción siguiente
```

```novedades-ca
millores:
- Sona la versió d'àlbum, sense escena de vídeo
- El silenci del final ja no s'espera
funcions:
- Amagar cançons explícites
- Baixar la veu per cantar tu
- Reproductor mini i tema clar Aire
correccions:
- Repetir un tros A-B ja no segueix a la cançó següent
```

## 4.7.9 - «Etapas, crossfade, reglas y palabra a palabra»

Ideas de Mix One y Sidefind, código propio (24/12/2026). La radio de casa
tiene etapas por hora: cada una empieza con la siguiente canción y la que
suena nunca se corta; enlace secreto para el equipo de sonido, cambiable si
se filtra. Crossfade configurable (0/3/6/10 s) que empieza antes del final.
Listas inteligentes por reglas combinables (género, artista, años, veces,
sin escuchar, favoritas y orden). Letra palabra a palabra en la app
principal con la palabra llenándose y tiempos repartidos hasta la frase
siguiente. Escuchar juntos ya sigue también canciones que el invitado no
tiene en su biblioteca, con la ficha completa del anfitrión.

```novedades-es
mejoras:
- Crossfade configurable entre canciones, sin corte seco
- La letra marca cada palabra y se va llenando al cantarla
funciones:
- Etapas por hora en la radio de casa, sin cortar la que suena
- Enlace secreto para el equipo de sonido
- Listas inteligentes por reglas combinables
correcciones:
- Escuchar juntos funciona aunque no tengas la canción en tu biblioteca
```

```novedades-ca
millores:
- Crossfade configurable entre cançons, sense tall sec
- La lletra marca cada paraula i es va omplint en cantar-la
funcions:
- Etapes per hora a la ràdio de casa, sense tallar la que sona
- Enllaç secret per l'equip de so
- Llistes intel·ligents per regles combinables
correccions:
- Escoltar junts funciona encara que no tinguis la cançó a la biblioteca
```

## 4.7.8 - «Tu lista de Apple Music, y sin intro hablada»

Ideas de Melomaniac y Tamplay, código propio (24/12/2026). Importar una
lista pública de Apple Music por enlace ya funciona: se lee su página
pública (sin token de pago), igual que Spotify y YouTube Music, y las
canciones se casan con la búsqueda de siempre, con informe de no
encontradas. Cliente de reserva «ios_producer» antes de caer a la casa:
medido aquí, android_vr daba 403 al medir en 2 de 3 canciones e
ios_producer sonó en 3 de 3 (456-603 KB/s). Y saltar intro/sponsor/
autopromoción con SponsorBlock (gratis) más capítulos «Intro», con
interruptor para apagarlo en la pantalla de escucha.

```novedades-es
mejoras:
- Importa tu lista pública de Apple Music pegando el enlace
- Menos esperas: un cliente de reserva antes de ir a la casa
funciones:
- Saltar intro y anuncios al reproducir, con interruptor para apagarlo
correcciones:
- Apple Music ya no dice que no se puede importar
```

```novedades-ca
millores:
- Importa la teva llista pública d'Apple Music enganxant l'enllaç
- Menys esperes: un client de reserva abans d'anar a la casa
funcions:
- Saltar intro i anuncis en reproduir, amb interruptor per apagar-ho
correccions:
- Apple Music ja no diu que no es pot importar
```

## 4.7.7 - «La primera canción no espera a las precargas»

Albert midió la 4.7.6 en su iPhone: primera canción 15 s entre pulsar
escuchar y sonar; el resto, menos de 1 s. Medido en la VPS el mismo día:
extracción del cliente bueno 1,35 s + medir velocidad (403) 0,34 s +
resolvedor de casa 3,20 s + primer tramo de audio 0,30 s ≈ 5,2 s. Los
otros ~10 s eran competencia: al pulsar, la app lanzaba a la vez la
precarga de la siguiente, y las listas precargaban 3 canciones en
paralelo, llenando la cola de la Pi (máximo 3) justo delante de la
canción tocada. Ahora las precargas van una a una, no arrancan mientras
la tocada espera, y si la dirección viene fresca de la casa se salta el
probe de 64 KB. El log del servidor apunta el tiempo de cada resolución.

```novedades-es
mejoras:
- La primera canción arranca antes: las precargas ya no se le ponen delante
funciones:
- Todo lo demás sigue igual: vistas, repetir y búsqueda desde el Inicio
correcciones:
- Menos espera entre pulsar escuchar y que suene la primera canción
- En «Las 10 de hoy» la siguiente es la de la lista, no otra
```

```novedades-ca
millores:
- La primera cançó arrenca abans: les precàrregues ja no se li posen davant
funcions:
- Tot la resta continua igual: vistes, repetir i cerca des de l'Inici
correccions:
- Menys espera entre prémer escoltar i que soni la primera cançó
- A «Les 10 d'avui» la següent és la de la llista, no una altra
```

## 4.7.6 - «La primera canción ya no espera media canción»

| Qué cambia | Qué hace |
|---|---|
| **Corte al primer señal claro** | Si YouTube estrangula la IP del servidor (403, formato no disponible del cliente bueno o velocidad estrangulada), ya no se prueban los 6 clientes en secuencia (13-29 s medidos): se va directo al resolvedor de casa. Primera canción estrangulada: de 13-29 s a unos 5 s |
| **Memoria de 30 minutos** | Una señal clara marca el servidor 30 minutos: dentro de esa ventana, caché primero y si no, directo a la casa. Pasados los 30, una canción vuelve a probar el servidor |
| **Caché larga** | Una canción ya pedida se guarda mientras su dirección siga viva (hasta 4 h): repetir suena al instante sin tocar la Pi. La misma canción pedida por varias personas a la vez se resuelve una sola vez |
| **Cola hacia la casa** | Como mucho 3 resoluciones a la vez hacia la Pi; el resto espera con límite o sigue por SoundCloud/archive.org. La domótica manda |
| **Buscar desde el Inicio** | «¿Qué te apetece escuchar?» es un campo de verdad: se escribe allí mismo y los resultados salen debajo, sin saltar a la pestaña Buscar ni hacer scroll en el móvil |

```novedades-es
mejoras:
- La primera canción cuando YouTube estrangula el servidor tarda unos 5 segundos en vez de hasta medio minuto
- Buscar desde el Inicio sin cambiar de pestaña: escribes y los resultados salen allí mismo
funciones:
- La pestaña Buscar sigue igual, con sus vibraciones y herramientas
correcciones:
- Repetir una canción ya pedida suena al instante durante horas
```

```novedades-ca
millores:
- La primera cançó quan YouTube estrangula el servidor triga uns 5 segons en lloc de fins a mig minut
- Cercar des de l'Inici sense canviar de pestanya: escrius i els resultats surten allà mateix
funcions:
- La pestanya Cercar continua igual, amb les seves vibracions i eines
correccions:
- Repetir una cançó ja demanada sona a l'instant durant hores
```

## 4.7.5 - «Las vistas del disco, grandes y visibles»

| Qué cambia | Qué hace |
|---|---|
| **Escena grande** | La vista del disco ocupa toda la amplitud del panel y todo el alto disponible, como antes: en modo disco el bloque de repetir trozo y la ayuda se apartan (siguen en las demás pestañas), sin nombre de vista escrito y con la canción y el artista dentro de la vista, abajo del todo, en una pastilla legible |
| **Vídeos visibles en iPhone** | El servidor sirve /vistes/*.mp4 con rangos (206/Accept-Ranges), que iOS Safari exige para reproducir mp4: sin eso las vistas de vídeo salían negras. Rutas absolutas (la del póster desenfocado daba 404) |
| **Nunca negro vacío** | El póster de la vista se ve siempre debajo del vídeo y el vídeo solo aparece cuando suena de verdad: si no puede sonar, queda la imagen fija |
| **Vista entera** | Cada vista se ve completa dentro de la escena, sin recorte: el vinilo entero deshaciéndose, el círculo completo de la Rueda del Tiempo, el cassette entero. Si la proporción no llena la escena, alrededor va su propio fondo desenfocado |
| **Cassette entero** | Ya no se corta por los laterales: cabe completo dentro de la escena |
| **Sin vista dentro de otra** | Flocs, Boles y Roda del Temps ya no llevan la carátula como un cuadrado con bordes en el centro, y el fondo es el de la vista misma, nunca la carátula difuminada |
| **Carátula en rodó dins del cercle** | En Flocs, Boles y Roda del Temps la carátula de la canción que suena va redonda dentro del círculo de la vista, grande, nítida y reconocible, con el círculo completo sin recorte y la nieve y las bolas cayendo encima |

```novedades-es
mejoras:
- Las vistas del disco ahora son grandes, ocupan toda la pantalla, con la canción y el artista abajo dentro de la vista
funciones:
- Tocar la imagen sigue cambiando de vista, igual que antes
correcciones:
- Las vistas de vídeo ya no salen negras en el iPhone
- La vista del cassette ya no se corta por los lados
```

```novedades-ca
millores:
- Les vistes del disc ara són grans, ocupen tota la pantalla, amb la cançó i l'artista a baix dins la vista
funcions:
- Tocar la imatge continua canviant de vista, igual que abans
correccions:
- Les vistes de vídeo ja no surten negres a l'iPhone
- La vista del cassette ja no es talla pels laterals
```

```novedades-en
improvements:
- Disc views are now big, filling the whole screen, with the song and artist at the bottom inside the view
features:
- Tapping the image still switches views, as before
fixes:
- Video views no longer show black on iPhone
- The cassette view is no longer cut off at the sides
```

## 4.7.4 - «Las vistas del disco, centradas»

| Qué cambia | Qué hace |
|---|---|
| **Vistas centradas** | La escena del disco cabe entera en el panel y queda centrada en vertical: Flocs, Boles, Roda del Temps y Cassette ya no quedan desplazadas hacia arriba ni recortadas |
| **Sin deformar** | El Cub y las demás vistas de vídeo conservan su proporción original, sin estirar |
| **Repetir** | Botón de repetir en la app (sin repetir → lista → esta canción), guardado en el aparato y respetado al acabar también con pantalla bloqueada/CarPlay. CarPlay no enseña botón de repetir para webs: MediaSession no tiene esa acción |
| **Fondo limpio** | Sin restos del póster anterior en las vistas dibujadas; nombre y pista siempre debajo, sin solaparse |
| **Sin cobertura** | La siguiente canción se baja entera mientras suena la actual (solo la siguiente segura, con tope y respetando el ahorro de datos): si al cambiar no hay cobertura, suena desde el aparato. Y si aun así no puede cargar, no finge reproducción: tiempo parado, aviso «sin cobertura» y reintento solo al volver la conexión |

```novedades-es
mejoras:
- Las vistas del disco quedan centradas en la pantalla
funciones:
- Tocar la imagen sigue cambiando de vista, igual que antes
correcciones:
- Las vistas del disco se ven centradas y enteras, también Flocs, Boles, Roda del Tiempo y Cassette
- El Cubo ya no se ve estirado
- Si se pierde la cobertura justo al cambiar de canción, la siguiente suena igual o espera sin fingir que suena, y arranca sola al volver la conexión
```

```novedades-ca
millores:
- Les vistes del disc queden centrades a la pantalla
funcions:
- Tocar la imatge segueix canviant de vista, igual que abans
correccions:
- Les vistes del disc es veuen centrades i senceres, també Flocs, Boles, Roda del Temps i Cassette
- El Cub ja no es veu allargat
- Si es perd la cobertura just en canviar de cançó, la següent sona igual o espera sense fingir que sona, i arrenca sola quan torna la connexió
```

## 4.7.3 - «Las vistas del disco, enteras y limpias»

| Qué cambia | Qué hace |
|---|---|
| **Escena vertical** | La zona del disco es alta y casi vertical: los vídeos 9:16 se ven enteros, sin el recorte de antes, sobre su propio póster desenfocado |
| **Imagen limpia** | Fuera las pastillas de título, artista, nombre y pista de encima de la imagen; el nombre de la vista y «toca para cambiar» van debajo, en una línea discreta |

```novedades-es
mejoras:
- Las vistas del disco se ven enteras y sin textos encima; el nombre va debajo de la imagen
funciones:
- Tocar la imagen sigue cambiando de vista, igual que antes
correcciones:
- Las vistas fotográficas ya no se ven recortadas en el móvil
```

```novedades-ca
millores:
- Les vistes del disc es veuen senceres i sense textos al damunt; el nom va sota la imatge
funcions:
- Tocar la imatge segueix canviant de vista, igual que abans
correccions:
- Les vistes fotogràfiques ja no es veuen retallades al mòbil
```

## 4.7.2 - «La casa entra también con la dirección caducada»

| Qué cambia | Qué hace |
|---|---|
| **403 en el proxy va a la casa primero** | Si la dirección guardada de una canción de biblioteca está caducada y la fuente la rechaza, la re-resolución pregunta primero al resolvedor de casa (Pi), que sirve él el audio; nunca re-resuelve solo en local |
| **Sin bucles** | Máximo 2 re-resoluciones por canción; después, respaldo o aviso claro |

```novedades-es
mejoras:
- Si YouTube rechaza al servidor, la canción suena igual por el resolvedor de casa
funciones:
- El resolvedor de casa sirve él mismo el audio por la red privada
correcciones:
- Las canciones con la dirección caducada suenan por el resolvedor de casa en vez de quedarse en «Reintentando…»
```

```novedades-ca
millores:
- Si YouTube rebutja el servidor, la cançó sona igual pel resolvedor de casa
funcions:
- El resolvedor de casa serveix ell mateix l'àudio per la xarxa privada
correccions:
- Les cançons amb l'adreça caducada sonen pel resolvedor de casa en comptes de quedar-se en «Reintentant…»
```

## 4.7.1 - «Que suene aunque YouTube rechace al servidor»

| Qué cambia | Qué hace |
|---|---|
| **403 ya no deja la canción muda** | Si YouTube entrega la dirección pero la rechaza al pedirla desde el servidor, se detecta al resolver y entra la cadena de respaldo, con el resolvedor de casa primero |
| **La casa sirve el audio** | El resolvedor de casa (Pi) sirve él mismo el audio por la red privada: la fuente solo ve la IP de casa y ya no rechaza |
| **Aviso claro** | Si una canción no puede sonar, el aviso sale en tu idioma, nunca el error crudo del navegador en inglés |

```novedades-es
mejoras:
- Si YouTube rechaza al servidor, la canción suena igual por el resolvedor de casa
funciones:
- El resolvedor de casa sirve él mismo el audio por la red privada
correcciones:
- Fuera el «Error de audio: The operation is not supported» en 0:00
```

```novedades-ca
millores:
- Si YouTube rebutja el servidor, la cançó sona igual pel resolvedor de casa
funcions:
- El resolvedor de casa serveix ell mateix l'àudio per la xarxa privada
correccions:
- Fora l'«Error d'àudio: The operation is not supported» en 0:00
```

## 4.7.0 - «Las vistas del disco, de foto»

| Qué cambia | Qué hace |
|---|---|
| **Seis vistas fotográficas** | Lava, Cara, Cub, Vinil, Marcs y Caràtula en bucle de vídeo espectacular, tocando para cambiar como siempre |
| **Diez vistas en total** | Las seis nuevas más Flocs, Boles, Roda del Temps y Cassette, mejoradas con más luz y movimiento |
| **Ligeras con tus datos** | Solo se descarga la vista que miras (máx. 1,25 MB); el vídeo se pausa si la música para o sales de la vista |

```novedades-es
mejoras:
- Las vistas del disco ahora son fotográficas y se mueven por dentro
funciones:
- Seis vistas nuevas en bucle: Lava, Cara, Cubo, Vinilo, Marcos y Carátula
correcciones:
- Fuera las vistas dibujadas del cubo y la lámpara, sustituidas por las nuevas
```

```novedades-ca
millores:
- Les vistes del disc ara són fotogràfiques i es mouen per dins
funcions:
- Sis vistes noves en bucle: Lava, Cara, Cub, Vinil, Marcs i Caràtula
correccions:
- Fora les vistes dibuixades del cub i la làmpada, substituïdes per les noves
```

## 4.6.1 - «En el coche, como debe ser»

| Qué cambia | Qué hace |
|---|---|
| **Anterior como Spotify** | Si la canción lleva más de 3 segundos, «anterior» la pone desde el principio; solo si acaba de empezar pasa a la anterior. Igual en la app, la pantalla de bloqueo y CarPlay |
| **Android no se apaga al bloquear** | Al bloquear la pantalla en Android se sueltan los grafos de análisis y el oscilador de sesión, y si el sistema pausa la canción sin que la hayas pausado tú, se reanuda sola |

```novedades-es
mejoras:
- En el móvil, «anterior» se comporta como en Spotify
funciones:
- La música sigue sonando en Android con la pantalla bloqueada
correcciones:
- «Anterior» reinicia la canción si lleva más de 3 segundos, como Spotify
- En Android la canción ya no se para al bloquear la pantalla
```

```novedades-ca
millores:
- Al mòbil, «anterior» es comporta com a Spotify
funcions:
- La música continua sonant a Android amb la pantalla bloquejada
correccions:
- «Anterior» reinicia la cançó si porta més de 3 segons, com Spotify
- A Android la cançó ja no s'atura en bloquejar la pantalla
```

## 4.6.0 - «La TV, espectacular y sin tropiezos»

| Qué cambia | Qué hace |
|---|---|
| **Karaoke palabra a palabra** | En la tele la letra se colorea palabra a palabra dentro de la línea, como un karaoke de verdad |
| **Repetir y aleatorio** | Botones tipo Spotify en el reproductor de la TV: repetir lista, repetir esta canción sin parar y aleatorio; se recuerdan |
| **Nunca muda ni esperando** | Si una canción no suena en la TV, avisa y salta a la siguiente (máximo 3); ninguna espera es eterna |
| **Ligera en teles viejas** | Fondos difuminados más baratos y menos trabajo por segundo: todo fluido en el FireTV antiguo |
| **Atrás cierra lo de encima** | El botón Atrás cierra el karaoke o el reproductor antes de volver al inicio |

```novedades-es
mejoras:
- La TV va más ligera en teles viejas
funciones:
- Karaoke en la TV palabra a palabra
- Repetir lista, repetir canción y aleatorio en la TV
correcciones:
- La TV ya no se queda muda esperando una canción que no suena
- El botón Atrás cierra el karaoke y el reproductor
```

```novedades-ca
millores:
- La TV va més lleugera en teles velles
funcions:
- Karaoke a la TV paraula a paraula
- Repetir llista, repetir cançó i aleatori a la TV
correccions:
- La TV ja no es queda muda esperant una cançó que no sona
- El botó Enrere tanca el karaoke i el reproductor
```

## 4.5.1 - «La TV también avisa»

| Qué cambia | Qué hace |
|---|---|
| **La TV reporta sus fallos** | Si una canción falla en la tele, queda en el registro del servidor como en la app |
| **Admin cabe entero** | La ventana de administración crece en pantalla ancha y la tabla de usuarios se ve sin desplazar |
| **Catalán sin restos** | Géneros, «Què sona?» y el pie de «Afegir a una llista» en el idioma elegido |
| **Disco legible** | Título y artista sobre pastilla oscura; el tiempo ya no se pega al borde |

```novedades-es
mejoras:
- La ventana de administración aprovecha la pantalla ancha
funciones:
- La TV avisa al servidor cuando una canción falla
correcciones:
- Sin castellano residual con el catalán elegido
- El artista ya no se superpone a la carátula en el modo disco
```

```novedades-ca
millores:
- La finestra d'administració aprofita la pantalla ampla
funcions:
- La TV avisa el servidor quan una cançó falla
correccions:
- Sense castellà residual amb el català triat
- L'artista ja no se superposa a la caràtula en el mode disc
```

## 4.5.0 - «Auditoría física: todo en orden»

| Qué cambia | Qué hace |
|---|---|
| **Si una canción falla, salta a la siguiente** | Nada de quedarse en pausa con el tiempo de la anterior; la cola dice «En pausa» si está en pausa |
| **Arranque sin esperas eternas** | Menos reintentos en cadena y la música subida se sirve por rangos |
| **El dial de radios abre siempre** | Antes decía que el directorio no respondía teniendo las emisoras cargadas |
| **Títulos largos con «…»** | En el detalle de lista ya no se meten debajo del botón ▶ |
| **Admin, nieve e idioma** | La tabla de usuarios se desplaza con pista visual, la nieve ya no tapa controles y el catalán no se mezcla |

```novedades-es
mejoras:
- Si una canción no puede sonar, salta sola a la siguiente
- La música subida arranca y salta al instante
funciones:
- El dial de radios abre con la primera emisora aunque las categorías estén cerradas
correcciones:
- Los títulos largos ya no se esconden debajo del botón de reproducir
- La nieve de Navidad ya no tapa los botones
- Biblioteca, Buscar y Radios respetan el idioma elegido
```

```novedades-ca
millores:
- Si una cançó no pot sonar, salta sola a la següent
- La música pujada arrenca i salta a l'instant
funcions:
- El dial de ràdios obre amb la primera emissora encara que les categories estiguin tancades
correccions:
- Els títols llargs ja no s'amaguen sota el botó de reproduir
- La neu de Nadal ja no tapa els botons
- Biblioteca, Cercar i Ràdios respecten l'idioma triat
```

## 4.4.3 - «Seguridad y arranque rápido»

| Qué cambia | Qué hace |
|---|---|
| **Límite de intentos de entrada** | 5 contraseñas mal y toca esperar; el código de recuperación muere tras 5 fallos |
| **Arranque mucho más rápido** | La app baja un tercio de lo que bajaba y se cachea por versión |
| **Primera canción en ~2 segundos** | Puerta rápida primero; aviso claro si solo pueden sonar 30 segundos |
| **Ningún error en silencio** | Lo que falle se reporta al servidor |
| **La música subida, solo con sesión** | El enlace suelto ya no descarga |

```novedades-es
mejoras:
- La app arranca mucho más rápido y la primera canción suena en unos 2 segundos
funciones:
- Aviso claro cuando una canción solo puede sonar 30 segundos
correcciones:
- La pantalla de bloqueo ya pausa y el contador no salta
- Las listas públicas de otros usuarios ya suenan
```

```novedades-ca
millores:
- L'app arrenca molt més ràpid i la primera cançó sona en uns 2 segons
funcions:
- Avís clar quan una cançó només pot sonar 30 segons
correccions:
- La pantalla de bloqueig ja pausa i el comptador no salta
- Les llistes públiques d'altres usuaris ja sonen
```

## 4.3.67 - «Cuántas canciones tiene cada lista»

| Qué cambia | Qué hace |
|---|---|
| **El sub de cada lista muestra cuántas canciones tiene** | «Privada · 50 canciones · Tuya» — el contador ya existía en la API, ahora se pinta |

```novedades-es
mejoras:
- Cada lista muestra cuántas canciones tiene (Privada · 50 canciones)
funciones:
- Crear una lista con toda la búsqueda de un artista con un toque (tope 50)
correcciones:
- El renombrar listas ya funciona en navegadores nuevos
```

```novedades-ca
millores:
- Cada llista mostra quantes cançons té (Privada · 50 cançons)
funcions:
- Crear una llista amb tota la cerca d'un artista amb un sol toc (tope 50)
correccions:
- El renomenar llistes ja funciona en navegadors nous
```

## 4.3.59 - «El cielo detrás de los menús»

| Qué cambia | Qué hace |
|---|---|
| **La nieve y la luna se atenúan con un menú abierto** | Los copos y la luna se veían a través del velo de los menús y parecían pegotes blancos sobre los botones; ahora el cielo baja su intensidad al abrir cualquier menú |

```novedades-es
mejoras:
- Al abrir un menú, la nieve y la luna se atenúan: ya no estorban sobre los botones
funciones:
- Las tres rayitas (≡) restauradas en todas las tarjetas
correcciones:
- El botón de «crear lista con la búsqueda» ya sale siempre dentro del menú
```

```novedades-ca
millores:
- En obrir un menú, la neu i la lluna s'atenuen: ja no molesten sobre els botons
funcions:
- Tres ratlletes (≡) restaurades a totes les targetes
correccions:
- El botó de «crear llista amb la cerca» ja surt sempre dins del menú
```

## 4.3.56 - «Las ≡ vuelven a la vida»

| Qué cambia | Qué hace |
|---|---|
| **Las ≡ de las tarjetas funcionan otra vez** | Un arreglo anterior las había dejado muertas: al tocarlas no abría nada (se restauró el código perdido) |

```novedades-es
mejoras:
- Crear una lista con toda la búsqueda de un artista con un solo toque (hasta 50 canciones)
- El botón ≡ de los resultados es redondo y compacto: ya no suena la canción al tocarlo
funciones:
- La notificación en el iPhone se puede apagar desde tu cuenta
correcciones:
- Las tres rayitas (≡) de las canciones vuelven a abrir el menú de listas
- La canción ya no da saltos mientras suena
```

```novedades-ca
mejoras:
- Crear una llista amb tota la cerca d'un artista amb un sol toc (fins a 50 cançons)
- El botó ≡ dels resultats és rodó i compacte: ja no sona la cançó en tocar-lo
funcions:
- La notificació a l'iPhone es pot apagar des del teu compte
correccions:
- Les tres ratlletes (≡) de les cançons tornen a obrir el menú de llistes
- La cançó ja no dona salts mentre sona
```

## 4.3.55 - «El patín de ruedas y las listas de un toque»

| Qué cambia | Qué hace |
|---|---|
| **Listas desde la búsqueda con un toque** | Al tocar ≡ en un resultado, arriba del todo sale «Crear lista con la búsqueda: [artista] (hasta 50 canciones)» — un toque y lista nueva con todas las canciones encontradas (tope 50) |
| **El botón ≡ de los resultados ya no reproduce la canción** | En el iPhone el toque se iba a la tarjeta y ponía a sonar; ahora es un botón redondo compacto (como en la biblioteca) con área táctil propia |
| **La canción ya no da saltos** | La vigía de silencios saltaba +10 s cuando el analizador no tenía señal (daba «silencio» falso): ahora comprueba si la posición avanza antes de saltar |
| **OAuth Google/Microsoft funcionando de punta a punta** | Token por fragmento de URL + header X-Sesion; cuentas externas nacen FREE con 30 días de prueba |
| **Arreglo de correo** | max_line_length=None rompía el envío en Python 3.11: los correos de SoundDS no salían |

```novedades-es
mejoras:
- «Crear lista con la búsqueda»: busca un artista, toca ≡ y con un toque tienes una lista con hasta 50 canciones
- El botón ≡ de los resultados ahora es redondo y compacto: ya no se dispara la canción al tocarlo
- La canción ya no da saltos mientras suena
- Acceso con Google y Microsoft de punta a punta
funciones:
- La notificación en el iPhone se puede apagar de verdad desde tu cuenta
correcciones:
- Los correos de SoundDS volvían a salir: arreglo en el envío
```

```novedades-ca
mejoras:
- «Crear llista amb la cerca»: busca un artista, toca ≡ i amb un toc tens una llista amb fins a 50 cançons
- El botó ≡ dels resultats ara és rodó i compacte: ja no es dispara la cançó en tocar-lo
- La cançó ja no dona salts mentre sona
- Accés amb Google i Microsoft de punta a punta
funcions:
- La notificació a l'iPhone es pot apagar de debò des del teu compte
correccions:
- Els correus de SoundDS tornaven a sortir: arreglo en l'envi
```

## 4.3.54 - «YouTube, sin captchas» — el servidor entra como usuario

| Qué cambia | Qué hace |
|---|---|
| **YouTube deja de pedir «confirma que no eres un bot»** | El servidor usa cookies de una cuenta de reparto al bajar el audio: YouTube lo trata como un usuario normal y entrega el audio completo, sin rebotar a la audición de 30 segundos |
| **Se activan los clientes «web» y «tv»** | Con las cookies funcionando y el QuickJS del paquete activo, el servidor usa los clientes más estables de YouTube (antes solo «android», el más castigado por los bloqueos) |
| **QuickJS detectado otra vez** | El detector miraba `--version`, que en quickjs no existe: ahora comprueba la salida igual que yt-dlp |

```novedades-es
Funciones: El servidor resuelve YouTube con cookies de una cuenta de reparto, así deja de pedir «confirma que no eres un bot» y entrega el audio completo
Mejoras: Al funcionar las cookies se usan los clientes «web» y «tv» de YouTube, más estables que «android», tanto para bajar el audio como para buscar
Correcciones: El detector de QuickJS del servidor se equivocaba (quickjs no tiene --version) y los retos de JavaScript de YouTube no se podían resolver
```

```novedades-ca
Funcions: El servidor resol YouTube amb galetes d'un compte de repartiment, així deixa de demanar «confirma que no ets un bot» i lliura l'àudio complet
Millores: En funcionar les galetes s'utilitzen els clients «web» i «tv» de YouTube, més estables que «android», tant per baixar l'àudio com per cercar
Correccions: El detector de QuickJS del servidor es confonia (quickjs no té --version) i els reptes de JavaScript de YouTube no es podien resoldre
```

# SoundDS — registro de cambios
## 4.3.53 - «La tele, también sin espera»

| Qué cambia | Qué hace |
|---|---|
| **La tele prepara al abrir** | Al abrir una lista, búsqueda o inicio se resuelven ya las 3 primeras: el primer play no espera a YouTube |
| **La que viene, en paralelo** | Mientras suena una, la siguiente se resuelve en la tele (antes «siguiente» esperaba ~6,5 s) |
| **Direcciones compartidas** | Abrir la lista y pulsar la primera es UNA sola petición de resolución, no dos |

```novedades-es
Funciones: La tele prepara las tres primeras canciones de una lista, búsqueda o inicio al abrirlas, así el primer play no espera
Mejoras: Mientras suena una canción en la tele, la siguiente ya se resuelve (antes «siguiente» esperaba ~6,5 s)
Correcciones: Al abrir una lista en la tele se pedía la resolución dos veces (una al abrirla y otra al pulsar)
```

```novedades-ca
Funcions: La tele prepara les tres primeres cançons d'una llista, cerca o inici en obrir-les, així el primer play no espera
Millores: Mentre sona una cançó a la tele, la següent ja es resol (abans «següent» esperava ~6,5 s)
Correccions: En obrir una llista a la tele es demanava la resolució dues vegades (una en obrir-la i una al prémer)
```

# SoundDS — registro de cambios
## 4.3.52 - «Sin espera» — las canciones ya vienen preparadas

| Qué cambia | Qué hace |
|---|---|
| **La 1.ª ya está preparada** | Al abrir una lista, una búsqueda, una década o la biblioteca se resuelven ya las 3 primeras: el primer play pasa de ~7 s a ~0,7 s |
| **La que viene, en paralelo** | Se resuelve mientras suena la actual (antes empezaba 2,5 s después de acabar: estaba lista ~16 s tarde) |
| **Aleatorio de verdad** | Con el modo aleatorio se preparan 3 candidatas al azar; antes se preparaba la de al lado y sonaba otra, así que TODAS esperaban |

```novedades-es
Funciones: Las tres primeras canciones de una lista, búsqueda, década o biblioteca se resuelven al abrirlas, así el primer play no espera
Mejoras: La canción siguiente se resuelve en paralelo con la que suena (antes empezaba 2,5 s después de acabar)
Correcciones: En modo aleatorio cada canción esperaba ~6,5 s, porque se preparaba la de al lado y sonaba otra
```

```novedades-ca
Funcions: Les tres primeres cançons d'una llista, cerca, dècada o biblioteca es resolen en obrir-les, així el primer play no espera
Millores: La cançó següent es resol en paral·lel amb la que sona (abans començava 2,5 s després d'acabar)
Correccions: En mode aleatori cada cançó esperava ~6,5 s, perquè es preparava la del costat i sonava una altra
```

# SoundDS — registro de cambios
## 4.3.51 - «Que no se calla» — el audio vuelve solo

| Qué cambia | Qué hace |
|---|---|
| **La canción sigue sonando** | Si YouTube caduca la dirección a mitad, el servidor recuerda qué canción la trajo, pide una fresca y el tramo sigue sonando (antes: error 502 y silencio) |
| **Desbloqueo del iPhone** | El archivo de silencio que mantiene el permiso de audio estaba escrito mal desde la 2.1.68: ya es un WAV válido |
| **Adiós al «no suena nada»** | Android y la PWA ya no se quedan mudas al cambiar de canción con una dirección caducada |

```novedades-es
Funciones: El servidor re-resuelve por su cuenta las direcciones de audio caducadas y la canción sigue sonando sin cortes
Mejoras: Memoria dirección→canción de una hora en el proxy de audio, para no depender de la caché de 10 minutos
Correcciones: El archivo de silencio del desbloqueo de audio en iPhone era un placeholder roto (error 4 al arrancar) y la canción salía muda en Android/PWA ante un 403 de YouTube
```

```novedades-ca
Funcions: El servidor re-resol per compte propi les direccions d'àudio caducades i la cançó continua sonant sense talls
Millores: Memòria direcció→cançó d'una hora al proxí d'àudio, per no dependre de la memòria de 10 minuts
Correccions: L'arxiu de silenci del desbloqueig d'àudio a l'iPhone era un marcador de posició trencat (error 4 a l'iniciar) i la cançó eixia muda a Android/PWA davant d'un 403 de YouTube
```

# SoundDS — registro de cambios
## 4.3.50 - «Ding!» — efectos de sonido en los juegos

| Qué cambia | Qué hace |
|---|---|
| **Campana de acierto** | Cada acierto suena una campanita alegre de concurso (ElevenLabs) junto a la voz del presentador |
| **Zumbador de fallo** | Un fallo suena un zumbido suave y amable, no agresivo |
| **Fanfarria de racha** | Con 3 aciertos seguidos la campana se cambia por una fanfarria corta |
| **Sin esperas** | Los 3 efectos se precargan al abrir Juegos, como las voces |

```novedades-es
Funciones: Efectos de sonido en los juegos: campana de acierto, zumbador de fallo y fanfarria de racha (ElevenLabs)
Mejoras: Los efectos se precargan al abrir Juegos y suenan al instante junto a la voz del presentador
Correcciones: Faltaban las claves de idioma de la pestaña «Tele» del panel de administración (en los dos idiomas)
```

```novedades-ca
Funcions: Efectes de so als jocs: campana d'encert, zumbador de fallada i fanfària de ratxa (ElevenLabs)
Millores: Els efectes es precarreguen en obrir Jocs i sonen al moment juntament amb la veu del presentador
Correccions: Faltaven les claves d'idioma de la pestanya «Tele» del panell d'administració (en els dos idiomes)
```

# SoundDS — registro de cambios
## 4.3.49 - «L'aro» — navegación circular en el karaoke

| Qué cambia | Qué hace |
|---|---|
| **Recorrido en círculo** | Buscador ↓ banderas ↓ canciones ↑ banderas ↑ buscador: el mando siempre tiene dónde ir |
| **ARRIBA desde una bandera** | Vuelve al buscador (antes caía en una canción cualquiera de la cola) |
| **ARRIBA desde la 1.ª canción** | Vuelve a SU bandera, no a la última de la lista |
| **IZQUIERDA/DERECHA en la fila** | Aro: del final se vuelve al principio y al revés |

```novedades-es
Funciones: Navegación circular con el mando en el karaoke (buscador, banderas y canciones en círculo)
Mejoras: Flechas arriba/abajo con recorrido previsible en toda la pantalla del karaoke
Correcciones: Al subir desde una bandera ya no se salta a una canción cualquiera
```

```novedades-ca
Funcions: Navegació circular amb el comandament al karaoke (cercador, banderes i cançons en cercle)
Millores: Fletxes amunt/amb recorregut previsible en tota la pantalla del karaoke
Correccions: En pujar des d'una bandera ja no es salta a una cançó qualsevol
```

# SoundDS — registro de cambios
## 4.3.48 - «Càrrega de consola» — barra de precarga también en los juegos

| Qué cambia | Qué hace |
|---|---|
| **Precarga en Juegos** | Al abrir Juegos se ve una barra dorada (la misma que el karaoke) que sube mientras la tele resuelve los audios de las partidas |
| **Sin barra falsa** | Si ya todo está resuelto, la barra no aparece |

```novedades-es
Funciones: Barra de precarga estilo consola al abrir Juegos (igual que en el karaoke)
Mejoras: La precarga de los juegos se cuenta en paralelo y no bloquea la pantalla
Correcciones: La precarga ya no se lanza dos veces a la vez (barra a medias)
```

```novedades-ca
Funcions: Barra de precàrrega d'estil consola en obrir Jocs (igual que al karaoke)
Millores: La precàrrega dels jocs es compta en paral·lel i no bloqueja la pantalla
Correccions: La precàrrega ja no es llança dos vegades alhora (barra a mig camí)
```

# SoundDS — registro de cambios
## 4.3.47 - «Senyera i línia justa» — banderas arregladas y letra a su sitio

| Qué cambia | Qué hace |
|---|---|
| **Senyera correcta** | 4 barras rojas horizontales sobre oro (se había quedado un rectángulo blanco que la hacía irreconocible) |
| **Estrangeres** | En vez de la bandera británica, un globo azul |
| **Letra a su sitio** | La letra del karaoke se retrasa 8 s: ya no va «4 frases antes que la música» |

```novedades-es
Funciones: Ajuste de sincronía en el karaoke (la letra se alinea con lo que suena)
Mejoras: Banderas redibujadas: la senyera catalana correcta y un globo para «Estrangeres»
Correcciones: La letra del karaoke ya no aparece antes que la música
```

```novedades-ca
Funcions: Ajust de sincronia al karaoke (la lletra s'alinea amb el que sona)
Millores: Banderes redibuixades: la senyera catalana correcta i un globus per a «Estrangeres»
Correccions: La lletra del karaoke ja no apareix abans de la música
```

# SoundDS — registro de cambios
## 4.3.46 - «Sense desincronitzar» — banderas de verdad, fila horizontal y audio precargado

| Qué cambia | Qué hace |
|---|---|
| **Banderas que SÍ aparecen** | Una línea de código borraba la bandera del botón al abrir el karaoke (pisaba el botón entero). Arreglado: se ven las 4 banderas |
| **Sin canciones hasta pulsar bandera** | Al entrar solo hay buscador y los 4 botones grandes; las canciones aparecen al pulsar una bandera |
| **Fila horizontal** | Las canciones van en una sola fila horizontal (IZQUIERDA/DERECHA), nunca una debajo de otra |
| **Audio precargado** | Los primeros audios del grupo se bajan a la caché del dispositivo y se reproducen desde ahí: empiezan al instante y la letra no se desincroniza |

```novedades-es
Funciones: Precarga de audio en el dispositivo (las primeras canciones del grupo se reproducen sin red)
Mejoras: Las canciones se muestran en fila horizontal y solo después de pulsar una bandera
Correcciones: Las banderas de los grupos ya no desaparecen al abrir el karaoke
```

```novedades-ca
Funcions: Precàrrega d'àudio al dispositiu (les primeres cançons del grup es reprodueixen sense xarxa)
Millores: Les cançons es mostren en fila horitzontal i només després de prémer una bandera
Correccions: Les banderes dels grups ja no desapareixen en obrir el karaoke
```

# SoundDS — registro de cambios
## 4.3.45 - «Banderes de veritat» — dibujadas con gradientes CSS

| Qué cambia | Qué hace |
|---|---|
| **Bandegas que se pintan siempre** | Las banderas se dibujan solo con CSS (degradados): ni emojis ni SVG, que el FireTV viejo no los pintaba |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Las banderas de los grupos del karaoke se dibujan con degradados CSS: se ven en cualquier tele
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Cap de nova
Millores: Les banderes dels grups del karaoke es dibuixen amb degradats CSS: es veuen a qualsevol tele
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.44 - «Quina versió tinc» — la versión visible en la tele

| Qué cambia | Qué hace |
|---|---|
| **Versión en pantalla** | En la esquina superior derecha del karaoke aparece el número de versión que corre en la tele: si dice una vieja, es que la app no ha recargado (diagnóstico de «0 cambios») |
| **version.txt sin caché** | El número de versión que muestra Ajustos siempre es el real |

```novedades-es
Funciones: El número de versión visible en la esquina del karaoke
Mejoras: version.txt se sirve sin caché (Ajustos muestra siempre la versión real)
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: El número de versió visible a l'angle del karaoke
Millores: version.txt se serveix sense memòria cau (Ajustos mostra sempre la versió real)
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.43 - «Sense memòria» — la tele siempre ve la última versión

| Qué cambia | Qué hace |
|---|---|
| **Adiós a los «0 cambios»** | La ruta `/tv` (la que abre la APK) no llevaba cabecera de «sin caché»: el FireTV guardaba la página y nunca veía las actualizaciones. Ahora siempre descarga la última |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: La tele ya no se queda con versiones antiguas: /tv se sirve sin caché, como el resto de la interfaz
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: La tele ja no es queda amb versions antigues: /tv se serveix sense memòria cau, com la resta de la interfície
```

# SoundDS — registro de cambios
## 4.3.42 - «Banderas visibles» — dibujadas, no emojis

| Qué cambia | Qué hace |
|---|---|
| **Banderas que se VEN en la tele** | Los emojis de bandera no se renderizan en el FireTV viejo: ahora son banderas dibujadas (SVG) dentro de cada botón |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Las banderas de los grupos del karaoke se ven en la tele (dibujadas en vez de emojis)
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Cap de nova
Millores: Les banderes dels grups del karaoke es veuen a la tele (dibuixades en lloc d'emojis)
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.41 - «Éxitos con letra» — La línia següent juega con canciones conocidas y suena

| Qué cambia | Qué hace |
|---|---|
| **Éxitos conocidos, no «sin letra»** | El juego usa primero canciones FAMOSAS con letra sincronizada (lrclib). Si ninguna sale, usa la biblioteca. Nunca se queda en «no tiene letra» |
| **Y SUENA la canción** | El juego reproduce la canción desde un poco antes de la línea mostrada: se oye el contexto y se adivina la siguiente |

```novedades-es
Funciones: Ninguna nueva
Mejoras: La línia següent usa éxitos conocidos con letra sincronizada y reproduce la canción desde justo antes de la línea
Correcciones: Ya no aparece «esta canción no tiene letra sincronizada» en medio del juego
```

```novedades-ca
Funcions: Cap de nova
Millores: La línia següent usa èxits coneguts amb lletra sincronitzada i reprodueix la cançó des de just abans de la línia
Correccions: Ja no apareix «aquesta cançó no té lletra sincronitzada» a mig joc
```

# SoundDS — registro de cambios
## 4.3.40 - «Tres banderes» — los grupos del karaoke como botones grandes

| Qué cambia | Qué hace |
|---|---|
| **Grupos con bandera grande** | Fuera los chips pequeños: cuatro botones grandes con bandera (🌍 Totes, 🇦🇩 Catalanes, 🇪🇸 Espanyoles, 🇬🇧 Estrangeres) que se pulsan con el mando |

```novedades-es
Funciones: Botones grandes con bandera para los grupos del karaoke
Mejoras: Ninguna adicional
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Botons grans amb bandera per als grups del karaoke
Millores: Cap d'addicional
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.39 - «Enrere per tornar» — el ATRÁS del mando vuelve al inicio

| Qué cambia | Qué hace |
|---|---|
| **ATRÁS vuelve al inicio** | Desde Jocs, Llistes o Ajustos, el botón ATRÁS del mando (o Escape) te lleva a la página de inicio. En los juegos sigue cerrando el juego, como ya hacía |

```novedades-es
Funciones: El botón ATRÁS del mando vuelve a la página de inicio desde cualquier sección
Mejoras: Ninguna adicional
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: El botó ENRERE del comandament torna a la pàgina d'inici des de qualsevol secció
Millores: Cap d'addicional
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.38 - «Un solo plató» — las escenas de los juegos se funden con el fondo

| Qué cambia | Qué hace |
|---|---|
| **Sin cajas ni recortes** | Las escenas de neón de los juegos se funden con el fondo de la app (máscara radial por los cuatro lados): ya no se ven como fotos recortadas en cuadrícula. Con el foco, la escena se ilumina y sube |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Las escenas de los juegos se funden con el fondo de la app (sin cajas ni bordes visibles)
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Cap de nova
Millores: Les escenes dels jocs es fonen amb el fons de l'app (sense caixes ni vores visibles)
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.37 - «Pulsa el logo para volver» — el logo SoundDS vuelve al inicio

| Qué cambia | Qué hace |
|---|---|
| **El logo SoundDS vuelve al inicio** | Desde Juegos, Ajustes o Listas, mover el foco arriba a la izquierda y pulsar el logo te lleva al banner de inicio (antes no había forma de volver) |

```novedades-es
Funciones: El logo SoundDS es pulsable y vuelve al inicio
Mejoras: Ninguna adicional
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: El logo SoundDS és clicable i torna a l'inici
Millores: Cap d'addicional
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.36 - «Sin barras» — el fondo ya no se pinta encima de las tarjetas

| Qué cambia | Qué hace |
|---|---|
| **Adiós a las barras diagonales grises** | El fondo fijo de la página se pintaba ENCIMA de las portadas al hacer scroll (bug del WebView del FireTV con background-attachment: fixed). Quitado el fondo fijo: las tarjetas se ven limpias |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: Las barras diagonales grises que cruzaban las tarjetas de juegos han desaparecido (bug del WebView del FireTV con el fondo fijo)
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: Les barres diagonals grises que creuaven les targetes de jocs han desaparegut (bug del WebView del FireTV amb el fons fix)
```

# SoundDS — registro de cambios
## 4.3.35 - «Portadas integradas» — las imágenes de juegos dejan de parecer pegadas

| Qué cambia | Qué hace |
|---|---|
| **Portadas de juego integradas en el diseño** | Las imágenes entran con un degradado hacia abajo (hacia el título), borde fino del mismo color que la interfaz y un brillo dorado de marca: ya no se ven como fotos cortadas encima de la app |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Las portadas de los juegos están integradas en el diseño (degradado, borde fino y brillo de marca) en vez de parecer fotos incrustadas
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Cap de nova
Millores: Les portades dels jocs estan integrades en el disseny (degradat, vora fina i brillor de marca) en lloc de semblar fotos incrustades
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.34 - «Juegos completos» — la última fila ya no se corta

| Qué cambia | Qué hace |
|---|---|
| **La rejilla de juegos no recorta** | Las tarjetas de la última fila (Ruleta, karaoke) se cortaban por abajo: el título/descripción ahora tiene alto propio dentro de la tarjeta y la rejilla deja margen al final |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: La última fila de la rejilla de juegos ya no se corta por abajo
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: L'última fila de la graella de jocs ja no es talla per sota
```

# SoundDS — registro de cambios
## 4.3.33 - «Cargando, como una consola» — precarga con barra en el karaoke

| Qué cambia | Qué hace |
|---|---|
| **Barra de carga en el karaoke** | Al entrar, una barra dorada sube mientras se comprueban las canciones (estilo consola, idea de Albert). El foco empieza en el buscador |

```novedades-es
Funciones: Barra de carga en el karaoke
Mejoras: El foco al entrar empieza en el buscador
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Barra de càrrega al karaoke
Millores: El focus en entrar comença al cercador
Correccions: Cap d'addicional
```

# SoundDS — registro de cambios
## 4.3.32 - «El locutor vuelve a hablar» — la voz tiene prioridad sobre la canción

| Qué cambia | Qué hace |
|---|---|
| **El presentador habla en los juegos** | Al lanzar voz y canción a la vez, el FireTV cortaba el canal de la voz y el locutor se quedaba mudo. Ahora la canción espera a que el locutor acabe su frase (máx 6 s) y luego suena |

```novedades-es
Funciones: Ninguna nueva
Mejoras: La ronda va mejor sincronizada: primero habla el locutor, luego suena la canción
Correcciones: El locutor vuelve a hablar en los juegos (el FireTV cortaba la voz al empezar la canción)
```

```novedades-ca
Funcions: Cap de nova
Millores: La ronda va millor sincronitzada: primer parla el locutor, després sona la cançó
Correccions: El locutor torna a parlar als jocs (el FireTV tallava la veu en començar la cançó)
```

# SoundDS — registro de cambios
## 4.3.31 - «Silencio al salir» — salir del karaoke para la canción

| Qué cambia | Qué hace |
|---|---|
| **Salir del karaoke para el sonido** | Al pulsar la X, la canción se detiene (antes seguía sonando hasta el final con la pantalla de juegos delante) |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: Al salir del karaoke (con la X o con el botón de la pantalla de elegir) la canción se para; antes seguía sonando
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: En sortir del karaoke (amb la X o amb el botó de la pantalla de triar) la cançó s'atura; abans continuava sonant
```

# SoundDS — registro de cambios
## 4.3.30 - «Sortir de verdad» — el botón usa la vía que la APK escucha

| Qué cambia | Qué hace |
|---|---|
| **Sortir funciona con la APK 0.2.4** | Tres vías en cascada: puente nativo → URL soundds://salir (la APK la intercepta) → cierre clásico. El código anterior solo probaba el puente nativo, que Amazon bloqueaba silenciosamente |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: El botón Sortir ya cierra la app con la APK 0.2.4 (antes solo probaba una vía y el WebView de Amazon la bloqueaba)
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: El botó Sortir ja tanca l'app amb l'APK 0.2.4 (abans només provava una via i el WebView d'Amazon la bloqueava)
```

# SoundDS — registro de cambios
## 4.3.29 - «Al compás» — la letra del karaoke ya no va desincronizada

| Qué cambia | Qué hace |
|---|---|
| **Letra sincronizada con el sonido** | La letra arrancaba con el audio a 0 y, cuando el buffering de la tele acababa (3-8 s), la letra iba por delante. Ahora el contador no empieza hasta que el audio suena de verdad |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: La letra del karaoke ya no va desincronizada (espera a que el audio empiece a sonar de verdad antes de contar)
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: La lletra del karaoke ja no va desincronitzada (espera que l'àudio comenci a sonar de debò abans de comptar)
```

# SoundDS — registro de cambios
## 4.3.28 - «Carátulas visibles» — el SVG que el FireTV no pintaba

| Qué cambia | Qué hace |
|---|---|
| **Carátula en TODAS las canciones del karaoke** | Las que no tienen vídeo mostraban un cuadrado vacío: el WebView del FireTV no renderiza el SVG de reserva. Ahora se usa el PNG de la marca |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: Las canciones del karaoke sin vídeo ya muestran su carátula (el SVG de reserva no se pintaba en el FireTV)
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: Les cançons del karaoke sense vídeo ja mostren la seva caràtula (l'SVG de reserva no es pintava al FireTV)
```

# SoundDS — registro de cambios
## 4.3.27 - «Carrusel de verdad» — el karaoke reproduce y se ve como Netflix

| Qué cambia | Qué hace |
|---|---|
| **Las canciones del karaoke YA SUENAN** | El buscador devuelve el vídeo en `id_externo`, no en `video`: la selección lo ignoraba y no sonaba nada. Arreglado |
| **Carrusel vertical de verdad** | Tarjetas grandes centradas con la carátula de la canción (estilo Netflix), se baja con el mando y el foco es la tarjeta entera con anillo dorado |

```novedades-es
Funciones: Ninguna nueva
Mejoras: El karaoke se ve como un carrusel vertical de tarjetas con carátula (estilo Netflix)
Correcciones: Las canciones del karaoke ya reproducen (el vídeo del buscador se leía del campo equivocado)
```

```novedades-ca
Funcions: Cap de nova
Millores: El karaoke es veu com un carrusel vertical de targetes amb caràtula (estil Netflix)
Correccions: Les cançons del karaoke ja reprodueixen (el vídeo del cercador es llegia del camp equivocat)
```

# SoundDS — registro de cambios
## 4.3.26 - «A terra» — el locutor ya no flota en la tele

| Qué cambia | Qué hace |
|---|---|
| **Pies al suelo, SIEMPRE** | El anclaje dinámico de los pies fallaba en la tele (zoom 92 % del FireTV): el charco queda fijo al borde inferior de la caja, que es donde pisan los pies del modelo |
| **El karaoke ya es carrusel** | La lista de canciones se solapaba en la tele (el WebView viejo colapsa las filas flex): ahora es un carrusel vertical robusto con carátula de cada canción, scroll clásico y anillo dorado de foco en la fila entera |
| **El resplandor a media altura** | El halo grande se centraba en la cabeza y se leía como «flota»: baja al centro-bajo del cuerpo |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: El presentador ya no se ve flotando en la tele; la lista del karaoke ya no se solapa (carrusel con carátulas); al salir del karaoke con la X ya no queda la pantalla vacía
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: El presentador ja no es veu flotant a la tele; la llista del karaoke ja no se solapa (carrusel amb caràtules); en sortir del karaoke amb la X ja no queda la pantalla buida
```

## 4.3.24 - «Primera en la VPS» — locutor que pisa, buscador en su sitio y juegos más rápidos

| Qué cambia | Qué hace |
|---|---|
| **El locutor pisa el charco de luz en la tele** | El cálculo de dónde están sus pies ahora usa el tamaño VISUAL de la caja (la tele aplica zoom 92 % y antes medía mal) |
| **El buscador deja de flotar** | «Cançó o artista…» estaba desplazado a la izquierda con 300 px de margen de más; ahora alineado con el resto, como las filas del inicio |
| **Juegos más rápidos** | La voz del presentador ya no bloquea la ronda: se lanza y la canción carga a la vez. La espera total baja de ~10 s a ~3 s |

```novedades-es
Funciones: Ninguna nueva
Mejoras: La ronda de juego arranca sin esperar a que el locutor acabe de hablar (voz y carga a la vez); el buscador del inicio queda alineado con las filas
Correcciones: El presentador ya no levita en la tele (el zoom 92 % del FireTV descalabraba el cálculo de los pies); el buscador desplazado vuelve a su sitio
```

```novedades-ca
Funcions: Cap de nova
Millores: La ronda de joc arrenca sense esperar que el locutor acabés de parlar (veu i càrrega alhora); el cercador de l'inici queda alineat amb les files
Correccions: El presentador ja no levita a la tele (el zoom 92 % del FireTV descabellava el càlcul dels peus); el cercador desplaçat torna al seu lloc
```

# SoundDS — registro de cambios
## 4.3.23 - «El karaoke encuentra su catálogo» — corrección al desplegar 4.3.22

| Qué cambia | Qué hace |
|---|---|
| **La pantalla de elegir canción ya muestra la lista** | El catálogo del karaoke no llegaba a `window.` y la lista salía vacía con 45 canciones invisibles. Mismo patrón que FAMOSAS/ANUNCIOS (publicar en `window` y `module.exports`) |

```novedades-es
Funciones: Ninguna nueva
Mejoras: Ninguna adicional
Correcciones: La lista de canciones del karaoke ya aparece (el catálogo no se publicaba en window al desplegar la 4.3.22)
```

```novedades-ca
Funcions: Cap de nova
Millores: Cap d'addicional
Correccions: La llista de cançons del karaoke ja apareix (el catàleg no es publicava a window en desplegar la 4.3.22)
```

# SoundDS — registro de cambios
## 4.3.22 - «Arreglos del mando» — sonido sin silencios, sin repeticiones y karaoke para elegir canción

| Qué cambia | Qué hace |
|---|---|
| **El sonido ya no se queda mudo** | Al abrir un juego la primera ronda ya suena: se «despierta» el audio con el primer toque del mando y se precargan 6 canciones y 6 anuncios. Si aun así no suena, lo dice y se pasa a otra ronda |
| **Se acabaron las repeticiones** | Canción o anuncio que ya ha sonado no vuelve a salir hasta que no queda otra cosa (memoria de las últimas 12) |
| **El mando llega a la X** | El recorrido dentro del juego es fijo: opción 1 → 2 → 3 → 4 → «Una altra ronda» → **«Salir del juego»**, que ahora está al final y se ve. Las flechas no se saltan nada y el foco se VE en todos los botones |
| **Karaoke: se elige canción** | Al pulsar Karaoke se abre una pantalla para elegir: buscador arriba, grupos Totes / Catalanes / Espanyoles / Estrangeres y lista vertical. Solo se puede cantar lo que tiene letra sincronizada (marca ✓), con éxitos conocidos |
| **El presentador pisa el suelo** | El charco de luz se coloca donde pisan los pies del modelo (antes flotaba según el tamaño de la tele) |
| **«Endevina l'anunci» vuelve a tener pista en vídeo** | El fotograma se ve muy borroso y se va aclarando mientras suena el anuncio |
| **Ajustes: «Sortir» y «Tancar sessió»** | «Sortir» sale de la aplicación (vuelve al menú de la tele) y «Tancar sessió» es un botón aparte, arriba del todo |
| **El buscador de la tele funcionaba a medias** | El servidor ya lee la búsqueda en la dirección: la tele buscaba y no encontraba nada |

```novedades-es
Funciones: Pantalla para elegir canción en el karaoke (buscador, grupos por idioma y lista vertical, solo canciones con karaoke); botón «Salir del juego» visible y alcanzable con el mando; «Sortir» sale de la app y «Cerrar sesión» es aparte
Mejoras: La primera ronda de cada juego ya suena (audio desbloqueado y 6 canciones/6 anuncios precargados); no se repiten canciones ni anuncios; el presentador apoya los pies en el charco de luz; el anuncio vuelve a mostrar el fotograma que se aclara; el buscador de la tele devuelve resultados
Correcciones: Al volver a entrar la sesión el inicio ya no aparece vacío; el foco se ve en «Una altra ronda» y en todas las opciones; si una canción no suena, se avisa en pantalla
```

```novedades-ca
Funcions: Pantalla per triar cançó al karaoke (buscador, grups per idioma i llista vertical, només cançons amb karaoke); botó «Sortir del joc» visible i assolible amb el comandament; «Sortir» surt de l'app i «Tancar sessió» és a part
Millores: La primera ronda de cada joc ja sona (àudio despertat i 6 cançons/6 anuncis precarregats); no es repeteixen cançons ni anuncis; el presentador recolza els peus al bassal de llum; l'anunci torna a mostrar el fotograma que s'aclara; el buscador de la tele retorna resultats
Correccions: En tornar a entrar la sessió l'inici ja no apareix buit; el focus es veu a «Una altra ronda» i a totes les opcions; si una cançó no sona, s'avisa a la pantalla
```

# SoundDS — registro de cambios
## 4.3.21 - «La tele empieza arriba» — apertura siempre desde el principio

| Qué cambia | Qué hace |
|---|---|
| **Abre por el principio** | La tele ya no aparece a media página al abrirse: siempre empieza con la cabecera SoundDS, el menú y el banner |
| **Foco donde toca** | Al entrar, el mando está en «▶ Jugar ara» del banner, no perdido abajo en el buscador |
| **Por qué pasaba** | El navegador recordaba dónde te quedaste la última vez y la página aparecía desplazada |

```novedades-es
Funciones: Ninguna nueva
Mejoras: La tele empieza siempre desde arriba al abrirse, con el foco en el botón «Jugar ara»
Correcciones: La pantalla ya no aparece desplazada a media página ni sin cabecera ni menú al entrar
```

```novedades-ca
Funcions: Cap de nova
Millores: La tele comença sempre des de dalt en obrir-se, amb el focus al botó «▶ Jugar ara»
Correccions: La pantalla ja no apareix desplaçada a mitja pàgina ni sense capçalera ni menú en entrar
```

# SoundDS — registro de cambios
## 4.3.20 - «Pulido» — listas con portada, reproductor con ambiente y menú limpio

| Qué cambia | Qué hace |
|---|---|
| **Listas con carátula** | La sección Listas ya no es una fila de texto: es una rejilla de tarjetas cuadradas con la portada de su primera canción y cuántas lleva |
| **Reproductor con ambiente** | La pantalla grande pone la carátula difuminada de fondo, como el karaoke; el inicio ya no desaparece al poner música (sigues viendo las portadas y el mini-reproductor abajo) |
| **Menú sin emojis rotos** | Fuera los iconos que la tele vieja pinta como cajas negras: el menú se lee «Cercar / Llistes / Jocs / Ajustos» |
| **Un solo foco dorado** | Todas las tarjetas se marcan con el mismo anillo dorado de marca (antes cada juego usaba un color y algunos halos flotaban sueltos) |
| **Ajustes completo** | Dice la versión que está corriendo y tiene botón «Sortir» para cerrar sesión |

```novedades-es
Funciones: Ajustes muestra la versión y permite cerrar sesión («Salir»)
Mejoras: Las listas se ven como tarjetas con la portada de su primera canción; el reproductor grande tiene la carátula difuminada de fondo; el inicio sigue visible mientras suena la música; el menú deja de enseñar cajas negras; todas las tarjetas se marcan con el mismo anillo dorado
Correcciones: La pantalla ya no se queda vacía al poner una canción desde el inicio; el karaoke no deja restos del juego anterior detrás
```

```novedades-ca
Funcions: Ajustos mostra la versió i permet tancar la sessió («Sortir»)
Millores: Les llistes es veuen com a targetes amb la portada de la primera cançó; el reproductor gran té la caràtula difuminada de fons; l'inici continua visible mentre sona la música; el menú deixa de mostrar caixes negres; totes les targetes es marquen amb el mateix anell daurat
Correccions: La pantalla ja no es queda buida en posar una cançó des de l'inici; el karaoke no deixa restes del joc anterior al darrere
```

## 4.3.19 - «Como una app de música de verdad» — inicio y juegos estilo Amazon Music/Spotify

| Qué cambia | Qué hace |
|---|---|
| **Inicio de app de música** | Banner visual con juego destacado (sin eslóganes), chips Todo/Música/Juegos, filas de portadas cuadradas de juegos y de tus listas (con la carátula de su primera canción), canciones para empezar y artistas en círculo que suenan al pulsar |
| **Sección de juegos renovada** | Rejilla de portadas cuadradas con título debajo, como «Explorar todo» de Spotify/Amazon Music |
| **Mando sin atascos** | Las opciones ya respondidas no bloquean el foco del mando: «Una altra ronda» siempre es alcanzable en la tele |

```novedades-es
Funciones: Ninguna nueva; rail de artistas en el inicio que reproducen su canción al pulsar
Mejoras: Inicio y sección de juegos estilo app de música (Amazon Music/Spotify TV): portadas cuadradas en filas; el presentador sale también en el inicio
Correcciones: El mando ya no se atasca en botones ya usados tras responder; el presentador apoya los pies en el foco del plató
```

```novedades-ca
Funcions: Cap de nova; rail d'artistes a l'inici que reprodueixen la seva cançó en prémer
Millores: Inici i secció de jocs estil app de música (Amazon Music/Spotify TV): portades quadrades en files; el presentador també surt a l'inici
Correccions: El comandament ja no s'encalla en botons ja usats després de respondre; el presentador recolza els peus al focus del plató
```

## 4.3.18 - «Espectáculo al entrar» — presentador en el inicio y tarjetas destacadas

| Qué cambia | Qué hace |
|---|---|
| **Inicio estilo app de música** | Banner visual sin eslóganes, filas de portadas de juegos y de tus listas (con la carátula de su primera canción) y canciones para empezar, como Amazon Music |
| **Precarga al arrancar** | Modelos, voces y canciones se precargan al abrir la app: la primera ronda ya no espera |

```novedades-es
Funciones: Ninguna nueva; el presentador 3D ahora también aparece en el inicio y se precarga al arrancar la app
Mejoras: Inicio estilo app de música (banner visual, filas de portadas de juegos y listas, canciones para empezar); precarga desde el arranque (menos espera en la primera ronda)
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Cap de nova; el presentador 3D ara també surt a l'inici i es precarrega en engegar l'app
Millores: Inici estil app de música (banner visual, files de portades de jocs i llistes, cançons per començar); precàrrega des de l'arrencada (menys espera a la primera ronda)
Correccions: Cap d'addicional
```

## 4.3.17 - «Que el mando llegue a todo» — navegación desbloqueada y pies en el suelo

| Qué cambia | Qué hace |
|---|---|
| **Botón «Una altra ronda» alcanzable** | Las opciones ya respondidas dejan de deshabilitarse: el mando puede pasar el foco a través de ellas hasta el botón siguiente. Con los botones deshabilitados, el ciclo de foco se quedaba atascado y la segunda ronda era inalcanzable en la tele |
| **Presentador con los pies en el suelo** | El foco del plató queda justo bajo los zapatos del presentador |

```novedades-es
Funciones: Ninguna nueva
Mejoras: El foco del mando avanza sin atascarse en botones ya usados; el presentador apoya los pies en el foco del plató
Correcciones: En la tele no se podía llegar a «Una otra ronda» tras responder (foco atascado en botones deshabilitados); el presentador parecía flotar
```

```novedades-ca
Funcions: Cap de nova
Millores: El focus del comandament avança sense encallar-se en botons ja usats; el presentador recolza els peus al focus del plató
Correccions: A la tele no es podia arribar a «Una altra ronda» després de respondre (focus encallat en botons deshabilitats); el presentador semblava flotar
```

## 4.3.16 - «Sin esperas» — precarga de canciones, inicio espectacular y presentador con los pies en el suelo

| Qué cambia | Qué hace |
|---|---|
| **Canciones sin espera** | Al abrir Juegos se precargan canciones: el servidor las resuelve en segundo plano (la primera vez tarda, después es instantáneo) y las rondas siguientes suenan al momento. El botón «Una altra ronda» se crea siempre |
| **Inicio espectacular** | Al entrar, la tele muestra el logo grande, el título en dorado y botones de acción directa (jugar ahora, todos los juegos, mis listas) |
| **Presentador con los pies en el suelo** | El foco del plató queda bajo los zapatos y los cambios de animación son más cortos, sin brazos dobles |
| **Icono de la app** | La APK de Android TV usa el logo de marca de SoundDS en el lanzador y el banner |

```novedades-es
Funciones: Ninguna nueva (los 4 juegos nuevos ya venían en la 4.3.15); precarga de canciones al abrir Juegos para que las rondas suenen sin esperar
Mejoras: Inicio de la tele con hero espectacular y botones de acción; presentador con los pies apoyados en el foco del plató; icono de marca en la app de TV
Correcciones: El botón «Otra ronda» podía no aparecer si la precarga fallaba; los clips ya no esperan a resolver en cada ronda
```

```novedades-ca
Funcions: Cap de nova (4 jocs nous ja venien a la 4.3.15); precàrrega de cançons en obrir Jocs perquè les rondes sonin sense esperar
Millores: Inici de la tele amb hero espectacular i botons d'acció; presentador amb els peus assentats al focus del plató; icona de marca a l'app de TV
Correccions: El botó «Una altra ronda» podia no aparèixer si la precàrrega fallava; els clips ja no esperen a resoldre a cada ronda
```

## 4.3.15 - «La tele con presentador» — presentadores 3D, voces ca/es y 4 juegos nuevos

| Qué cambia | Qué hace |
|---|---|
| **Presentador 3D con voz** | Dos presentadores (traje azul/dorado y crema/turquesa) aparecen en los juegos, gesticulan al hablar y la mandíbula sigue la voz real. Voces grabadas y verificadas una a una en catalán (Gabriel) y castellano peninsular (Daniel), sin clave en el servidor |
| **4 juegos nuevos** | La línia següent (con la letra sincronizada), de quina llista és, original o versió y mode llampec (3 segundos, puntos dobles) |
| **Más rápido y con efectos** | Precarga al abrir Juegos, los clips saltan al trozo central de la canción para no oír solo la intro, confeti y brillos al acertar, y portadas fotográficas en todas las tarjetas |

```novedades-es
Funciones: Presentador 3D que habla con gestos y mandíbula sincronizada con la voz (catalán y castellano); 4 juegos nuevos: la línea siguiente, ¿de qué lista es?, original o versión y modo relámpago
Mejoras: Los clips de juego saltan al trozo central de la canción; precarga de voces y presentador al abrir Juegos; portadas fotográficas en todas las tarjetas
Correcciones: La r/t final ya no suena en las frases de voz; el reproductor ya no se come la primera palabra
```

```novedades-ca
Funcions: Presentador 3D que parla amb gestos i mandíbula sincronitzada amb la veu (català i castellà); 4 jocs nous: la línia següent, de quina llista és?, original o versió i mode llampec
Millores: Els clips de joc salten al tros central de la cançó; precàrrega de veus i presentador en obrir Jocs; portades fotogràfiques a totes les targetes
Correccions: La r/t final ja no sona a les frases de veu; el reproductor ja no es menja la primera paraula
```

## 4.3.14 - «Espectáculo en la tele» — portadas SVG, catalán por defecto y arranque arreglado

| Qué cambia | Qué hace |
|---|---|
| **Portadas de juego hechas a mano** | Cada juego tiene su arte: vinilo verde, tele retro, micrófono. Todo SVG/CSS puro: cero imágenes que descargar (clave en el Fire TV viejo) y nítido a cualquier distancia |
| **Catalán por defecto** | La tele arranca en catalá (con interruptor en el nuevo Ajustes, que se recuerda). Antes quedaban textos mezclados: ahora TODO va en el idioma elegido, incluidos juegos y avisos |
| **Arranque arreglado** | Al abrir la app con la sesión recordada, la tele se quedaba en negro (la caja no se mostraba) |
| **Reproductor con carátula** | La carátula sale de nuestro servidor (la del sistema); marco vinilo detras de la portada y mini-reproductor siempre visible |

```novedades-es
Funciones: Ajustes en la tele con idioma catal/es; portadas de juego propias (arte SVG)
Mejoras: La tele arranca siempre visible; diseño de salón con logo de marca, foco dorado y carátulas reales
Correcciones: Con la sesión recordada la app no arrancaba (pantalla en negro); textos a medio traducir en la tele
```

```novedades-ca
Funcions: Ajustos a la tele amb idioma cat/cast; portades de joc pròpies (art SVG)
Millores: La tele arrenca sempre visible; disseny de saló amb logo de marca, focus daurat i caràtules reals
Correccions: Amb la sessió recordada l'app no arrencava (pantalla en negre); textos a mig traduir a la tele
```

## 4.3.13 - «Que parezca un espectáculo» — /tv con diseño de salón

| Qué cambia | Qué hace |
|---|---|
| **Diseño general** | Fondo con profundidad (gradientes cálidos), títulos en dorado degradado, pestañas en pastilla dorada, foco del mando con halo y las filas de resultados con carátulas grandes con sombra |
| **Reproductor y karaoke** | Carátula gigante con sombra profunda, barra de progreso dorada, letra activa en degradado dorado; login en tarjeta propia |

```novedades-es
Funciones: Ninguna nueva (pulido visual completo de la tele)
Mejoras: La página de la tele tiene diseño propio de salón: fondos con profundidad, dorado protagonista, foco del mando con halo; el reproductor grande gana sombras y barra dorada
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Cap de nova (polit visual complet de la tele)
Millores: La pàgina de la tele té disseny propi de saló: fons amb profunditat, daurat protagonista, focus del comandament amb halo; el reproductor gran guanya ombres i barra daurada
Correccions: Cap d'addicional
```

## 4.3.12 - «Reproductor de salón» — carátula grande estilo Spotify en /tv

| Qué cambia | Qué hace |
|---|---|
| **Reproductor grande** | Al tocar la carátula o el título en la barra de abajo se abre la vista de reproducción: carátula enorme centrada, título y artista, barra de progreso con tiempos, play/pausa y anterior/siguiente. La barra mini queda siempre abajo con controles |
| **Carátula real** | El reproductor pide la carátula de la fuente por el servidor (la misma del sistema), no un hueco genérico |
| **Cola automática** | Al acabar una canción sigue la siguiente de la lista o del resultado de búsqueda |

```novedades-es
Funciones: Reproductor a pantalla completa en la tele con carátula grande, progreso y controles; la música sigue sola con la siguiente
Mejoras: Barra mini siempre visible con carátula y play/pausa/siguiente; tocarla abre la vista grande
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Reproductor a pantalla completa a la tele amb caràtula gran, progrés i controls; la música continua sola amb la següent
Millores: Barra mini sempre visible amb caràtula i play/pausa/següent; tocar-la obre la vista gran
Correccions: Cap d'addicional
```

## 4.3.11 - «Juegos de la tele con presencia» — tarjetas grandes y de color

| Qué cambia | Qué hace |
|---|---|
| **Tarjetas de Juegos** | De texto simple a tarjetas grandes con icono, gradiente de color propio por juego (azul canción, rosa anuncio, dorado karaoke) y foco que ilumina la tarjeta entera |

```novedades-es
Funciones: Ninguna nueva (pulido visual de la tele)
Mejoras: Las tarjetas de juegos de /tv son grandes, con icono y color propio por juego; el foco del mando ilumina la tarjeta entera
Correcciones: Ninguno adicional
```

```novedades-ca
Funcions: Cap de nova (polit visual de la tele)
Millores: Les targetes de jocs de /tv són grans, amb icona i color propi per joc; el focus del comandament il·lumina la targeta sencera
Correccions: Cap d'addicional
```

## 4.3.10 - «Karaoke en la tele» — letra gigante sincronizada en /tv

| Qué cambia | Qué hace |
|---|---|
| **Karaoke TV** | Nuevo botón en Juegos de la tele: la letra de la canción sonando, sincronizada, con la frase activa GIGANTE y el contexto arriba y abajo. Sin micro — el micro se lleva en el móvil; en el salón se canta siguiendo la letra |

```novedades-es
Funciones: Karaoke en la página de la tele: letra sincronizada gigante de la canción que suena
Mejoras: Se abre desde Juegos; si la canción no tiene letra sincronizada, se dice con claridad
Correcciones: Ninguno adicional (la prueba de la tele confirmó la /tv)
```

```novedades-ca
Funcions: Karaoke a la pàgina de la tele: lletra sincronitzada gegant de la cançó que sona
Millores: S'obre des de Jocs; si la cançó no té lletra sincronitzada, es diu amb claredat
Correccions: Cap d'addicional (la prova de la tele va confirmar la /tv)
```

## 4.3.9 - «SoundDS en la tele» — página /tv ligera y códigos de instalación

| Qué cambia | Qué hace |
|---|---|
| **Página `/tv`** | Una web nueva, hecha para teles y mandos: sin fondos animados, sin desenfoques ni efectos, solo Buscar / Listas / Juegos con botones grandes y borde dorado de foco. Los juegos van DENTRO de la página (nada de la capa a pantalla completa del móvil, que en las teles se cortaba) |
| **Códigos de instalación** | El administrador crea un código numérico de 6 cifras (vale 2 h, caduca solo); en soundds.duckdns.org/tv se teclea y arranca la descarga de la APK para Fire TV / Android TV |
| **APK 0.2.0** | La app de la tele abre ahora `/tv` (no la app completa), con zoom del 92 % para el recorte de bordes de algunas teles |

```novedades-es
Funciones: Página /tv ligera para teles (buscar, listas y los 3 juegos con mando) y códigos numéricos de instalación de la APK desde el panel de administración
Mejoras: La app de la tele abre la página ligera en vez de la app completa: aunque la tele sea lenta, se mueve bien; zoom de seguridad para teles que recortan los bordes
Correcciones: En las teles, los juegos a pantalla completa se veían cortados o vacíos (se usaba la capa del móvil); el punto de entrada no servía para mandos
```

```novedades-ca
Funcions: Pàgina /tv lleugera per a teles (cercar, llistes i els 3 jocs amb comandament) i codis numèrics d'instal·lació de l'APK des del panell d'administració
Millores: L'app de la tele obre la pàgina lleugera en comptes de l'app completa: tot i que la tele sigui lenta, es mou bé; zoom de seguretat per a teles que retallen les vores
Correccions: A les teles, els jocs a pantalla completa es veien retallats o buits (s'usava la capa del mòbil); el punt d'entrada no servia per a comandaments
```

## 4.3.8 - «El karaoke puntúa también en la app» — contextos que despiertan solos

| Qué cambia | Qué hace |
|---|---|
| **Karaoke en la app instalada** | Al cantar, los contextos de audio (micro y canción) se reanudan y se espera a que corran de verdad antes de puntuar; el del micro se sigue reanudando solo si iOS lo vuelve a dormir. Y si la app dormida cerró el grafo de la canción, se recarga una vez (con guarda) y queda nuevo |
| **«Solicitar cuenta»** | El enlace del login ya no dice «Crear cuenta familiar»: dice «Solicitar cuenta» (la casa decide quién entra) |

```novedades-es
Funciones: Ninguna nueva (corrección del karaoke en la app y texto del login)
Mejoras: En la app instalada el karaoke reanuda sus contextos de audio y puntúa como en el navegador; si el grafo quedó cerrado al dormir la app, se recarga una sola vez
Correcciones: En la app el micro se activaba pero no puntuaba (contextos suspendidos); el login anunciaba «Crear cuenta familiar»
```

```novedades-ca
Funcions: Cap de nova (correcció del karaoke a l’app i text del login)
Millores: A l’app instal·lada el karaoke reprèn els seus contextos d’àudio i puntua com al navegador; si el graf va quedar tancat en dormir l’app, es recarrega una sola vegada
Correccions: A l’app el micro s’activava però no puntuava (contextos suspesos); el login anunciava «Crear compte familiar»
```

## 4.3.7 - «La pista del afinador, visible» — sin recorte y app instalada al día

| Qué cambia | Qué hace |
|---|---|
| **Texto del afinador visible** | El mensaje de pista («Canta…», «Et falta avisar»…) vivía dentro de la barrita del afinador (12 px con recorte) y se veía cortado detrás de los botones; ahora va debajo de la barra, entero |
| **App instalada al día** | Revisión de caché del service worker renovada (r13): la app del icono vacía su caché y se baja el código nuevo, incluido el arreglo del micro de la 4.3.6 |
| **Reintentos con tope** | Si una canción no arranca (dirección caducada…), se reintenta unas veces y se para con el error a la vista; antes la vigía de cobertura insistía para siempre («Reintentant…» sin fin y sin sonar nunca) |
| **▶ tras un error** | Después de un fallo de audio, el botón de play vuelve a intentarlo en vez de no hacer nada |
| **«Carregant cançons…»** | El botón de petición decía «Carregant lletra…» mientras cargaba la selección de canciones; ahora dice lo que carga |
| **Karaoke que no se atasca** | Un segundo toque en «Canta i puntúa» (o una sesión anterior sin cerrar) ya no falla con «ya está» dejando el micro abierto sin puntuar: se para la sesión anterior y se arranca limpio |
| **El proxy resuelve en el servidor** | Cuando la fuente rechaza una dirección (403), el paso de audio la vuelve a resolver en el propio servidor y sin pasar por la Pi: sus direcciones vienen firmadas para la IP de casa y el servidor no las puede pedir. Además, esos 403 ya no marcan la IP del servidor como estrangulada (antes todo acababa yendo a la Pi en círculo) |

```novedades-es
Funciones: Ninguna nueva (pulido visual y de caché tras la batería en iPhone)
Mejoras: En el karaoke el texto de pista del afinador se lee entero, sin quedar tapado por los botones
Correcciones: El texto del afinador salía recortado; la app instalada podía quedarse con el código viejo en su caché mientras el navegador ya tenía el nuevo; con una dirección caduca los reintentos eran infinitos y el ▶ no respondía tras el error; el botón de petición anunciaba «Cargando letra» cargando canciones; un segundo toque al cantar fallaba con «ya está» y dejaba el micro abierto sin puntuar; casi ninguna canción sonaba (403 en cadena) porque las direcciones de la Pi no se pueden pedir desde el servidor
```

```novedades-ca
Funcions: Cap de nova (polit visual i de memòria cau després de la bateria a l’iPhone)
Millores: Al karaoke el text de pista de l’afinador es llegeix sencer, sense quedar tapat pels botons
Correccions: El text de l’afinador sortia retallat; l’app instal·lada es podia quedar amb el codi vell a la seva memòria cau mentre el navegador ja tenia el nou; amb una adreça caducada els reintents eren infinits i el ▶ no responia després de l’error; el botó de petició anunciava «Carregant lletra» carregant cançons; un segon toc en cantar fallava amb «ya está» i deixava el micro obert sense puntuar; gairebé cap cançó sonava (403 en cadena) perquè les adreces de la Pi no es poden demanar des del servidor
```

## 4.3.6 - «El micro, con la canción en pausa» — Safari 26 libera la sesión y pregunta

| Qué cambia | Qué hace |
|---|---|
| **Micrófono en iPhone (InvalidStateError)** | La canción se pausa y su contexto de audio se suspende antes de pedir el micro, y la sesión se declara «play-and-record» (grabar y sonar a la vez): con la música sonando, Safari 26 dejaba la sesión en solo reproducción y denegaba el micro sin ni preguntar, aunque el sitio tuviera el permiso en Permitir. Si el micro no llega, la canción vuelve sola |

```novedades-es
Funciones: Ninguna nueva (corrección del karaoke puntuado en iPhone)
Mejoras: Al pulsar «Canta y puntúa» la canción se pausa un instante mientras el micro se pide con la sesión de grabación preparada, y vuelve sola al terminar
Correcciones: En iPhone el karaoke fallaba con InvalidStateError aunque el sitio tuviera Micrófono en Permitir; ahora la petición llega con la sesión libre
```

```novedades-ca
Funcions: Cap de nova (correcció del karaoke puntuat a l’iPhone)
Millores: En prémer «Canta i puntua» la cançó es pausa una estona mentre el micro es demana amb la sessió d’enregistrament preparada, i torna sola en acabar
Correccions: A l’iPhone el karaoke fallava amb InvalidStateError tot i que el lloc tingués el Micròfon en Permet; ara la petició arriba amb la sessió lliure
```

## 4.3.5 - «El micro, a la primera» — Safari 26 ya no lo deniega en silencio

| Qué cambia | Qué hace |
|---|---|
| **Micrófono en iPhone robusto** | Antes de pedir el micro se intenta la sesión de audio «spoken-audio» si Safari la expone, se espera a que el contexto de la canción esté corriendo (sin eso, Safari 26 responde InvalidStateError sin ni preguntar), y si los ajustes finos se rechazan se reintenta con audio simple; y si aun así falla, el aviso enseña el nombre exacto del error para diagnosticarlo sin dar vueltas |
| **El iPhone vuelve a sonar solo al tocar** | Al tocar una canción se desbloquea el audio en el mismo gesto: antes, al tardar el resolvedor unos segundos, iOS rechazaba el arranque y había que pulsar ▶ |
| **Al volver la cobertura, sigue donde iba** | Si se pierde la red sonando, al recuperarla la canción se reanuda en el mismo segundo (con URL recién resuelta, porque la anterior caduca) |
| **Saltos de silencio** | Con el analizador montado (ecualizador/karaoke), si no se oye nada durante 6 segundos se avanza hasta encontrar música: adiós huecos de minutos entre temas en directo |
| **Motor yt-dlp 2026.12.12** | Actualizado el motor de resolución (con los parches locales reaplicados: sin extractor Shahid y con red de seguridad en el registro) |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería en producción)
Mejoras: En iPhone el karaoke pide el micro con la sesión preparada y reintento automático; al tocar una canción vuelve a sonar sola; al recuperar cobertura la canción continúa donde iba; los silencios largos entre temas se saltan solos
Correcciones: En Safari 26 el karaoke se quedaba siempre con «sin permiso» aunque el sitio tuviera Micrófono en Permitir; el iPhone no arrancaba solo tras resolver; sin cobertura la canción no volvía nunca; yt-dlp estaba en la 2026.12.06
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria en producció)
Millores: A l’iPhone el karaoke demana el micro amb la sessió preparada i reintent automàtic; en tocar una cançó torna a sonar sola; en recuperar la cobertura la cançó continua on era; els silencis llargs entre temes se salten sols
Correccions: A Safari 26 el karaoke es quedava sempre amb «sense permís» tot i que el lloc tingués el Micròfon en Permet; l’iPhone no arrencava sol després de resoldre; sense cobertura la cançó no tornava mai; yt-dlp era a la 2026.12.06
```

# SoundDS — registro de cambios
## 4.3.4 - «El micro en Safari 26» — se pide antes de tocar el audio de la canción

| Qué cambia | Qué hace |
|---|---|
| **Micrófono en iPhone** | El micro se pide AL PRINCIPIO del gesto, antes de montar el contexto de audio de la canción: en Safari 26 (iOS 26), montarlo antes denegaba la petición en silencio aunque el permiso estuviera en Permitir |

```novedades-es
Funciones: Ninguna nueva (corrección del karaoke puntuado en iPhone)
Mejoras: El karaoke puntuado vuelve a pedir el micrófono en Safari 26 de iOS, donde dejaba de funcionar
Correcciones: Al pulsar «Canta i puntua» se pedía el micro después de montar el audio de la canción y Safari lo denegaba sin preguntar; ahora se pide primero, dentro del gesto
```

```novedades-ca
Funcions: Cap de nova (correcció del karaoke puntuat a l’iPhone)
Millores: El karaoke puntuat torna a demanar el micròfon a Safari 26 d’iOS, on deixava de funcionar
Correccions: En prémer «Canta i puntua» es demanava el micro després de muntar l’àudio de la cançó i Safari el denegava sense preguntar; ara es demana primer, dins del gest
```

# SoundDS — registro de cambios
## 4.3.3 - «Que se lea y se entienda» — catalán correcto, letra legible, micro robusto y bucle de trozo claro

| Qué cambia | Qué hace |
|---|---|
| **Catalán correcto** | «Cançons semblants» (antes «paregudes», que no existe) y «aquest punt» en la ayuda de la escucha |
| **Letra del karaoke legible** | Velo más oscuro tras la letra, foto de fondo más difuminada y líneas pasadas/ajenas con más contraste: en el móvil ya no desaparecen |
| **Micrófono que no se rinde** | El micro se pide en la cadena del gesto del botón (en iPhone, esperar rompía el permiso), con reintento de audio simple si iOS rechaza los ajustes finos, contexto de audio reanudado y mensajes según la causa: permiso en Safari («aA») o micro ocupado en otra app |
| **Bucle de trozo que se entiende** | «Marcar inicio/fin del trozo» y «Repetir este trozo» con su frase de ayuda, en vez del A/B sin explicar |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería en producción)
Mejoras: La letra del karaoke se lee en el móvil incluso con portadas claras, y el aviso sin permiso de micro dice dónde tocar en Safari
Correcciones: Catalán «paregudes/eixe punto» corregido a «semblants/aquest punt»; en iPhone el karaoke podía quedarse en pantalla completa sin panel cuando el micro fallaba, y el permiso se perdía al esperar a que la canción arrancara
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria en producció)
Millores: La lletra del karaoke es llegeix al mòbil fins i tot amb portades clares, i l’avís sense permís de micro diu on tocar a Safari
Correccions: Català «paregudes/eixe punto» corregit a «semblants/aquest punt»; a l’iPhone el karaoke es podia quedar a pantalla completa sense panell quan el micro fallava, i el permís es perdia en esperar que la cançó comencés
```

# SoundDS — registro de cambios
## 4.3.2 - «El DJ no calla» — presentación por todos los caminos y voz en cada rincón

| Qué cambia | Qué hace |
|---|---|
| **Presentación siempre** | Lanzar una canción por cualquier camino (API, paneles, atajos) sin abrir la pantalla de escucha ya presenta la canción con el DJ: antes solo sonaba al abrir el reproductor |
| **Voz real en los juegos** | Al empezar: «Suena el anuncio…» / «Escucha…»; con racha de 3 y 5: «¡Llevas tres seguidas!» / «¡Cinco de cinco!»; al revelar el anuncio: «Y era de…» |
| **Karaoke y sueño** | En el dúo: «Empiezas tú» / «Ahora te toca a ti» en cada cambio de turno; el temporizador de sueño avisa con voz «Quedan cinco minutos» |

```novedades-es
Funciones: El DJ de casa presenta las canciones por cualquier camino, y el karaoke, los juegos y el sueño hablan con voz real en más momentos (rondas, rachas, revelación, turnos del dúo y aviso de 5 minutos)
Mejoras: La presentación ya no depende de estar en la pantalla de escucha
Correcciones: Lanzar una canción por API sin abrir el reproductor dejaba al DJ callado
```

```novedades-ca
Funcions: El DJ de casa presenta les cançons per qualsevol camí, i el karaoke, els jocs i el son parlen amb veu real en més moments ( rondes, ratxa, revelació, torns del dúo i avís de 5 minuts)
Millores: La presentació ja no depèn d’estar a la pantalla d’escolta
Correccions: Llançar una cançó per API sense obrir el reproductor deixava el DJ mut
```

# SoundDS — registro de cambios
## 4.3.1 - «Voz de verdad» — el DJ de casa presenta con voces reales pregrabadas

| Qué cambia | Qué hace |
|---|---|
| **Frases del DJ con voces reales** | 100 frases de presentación pregrabadas con ElevenLabs (Roger y Eli en catalán; Bernardo y Eli en castellano): suena una frase al azar y después el título/artista con la voz del navegador, como siempre. Si un MP3 falla, la presentación sigue igual que antes |
| **Selector de voz del DJ** | En Ajustes: automática por idioma, Roger, Bernardo, Eli o solo la del navegador; se guarda en cada aparato |
| **Voz real en karaoke, juegos y sueño** | «¡Vas perfecto!», «¡A cantar!», «¡Correcto!», «Casi…», «Buenas noches, hasta mañana» y el saludo por hora del DJ, con la misma voz elegida |

```novedades-es
Funciones: El DJ de casa presenta las canciones con frases pregrabadas con voces reales en catalán y castellano, con selector de voz en Ajustes; el karaoke, los juegos y el temporizador de sueño también hablan con voz real
Mejoras: La presentación suena natural (Roger, Bernardo y Eli) manteniendo la voz del navegador para los títulos infinitos; si un MP3 falla, la presentación continúa como antes
Correcciones: Ninguna (función nueva; el comportamiento anterior se conserva como respaldo)
```

```novedades-ca
Funcions: El DJ de casa presenta les cançons amb frases pregravades amb veus reals en català i castellà, amb selector de veu als ajustos; el karaoke, els jocs i el temporitzador de son també parlen amb veu real
Millores: La presentació sona natural (Roger, Bernardo i Eli) mantenint la veu del navegador per als títols infinits; si un MP3 falla, la presentació continua com abans
Correccions: Cap (funció nova; el comportament anterior es conserva com a recurs)
```

# SoundDS — registro de cambios
## 4.3.0 - «A jugar a lo grande» — sección Juegos a pantalla completa y el juego de los anuncios

| Qué cambia | Qué hace |
|---|---|
| **Adivina el anuncio** | Juego nuevo con 47 marcas reales buscadas al revés (campaña → vídeo verificado): suena el jingle 8 segundos, eliges la marca entre cuatro del mismo sector, con fotograma borroso de pista, y al responder se revela el anuncio en vídeo |
| **Sección Juegos en el «+»** | El menú «+» pasa a rejilla compacta de tarjetas (todo visible de una vez) con una sección Juegos que reúne los tres juegos; en ordenador o proyector se ven en grande |
| **Adivina la canción, corregida** | Juega con 36 éxitos hiperconocidos en vez de tu biblioteca y CORTA el audio a los 6 segundos (antes seguía sonando la canción entera mientras elegías) |
| **Pantalla completa en los juegos** | Adivina la canción, Adivina el anuncio y el karaoke puntuado ocupan toda la pantalla sin barra ni distracciones, con botón para salir y volver a la app normal |

```novedades-es
Funciones: Juego «Adivina el anuncio» con 47 marcas y revelación en vídeo tras responder; sección Juegos en el menú + con pantalla completa en móvil y ordenador para los tres juegos
Mejoras: El menú + es una rejilla compacta de tarjetas con todo visible de una vez, y los juegos se ven grandes en TV o proyector
Correcciones: «Adivina la canción» cortaba solo el texto y dejaba sonar la canción entera; ahora corta a los 6 segundos y usa éxitos hiperconocidos
```

```novedades-ca
Funcions: Joc «Endevina l’anunci» amb 47 marques i revelació en vídeo després de respondre; secció Jocs al menú + amb pantalla completa al mòbil i a l’ordinador per als tres jocs
Millores: El menú + és una graella compacta de targetes amb tot visible d’una vegada, i els jocs es veuen grans a la TV o al projector
Correccions: «Endevina la cançó» tallava només el text i deixava sonar la cançó sencera; ara talla als 6 segons i fa servir èxits hiperconeguts
```

# SoundDS — registro de cambios
## 4.2.7 - «Pies en la nieve» — los camellos pisan y el género se rellena

| Qué cambia | Qué hace |
|---|---|
| **Camellos con pies en la nieve** | Patas más largas que llegan a la franja del buscador y fuera la segunda franja duplicada: antes flotaban y se veía «doble nieve» |
| **Géneros normalizados + rotación** | «Rock y Alternativo», «Alternative» y «Rock» cuentan como el mismo género para el consenso, y el completado automático rota por toda la biblioteca en trozos en vez de atascarse siempre en las 100 más recientes |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería de producción)
Mejoras: Los camellos caminan con las patas en la nieve del buscador, sobre una única franja con bultos
Correcciones: Los camellos flotaban sobre la nieve y se veía doble franja; el género por consenso no llenaba nada porque cada fuente nombra el género a su manera y el hilo se atascaba siempre en las mismas canciones
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria de producció)
Millores: Els camells caminen amb les potes a la neu del cercador, sobre una única franja amb bonys
Correccions: Els camells flotaven sobre la neu i es veia doble franja; el gènere per consens no omplia res perquè cada font anomena el gènere a la seva manera i el fil s'encallava sempre a les mateixes cançons
```

# SoundDS — registro de cambios
## 4.2.6 - «Cada uno en su sitio» — el muñeco despide a los Reyes desde la izquierda

| Qué cambia | Qué hace |
|---|---|
| **El muñeco, a la izquierda** | En la nieve del buscador pero en el extremo izquierdo: los camellos salen junto a él y cruzan despejados hacia la estrella, sin amontonarse los tres camellos y el muñeco en la esquina al final del recorrido |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería de producción)
Mejoras: El muñeco de nieve despide a los Reyes Magos desde la izquierda del buscador: la caravana cruza despejada hacia la estrella
Correcciones: Al final del recorrido se amontonaban los tres camellos y el muñeco en la misma esquina
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria de producció)
Millores: El ninot de neu acomiada els Reis Mags des de l'esquerra del cercador: la caravana creua despejada cap a l'estrella
Correccions: Al final del recorregut s'amuntegaven els tres camells i el ninot a la mateixa cantonada
```

# SoundDS — registro de cambios
## 4.2.5 - «Pies en la nieve» — los camellos pisan de verdad y el género se normaliza

| Qué cambia | Qué hace |
|---|---|
| **Camellos con pies en la nieve** | Patas más largas que llegan a la franja de nieve del buscador (fuera la segunda franja duplicada, que se veía como «doble nieve»); el bote del cuerpo se reduce para que no parezca que vuelan |
| **Géneros normalizados** | «Rock y Alternativo», «Alternative» y «Rock» cuentan como el mismo género al rellenar por consenso (antes no coincidían nunca y no se llenaba ninguno) |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería de producción)
Mejoras: Los camellos de Reyes caminan CON las patas en la nieve del buscador, sobre una única franja de nieve con bultos
Correcciones: Los camellos parecían volar sobre la nieve y se veía doble franja; el género por consenso no llenaba nada porque cada fuente nombra el género a su manera
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria de producció)
Millores: Els camells de Reis caminen AMB les potes a la neu del cercador, sobre una única franja de neu amb bonys
Correccions: Els camells semblaven volar sobre la neu i es veia doble franja; el gènere per consens no omplia res perquè cada font anomena el gènere a la seva manera
```

# SoundDS — registro de cambios
## 4.2.4 - «Los camellos andan» — la caravana cruza de verdad

| Qué cambia | Qué hace |
|---|---|
| **Marcha de camello** | Los tres camellos mueven las patas con paso lateral (las del mismo lado a la vez, como los de verdad), con el cuello y la cola en contrapeso y el jinete botando; antes eran siluetas fijas deslizándose |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería de producción)
Mejoras: La caravana de Reyes ahora camina de verdad sobre la nieve del buscador, con las patas moviéndose
Correcciones: Los camellos se deslizaban como carteles sin mover las patas
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria de producció)
Millores: La caravana de Reis ara camina de veritat sobre la neu del cercador, amb les potes movent-se
Correccions: Els camells lliscaven com cartells sense moure les potes
```

# SoundDS — registro de cambios
## 4.2.3 - «Los Reyes se ven» — camellos dorados sobre la nieve

| Qué cambia | Qué hace |
|---|---|
| **Camellos visibles** | La caravana del 1-6 de enero ahora es dorada y camina sobre una franja de nieve: en verde oscuro sobre el fondo verde casi negro no se distinguía nada (visto en producción, 13/12/2026) |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería de producción)
Mejoras: Los Reyes Magos cruzan sobre una franja de nieve y se ven desde lejos, en dorado
Correcciones: La caravana del 1-6 de enero era invisible (silueta verde oscura sobre fondo verde oscuro)
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria de producció)
Millores: Els Reis Mags creuen sobre una franja de neu i es veuen de lluny, en daurat
Correccions: La caravana de l'1 al 6 de gener era invisible (silueta verda fosca sobre fons verd fosc)
```

# SoundDS — registro de cambios
## 4.2.2 - «El género, por consenso» — las 114 sin género se rellenan de verdad

| Qué cambia | Qué hace |
|---|---|
| **Género por consenso** | El completado automático llenaba 1 de cada 400 (la exigencia de identidad perfecta es correcta para álbum/portada, pero ahogaba el género). Ahora, si las candidatas fuertes coinciden en género, se rellena **solo el género** sin tocar nada más; si no coinciden, no se toca nada, como siempre |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería de producción)
Mejoras: El género automático rellena por consenso entre candidatas: las canciones que traían «None» como género se van completando solas en segundo plano
Correcciones: El completado automático apenas llenaba género (1 de 400 revisadas) porque exigía identidad perfecta también para un dato blando como el género
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria de producció)
Millores: El gènere automàtic s'omple per consens entre candidates: les cançons que portaven «None» com a gènere es van completant soles en segon pla
Correccions: El completament automàtic a penes omplia gènere (1 de 400 revisades) perquè exigia identitat perfecta també per a una dada tova com el gènere
```

# SoundDS — registro de cambios
## 4.2.1 - «Navidad de verdad» — la estrella brilla y el género se rellena

| Qué cambia | Qué hace |
|---|---|
| **La Navidad sí se pone sola** | «Original» y «oscuro» cuentan como tema por defecto, no como elección: en diciembre (y 1-6 de enero) se activa Navidad aunque tu cuenta trajera el defecto guardado. Tu tema elegido de verdad se respeta siempre |
| **Estrella de Oriente todo diciembre** | La estrella luce durante todo el tema Navidad (no solo del 1 al 6), más grande y con halo; los camellos cruzan como antes del 1 al 6 |
| **Muñeco de nieve** | En la tarjeta grande del inicio: se le cae la cabeza, la busca, la recoge, se la pone y sonríe a cámara, en bucle |
| **Género de verdad automático** | Las canciones con «None» guardado como género (114 de 139) cuentan ahora como sin género y se rellenan en segundo plano |

```novedades-es
Funciones: La Navidad se pone sola también en las cuentas con el tema por defecto, la estrella de Oriente brilla todo diciembre y un muñeco de nieve saluda desde la tarjeta grande del inicio
Mejoras: El género automático rellena también las canciones que traían «None» como género guardado
Correcciones: La Navidad automática no se activaba en las cuentas con el tema por defecto guardado, y la estrella solo salía del 1 al 6 de enero
```

```novedades-ca
Funcions: El Nadal es posa sol també als comptes amb el tema per defecte, l'estrella d'Orient brilla tot el desembre i un ninot de neu saluda des de la targeta gran de l'inici
Millores: El gènere automàtic omple també les cançons que portaven «None» com a gènere desat
Correccions: El Nadal automàtic no s'activava als comptes amb el tema per defecte desat, i l'estrella només sortia de l'1 al 6 de gener
```

# SoundDS — registro de cambios
## 4.2.0 - «En tu idioma» — letra traducida, género automático y pódcasts en cola

| Qué cambia | Qué hace |
|---|---|
| **🌐 Traducir la letra** | Botón en la vista de letra: la IA de la casa traduce línea a línea a tu idioma (español/catalán) y se intercambia al momento; «Ver original» vuelve atrás. Solo se llama a la IA al pulsarlo |
| **Género automático** | Lo que falte (género, álbum, portada, duración) se rellena solo en segundo plano al arrancar el servidor y cada 6 horas, sin tener que ir a Admin |
| **Pódcasts en cola** | Al tocar un episodio, la lista del pódcast queda en cola en su orden: al acabar uno suena el siguiente solo (y si está descargado, desde el aparato) |
| **Navidad automática** | En diciembre (y hasta el 6 de enero), si no has elegido un tema de verdad, se pone solo el tema Navidad: verde, oro y nieve cayendo, nieve sobre los botones principales y el buscador y la estrella de Oriente brillando; un muñeco de nieve en la tarjeta grande al que se le cae la cabeza, la busca, la recoge y sonríe a cámara; y del 1 al 6 de enero cruzan los Reyes Magos en camello sobre el buscador hacia la estrella. Tu tema elegido no se toca nunca |

```novedades-es
Funciones: Botón para traducir la letra al instante en la vista de letra (con «Ver original» para volver), género y metadatos automáticos en segundo plano sin pasar por Admin, pódcasts en cola (al acabar un episodio suena el siguiente de la lista) y tema Navidad automático en diciembre si no has elegido otro tema
Mejoras: La traducción se guarda en memoria: repetir es instantáneo y no gasta IA; si la IA no responde, se dice y la letra queda como estaba
Correcciones: Ninguna en esta versión
```

```novedades-ca
Funcions: Botó per traduir la lletra a l'instant a la vista de lletra (amb «Veure l'original» per tornar), gènere i metadades automàtiques en segon pla sense passar per Admin, pòdcasts en cua (en acabar un episodi sona el següent de la llista) i tema Nadal automàtic al desembre si no has triat cap altre tema
Millores: La traducció es guarda en memòria: repetir és instantani i no gasta IA; si l'IA no respon, es diu i la lletra queda tal com estava
Correccions: Cap en aquesta versió
```

# SoundDS — registro de cambios
## 4.1.1 - «La batería de pruebas» — cinco fallos cazados en producción y arreglados

| Qué cambia | Qué hace |
|---|---|
| **«No me gusta» ya trae otras** | Se buscan canciones de más y se recorta tras excluir las enseñadas: antes pedía 10, excluía las 10 y salía vacío |
| **El cuadro no tapa el formulario** | El cuadro de selección va en el flujo bajo el campo: puedes pedir otra cosa sin cerrarlo, y si cambias de idioma con el cuadro abierto su mensaje se repinta en el idioma nuevo, sin mezcla |
| **«No es la letra» ahora aparece** | El botón se repinta cuando la letra acaba de cargar (antes se pintaba antes y nunca se veía) y al bloquear pasa a «↩ Restaurar la lletra» en el acto |

```novedades-es
Funciones: Ninguna nueva (ronda de correcciones tras la batería de pruebas en producción)
Mejoras: El cuadro de selección ya no tapa el formulario, y su mensaje cambia de idioma contigo al momento si cambias de idioma con el cuadro abierto
Correcciones: «No me gusta» no encontraba otras canciones; el botón «No es la letra» nunca aparecía porque se pintaba antes de que la letra cargara
```

```novedades-ca
Funcions: Cap de nova (ronda de correccions després de la bateria de proves a producció)
Millores: El quadre de selecció ja no tapa el formulari, i el seu missatge canvia d'idioma amb tu a l'instant si canvies d'idioma amb el quadre obert
Correccions: «No m'agrada» no trobava altres cançons; el botó «No és la lletra» mai apareixia perquè es pintava abans que la lletra carregués
```

# SoundDS — registro de cambios
## 4.1.0 - «Dulces sueños» — temporizador de sueño en el menú ⋯

| Qué cambia | Qué hace |
|---|---|
| **🌙 Temporizador de sueño** | En el menú ⋯ de la pantalla de escucha: parar a los 15, 30, 45 o 60 minutos, o al terminar esta canción. La fila del menú enseña la cuenta atrás («🌙 Temporitzador de son · 15 min») |
| **Desvanecimiento suave** | En los últimos 30 segundos el volumen baja poco a poco y al llegar a cero la música se para; si se apaga a mano, el volumen vuelve a su sitio |
| **Tu selección, en un cuadro** | Al pedir con «Digues el que vulguis» se abre un cuadro flotante con el mensaje («T'he escollit amb molta cura…») y las canciones elegidas: toca cualquiera para ponerla en su orden, «Modo aleatorio» la pone al azar, «Crear lista» te la guarda como «Llista personalitzada 1, 2, 3…» y «No me gusta» busca otra selección con canciones nuevas |
| **Altavoz y DJ, a la vista** | El menú ⋯ suma «🔊 Altavoz de salida» (solo donde el navegador lo permite) y «🎙️ DJ que habla» con su estado; y en la letra, «No es la letra» ahora se puede deshacer con «↩ Restaurar la letra» en el acto |

```novedades-es
Funciones: Temporizador de sueño en el menú ⋯ de la pantalla de escucha: para la música a los 15, 30, 45 o 60 minutos, o al terminar la canción actual, con el volumen desvaneciéndose en los últimos 30 segundos; y al pedir con texto («Di lo que quieras») se abre un cuadro flotante con el mensaje y las canciones elegidas para tocar la que quieras, escucharla en aleatorio, crear tu lista («Lista personalizada 1, 2, 3…») o pedir otra selección con «No me gusta»
Mejoras: La fila del temporizador enseña la cuenta atrás mientras está puesto, y al apagarlo el volumen vuelve a su sitio; el menú ⋯ suma el altavoz de salida (donde el navegador lo permite) y el DJ que habla con su estado visible, y «No es la letra» se puede deshacer al momento con «↩ Restaurar letra»
Correcciones: Ninguna en esta versión
```

```novedades-ca
Funcions: Temporitzador de son al menú ⋯ de la pantalla d'escolta: atura la música als 15, 30, 45 o 60 minuts, o en acabar la cançó actual, amb el volum esvaint-se els últims 30 segons; i en demanar amb text («Digues el que vulguis») s'obre un quadre flotant amb el missatge i les cançons escollides per tocar la que vulguis, escoltar-la a l'atzar, crear la teva llista («Llista personalitzada 1, 2, 3…») o demanar una altra selecció amb «No m'agrada»
Millores: La fila del temporitzador ensenya el compte enrere mentre està posat, i en apagar-lo el volum torna al seu lloc; el menú ⋯ suma l'altaveu de sortida (on el navegador ho permet) i el DJ que parla amb el seu estat visible, i «No és la lletra» es pot desfer a l'acte amb «↩ Restaurar la lletra»
Correccions: Cap en aquesta versió
```

# SoundDS — registro de cambios
## 4.0.9 - «Toca la foto y suena» — la tarjeta grande del inicio ya reproduce

| Qué cambia | Qué hace |
|---|---|
| **La tarjeta grande reproduce** | Tocar la foto de «La teva música» en el inicio (p. ej. Jenifer) no hacía nada: no tenía ningún toque asignado y el botón ▶ quedó escondido con la portada nueva. Ahora lleva un ▶ visible y al tocarla suena |
| **«Posa'm algo amb marxa» se entiende** | «Amb marxa» entra directo como música con energía, sin pasar por la IA |
| **El mensaje cita lo que pediste** | «Te he escogido con mucho mimo, esta selección de canciones, según tus gustos y para "lo que pediste", como pedías. Tu música, tus reglas. 🎶» — tu frase, entre comillas; en catalán igual, sin mezclar español |

```novedades-es
Funciones: Tocar la tarjeta grande del inicio («Tu música») pone esa canción — antes no hacía nada — y lleva un botón ▶ visible que lo deja claro
Mejoras: «Ponme algo con marcha» se entiende al momento y con energía, sin esperar a la IA; los fallos del aparato siguen anotándose en el servidor con su motivo real
Correcciones: Al tocar la foto grande del inicio no sonaba nada (la tarjeta no tenía ningún toque asignado); el mensaje del ánimo inventaba lo que habías pedido («para animarte») en vez de citar tu frase
```

```novedades-ca
Funcions: Tocar la targeta gran de l'inici («La teva música») posa aquella cançó — abans no feia res — i porta un botó ▶ visible que ho deixa clar
Millores: «Posa'm algo amb marxa» s'entén a l'instant i amb energia, sense esperar l'IA; el missatge cita la teva frase entre cometes i tanca amb «La teva música, les teves regles»; els errors de l'aparell continuen anotant-se al servidor amb el seu motiu real
Correccions: En tocar la foto gran de l'inici no sonava res (la targeta no tenia cap toc assignat); el missatge en català sortia barrejat amb espanyol («per a animarte») quan havies demanat algo amb marxa
```

# SoundDS — registro de cambios
## 4.0.8 - «Que suene de verdad» — el motivo real de los tres fallos del iPhone

| Qué cambia | Qué hace |
|---|---|
| **El pedido YA suena** | Las canciones que elegía el ánimo llegaban SIN `referencia`: el resolvedor contestaba «falta la referencia» y no sonaba nada, aunque el mensaje saliera bonito. Ahora viajan completas y arrancan |
| **No hay silencio sin avisar** | Si el iPhone no deja arrancar el audio (permiso del navegador), se dice «pulsa ▶ para que empiece a sonar» en lugar de quedarse mudo |
| **El mensaje no miente** | Si la canción no arranca, debajo del campo se ve el fallo en rojo; el «mimo» solo sale cuando la música va sonando |
| **Direcciones caducadas** | Si la fuente rechaza el audio (403), se vuelve a resolver en el momento y, si insiste, se va a SoundCloud → archive.org → 30 s: suena algo en lugar de nada |
| **El cuadro no desborda** | En el iPhone, el campo de texto a 16 px: el sistema ya no hace zoom al pulsarlo |
| **Se ve el motivo real** | Los fallos del aparato (resolutor, permiso, audio) se anotan en el log del servidor para leerlos después |

```novedades-es
Funciones: Si el iPhone bloquea el arranque del audio ahora se avisa («pulsa ▶ para que empiece a sonar») en vez de quedarse en silencio, y si la canción no arranca se dice en rojo debajo del campo — el mensaje de ánimo solo sale cuando la música va sonando
Mejoras: Si YouTube rechaza el audio, SoundDS vuelve a resolver al momento y si insiste pasa a SoundCloud, archive.org o 30 segundos, para que siempre suene algo; los fallos del aparato quedan anotados en el servidor con su motivo real
Correcciones: «Estoy cansado, ponme algo tranquilo» no sonaba: las canciones elegidas llegaban sin referencia y el resolvedor respondía «falta la referencia»; las direcciones de audio caducadas daban error 403; y el cuadro de texto hacía zoom en el iPhone al pulsarlo y se desbordaba
```

```novedades-ca
Funcions: Si l'iPhone bloqueja l'arrencada de l'àudio ara s'avisa («pulsa ▶ perquè comenci a sonar») en lloc de quedar-se en silenci, i si la cançó no arrenca es diu en vermell a sota del camp — el missatge de l'ànim només surt quan la música està sonant
Millores: Si YouTube rebutja l'àudio, SoundDS torna a resoldre al moment i si insisteix passa a SoundCloud, archive.org o 30 segons, perquè sempre soni alguna cosa; els errors de l'aparell queden anotats al servidor amb el seu motiu real
Correccions: «Estic cansat, posa'm algo tranquil» no sonava: les cançons escollides arribaven sense referència i el resolvedor responia «falta la referència»; les direccions d'àudio caducades donaven error 403; i el quadre de text feia zoom a l'iPhone en prémer-lo i desbordava
```

# SoundDS — registro de cambios
## 4.0.7 - «Ahí va.» — el mensaje cálido y la música arrancando

| Qué cambia | Qué hace |
|---|---|
| **El mensaje es cálido y corto** | «He escogido esto con mucho mimo, según tus gustos y para algo tranquilo como pediste. Ahí va. 🎶» — nada de números técnicos ni nombres de proveedores |
| **Y suena** | «estoy cansado» ya se entiende (calma) y la cola empieza sola: no hay que buscar nada |
| **El campo no desborda** | en el iPhone el cuadro de texto ya no se sale al pulsarlo |

```novedades-es
Funciones: Al escribir cómo estás, la app responde con la selección ya sonando y el mensaje cálido de siempre
Mejoras: El mensaje del ánimo ahora es el que pediste: «He escogido esto con mucho mimo, según tus gustos y para algo tranquilo como pediste. Ahí va» — sin números técnicos ni nombres de proveedores, y la música empieza sola
Correcciones: «Estoy cansado» no se entendía (no ponía música): ahora es calma y arranca; el cuadro de texto de Experience desbordaba en el iPhone al pulsarlo
```

```novedades-ca
Funcions: En escriure com estàs, l'app respon amb la selecció ja sonant i el missatge càlid de sempre
Millores: El missatge de l'ànim ara és el que vas demanar: «Ho he escollit amb molt de mimo, segons els teus gustos i per a algo tranquil com demanaves. Aquí va» — sense números tècnics ni noms de proveïdors, i la música comença sola
Correccions: «Estic cansat» no s'entenia (no posava música): ara és calma i arrenca; el quadre de text d'Experience desbordava a l'iPhone en prémer-lo
```

# SoundDS — registro de cambios
## 4.0.6 - «Ponme música de The Beatles» llega de verdad a las 15-20

| Qué cambia | Qué hace |
|---|---|
| **Cola completa del artista** | Las canciones resueltas de fuera llegaban sin id y el dedup las descartaba: quedaba 2-3 en vez de 15-20. Ahora cada una lleva su id de YouTube y suenan todas (Help!, Paperback Writer, In My Life… enteras) |

```novedades-es
Funciones: Las selecciones de un pedido («ponme música de The Beatles», «quiero música de navidad») llegan a 15-20 canciones entre lo que ya has escuchado y lo que aún no, y si no llega la cifra te lo dice claro
Mejoras: Las canciones de fuera van con su id de YouTube estable: suenan enteras y no se repiten
Correcciones: «Ponme música de The Beatles» daba solo 2-3 canciones en vez de 15-20 (las de fuera llegaban sin id y se descartaban solas): ahora llegan todas y suenan enteras
```

```novedades-ca
Funcions: Les seleccions d'una petició («posa'm música de Sopa de Cabra», «vull música de nadal») arriben a 15-20 cançons entre el que ja has escoltat i el que encara no, i si no arriba la xifra t'ho diu clar
Millores: Les cançons de fora van amb el seu id de YouTube estable: sonen sencers i no es repeteixen
Correccions: «Posa'm música de The Beatles» donava només 2-3 cançons en lloc de 15-20 (les de fora arribaven sense id i es descartaven soles): ara arriben totes i sonen sencers
```

# SoundDS — registro de cambios
## 4.0.5 - Salta las intros de los vídeos (con seguro) + el pedido llega a 15-20

| Qué cambia | Qué hace |
|---|---|
| **Saltar intros de vídeos** | Los vídeos de YouTube arrancan muchas veces con escena antes de la música: SoundDS mide dónde empieza de verdad y la próxima vez arranca ahí. OFF por defecto (en Configuración: automático/sí/no); solo vídeos; salto solo entre 2 y 25 s; nunca se toca el fichero |
| **Pedidos de 15-20** | «Ponme música de The Beatles» ya no se queda con lo que tengas: llega a 15-20 canciones entre lo escuchado y lo nuevo, y si no llega, lo dice: «solo he encontrado X, te he añadido Y del mismo estilo» |
| **Sin repetidas** | La misma canción que llega de tu biblioteca y de fuera ya no sale doble |

Probado con batería propia (tests/test_intro.js, 15 comprobaciones): intro detectada y guardada, canción que empieza en seco NO se toca, balada suave NO se toca, salto fuera de rango rechazado por el servidor, preferencia apagada no mide nada, y el endpoint guarda y lee bien.

```novedades-es
Funciones: «Saltar las intros de los vídeos»: SoundDS mide dónde empieza la música de verdad y la próxima vez arranca ahí (apagado por defecto; en Configuración puedes ponerlo automático, sí o no); los pedidos («ponme música de The Beatles») llegan a 15-20 canciones entre lo escuchado y lo nuevo, y si no llega la cifra, te dice la verdad: «solo he encontrado X, te he añadido Y del mismo estilo»
Mejoras: La misma canción ya no sale doble si llega de tu biblioteca y de fuera; cada canción del pedido dice si ya la habías escuchado o es nueva
Correcciones: «Quiero música de navidad» daba lista vacía: los temas también se buscan fuera ahora
```

```novedades-ca
Funcions: «Salta les intros dels vídeos»: SoundDS mesura on comença la música de debò i la pròxima vegada arrenca allà (apagat per defecte; a Configuració el pots posar automàtic, sí o no); les peticions («posa'm música de Sopa de Cabra») arriben a 15-20 cançons entre el que has escoltat i el que encara no, i si no arriba la xifra, et diu la veritat: «només n'he trobat X, t'he afegit Y del mateix estil»
Millores: La mateixa cançó ja no surt doble si arriba de la teva biblioteca i de fora; cada cançó de la petició diu si ja l'havies escoltada o és nova
Correccions: «Vull música de nadal» donava llista buida: els temes també es busquen fora ara
```

# SoundDS — registro de cambios
## 4.0.4 - Los TEMAS también van de fuera («música de navidad» ya suena)

| Qué cambia | Qué hace |
|---|---|
| **Temas con búsqueda fuera** | «quiero música de navidad» buscaba solo en tu biblioteca (0 canciones): ahora busca fuera villancicos y navideñas y las resuelve enteras |

```novedades-es
Funciones: Las selecciones de un pedido llegan a 15-20 canciones SIEMPRE que se pueda, entre lo que has escuchado y lo que aún no, con la verdad por delante: «solo he encontrado X, te he añadido Y del mismo estilo»
Mejoras: Si la MISMA canción llega de tu biblioteca y de fuera, ya no sale doble; el mensaje dice canción por canción si ya la habías escuchado o es nueva
Correcciones: «Quiero música de navidad» daba lista vacía (la búsqueda fuera solo funcionaba con artistas): ahora los temas también se buscan fuera y suenan enteros
```

```novedades-ca
Funcions: Les seleccions d'una petició arriben a 15-20 cançons SEMPRE que es pugui, entre el que has escoltat i el que encara no, amb la veritat per davant: «només n'he trobat X, t'he afegit Y del mateix estil»
Millores: Si la MATEIXA cançó arriba de la teva biblioteca i de fora, ja no surt doble; el missatge diu cançó per cançó si ja l'havies escoltada o és nova
Correccions: «Vull música de nadal» donava llista buida (la cerca fora només funcionava amb artistes): ara els temes també es busquen fora i sonen sencers
```

# SoundDS — registro de cambios
## 4.0.3 - El ánimo se NOTA: mezcla tus favoritas con lo que pide tu estado

| Qué cambia | Qué hace |
|---|---|
| **Mezcla en serpentina** | tu favorita, una que encaja con tu ánimo, tu siguiente favorita, otra del ánimo… La cola siempre lleva lo tuyo PERO «nerviosa» y «fiesta» ya no suenan igual |
| **Probado con el caso real** | la prueba nueva reproduce producción exacta (biblioteca con canciones sin género y escuchas reales) y clava el orden |

```novedades-es
Funciones: Pide lo que quieras por su nombre: «ponme música de The Beatles», «quiero música de navidad», «quiero escuchar a Metallica» — busca en tu biblioteca y, si no lo tienes, lo trae de fuera sonando entero
Funciones: La selección llega a 15-20 canciones SIEMPRE que se pueda, mezclando lo que ya escuchaste con lo que aún no, y te dice la verdad: «solo he encontrado X, te he añadido Y del mismo estilo»
Mejoras: Los tres estados (animar, calmar, bailar) daban casi la misma cola: ahora se mezclan tus favoritas con canciones que encajan con tu estado, una y una, para que el ánimo se note de verdad; si pides un género expreso («música latina para una fiesta»), ese género manda, y «sin rock» se respeta siempre
Correcciones: «Estoy nervioso» y «vamos de fiesta» devolvían la misma lista que «estoy apagado»; tus favoritas podían salir DOBLE en la cola
```

```novedades-ca
Funcions: Demana el que vulguis pel seu nom: «posa'm música de Sopa de Cabra», «vull música de nadal», «vull escoltar a Metallica» — cerca a la teva biblioteca i, si no la tens, la porta de fora sonant sencera
Funcions: La selecció arriba a 15-20 cançons SEMPRE que es pugui, barrejant el que ja has escoltat amb el que encara no, i et diu la veritat: «només n'he trobat X, t'he afegit Y del mateix estil»
Millores: Els tres estats (animar, calmar, ballar) donaven gairebé la mateixa cua: ara es barregen les teves preferides amb cançons que encaixen amb el teu estat, una i una, perquè l'ànim es noti de debò; si demanes un gènere expreso («música llatina per a una festa»), aquest gènere mana, i «sense rock» es respecta sempre
Correccions: «Estic nerviós» i «anem de festa» tornaven la mateixa llista que «estic apagat»; les teves preferides podien sorti DOBLE a la cua
```

# SoundDS — registro de cambios
## 4.0.2 - «Súbeme el ánimo» ahora SÍ usa lo que has escuchado (en producción también)

| Qué cambia | Qué hace |
|---|---|
| **Tus más escuchadas, primero** | El ánimo lee tus escuchas REALES (la tabla donde se guardan de verdad) y pone tus canciones más puestas al principio de la cola, con su «la has escuchado X veces» |
| **Se acabó el alfabético** | Antes, con el perfil vacío, todas las canciones empataban y salían por orden alfabético (solo las de la «A»). Ahora el orden sale de lo que escuchaste |

Probado con datos reales: la cola de «estoy apagado» empieza por la canción con más escuchas de la cuenta.

```novedades-es
Funciones: La cola del ánimo explica cada canción con su número de escuchas reales («la has escuchado 37 veces»)
Mejoras: Las canciones que más has puesto van SIEMPRE al principio de la cola del ánimo, aunque el motor de recomendaciones no las vea
Correcciones: «Estoy apagado, súbeme el ánimo» salía por orden alfabético (solo canciones de la «A»): el motor leía una tabla de eventos VACÍA mientras tus escuchas de verdad se guardan en otra. Ahora el ánimo lee directamente tus escuchas reales y pone primero lo que más has puesto
```

```novedades-ca
Funcions: La cua de l'ànim explica cada cançó amb el seu número d'escoltes reals («l'has escoltada 37 vegades»)
Millores: Les cançons que més has posat van SEMPRE al principi de la cua de l'ànim, encara que el motor de recomanacions no les vegi
Correccions: «Estic apagat, anima'm» sortia per ordre alfabètic (només cançons de la «A»): el motor llegia una taula d'esdeveniments BUIDA mentre les teves escoltes de veritat es guarden en una altra. Ara l'ànim llegeix directament les teves escoltes reals i posa primer el que més has posat
```

# SoundDS — registro de cambios
## 4.0.1 - El ánimo ordena por lo que TÚ has escuchado (datos reales, sin adivinar)

| Qué cambia | Qué hace |
|---|---|
| **Tus favoritos primero** | «Estoy apagado, súbeme el ánimo» pone DELANTE las canciones que más has escuchado de verdad (con su «la has escuchado X veces»), antes que música que nunca has puesto |
| **Funciona sin género** | la mayoría de tus canciones de YouTube no tienen género: ahora el orden se apoya en las escuchas reales (canción primero, artista después) y no depende de si el género está o no |
| **Te conozco un poco** | antes de la selección dice cuánto has escuchado (minutos reales) y qué artistas son los tuyos |

Arreglo probado con datos reales: «Viva La Vida» (46 escuchas) sale primera, y todas las canciones de la cola llevan su razón con números de verdad.

```novedades-es
Funciones: «Te conozco un poco»: antes de la selección, la app te dice cuánto has escuchado (minutos reales) y qué artistas son los tuyos
Mejoras: El botón «Estoy apagado, súbeme el ánimo» y el de «Estoy nervioso, cita importante» están también en el panel de Experience, junto al campo de siempre
Correcciones: «Estoy apagado, súbeme el ánimo» ordenaba por orden alfabético y ponía primero canciones que nunca habías escuchado (la causa: la mayoría de las canciones no tienen género y el buscador se quedaba sin datos). Ahora usa las escuchas REALES de cada canción y de su artista, con tope para que el artista no tape a tu canción favorita
```

```novedades-ca
Funcions: «Et conec una mica»: abans de la selecció, l'app et diu quant has escoltat (minuts reals) i quins artistes són els teus
Millores: El botó «Estic apagat, anima'm» i el de «Estic nerviós, tinc una cita important» són també al panell d'Experience, al costat del camp de sempre
Correccions: «Estic apagat, anima'm» ordenava per ordre alfabètic i posava primer cançons que mai havies escoltat (la causa: la majoria de les cançons no tenen gènere i el cercador es quedava sense dades). Ara usa les escoltes REALS de cada cançó i del seu artista, amb tope perquè l'artista no tapi la teva cançó preferida
```

# SoundDS — registro de cambios
## 4.0.0 - La app que te entiende: le dices cómo estás y te arma la cola

| Qué cambia | Qué hace |
|---|---|
| **«Estoy apagado, súbeme el ánimo»** | Lo escribes (o tocas el botón) y SoundDS arma la cola con TU música: empieza por lo suave y va subiendo poco a poco, para que el ánimo suba con ella y no de golpe |
| **«Estoy nervioso, cita importante»** | Selección zen, sin subidones, ordenada de la más tranquila a la más animada pero sin eso: tranquila de principio a fin |
| **Te dice POR QUÉ, con números de verdad** | «Lo he escogido con mimo: 5 canciones… · «Tema arriba 1» — la has escuchado 6 veces». Las razones salen de tu historial real (veces escuchada, género medido). Nada inventado |
| **También de fuera** | Si queda hueco, entran canciones que NO tienes, parecidas a lo que te gusta (comunidad, el top de hoy de Deezer, tus artistas), y se dice de dónde viene cada una |
| **Pocos datos, se dice y se ayuda** | «Aún no has escuchado mucha música en SoundDS, pero creo que puedo ayudarte con esto; ya me dirás qué te parece.» — y se propone igualmente lo que hay |
| **Catalán y español** | Todo el motor entiende las dos lenguas («estic apagat, anima'm», «estic nerviosa, tinc una cita important») y todos los mensajes están en las dos |

Lo importante, y es lo que hace que no sea un adorno: entender «estoy apagado» lo hace un diccionario local EN LAS DOS LENGUAS, en un milisegundo y sin depender de ninguna IA. La IA (el FreeLLMAPI de casa modelo auto) solo entra si la frase no está en el diccionario, y nunca puede elegir canciones: solo afinar la intención. Las canciones vienen siempre de tu biblioteca MEDIDA, y las razones siempre de números reales.

Y una regla que no se rompe: el orden por energía no se inventa — usa el género que ya tiene la canción en tu biblioteca (pop/rock arriba, clásica/ambient/jazz abajo), y nunca se empieza con un cañón.

Probado con historial real insertado en una base de prueba: «estoy apagado, súbeme el ánimo» → 5 canciones ordenadas de la más suave a la más alegre, con «la has escuchado 6 veces» como razón; una cuenta sin datos → «memoria: false», cero razones inventadas y el mensaje de pocos datos puesto.

```novedades-es
Funciones: «Estoy apagado, súbeme el ánimo» y «Estoy nervioso, cita importante»: dos botones con la frase ya escrita (o la escribes tú) y SoundDS arma la cola con tu música, ordenada sin sobresaltos
Mejoras: La respuesta explica por qué con NÚMEROS de verdad (veces que has escuchado esa canción, género medido), también trae canciones de fuera parecidas a lo que te gusta cuando queda hueco, y si aún no has escuchado mucha música te lo dice con esta frase: «Aún no has escuchado mucha música en SoundDS, pero creo que puedo ayudarte con esto; ya me dirás qué te parece» — y te propone igualmente lo que hay
Correcciones: «Sorpréndeme» decía «no hay datos suficientes» y paraba; ahora usa esa misma frase de ánimo y sigue ayudando con lo que hay
```

```novedades-ca
Funcions: «Estic apagat, anima'm» i «Estic nerviós, tinc una cita important»: dos botons amb la frase ja escrita (o l'escrius tu) i SoundDS arma la cua amb la teva música, ordenada sense sobresalts
Millores: La resposta explica per què amb NOMBRES de debò (vegades que has escoltat aquella cançó, gènere mesurat), també porta cançons de fora paregudes al que t'agrada quan queda lloc, i si encara no has escoltat gaire música t'ho diu amb aquesta frase: «Encara no has escoltat gaire música a SoundDS, però crec que puc ajudar-te amb això; ja em diràs què et sembla» — i et proposa igualment el que hi ha
Correccions: «Sorprèn-me» deia «no hi ha dades suficients» i parava; ara usa aquesta mateixa frase d'ànim i segueix ajudant amb el que hi ha
```

# SoundDS — registro de cambios
## 3.0.0 - La IA que entiende lo que pides, con orquestador para no quedarse sin cuota

| Qué cambia | Qué hace |
|---|---|
| **Orquestador de IA** | Varios proveedores, uno detrás de otro: si uno se queda sin cuota o se cae, salta al siguiente. Si fallan todos, la música se elige como siempre y no se nota. El proveedor principal es el FreeLLMAPI que ya corre en el contenedor (127.0.0.1:31415), que es el único sitio con claves |
| **Buscar hablando** | Escribes «algo tranquilo para estudiar, de después de 2015» y SoundDS arma la cola. El campo y el botón ya estaban: les faltaba una IA que respondiera |
| **Panel: `/api/admin/ia`** | Ves de un vistazo qué proveedores hay, cuáles responden, aciertos, fallos y cuánto descansa cada uno |
| **El aviso dice con qué** | Al elegir con IA, el aviso dice qué proveedor contestó |

Lo importante, y es lo que hace que no sea un adorno: la IA **solo devuelve una intención** (energía, novedad, qué evitar) que se valida contra una lista cerrada. Las canciones salen siempre de lo que SoundDS ha MEDIDO. Si la IA se inventa algo, se descarta.

Las claves van en las variables de entorno del panel, nunca en el código ni en el paquete. A la IA solo se le manda la frase y la actividad: ni el nombre de la cuenta ni nada personal.

Groq, NVIDIA y FreeInference vienen con URL y modelo por omisión (solo hace falta la clave). FreeLLMAPI, RunComputer y Vireonix se añaden poniendo su URL.

```novedades-es
Funciones: Buscar hablando: escribe lo que te apetece y SoundDS arma la cola con eso (usa varios proveedores de IA, uno detrás de otro, para no quedarse sin cuota)
Mejoras: Las claves de los proveedores de IA se guardan desde el panel de administración de la app (como las del correo), entran en marcha sin reiniciar el contenedor y hay un botón para probar todos de verdad; SoundDS consume el FreeLLMAPI que ya tenemos en el contenedor (127.0.0.1:31415, modelo auto), que es el único que guarda claves de proveedores; el aviso de la app dice con qué proveedor se eligió
Correcciones: La IA daba por válida cualquier respuesta (hasta un objeto vacío); «IA central no disponible» salía nada más entrar en Experience aunque no se hubiera preguntado nada; una canción aparecía en el reproductor del iPhone al abrir la app como si estuviera sonando
```

```novedades-ca
Funcions: Cercar parlant: escriu el que t'apeteix i SoundDS arma la cua amb això (usa diversos proveïdors d'IA, un darrere l'altre, per no quedar-se sense quota)
Millores: Les claus dels proveïdors d'IA es guarden des del panell d'administració de l'app (com les del correo), entren en marxa sense reiniciar el contenidor i hi ha un botó per provar-los tots de debò; l'avís de l'app diu amb quin proveïdor es va triar
Correccions: La IA donava per vàlida qualsevol resposta (fins i tot un objecte buit); «IA central no disponible» sortia només entrar a Experience sense haver demanat res; una cançó apareixia al reproductor de l'iPhone en obrir l'app com si estigués sonant
```
## 2.2.31 - El sello Hi-Res, que solo se pone cuando la canción lo es de verdad

| Qué cambia | Qué hace |
|---|---|
| **Sello «Hi-Res»** | Las canciones de casa que son de MÁS calidad que un CD (más de 16 bits o más de 44 100 Hz) llevan su sello al lado del título, con la calidad real al lado: «24 bits · 96 kHz». |

**Y lo importante:** el sello solo sale cuando el fichero LO DICE. Se lee la cabecera del fichero (WAV, AIFF, FLAC), sin ffmpeg ni descargas: si el formato no guarda bits —mp3, m4a, opus, webm…— **no se pone nada**. Un mp3 de 320 kbps suena muy bien pero no es Hi-Res, y las canciones que vienen de internet tampoco lo son.

Hoy en la biblioteca no hay ninguna canción de 24 bits (todas son mp3 o se resuelven por internet), así que el sello no se verá todavía: aparecerá solo, y sin mentir, el día que entre un fichero sin pérdida de más de CD.

Probado con un WAV real de 24 bits/96 kHz: el sello salió con «24 bits · 96 kHz»; el mp3, el WAV de 16 bits/22 kHz y las de internet no lo llevaron.

```novedades-es
Funciones: Sello «Hi-Res» en las canciones de más calidad que un CD (más de 16 bits o más de 44 100 Hz), con la calidad real al lado: «24 bits · 96 kHz»
Mejoras: La calidad de las canciones de casa (bits y frecuencia) se lee de la cabecera del fichero y queda guardada, sin inventar ningún dato
Correcciones: —
```

```novedades-ca
Noves funcions: Segell «Hi-Res» a les cançons de més qualitat que un CD (més de 16 bits o més de 44 100 Hz), amb la qualitat real al costat: «24 bits · 96 kHz»
Millores: La qualitat de les cançons de casa (bits i freqüència) es llegeix de la capçalera del fitxer i queda guardada, sense inventar cap dada
Correccions: —
```
## 2.2.30 - Que todas suenen igual de fuerte y votar para saltar en la radio

Dos de la cola de TamPlay y Prisma, las dos probadas con canciones de verdad:

| Mejora | Qué hace |
|---|---|
| **Volumen equilibrado** | SoundDS mide cada canción mientras suena y la ajusta para que ninguna salga más fuerte que otra. El ajuste queda guardado en el móvil por canción: la próxima vez sale aplicado al instante. Se apaga en Configuración («Que todas suenen igual de fuerte»). |
| **Votar para saltar** | En la radio de la casa, quien está oyendo vota por saltar la que suena. Con los votos de la MAYORÍA de los oyentes la canción salta para todos: nadie manda solo sobre la de todos. El recuento se ve bajo los botones y se refresca solo cada 15 segundos. |
| **Modo mix** | La siguiente canción se elige por TEMPO: la de entre las cinco que vienen con un pulso más cercano (y a 10 BPM o menos) al que suena. Si va a otro tempo, entra acelerada o frenada como mucho un 8 % para sonar al mismo pulso, **sin cambiar de tono**. Se apaga en Configuración. |

Probado: la canción de Coldplay midió 1,12 de ajuste y quedó en la caché; el voto de una persona no salta nada con dos oyentes, y con los dos sí (índice 0 → 1 → 2); el tempo se mide solo al darle al play (Tema 2 midió 136 BPM sin abrir nada) y al acabar Tema 1 (137,7) sonó Tema 3 (139,1) por el puente a velocidad 0,99 con el tono intacto.

```novedades-es
Funciones: Volumen equilibrado: SoundDS mide cada canción y la ajusta para que todas suenen igual de fuerte (se apaga en Configuración); Modo mix: la siguiente canción se elige por tempo parecido y entra a la misma velocidad, sin cambiar de tono (se apaga en Configuración); Votar para saltar en la radio de la casa: con la mayoría de los oyentes la canción salta para todos
Mejoras: La radio de la casa se refresca sola cada 15 segundos mientras la estés oyendo (recuento de votos, latido de oyente y saltos de todos a la vez); el tempo de cada canción se mide solo al darle al play (antes solo al abrir la vista de escucha, así que casi ninguna canción lo tenía)
Correcciones: El GET de la radio de la casa devolvía un error 500 al contar los votos (la cola guarda IDs, no fichas); las canciones de una lista no traían el tempo medido, y el modo mix se quedaba ciego al reproducirlas
```

```novedades-ca
Noves funcions: Volumen equilibrat: SoundDS mesura cada cançó i l’ajusta per a que totes sonin igual de fort (s’apaga en Configuració); Mode mix: la següent cançó es tria per tempo pròxim i entra a la mateixa velocitat, sense canviar de to (s’apaga en Configuració); Votar per saltar en la ràdio de la casa: amb la majoria dels oients la cançó salta per a tots
Millores: La ràdio de la casa es refresca sola cada 15 segons mentre l’estiguis escoltant (recompte de vots, pols d’oient i salts de tots alhora); el tempo de cada cançó es mesura tot sol en donar-li al play (abans només en obrir la vista d’escolta, així que gairebé cap cançó no tenia)
Correccions: El GET de la ràdio de la casa tornava un error 500 en comptar els vots (la cua guarda IDs, no fitxes); les cançons d’una llista no portaven el tempo mesurat, i el mode mix es quedava cec en reproduir-les
```

## 2.2.29 - El aspecto de siempre, los versos que se comparten y el audio que se paraba

Tres cosas de Albert y las tres arregladas:

| Lo que decías | Qué pasaba | Cómo está |
|---|---|---|
| «Falta algo importante: la vista por defecto, la de la app de siempre» | había 12 temas pero ninguna forma de volver al aspecto de antes de las skins | **Original** es el PRIMERO del selector: sin textura, sin cielo, los colores de siempre |
| «Otro error» (en La teva música, «The operation is not supported») | el reproductor hacía `load()` sin haber puesto ningún `src`, que en el iPhone deja la canción parada | solo se vacía la pista cuando hay algo que vaciar |
| «Error: "nombre is not defined"» (aviso rojo al entrar) | una línea fantasma llamaba a `pintarNombreLista`, que no existe | fuera: la notificación ya no falla |

Y de la tanda de TamPlay y Prisma:

- **Compartir versos**: toca hasta 5 líneas de la letra y se hace una imagen con la portada detrás, lista para WhatsApp. Si el móvil puede compartirla directamente, la comparte; si no, se descarga como una foto más.

De propina, el generador de las texturas vive en `utilidades/rehacer-texturas.py`.

```novedades-es
Funciones: Tema Original (el aspecto de la app de siempre, primero del selector); Compartir versos: hasta 5 líneas de la letra convertidas en imagen con la portada, para WhatsApp
Mejoras: El reproductor ya no se queda parado en el iPhone con «The operation is not supported» (se evita el load() sin src)
Correcciones: Una línea fantasma (pintarNombreLista) rompía la notificación y salía el aviso rojo «nombre is not defined»; falta el tema Original para volver al aspecto de siempre
```

```novedades-ca
Funcions: Tema Original (l'aspecte de l'app de sempre, primer del selector); Compartir versos: fins a 5 línies de la lletra convertides en imatge amb la portada, per a WhatsApp
Millores: El reproductor ja no es queda parat a l'iPhone amb «The operation is not supported» (s'evita el load() sense src)
Correccions: Una línia fantasma (pintarNombreLista) trencava la notificació i sortia l'avís vermell «nombre is not defined»; falta el tema Original per tornar a l'aspecte de sempre
```

## 2.2.28 - El camino de baldosas de partitura, Gaudí de verdad y el reproductor que callaba

Tres cosas de Albert y las tres arregladas:

| Lo que decías | Qué pasaba | Cómo está |
|---|---|---|
| «No me deja reproducir» (en local) | la app arrancaba a medias: la vista Biblioteca se quedaba vacía y el reproductor mudo | la sesión entra entera y **suena** (Tema 1 al instante, Coldplay por el resolvedor de casa) |
| «En el Clàssic quiero una partitura de verdad que haga forma de camino, no líneas que ni se parecen» | cinco líneas rectas con tres manchitas encima | un **camino de pentagramas** que serpentea hasta el horizonte y lo recorren **46 notas de verdad**: cabeza elíptica inclinada, plica, corcheas con banderín, semicorcheas con doble plica y una clave al principio |
| «El trencadís tiene que ser Gaudí, que diga 'esto es la Pedrera'» | un mosaico de rombitos que parecía papel pintado | mosaico con **junta oscura, teselas de tamaños variados, bandas onduladas anchas (la piedra de la Pedrera) y rosetas de escamas** como las del banco del Parque Güell, en la paleta de Gaudí |

Y de la tanda de TamPlay y Prisma que acordamos:

- **«No es esta letra»**: un toque al lado de la letra y esa letra no se vuelve a buscar en esa canción (se puede poner a mano).
- **Chips de género en Buscar**: tus géneros arriba del todo, a un toque.
- **Tema Camaleón**: la app se tiñe con el color de la portada de lo que suena (fondo incluido, siempre legible).

De propina, el generador de las dos texturas vive en
`utilidades/rehacer-texturas.py`, para poder retocarlo sin pelearse con las
comillas dentro de un script de shell.

```novedades-es
Funciones: «No es esta letra» (un toque y no vuelve a buscarse en esa canción); chips de género en Buscar; tema Camaleón que tiñe toda la interfaz con el color de la portada; textura del Clàssic: camino de pentagramas con notas de verdad; textura del Modernista: mosaico trencadís de Gaudí (Park Güell / Pedrera) con rosetas de escamas
Mejoras: el reproductor ya no se queda mudo al entrar con un tema distinto de Noche; los errores del arranque se ven en pantalla en lugar de tragarse en silencio; las portadas de internet ya se pueden leer para el color gracias al proxy con CORS
Correcciones: entraba a medias (biblioteca vacía, sin reproducir) cuando el tema guardado no era Noche — «nombre is not defined» rompía el Inicio 1.x; el aviso de los temas decía «Veus el tema undefined»; la biblioteca local se llenó de 262 canciones de prueba sin audio que al tocarlas no sonaban ni avisaban
```

```novedades-ca
Funcions: «No és la lletra» (un toc i no es torna a buscar en aquella cançó); xips de gènere a Cercar; tema Camaleó que teny tota la interfície amb el color de la portada; textura del Clàssic: camí de pentagrames amb notes de debò; textura del Modernista: mosaic trencadís de Gaudí (Park Güell / Pedrera) amb rosetes d'escates
Millores: el reproductor ja no muda en entrar amb un tema diferent de Nit; els errors de l'arrencada es veuen a la pantalla en comptes de Tragar-se en silenci; les portades d'internet ja es poden llegir per al color gràcies al proxy amb CORS
Correccions: s'entrava a mitges (biblioteca buida, sense reproduir) quan el tema desat no era Nit — «nombre is not defined» trencava l'Inici 1.x; l'avís dels temes deia «Veus el tema undefined»; la biblioteca local s'omplí de 262 cançons de prova sense àudio que en tocar-les no sonaven ni avisaven
```

## 2.2.27 - La luna parece la luna, el vinilo parece un vinilo y la textura ya no se esconde

Tres cosas que viste y las tres arregladas:

| Lo que decías | Qué pasaba | Cómo está |
|---|---|---|
| «Los cráteres parecen varicela» | cráteres grandes y oscuros con un punto blanco encima | los **maria** (manchas grandes y suaves) mandan, y los cráteres son diminutos anillos de luz con sombra tenue: **7 tonos de gris en el disco** |
| «El disco parece un circulo girando» | 10 surcos gordos y una etiqueta plana | 44 surcos finos, pistas marcadas, etiqueta con anillo y **reflejos de luz** cruzando el disco |
| «No tiene nada, ¿dónde está el cine?» | la textura iba en la capa de detrás y la tapaba el contenido | la textura va en **capa 0** y se ve en todas las pantallas |

Y dos cosas que se cayeron por el camino y también están:

- El **cine** recuperó su sala: pantalla, las dos cajas con sus conos, el haz del proyector y el polvo dentro del haz.
- Los **nombres de los temas se traducen**: en castellano **Navidad**, en català **Nadal**; «Llatí» es «Latino», «Clàssic» es «Clásico», «Cinema» es «Cine».
- El **saludo** ya no se queda con el nombre de la app cuando una cuenta todavía no tiene música.

De propina, el generador de la sala de cine vive en
`utilidades/rehacer-sala-cine.py`, para poder retocarlo sin pelearse con las
comillas dentro de un script de shell.

```novedades-es
Funciones: Los nombres de los temas se traducen (Navidad, Latino, Clásico, Cine…); la sala de cine del tema Cine se regenera con un script (utilidades/rehacer-sala-cine.py) para poder retocarla
Mejoras: La luna tiene los maria grandes y cráteres diminutos; el vinilo tiene 44 surcos finos, etiqueta con anillo y reflejos de luz; la textura de los temas va en una capa visible en todas las pantallas
Correcciones: La textura no se veía porque iba detrás del contenido; el SVG del cine se perdió en un intercambio y se ha regenerado; el saludo se quedaba con el nombre de la app si la cuenta no tenía música; el nombre del tema navideño salía en catalán en la app en castellano
```

```novedades-ca
Funcions: Els noms dels temes es tradueixen (Nadal, Llatí, Clàssic, Cinema…); la sala de cinema del tema Cinema es regenera amb un script (utilidades/rehacer-sala-cine.py) per poder retocar-la
Millores: La lluna té els maria grans i cràters diminuts; el vinilo té 44 solcs fins, etiqueta amb anell i reflexos de llum; la textura dels temes va en una capa visible a totes les pantalles
Correccions: La textura no es veia perquè anava darrere del contingut; el SVG del cinema es va perdre en un intercanvi i s’ha regenerat; el salut es quedava amb el nom de l’app si el compte no tenia música; el nom del tema nadalenc sortia en català a l’app en castellà
```

## 2.2.26 - Los temas tienen TEXTURA: tocadiscos, butacas, partitura, reggaetón y un cielo de estrellas

Dijiste que no se veían bastante distintos. Ahora cada uno tiene su marca:

| Tema | Su marca |
|---|---|
| **Noche** | un **cielo de estrellas** que brillan y se apagan, y la **luna con relieve de verdad**: maria (los mares oscuros) y cráteres con su sombra y su pared iluminada, como vista por un telescopio |
| **Vinilo** | estás **dentro de un tocadiscos**: el disco gira despacio al fondo, con sus surcos, su etiqueta y su agujero |
| **Cinema** | el **patio de butacas** visto desde la puerta, como lo ve el acomodador: filas de respaldos rojos que crecen hacia ti, el pasillo en medio y sus lucecitas |
| **Clàssic** | una **partitura antigua**, como escrita a mano por Mozart: pentagramas, claves y notas con plica en tinta sepia |
| **Llatí** | **reguetonero**: diamantes de cadenilla de oro, conos de altavoz y el degradado de atardecer de Miami |
| **Modernista** | **trencadís de Gaudí** dentro de las tarjetas: piezas irregulares de los colores del modernismo, como el banco de Park Güell |
| **Neón** | la rejilla de perspectiva de los sintes de los 80 |
| **Rock** | rayas diagonales de póster punk |
| **Nadal** | la nieve de siempre + un velo de luz cálida |

Y el **centro de cada pantalla** coge el color del tema (antes llevaba tres
manchas fijas rosa/violeta/cian en todas).

Todo respeta «reducir movimiento» del sistema, son patrones CSS y SVG
minúsculos que no hay que descargar, y las estrellas solo brillan con el tema
Noche.

```novedades-es
Funciones: Cada tema tiene su textura: Noche con cielo de estrellas y luna con maria y crateres, Vinilo dentro de un tocadiscos con el disco girando, Cinema con el patio de butacas del acomodador, Clàssic con una partitura antigua, Llati reguetonero con oro y altavoces, Modernista con trencadís de Gaudí en las tarjetas, Neón con rejilla de los 80 y Rock con rayas de póster
Mejoras: El centro de cada pantalla respira del color del tema en lugar de llevar siempre las mismas manchas fijas; el lienzo del cielo coge sus píxeles y la densidad de la pantalla; con «reducir movimiento» ni el disco ni las estrellas se mueven
Correcciones: El saludo se quedaba con el nombre de la app y el nombre vacío cuando la cuenta no tenía nada que enseñar todavía; el lienzo del cielo se estiraba (los copos salían alargados) y las estrellas no se veían porque iban en una capa detrás del fondo
```

```novedades-ca
Funcions: Cada tema té la seva textura: Nit amb cel d’estrelles i lluna amb maria i cràters, Vinilo dins d’un tocadiscos amb el disc girant, Cinema amb el pati de butaques de l’acomodador, Clàssic amb una partitura antiga, Llatí reguetonero amb or i altaveus, Modernista amb trencadís de Gaudí a les targetes, Neó amb reixeta dels 80 i Rock amb ratlles de pòster
Millores: El centre de cada pantalla respira del color del tema en lloc de portar sempre les mateixes taques fixes; el llenç del cel agafa els seus píxels i la densitat de la pantalla; amb «reduir moviment» ni el disc ni les estrelles es mouen
Correccions: El salut es quedava amb el nom de l’app i el nom buit quan el compte no tenia res a ensenyar encara; el llenç del cel s’estirava (els flocs sortien allargats) i les estrelles no es veien perquè anaven en una capa darrere del fons
```

## 2.2.25 - El reproductor y las etiquetas también se visten del tema

Con el tema claro quedaban dos cosas en oscuro:

| | |
|---|---|
| El **minirreproductor** | Tenía un fondo oscuro escrito a pincho que pisaba al del tema, y los botones no se veían. Ahora toma el color del panel, los mandos el del texto y el de jugar la tinta del acento (va sobre el degradado) |
| El **«Bona tarda / Bona nit»** | Iba en lima, que sobre fondo claro no se lee. Ahora va en el gris del texto |

Y lo que está sobre una **foto** (la portada de «La teva música», los bloques
con imagen) se queda en blanco, porque va sobre un velo oscuro y no sobre el
fondo.

Verificado en el navegador: fondo claro, «BONA NIT» en gris, el título blanco
sobre la carátula y el play lila con la flecha blanca.

```novedades-es
Funciones: Ninguna función nueva
Mejoras: El minirreproductor toma el color del tema (fondo del panel, mandos del texto, play con la tinta del acento) y las etiquetas en mayúsculas pasan al color del texto en los temas claros
Correcciones: Con el tema claro, el reproductor se quedaba oscuro y los botones no se veían; el «Buenas tardes» salía en lima sobre fondo claro; los títulos sobre las fotos se ponían oscuros sobre la imagen
```

```novedades-ca
Funcions: Cap funció nova
Millores: El minirreproductor pren el color del tema (fons del panell, controls del text, play amb la tinta de l’accent) i les etiquetes en majúscules passen al color del text en els temes clars
Correccions: Amb el tema clar, el reproductor es quedava fosc i els botons no es veien; el «Bona tarda» sortia en llima sobre fons clar; els títols sobre les fotos es posaven foscos sobre la imatge
```

## 2.2.24 - Los temasllegan al centro, y la nieve son copos de verdad

Dos cosas que viste y tenías razón:

| Lo que pasaba | Qué pasa ahora |
|---|---|
| Los temas solo cambiaban **arriba y abajo**; el centro se quedaba oscuro | Se ha conectado la **segunda familia de colores** (`--x-*`, la que usan Inicio, Buscar, La teva música, Biblioteca y Més), así que el centro se tiñe como el resto. Los 19 sitios con texto blanco sobre el fondo quedaban invisibles en claro: ahora siguen al tema |
| Los copos de nieve eran **cosas alargadas** | El lienzo tenía el tamaño por defecto (300×150) y el CSS lo estiraba, así que cada círculo salía como una gota. Ahora coge sus píxeles de verdad (con la densidad de la pantalla) y **son copos redondos** |

Verde y oro, con nieve cayendo por toda la pantalla ❄️

```novedades-es
Funciones: Ninguna función nueva
Mejoras: Los temas cambian también las pantallas del centro (Inicio, Buscar, La teva música, Biblioteca y Més), que usaban otra familia de colores; el texto blanco sobre el fondo sigue al tema en los temas claros; los copos de nieve del tema Nadal son círculos de verdad (el lienzo coge sus píxeles y la densidad de la pantalla)
Correcciones: Con el tema Papel, la parte central de la app se quedaba oscura y el texto se leía en blanco sobre claro; la nieve salía alargada
```

```novedades-ca
Funcions: Cap funció nova
Millores: Els temes canvien també les pantalles del centre (Inici, Cercar, La teva música, Biblioteca i Més), que feien servir una altra família de colors; el text blanc sobre el fondo segueix al tema en els temes clars; els flocs de neu del tema Nadal són cercles de debò (el llenç agafa els seus píxels i la densitat de la pantalla)
Correccions: Amb el tema Paper, la part central de l’app es quedava fosca i el text es llegia en blanc sobre clar; la neu sortia allargada
```

## 2.2.23 - 11 temas, radios del mundo por país y «Sorpréndeme con una década»

Te dije que te sorprendería. Tres cosas:

### 1 · Los TEMAS (11, y uno con nieve)

En Configuración, debajo del idioma. Toca uno y lo ves **al momento**; cuando
te guste, «Guardar el tema» y se queda en todos tus aparatos.

| Tema | Qué es |
|---|---|
| Noche | el de siempre |
| Vinilo | cálido, como un disco antiguo |
| Neón | cian eléctrico sobre negro |
| Papel | **claro**, para leer a la luz del día |
| Contraste | grande y con bordes marcados, para quien ve poco |
| **Nadal** | verde abeto, oro… **y copos de nieve que caen de verdad** |
| Llatí | naranja de agosto |
| Clàssic | teatro, con los títulos en letra con gracia |
| Rock | negro y rojo, como un póster de gira |
| Cinema | butaca y proyector |
| Modernista | trencadís, como el pop rock de casa |

La nieve es de verdad: unos copos cayendo en un lienzo detrás de todo. **Solo
cae con el tema Nadal puesto** — con los demás se apaga y no gasta batería —,
respeta lo de «reducir movimiento» del sistema, y va a 20 fotogramas por
segundo.

### 2 · Las radios del mundo, por país

Con «Món» puesto aparece un selector de país, y te dice cuántas emisoras hay de
cada uno: *Estados Unidos 87 · Alemania 84 · Francia 50 · Rusia 45 · Italia 41 ·
Reino Unido 37 · Polonia 35…* Elige uno y te quedas con las suyas. Los nombres
largos de la base de datos van acortados («The United States Of America» →
«Estados Unidos»), que si no no caben en el móvil.

### 3 · «Sorpréndeme con una década»

Un botón en el Salto de década: elige una al azar y salta. Como el
«Sorpréndeme» de las canciones, pero para épocas.

```novedades-es
Funciones: 11 temas para la app (Noche, Vinilo, Neón, Papel, Contraste, Nadal, Llatí, Clàssic, Rock, Cinema y Modernista), con vista previa al momento y el tema de Nadal con copos de nieve de verdad; las radios del mundo se pueden filtrar por país; «Sorpréndeme con una década», que elige una época al azar y salta a ella
Mejoras: La nieve solo cae con el tema Nadal (con los demás se apaga), respeta «reducir movimiento» del sistema y va a 20 fotogramas por segundo para no gastar batería; los nombres largos de país se acortan para que quepen en el móvil
Correcciones: El selector de temas no se pintaba al abrir Configuración, así que la caja se veía vacía
```

```novedades-ca
Funcions: 11 temes per a l’app (Nit, Vinilo, Neó, Paper, Contraste, Nadal, Llatí, Clàssic, Rock, Cinema i Modernista), amb vista prèvia al moment i el tema Nadal amb flocs de neu de debò; les ràdios del món es poden filtrar per país; «Sorprèn-me amb una dècada», que tries una època a l’atzar i hi salta
Millores: La neu només cau amb el tema Nadal (amb els altres s’apaga), respecta «reduir moviment» del sistema i va a 20 fotogrames per segon per no gastar bateria; els noms llargs de país s’escurcen perquè capegin al mòbil
Correccions: El selector de temes no es pintava en obrir Configuració, així que la caixa es veia buida
```

## 2.2.22 - Un texto que decía «año» donde debía decir «década»

Albert (10/12/2026): «debería ser *cercant d'aquesta dècada*, no *d'aquest
any*». Tenía razón: el «Salt de dècada» había heredado el mensaje de la banda
sonora de un año, así que mientras buscaba decía que buscaba «lo de ese año».

```novedades-es
Funciones: Ninguna función nueva
Mejoras: El «Salto de década» dice que busca música de esa década, no de ese año (texto que había heredado de la banda sonora)
Correcciones: Ninguna
```

```novedades-ca
Funcions: Cap funció nova
Millores: El «Salt de dècada» diu que cerca música d’aquesta dècada, no d’aquell any (text que havia heretat de la banda sonora)
Correccions: Cap
```

## 2.2.21 - «Busca fuera» de verdad: los éxitos del año y de la década

Dos cosas que dijiste y tenías razón:

| Lo que pasaba | Qué hace ahora |
|---|---|
| La banda sonora y el salto de década **solo encontraban dentro de casa** | Buscan fuera, y en este orden: **los éxitos del año** (la lista que publica Billboard), la web de siempre (YouTube y todas las fuentes de Buscar) y lo publicado entonces según MusicBrainz |
| Un año o una década sin nada en tu biblioteca se quedaba vacío | 1967 da *To Sir with Love*, *The Letter*, *Respect*, *Happy Together*; los 70 dan *Let It Be* y *Bridge Over Troubled Water*; los 80 dan *Call Me* y *Off the Wall* |

Y tres mentiras que ya no cuenta:

- **La banda «The 1975» no es música de 1975**: si el artista lleva el año en el nombre, se descarta.
- Buscando los 70 **no cuelan vídeos de los 80**: la canción tiene que decir su año y caer dentro.
- Lo que no se puede comprobar **no se promete**: si una época no da nada, se dice.

Cada canción de fuera lleva su etiqueta: de la lista de éxitos, o encontrada
fuera sonando entera.

### Y las radios, que se quedaron vacías

Si el directorio contesta **vacío** (que a veces pasa cuando va límite de
peticiones), la app se quedaba sin emisoras teniendo mil en memoria. Ahora una
respuesta vacía no cuenta como lista buena: se queda con la última buena y lo
dice.

```novedades-es
Funciones: La banda sonora de un año y el salto de década buscan FUERA de SoundDS: primero los éxitos de ese año o década, después la web de siempre y por último lo publicado entonces; si el directorio de emisoras contesta vacío, la radio se queda con la última lista buena en vez de quedarse sin emisoras
Mejoras: Cada canción de fuera dice de dónde sale (lista de éxitos o encontrada fuera sonando entera); fuera la banda del año (The 1975 no es de 1975) y los vídeos de décadas que no son la pedida
Correcciones: La banda sonora y el salto de década se quedaban vacíos cuando no había nada en la biblioteca: la búsqueda fuera no estaba llamando a sus funciones
```

```novedades-ca
Funcions: La banda sonora d’un any i el salt de dècada cerquen FORA de SoundDS: primer els èxits d’aquell any o dècada, després la web de sempre i per últim el publicat aleshores; si el directori d’emissores contesta buit, la ràdio es queda amb l’última llista bona en lloc de quedar-se sense emissores
Millores: Cada cançó de fora diu d’on surt (llista d’èxits o trobada fora sonant sencera); fora la banda de l’any (The 1975 no és del 1975) i els vídeos de dècades que no són la demanada
Correccions: La banda sonora i el salt de dècada es quedaven buits quan no hi havia res a la biblioteca: la cerca fora no cridava les seves funcions
```

## 2.2.20 - Más estable cuando MusicBrainz está estricto

MusicBrainz (el sitio de donde sale la música de fuera por año y por década)
es gratis, pero solo deja **una petición por segundo**. Si en un momento de
mucho uso contesta 503, la banda sonora y el salto de década se quedaban
vacíos sin que hubiera nada vacío.

Ahora, si la petición falla, se espera 3 segundos y se reintenta una vez. Un
vacío de verdad (no hay canciones de ese año) no se reintenta: no cuesta una
petición más.

Comprobado esta misma noche: los 2000, los 90 y los 2010 responden todos.

```novedades-es
Funciones: Ninguna función nueva: este paquete es de estabilidad
Mejoras: Si MusicBrainz contesta 503 por ir rápido, se espera y se reintenta una vez: la banda sonora y el salto de década ya no se quedan vacíos sin motivo
Correcciones: Ninguna
```

```novedades-ca
Funcions: Cap funció nova: aquest paquet és d’estabilitat
Millores: Si MusicBrainz contesta 503 per anar ràpid, s’espera i es reintenta una vegada: la banda sonora i el salt de dècada ja no es queden buits sense motiu
Correccions: Cap
```

## 2.2.19 - «Salto de década»: la música de una época que no tienes

En Experience, al lado de la banda sonora. Eliges una década y suena su
música: primero lo que ya tienes en casa que encaja en esos años, y después lo
que TUS artistas publicaron entonces, sonando enteros.

| | |
|---|---|
| Décadas | 70s, 80s, 90s, 2000s, 2010s y 2020s, con botones |
| De casa | Las canciones de tu biblioteca cuyo año cae en esa década |
| De fuera | Lo publicaron entonces los artistas que ya escuchas (MusicBrainz filtra por fecha), resuelto a la versión entera por el camino de siempre |
| Canción de verdad | Fuera remixes, instrumentales, directos y versiones: si MusicBrainz da «Paradise (Fedde le Grand remix)», esa no entra |
| Si no hay nada | Se dice: «no encuentro música de esa década». Nunca se rellena con otra época |

Y el mismo filtro de «canción de verdad» se aplica también a la **banda
sonora de un año**, que antes podía traer un remix.

```novedades-es
Funciones: «Salto de década» en Experience: eliges una década (70s a 2020s) y suena su música, primero lo de tu biblioteca de esos años y después lo que publicaron entonces los artistas que escuchas
Mejoras: Ni la banda sonora de un año ni el salto de década traen remixes, instrumentales, directos ni versiones: se queda la canción de verdad
Correcciones: Ninguna
```

```novedades-ca
Funcions: «Salt de dècada» a Experience: tries una dècada (70s a 2020s) i sona la seva música, primer el de la teva biblioteca d’aquells anys i després el que van publicar aleshores els artistes que escoltes
Millores: Ni la banda sonora d’un any ni el salt de dècada porten remixes, instrumentals, en directe ni versions: es queda la cançó de debò
Correccions: Cap
```

## 2.2.18 - Las radios de TODO EL MUNDO (no solo de España)

Albert (08/12/2026): «radios nacionales e internacionales». Las nacionales
ya estaban; estas son las de fuera.

| | |
|---|---|
| Dónde | Pantalla de Radios, dos botones arriba: **España** / **Mundo** |
| Qué trae «Mundo» | Las 1.000 mejores emisoras del directorio comunitario, por votos: BBC World Service, Radio 2, FIP, Radio Canada… de 100 países |
| Funciona igual | Se agrupan por tipo, se filtran con la caja, se guardan en favoritas, se abren en el dial y tienen «suena ahora» con su carátula |
| No inventa nada | Si el directorio no contesta, se dice. Las que emiten sin candado suenan por el servidor y se marcan con el puntito |
| Se recuerda | Quien elige «Mundo» no tiene que volver a elegirlo cada vez que abre la pantalla |

Comprobado en el navegador: con «Mundo» puesto, escribir **bbc** da BBC World
Service, BBC Afique Radio, BBC Arabic Radio, BBC News y BBC Radio 2.

```novedades-es
Funciones: Radios de todo el mundo: un selector España/Mundo en la pantalla de Radios trae las mil mejores emisoras del directorio comunitario, con las mismas categorías, favoritas, filtro y «suena ahora» que las de España
Mejoras: El ámbito elegido se recuerda, y al cambiar de España a Mundo las categorías se cierran para no dejar abiertas las de la otra lista
Correcciones: La lista mundial repetía emisoras cuando el directorio mandaba el mismo uuid dos veces
```

```novedades-ca
Funcions: Ràdios de tot el món: un selector Espanya/Món a la pantalla de Ràdios porta les mil millors emissores del directori comunitari, amb les mateixes categories, preferides, filtre i «sona ara» que les d’Espanya
Millores: L’àmbit triat es recorda, i en canviar d’Espanya a Món les categories es tanquen per no deixar obertes les de l’altra llista
Correccions: La llista mundial repetia emissores quan el directori manava el mateix uuid dues vegades
```

## 2.2.17 - Cuatro ideas de ytm-rs que nos vale la pena

Miré **ytm-rs** (4.064 ⭐, app nativa de YouTube Music en Rust) para ver qué se
podía aprovechar AQUÍ, a coste 0 y sin rehacer nada. De su lista de funciones,
unas ya las teníamos (velocidad conservando el tono, letra palabra por
palabra) y otras no tienen sentido en una web (app nativa, cuenta de YouTube
Music, 30 temas). Las que sí valían, escritas desde cero:

| | |
|---|---|
| **Caja de filtrar** en la lista de emisoras | Con mil emisoras en el directorio, encontrar una por la vista era misión imposible. Ahora se escribe y la lista se estrecha: busca por nombre y por estilo (rock, jazz, noticias…), sin acentos |
| **Desfase de la letra** | Algunas letras llegan tarde o pronto. Dos botones (− / +) la ajustan de medio segundo en medio segundo, y se recuerda para esa canción |
| **Repetir un trozo (A-B)** | Para ensayar el estribillo: marcas dónde empieza (A) y dónde acaba (B), y la canción da vueltas a ese trozo hasta que lo quitas |
| Ver el año en 30 segundos | Eso es 2.2.16, la de arriba |

Nada de copiar su código (es GPL-3.0): solo las ideas.

Lo del **silencio del final** y el **crossfade que empieza donde acaba la
música** quedan apuntados en `docs/COLA-MEJORAS.md` para más adelante: los dos
tocan el motor de audio y prefiero hacerlos con calma y no a las tres de la
mañana.

```novedades-es
Funciones: Repetir un trozo de una canción (marcas A y B y da vueltas hasta que lo quitas), para ensayar el estribillo
Mejoras: La lista de emisoras se puede filtrar por nombre o por estilo sin acentos; la letra se puede desplazar medio segundo a medio segundo cuando llega tarde o pronto, y el ajuste se recuerda para cada canción
Correcciones: Al rechazar un trozo demasiado corto para repetir, se quedaba marcado el punto B y el botón decía que sí se podía repetir
```

```novedades-ca
Funcions: Repetir un tros d’una cançó (marques A i B i hi dóna voltes fins que el treus), per assajar l’estribillo
Millores: La llista d’emissores es pot filtrar per nom o per estil sense accents; la lletra es pot desplaçar mig segon a mig segon quan arriba tard o d’hora, i l’ajust es recorda per a cada cançó
Correccions: En rebutjar un tros massa curt per repetir, quedava marcat el punt B i el botó deia que sí que es podia repetir
```

## 2.2.16 - «Emisoras por artista» y «El teu any en 30 segons»

Las dos funciones que quedaban de la ronda, las dos que pediste.

### 1 · 📻 Emisoras por artista

Desde la ficha de un artista (o de cualquier tarjeta con su nombre) sale un
botón: **«Emisoras de este artista»**. Abre, dentro de la pantalla de Radios,
las emisoras que el directorio comunitario tiene dedicadas a ese artista, y se
escuchan igual que las demás.

| Qué | Cómo |
|---|---|
| De dónde salen | Del directorio comunitario (Radio Browser), el mismo de las radios de España |
| Qué sale | Emisoras que llevan el artista **en el nombre** («Exclusively Coldplay», «Radio Maximum - Nirvana») o en unas pocas etiquetas |
| Qué NO sale | Emisoras de época que llevan 30 etiquetas con cada artista que suena alguna vez (esas no son de nadie), ni nombres que solo se parecen |
| Si no hay | Se dice: «no hay emisoras dedicadas a este artista». No se inventa ninguna |

Coldplay → 5, Nirvana → 4, The Beatles → 6. Serrat o Els Catarres → ninguna
(honesto: todavía no las hay).

### 2 · ⚡ El teu any en 30 segons

En Experience, al lado de «Tu año musical». Una pantalla, números grandes, y
se lee en 30 segundos. No es la historia larga con sus tarjetas: es el resumen
rápido, el de un martes cualquiera.

| Lo que cuenta | De dónde sale |
|---|---|
| Canciones distintas, empezadas y acabadas | Los eventos de escucha de verdad |
| **Minutos** | **Solo de las canciones que se acabaron**: no se inventa un tiempo que no se puede saber |
| Días con música y tu mejor racha | Los días con escucha, ordenados |
| El artista de tu año y la canción más repetida | Los que más han sonado |
| Emisoras oídas, canciones estrenadas (y cuántas de fuera), favoritos, listas | Cada uno de su tabla |
| Tu mejor nota de karaoke | Solo si has cantado |

Y un botón para **compartirlo**: copia un texto ya escrito con tu año.

```novedades-es
Funciones: «Emisoras por artista» desde la ficha del artista, con las emisoras del directorio comunitario (y se dice claro cuando no hay ninguna); «El teu any en 30 segons», el resumen del año en una pantalla con números grandes, artista de arriba, canción más repetida, días con música, mejor racha y botón para compartirlo
Mejoras: Los minutos del resumen del año se cuentan solo de las canciones que se acabaron (nunca se inventa un tiempo de escucha); las emisoras de un artista se filtran para que no entren emisoras de época con decenas de etiquetas ni nombres que solo se parecen
Correcciones: Ninguna
```

```novedades-ca
Funcions: «Emissores per artista» des de la fitxa de l’artista, amb les emissores del directori comunitari (i es diu clar quan no n’hi ha cap); «El teu any en 30 segons», el resum de l’any en una pantalla amb números grans, artista de dalt, cançó més repetida, dies amb música, millor ratxa i botó per compartir-lo
Millores: Els minuts del resum de l’any es compten només de les cançons que es van acabar (mai no s’inventa un temps d’escolta); les emissores d’un artista es filtren perquè no hi entren emissores d’època amb desenes d’etiquetes ni noms que només s’hi assemblen
Correccions: Cap
```

## 2.2.15 - «Banda sonora de un año» busca en TODAS las fuentes

Pediste que buscara «en YouTube y en todas las plataformas que buscamos en
buscar canciones». Ya lo hace:

| | |
|---|---|
| Dónde busca | Tu biblioteca, y si no hay bastante: **YouTube, Deezer, iTunes, MusicBrainz y Archive** —las mismas que usa la pantalla de Buscar |
| Cómo suena | Lo que solo se oye de 30 segundos (Deezer, iTunes) se resuelve a la versión **entera** por el camino de siempre, el mismo que usa Descubrir |
| Qué sale | Solo **canciones**: sedescartan recopilatorios, documentales, programas de radio y vídeos largos disfrazados de canción |
| Sin repetidos | La misma canción no sale cuatro veces aunque llegue con «(Upbeat 1967)» o desde otra fuente |
| Artista de verdad | En YouTube el «artista» suele ser el canal que subió el vídeo («vinylsolut»): ahora se saca del título («The Box Tops - The Letter») |

Comprobado con el **1967**: salen The Letter (The Box Tops), Pata Pata (Miriam
Makeba), Black Is Black (Los Bravos), Georgy Girl (The Seekers), Mas que nada
(Sergio Mendes) y Daydream Believer (The Monkees). Canciones de ese año, no de
cualquiera.

**Y el botón «Preparar» no se entendía**: ahora dice **«Buscar»** (en català,
**«Cercar»**) y es más grande.

```novedades-es
Funciones: La banda sonora de un año busca en TODAS las fuentes de SoundDS (YouTube, Deezer, iTunes, MusicBrainz y Archive), no solo en tu biblioteca, y resuelve a versión entera lo que suena 30 segundos
Mejoras: Solo entran canciones de verdad (se descartan recopilatorios, documentales y vídeos largos); la misma canción no sale repetida aunque llegue con ruido en el título; en YouTube el artista es el real, no el canal que subió el vídeo; el botón pasa de «Preparar» a «Buscar» y es más grande
Correcciones: La banda sonora traía canciones que no tenían nada que ver con el año (artistas que aún no habían nacido) y salían duplicadas
```

```novedades-ca
Funcions: La banda sonora d’un any cerca en TOTES les fonts de SoundDS (YouTube, Deezer, iTunes, MusicBrainz i Archive), no només a la teva biblioteca, i resol a versió sencera el que sona 30 segons
Millores: Només hi entren cançons de debò (es descarten recopilatoris, documentals i vídeos llargs disfressats de cançó); la mateixa cançó no surt repetida encara que arribi amb soroll al títol; a YouTube l’artista és el real, no el canal que va pujar el vídeo; el botó passa de «Preparar» a «Cercar» i és més gran
Correccions: La banda sonora portava cançons que no tenien res a veure amb l’any (artistes que encara no havien nascut) i sortien duplicades
```

## 2.2.14 - «de la casa» -> «de SoundDS», y catalán corregido

Dos cosas que pediste.

**1 · «De la casa» no te gusta, y tienes razón: es la emisora de la app.** Ahora
todo dice **SoundDS**:

| Antes | Ahora |
|---|---|
| El muro **de la casa** | El muro **de SoundDS** |
| Lo que la casa ha descubierto | Lo que **SoundDS** ha descubierto |
| Echar **a la radio de la casa** | **Enviar** a la radio de SoundDS |
| «está en la cola de la casa» | «está en la cola de SoundDS» |
| música de casa | música de SoundDS |

**2 · El catalán tenía «tirar» donde debía ser «enviar»** (Albert: «te
equivocas mucho en las traducciones»):

| Antes | Ahora |
|---|---|
| «si quelcom t’agrada, **tira-l** a la ràdio» | «si quelcom t’agrada, **envia’l** a la ràdio» |
| «**Tira** una cançó i sona per a tothom» | «**Envia** una cançó i sona per a tothom» |
| «**Tirar** a la ràdio de la casa» | «**Enviar** a la ràdio de SoundDS» |

Corregido en los dos idiomas, que si no se desincronizan.

```novedades-es
Funciones: —
Mejoras: Todo lo que decía «de la casa» dice ahora «de SoundDS» (el muro, la emisora, la cola, la música); los textos en catalán usan «enviar» en vez de «tirar», que era incorrecto
Correcciones: Varias traducciones al catalán estaban mal («tirar» por «enviar», «la ràdio de la casa» por «la ràdio de SoundDS»)
```

```novedades-ca
Funcions: —
Millores: Tot el que deia «de la casa» diu ara «de SoundDS» (el mur, l’emissora, la cua, la música); els textos en català fan servir «enviar» en comptes de «tirar», que era incorrecte
Correccions: Diverses traduccions al català estaven malament («tirar» per «enviar», «la ràdio de la casa» per «la ràdio de SoundDS»)
```

## 2.2.13 - 🧱 El muro de la casa

Lo que la casa ha descubierto esta semana, **sin decir de quién**:

| Bloque | Qué enseña |
|---|---|
| 🎤 **Artistas descubiertos** | Los que se han oído por primera vez aquí, con cuántas veces |
| 🔥 **Lo que más ha sonado** | Las 10 canciones de la semana, con su carátula |
| 🎨 **Géneros estrenados** | Los que habéis pisado por primera vez |

Y lo que más mola: cada canción tiene un botón **＋ «quiero oír eso»** que la
echa de inmediato a la **radio de SoundDS**. Lo que a alguien de casa le ha
gustado, lo oís todos.

**Nada de lo que se inventa:** sale todo de los eventos reales de escucha. No
hay «me gusta» que pulsan las personas: son hechos.

Tercera de las cinco. Quedan dos: el resumen del año para compartir y las
emisoras por artista (el widget de la pantalla de inicio depende del móvil, así
que lo miro aparte).

```novedades-es
Funciones: «El muro de la casa»: lo descubierto esta semana por la familia (artistas nuevos, lo que más ha sonado y géneros estrenados), sin decir de quién, y con un botón «quiero oír eso» que lo echa a la radio de SoundDS
Mejoras: —
Correcciones: —
```

```novedades-ca
Funcions: «El mur de la casa»: el descobert aquesta setmana per la familia (artistes nous, el que més ha sonat i gèneres estrenats), sense dir de qui, i amb un botó «vull sentir això» que el tira a la ràdio de SoundDS
Millores: —
Correccions: —
```

## 2.2.12 - «Banda sonora de un año» tenía su propia pantalla, y busca FUERA

**Dos cosas.**

**1 · No se encontraba.** Estaba escondida al final de Novedades, detrás de
cinco secciones (Albert, 09/12/2026: «¿dónde está? no lo encuentro»). Ahora:

| | |
|---|---|
| Una **tarjeta 🎬** en Experience → Descobrir | Se entra directo |
| Su **propia pantalla** | El año bien grande y el botón «Preparar» |
| También pulsando **Enter** | Sin ir al botón |

**2 · Buscaba solo en casa.** Quedamos en que también buscaría fuera, y no lo
hacía (Albert: «quedamos que buscaba canciones fuera de casa, también»). Ahora
sí: si en tu biblioteca no hay bastante, busca **canciones de ese año fuera**,
que suenan **enteras**.

Y lo busca por **los artistas que ya escuchas** + el año: así salen canciones de
ese año, no recopilaciones de dos horas. Comprobado con el 1998: salen
canciones de Coldplay y de James de ese año.

**Cada canción dice de dónde sale** —«de fora, sona sencera»—: nunca se hace
pasar por tuya una canción que no lo es.

**Y la radio de la casa ya no se llama «de la casa»:** ahora es **la emisora de
SoundDS**, porque es la emisora de la app, no de una familia.

```novedades-es
Funciones: La banda sonora de un año busca también FUERA de tu biblioteca: canciones de ese año que suenan enteras, elegidas por los artistas que ya escuchas
Mejoras: «Banda sonora de un año» tiene su propia pantalla y su tarjeta en Experience → Descobrir (estaba enterrada al final de Novedades); se puede buscar pulsando Enter; cada canción dice si es de casa o de fuera; «La radio de la casa» pasa a llamarse «La radio de SoundDS»
Correcciones: No se encontraba el campo para poner el año; la banda sonora no buscaba fuera pese a haberse acordado
```

```novedades-ca
Funcions: La banda sonora d’un any cerca també FORA de la teva biblioteca: cançons d’aquell any que sonen senceres, triades pels artistes que ja escoltes
Millores: «Banda sonora d’un any» té la seva pròpia pantalla i la seva targeta a Experience → Descobrir (estava enterrada al final de Novetats); es pot cercar prement Enter; cada cançó diu si és de casa o de fora; «La ràdio de la casa» passa a dir-se «La ràdio de SoundDS»
Correccions: No es trobava el camp per posar l’any; la banda sonora no cercava fora tot i haver-se quedat així
```

## 2.2.12 - «Banda sonora de un año» tenía su propia pantalla

Estaba escondida al **final de Novedades**, detrás de cinco secciones, y no la
encontraba nadie (Albert, 09/12/2026: «¿dónde está? no lo encuentro»).

Ahora:

| | |
|---|---|
| Una **tarjeta 🎬** en Experience → Descobrir | Se entra directo |
| Su **propia pantalla** | El año bien grande, y el botón «Preparar» |
| También pulsando **Enter** | Sin tener que ir al botón |

Y sigue funcionando como la dejamos: busca por el año de la canción además de
por cuándo se añadió, así que si tienes música del 2009 añadida en 2024, el
2009 ya no sale vacío.

```novedades-es
Funciones: —
Mejoras: «Banda sonora de un año» tiene su propia pantalla y una tarjeta en Experience → Descobrir (antes estaba enterrada al final de Novedades); se puede buscar pulsando Enter
Correcciones: No se encontraba el campo para poner el año: estaba debajo de todas las secciones de Novedades
```

```novedades-ca
Funcions: —
Millores: «Banda sonora d’un any» té la seva pròpia pantalla i una targeta a Experience → Descobrir (abans estava enterrada al final de Novetats); es pot cercar prement Enter
Correccions: No es trobava el camp per posar l’any: estava sota totes les seccions de Novetats
```

## 2.2.11 - 📡 La radio de la casa

**La emisora de la familia.** Una cola compartida con un «suena ahora» que
funciona en el salón, en el coche y en el móvil del abuelo.

| | |
|---|---|
| Suena ahora | La canción que está sonando, con quién la ha echado |
| Oyentes | Cuántos de casa la están oyendo |
| La cola | Lo que viene, en orden, y se puede quitar |
| **Nunca se queda muda** | Si la cola se queda corta, se rellena sola con música de casa |

Tres botones: **«Oírlo ahora»** (te unes, con su siguiente canción), **«Pasar a la
siguiente»** y **«Compartir por WhatsApp»**.

Y desde el menú (⋯) de **cualquier canción**: **📡 Echar a la radio de la casa**.

**Por qué no es un stream de audio:** cada persona lo oye en su móvil siguiendo
la misma cola. Así funciona en cualquier aparato —incluido el coche— **sin
gastar nada del servidor** y sin que el contenedor tenga que codificar audio.

La primera de las cinco cosas que pediste. Quedan cuatro: el resumen del año
para compartir, el muro de la casa, las emisoras por artista y el widget.

```novedades-es
Funciones: «La radio de la casa»: cola compartida por toda la familia con «suena ahora», oyentes, botón de oírlo, pasar a la siguiente y compartir por WhatsApp; botón «Echar a la radio de la casa» en el menú de cualquier canción
Mejoras: La cola se rellena sola con música de casa si se queda corta, así la radio nunca se queda muda; funciona en cualquier aparato (coche incluido) sin codificar audio en el servidor
Correcciones: —
```

```novedades-ca
Funcions: «La ràdio de la casa»: cua compartida per tota la família amb «sona ara», oients, botó de sentir-ho, passar a la següent i compartir per WhatsApp; botó «Tirar a la ràdio de la casa» al menú de qualsevol cançó
Millores: La cua es reomple sola amb música de casa si es queda curta, així la ràdio mai no es queda muda; funciona a qualsevol aparell (cotxe inclòs) sense codificar àudio al servidor
Correccions: —
```

## 2.2.10 - La radio ya no se para: se reconecta sola

**Si la emisora se corta, la radio vuelve.** Antes, al cabo un rato de escuchar
(el servidor de la emisora cierra la conexión, el móvil cambia de red…), el
sonido se paraba y había que darle otra vez a la emisora.

| Qué pasa ahora | Cómo |
|---|---|
| La conexión se cae | Se espera 1 segundo y se vuelve a pedir la misma emisora |
| La emisora se queda colgada (suena, pero no avanza) | Un vigilante lo detecta a los 40 s y reconecta |
| Se corta de verdad y no hay manera | Se dice «esta emisora se ha cortado y no hay forma de recuperarla», y no se queda en silencio |
| La paran a propósito (botón Parar) | **No** se reconecta: se quedas callada |

Comprobado de verdad: cortando la conexión a mano, la radio siguió sonando.

**Tres fallos que salieron probándolo y están arreglados:**

- Escuchaba también `stalled` y `abort`… que **saltan cuando cambiamos la fuente nosotros**, o sea justo al reconectar: se montaba un bucle que daba la emisora por perdida. Ahora solo escucha `error`.
- Dos errores seguidos en 5 segundos son el **mismo** corte protestando: con un candado, no se cuentan dos veces.
- El vigilante mezclaba el tiempo del audio con el del reloj, así que habría reconectado a lo tonto. Ahora cada cosa en su variable.

Y en el iPhone se le dice al sistema que el sonido es de «reproducción», para que no lo suspenda al bloquear la pantalla.

```novedades-es
Funciones: —
Mejoras: La radio se reconecta sola si la emisora se corta o se queda colgada (con aviso honesto si no hay manera); en el iPhone se marca el sonido como reproducción para que no lo suspenda el sistema
Correcciones: La radio se paraba al cabo de un rato y no volvía; escuchaba «stalled» y «abort», que saltan al reconectar y formaban un bucle; dos errores seguidos se contaban como dos cortes; el vigilante mezclaba el tiempo del audio con el del reloj
```

```novedades-ca
Funcions: —
Millores: La ràdio es reconnecta sola si l’emissora es talla o es queda penjada (amb avís honest si no hi ha manera); a l’iPhone es marca el so com a reproducció perquè no el suspengui el sistema
Correccions: La ràdio es parava al cap d’una estona i no tornava; escoltava «stalled» i «abort», que salten en reconnectar i formaven un bucle; dos errors seguits es comptaven com dos talls; el vigilant barrejava el temps de l’àudio amb el del rellotge
```

## 2.2.9 - La carátula en la pantalla de bloqueo, y menos emisoras que fallan

**La carátula ya se ve en la pantalla de bloqueo y en el coche.** Antes salía
el icono de la app. Ahora:

| Si… | Se ve |
|---|---|
| La emisora tiene logo | El **logo de la emisora** en grande |
| La emisora dice qué canción suena | La **portada de la canción**, con su título y su artista |

Comprobado: bloqueando el móvil con una emisora sonando, sale «Not Giving Up On
Us · Martin Garrix» con su carátula.

**Y menos emisoras que fallan.** Las que emiten en `https` —753 de 1.000— se
oyen ahora **directas**, sin pasar por nuestro servidor: si nuestro paso falla,
la emisora suena igual. Las 247 que van sin candado siguen pasando por el paso
del servidor, que además reintenta más veces antes de darse por vencido.

**También:** los filtros de categoría y las cabeceras de los desplegables
compartían el mismo atributo, que era un lío peligroso. Separados.

```novedades-es
Funciones: —
Mejoras: La pantalla de bloqueo y el coche enseñan el logo de la emisora y, cuando se conoce, la portada de la canción que suena con su título y artista; las 753 emisoras que emiten en https se oyen directas (sin pasar por el servidor), lo que arregla las que daban «no ha respondido»
Correcciones: La pantalla de bloqueo enseñaba el icono de la app en vez de la carátula porque no se pasaba el logo; varias emisoras en https fallaban al pasar por el servidor pudiendo sonar directas; los filtros y las cabeceras de los desplegables compartían el mismo atributo
```

```novedades-ca
Funcions: —
Millores: La pantalla de bloqueig i el cotxe ensenyen el logo de l’emissora i, quan es coneix, la portada de la cançó que sona amb el seu títol i artista; les 753 emissores que emeten en https se senten directes (sense passar pel servidor), la qual cosa arregla les que donaven «no ha respost»
Correccions: La pantalla de bloqueig ensenyava la icona de l’app en comptes de la caràtula perquè no es passava el logo; diverses emissores en https fallaven en passar pel servidor podent sonar directes; els filtres i les capçaleres dels desplegables compartien el mateix atribut
```

## 2.2.8 - El dial y «Sorpréndeme» arriba, las radios en desplegables, y un error

**Los dos botones estaban abajo del todo** y había que bajar hasta el final
para encontrarlos. Ahora están **arriba**, antes de la lista.

**Cada categoría es un desplegable.** Con mil emisoras, tener las cinco listas
abiertas era una pantalla que no acababa: ahora solo se ven los nombres con su
contador («Generalistes 76») y se abren cuando quieres. Una vez abierta, siguen
saliendo 40 con el botón de ver el resto.

**Y una leyenda arriba** que dice qué significan las marcas de cada emisora:
el **punto lila** es «esta emisora emite sin candado, suena por el servidor», y
el **corazón** es «guardar en favoritas». Preguntaste qué era el punto: ya no
hay que adivinarlo.

**Un error que había que arreglar:** al tocar una emisora podía saltar
«SoundDS no va bé» con «no se encuentra radAhoraParar». Las funciones de «lo
que suena ahora» se habían quedado dentro de otra función y no se veían desde
donde se llamaban. Ahora están donde tocan y queda documentado el porqué.

```novedades-es
Funciones: —
Mejoras: «Abrir el dial» y «Sorpréndeme con una radio» pasan arriba de la lista; cada categoría de emisoras es un desplegable que se abre y se cierra; hay una leyenda que explica el punto lila (suena por el servidor) y el corazón (favoritas)
Correcciones: Al tocar una emisora saltaba «Can't find variable: radAhoraParar» porque las funciones de «lo que suena ahora» estaban anidadas dentro de otra función
```

```novedades-ca
Funcions: —
Millores: «Obre el dial» i «Sorprèn-me amb una ràdio» passen a dalt de la llista; cada categoria d’emissores és un desplegable que s’obre i es tanca; hi ha una llegenda que explica el punt lila (sona pel servidor) i el cor (favorites)
Correccions: En tocar una emissora saltava «Can't find variable: radAhoraParar» perquè les funcions de «el que sona ara» estaven imbricades dins d’una altra funció
```

## 2.2.7 - La radio te dice QUÉ suena, con su carátula

**Lo que suena ahora, con su portada.** La radio ya no es solo el nombre de la
emisora: mientras suena, la app va mirando cada 30 segundos qué canción está
poniendo y la enseña con su carátula.

| Dónde | Qué se ve |
|---|---|
| Barra de «suena ahora» | La **carátula de la canción**, su título y su artista |
| El dial | La portada de la canción a lo grande (y de fondo, desenfocada) |
| La emisora | Sigue ahí: si la canción no se conoce, se ve el logo de la emisora |

Detrás: las emisoras mandan dentro del audio el nombre de lo que suena. El
navegador no puede leerlo entre dominios, así que lo lee el servidor (unos
pocos miles de bytes, sin descargar audio) y busca la carátula en el mismo
catálogo que usa la app para las canciones.

**Y «✨ Sorpréndeme con una radio»:** te pone una emisora que **no has escuchado
todavía** y la abre en el dial. Con mil emisoras, hay donde elegir.

**Nada de esto cuesta nada:** 0 €, 0 disco (no se guarda nada) y las emisoras
no se martillean (se recuerda 25 segundos lo que suena).

**Honesto:** si una emisora no dice qué suena, no se inventa: se ve el logo de
la emisora y punto. Y el artista y el título salen del catálogo, no de partir
el texto a ojo: muchas emisoras ponen su cuña («La Mejor Variedad Musical -
CADENA 100»), y partir eso sería inventarse un artista.

```novedades-es
Funciones: La radio muestra qué canción suena AHORA con su carátula (en la barra y en el dial), y «Sorpréndeme con una radio» te pone una emisora que no has escuchado
Mejoras: Lo que suena se lee de los metadatos de la emisora en el servidor (unos pocos KB, sin descargar audio) y se recuerda 25 s para no martillearla
Correcciones: «Sorpréndeme con una radio» no funcionaba: la ruta iba en singular en el servidor y en plural en el cliente
```

```novedades-ca
Funcions: La ràdio mostra quina cançó sona ARA amb la seva caràtula (a la barra i al dial), i «Sorprèn-me amb una ràdio» et posa una emissora que no has escoltat
Millores: El que sona es llegeix dels metadades de l’emissora al servidor (uns pocs KB, sense descarregar àudio) i es recorda 25 s per no martellejar-la
Correccions: «Sorprèn-me amb una ràdio» no funcionava: la ruta anava en singular al servidor i en plural al client
```

## 2.2.6 - Favoritas de radio y «el dial», con el sonido dibujado

**Las emisoras que te gustan se quedan contigo.** Cada emisora lleva un
corazón: tócalo y se guarda en tu cuenta. Hay un filtro **«Favoritas»** arriba
del todo para verlas solas, y se pueden escuchar aunque el directorio de
emisoras esté caído (se guarda la ficha, no solo el nombre).

**Y el DIAL.** Un botón al final de la lista abre la emisora a pantalla
completa:

| | |
|---|---|
| El logo de la emisora | grande, y desenfocado de fondo: el fondo **late con la música** |
| El sonido | **28 barras dibujadas en vivo**, con el color de la casa |
| Cambiar de emisora | **deslizando** a izquierda o derecha, como la rueda de una radio |
| Control | play/pausa, flechas ‹ ›, y el corazón para guardarla |
| La pantalla de bloqueo | sigue diciendo qué emisora suena |

Detrás usa el analizador de sonido que la app ya tenía: cuesta 0 € y 0 disco.

**Y un fallo que sólo se ve en según qué ventanas:** el dibujo se movía con
`requestAnimationFrame`, que **deja de disparar cuando la ventana no está a la
vista** (el navegador detrás de otra ventana, o el móvil a punto de apagarse):
el visualizador se quedaba congelado sin decir nada. Ahora va con un
temporizador, que funciona siempre.

```novedades-es
Funciones: Favoritas de radio (corazón en cada emisora, filtro «Favoritas» que funciona aunque el directorio esté caído) y «el dial»: la emisora a pantalla completa con el sonido dibujado en vivo, el fondo latiendo con la música y cambio de emisora deslizando
Mejoras: El visualizador del dial usa un temporizador en vez de requestAnimationFrame, que se congelaba cuando la ventana no estaba a la vista; el dial se cierra solo al irse a otra pantalla
Correcciones: Algunas emisoras traían de logo el texto «null» y el navegador se pegaba pidiendo una imagen que no existía
```

```novedades-ca
Funcions: Favorites de ràdio (cor a cada emissora, filtre «Favorites» que funciona encara que el directori estigui caigut) i «el dial»: l’emissora a pantalla completa amb el so dibuixat en viu, el fons bategant amb la música i canvi d’emissora lliscant
Millores: El visualitzador del dial fa servir un temporitzador en comptes de requestAnimationFrame, que es congelava quan la finestra no era a la vista; el dial es tanca sol en anar-se’n a una altra pantalla
Correccions: Algunes emissores portaven de logo el text «null» i el navegador s’encallava demanant una imatge que no existia
```

## 2.2.5 - Todas las emisoras de España (1.000) y las categorías en tu idioma

**De 200 a 1.000 emisoras.** Con 200 se quedaban fuera casi todas las de las
comunidades, porque tienen muy pocos votos: se veía Catalunya Informació pero
no las demás. Ahora están todas, y cada categoría enseña las primeras 40 con
un botón **«Ver {n} más»** para sacar el resto sin que el móvil se ahoga.

| Categoría | Antes | Ahora |
|---|---|---|
| Generalistes | 22 | **76** |
| De comunitats | 23 | **95** (Canal Sur, EITB, IB3, RAC1, CatMúsica, SER de cada ciudad…) |
| Musicals | 102 | **433** |
| Esportives | 66 | **66** |
| Altres | 40 | **330** |

**Y las categorías se traducen.** Antes el nombre venía del servidor en
castellano, así que en català se leía «De comunidades» en medio de una pantalla
en català. Ahora el servidor manda la clave y la traduce la app.

También se amplió la lista de nombres de emisoras de comunidad (autonómicas y
sus segundas cadenas) para que caigan en su categoría y no en «otras».

```novedades-es
Funciones: —
Mejoras: Las emisoras pasan de 200 a 1.000 (sobre todo de comunidades: de 23 a 95), con 40 visibles por categoría y un botón «Ver {n} más»; los nombres de las categorías se traducen al idioma de la app
Correcciones: Faltaban casi todas las emisoras de las comunidades (solo 23 de 570 que hay) porque tienen pocos votos y se quedaban fuera del límite; en català los nombres de categoría salían en castellano
```

```novedades-ca
Funcions: —
Millores: Les emissores passen de 200 a 1.000 (sobretot les de comunitats: de 23 a 95), amb 40 visibles per categoria i un botó «Veure’n {n} més»; els noms de les categories es tradueixen a l’idioma de l’app
Correccions: Faltaven gairebe totes les emissores de les comunitats (només 23 de les 570 que hi ha) perquè tenen pocs vots i es quedaven fora del límit; en català els noms de categoria sortien en castellà
```

## 2.2.4 - La radio se ve en la pantalla de bloqueo, y va en orden alfabético

**La radio ya aparece en la pantalla de bloqueo y en el coche.** Antes se
oía, pero el sistema seguía enseñando la última canción de la biblioteca, con
su carátula y su barra de progreso: parecía que la radio no estuviera sonando.

| Antes | Ahora |
|---|---|
| Carátula y nombre de la última canción | **Nombre de la emisora**, «Ràdios d'Espanya» y sus etiquetas |
| Barra de progreso hacia un final que no existe | Sin duración: es música en directo |
| Al parar se quedaba un fantasma | **Parar** apaga la emisora y limpia la pantalla |

Desde la pantalla de bloqueo y desde Android Auto se puede darle a play,
pausa y parar.

**Y las emisoras van en orden alfabético dentro de cada categoría**, sin que
los acentos manden: «Ona Mediterrània» cae donde toca, no al final de todo.

**También se arregla un texto catalán que se veía roto** en la pantalla de
completar metadatos: decía «ambígu¨s» con la diéresis separada de la letra.
Ahora dice **«ambígües»**. Hay una prueba que vigila que no vuelva a colarse
ese carácter.

```novedades-es
Funciones: —
Mejoras: La radio aparece en la pantalla de bloqueo y en el coche (nombre de la emisora, artista y etiquetas, sin barra de duración porque es en directo), con play/pausa/parar; las emisoras se ordenan alfabéticamente dentro de cada categoría
Correcciones: La radio no salía en la pantalla de bloqueo: el sistema seguía enseñando la última canción de la biblioteca; texto catalán corrupto («ambígu¨s» con la diéresis suelta) en la pantalla de completar metadatos
```

```novedades-ca
Funcions: —
Millores: La ràdio surt a la pantalla de bloqueig i al cotxe (nom de l’emissora, artista i etiquetes, sense barra de durada perquè és en directe), amb play/pausa/parar; les emissores s’ordenen alfabèticament dins de cada categoria
Correccions: La ràdio no sortia a la pantalla de bloqueig: el sistema seguia ensenyant la darrera cançó de la biblioteca; text català corromput («ambígu¨s» amb la dièresi sola) a la pantalla de completar metadades
```

## 2.2.3 - Las radios ya arrancan solas al reiniciar

**El fallo que arregla:** al reiniciar el contenedor, la pantalla de Radios
decía «No s'ha pogut connectar amb el servidor» y no salía ninguna emisora.

Dos cosas lo causaban:

1. La copia de emergencia de la lista **no viajaba en el paquete** (la carpeta
   de datos está fuera de git), así que un contenedor recién arrancado se
   quedaba sin nada que enseñar.
2. El servidor se pasaba **hasta un minuto** intentando hablar con el
   directorio antes de responder.

**Ahora:**

- La lista se pide **por detrás**, en un hilo aparte. La pantalla responde al
  instante con lo que tenga y se actualiza sola cuando llega la lista nueva.
- El paquete lleva una **semilla** con las 200 emisoras: un contenedor recién
  arrancado las tiene desde el primer segundo.
- Comprobado: con el directorio completamente caído y sin ninguna copia, la
  respuesta tarda **0,65 s** y salen las 200 emisoras de siempre.

```novedades-es
Funciones: —
Mejoras: La lista de emisoras se pide en segundo plano, así la pantalla responde al instante; el paquete lleva una semilla con las 200 emisoras para que un contenedor recién reiniciado las tenga desde el primer segundo
Correcciones: Al reiniciar, la pantalla de Radios se quedaba sin emisoras porque la copia de emergencia no viajaba en el paquete y el servidor se colgaba hasta un minuto intentando hablar con el directorio
```

```novedades-ca
Funcions: —
Millores: La llista d’emissores es demana en segon pla, així la pantalla respon a l’instant; el paquet porta una llavor amb les 200 emissores perquè un contenidor acabat de reiniciar les tingui des del primer moment
Correccions: En reiniciar, la pantalla de Ràdios es quedava sense emissores perquè la còpia d’emergència no viatjava al paquet i el servidor es penjava fins a un minut provant de parlar amb el directori
```

## 2.2.2 - Radios de España, con su audio pasado por el servidor

Nueva sección en Experience, en el bloque **Descobrir**: **📻 Radios de
España**. Emisoras de verdad, agrupadas por tipo, cada una con su logo.

Cómo está organizado:

| Categoría | Qué hay |
|---|---|
| Generalistas | RNE, esRadio, Onda Cero, COPE, SER… |
| De comunidades | Catalunya Informació, RAC1, Canal Sur, Onda Vasca, SER de cada ciudad… |
| Musicales | LOS40, Cadena 100, Dial, Loca FM, Flaix FM, Kiss FM, RNE Radio 3… |
| Deportivas | Radio Marca y las SER de deportes |
| Otras | las que no dicen nada de sí mismas: no se finge su tipo |

- **200 emisoras** del directorio comunitario Radio Browser (gratis y sin
  clave), ordenadas por lo que la comunidad considera mejores. Ninguna está
  inventada: si el directorio no la da, no sale.
- **El audio pasa por el servidor**, así que también suenan las emisoras que
  emiten sin candado. Las que van así se marcan con un **puntito**, y se dice
  para qué es el puntito.
- Si una emisora está caída, se dice («esta emisora no ha respondido, prueba
  con otra»). Nunca se promete una emisora que no suena.
- Si el directorio no contesta, se usa la última lista buena (una copia
  única de ~75 KB) para no quedarse con la pantalla vacía.
- Funciona en los dos idiomas.

Lo que viene después, cuando digas: límite de escucha, favoritas, el «dial» a
pantalla completa con el visualizador que ya tenemos, y el nombre de la
canción que suena con su carátula.

```novedades-es
Funciones: «Radios de España»: 200 emisoras reales agrupadas por tipo (generalistas, de comunidades, musicales, deportivas y otras), cada una con su logo, y el audio pasado por el servidor para que suenen también las que emiten sin candado
Mejoras: La lista de emisoras sobrevive a los cortes del directorio (copia única de la última lista buena, y reintentos antes de darse por vencido)
Correcciones: «Cadena 100» y «CatMúsica» se colaban en la categoría equivocada porque se miraba el nombre antes que las etiquetas; el audio daba 502 en emisoras que sí responden por una cabecera que no se usaba
```

```novedades-ca
Funcions: «Ràdios d’Espanya»: 200 emissores reals agrupades per tipus (generalistes, de comunitat, musicals, esportives i altres), cadascuna amb el seu logo, i l’àudio passat pel servidor perquè sonin també les que emeten sense cadenat
Millores: La llista d’emissores sobreviu als talls del directori (còpia única de la darrera llista bona, i reintents abans de donar-se per vençut)
Correccions: «Cadena 100» i «CatMúsica» es colaven a la categoria equivocada perquè es mirava el nom abans que les etiquetes; l’àudio donava 502 en emissores que sí responen per una capçalera que no s’usava
```

## 2.2.1 - Novedades se lee en el móvil, y la banda sonora encuentra más

**Lo que arregla esta versión, en una frase: en «Novedades» la sección
«Géneros para explorar» no se podía leer en el móvil.**

Cada género lleva dentro su lista de canciones, pero esa lista vivía metida
en la rejilla de dos columnas: en un iPhone cada género se quedaba con 171 px
de ancho y los títulos de las canciones salían cortados en cuatro letras
(«The ...»), con el artista igual. No se veía y no se entendía.

| Antes | Ahora |
|---|---|
| 2 columnas de 171 px | **1 columna** a lo ancho del móvil (2 columnas a partir de 700 px) |
| Título cortado en una línea | **2 líneas**, y si sobra texto se corta al final |
| Texto largo que se salía de la caja | Se parte y se queda dentro |

El «texto que se salía de la caja» era un fallo de CSS que estaba en varios
sitios a la vez: una columna de rejilla escrita como `1fr` tiene como ancho
mínimo el del texto, así que una palabra larguísima empujaba la caja hacia
fuera. Corregido donde aparecía (canciones en v3, rejilla de tarjetas,
Experience en escritorio y las tarjetas de «Descubrir»).

**Y además:**

- La **banda sonora de un año** ahora busca también por el año de la canción,
  no solo por cuándo se añadió a casa. Antes, si tenías música de 2009 añadida
  en 2024, ponías «2009» y te decía que no había nada.
- Si la versión que sirve el navegador no cuadra con la del servidor, la app
  ya no se queda **bloqueada en la pantalla de acceso**: entra y avisa.

```novedades-es
Funciones: —
Mejoras: «Géneros para explorar» (Novedades) pasa a una columna en el móvil y dos en pantalla ancha, con los títulos a dos líneas; la banda sonora de un año busca también por el año de la canción además de por cuándo se añadió
Correcciones: En el móvil, las listas de canciones dentro de «Géneros para explorar» se Cortaban a 171 px de ancho y los títulos salían en cuatro letras; el texto largo se salía de la caja en varios sitios (columnas de rejilla escritas como 1fr); si la versión del navegador no cuadraba, la app se quedaba bloqueada en la pantalla de acceso
```

```novedades-ca
Funcions: —
Millores: «Gèneres per explorar» (Novetats) passa a una columna al mòbil i dues en pantalla ampla, amb els títols a dues línies; la banda sonora d’un any cerca també per l’any de la cançó a més de per quan es va afegir
Correccions: Al mòbil, les llistes de cançons dins «Gèneres per explorar» es retallaven a 171 px d’ample i els títols sortien en quatre lletres; el text llarg se sortia de la caixa en diversos llocs (columnes de reixeta escrites com a 1fr); si la versió del navegador no quadrava, l’app es quedava blocada a la pantalla d’accés
```

## 2.2.0 - «Sorpréndeme» con el motivo dicho, y el menú «+» más corto

Dos cosas grandes en esta versión.

**1. «Sorpréndeme» con una canción que no has oído, y te digo por qué.**

Está en Experience, en un bloque nuevo que se llama **Descubrir**, junto a
Novedades: las dos son "enséñame algo que no conozco", así que ahora viven
juntas. Cada canción sale con su razón de verdad, sacada de tus datos:

| Razón | Lo que verás |
|---|---|
| Artista que escuchas | «Porque escuchas a Shakira» |
| Género que te gusta | «Porque te gusta el pop» |
| Década de los últimos 30 días | «Porque te va la música de los 90» |
| Actividad puesta | «Porque encaja con lo que estás haciendo» |
| Canción de fuera | «Lo escuchan otras casas», «Está entre lo nuevo de hoy», «Es de Aitana, que escuchas» |

Si no hay motivo claro, **no se dice nada**: no se inventa nunca. Y si en los
últimos 30 días no has escuchado música, te lo dice («no hay datos
suficientes») en lugar de recomendarte de memoria.

**2. Fallos internos de verdad, arreglados.**

- **El perfil musical estaba roto**: leía una columna que no existe
  (`cancion_id` en vez de `id`), así que calcularlo fallaba SIEMPRE. Con ese
  arreglo, las recomendaciones vuelven a tener razones reales.
- El perfil se calcula con los **últimos 30 días**, no con todo el historial.
- El traductor **no ponía los datos** en los huecos: se veía «Es de {artista},
  que escuchas» con el hueco puesto. Ahora sale con el nombre.
- La música de fuera tarda ~30 s en resolverse: la pantalla se queda al
  instante con lo de dentro que no has oído, y la de fuera se añade cuando
  llega (con un aviso de que sigue buscando).

**Y el menú «+» baja de 10 a 8 filas** al salir de él Sorpréndeme y Novedades.

```novedades-es
Funciones: «Sorpréndeme»: canciones que no has oído con el motivo real de cada una (artista, género, década de los últimos 30 días, actividad, o el origen de la canción de fuera); vive en Experience, en un bloque nuevo llamado «Descubrir»
Mejoras: «Sorpréndeme» y «Novedades» salen del menú «+» y van a Experience (el «+» baja de 10 a 8 filas); el perfil musical se calcula con los últimos 30 días; el panel pinta al instante y la música de fuera se añade cuando llega; las traducciones rellenan sus huecos ({artista}, {dias}…) de verdad
Correcciones: El perfil musical estaba roto (leía una columna que no existía y fallaba siempre), así que ninguna recomendación salía ni tenía motivo; la música de fuera tardaba 30 s sin verse nada en pantalla; faltaba la descripción de «Novedades»; catalán: «pel qual et les poso» → «pel qual te les poso»
```

```novedades-ca
Funcions: «Sorprèn-me»: cançons que no has sentit amb el motiu real de cadascuna (artista, gènere, dècada dels darrers 30 dies, activitat, o l’origen de la cançó de fora); viu a Experience, en un bloc nou que es diu «Descobrir»
Millores: «Sorprèn-me» i «Novetats» surten del menú «+» i van a Experience (el «+» baixa de 10 a 8 files); el perfil musical es calcula amb els darrers 30 dies; el panell pinta a l’instant i la música de fora s’afegeix quan arriba; les traduccions reomplen els seus buits ({artista}, {dias}…) de debò
Correccions: El perfil musical estava trencat (llegia una columna que no existia i fallava sempre), així que cap recomanació sortia ni tenia motiu; la música de fora tardava 30 s sense veure res per pantalla; faltava la descripció de «Novetats»; català: «pel qual et les poso» → «pel qual te les poso»
```

## 2.1.84 - «Sorpréndeme» da siempre algo, y dice el porqué de verdad

El panel se quedaba en «no encuentro nada». Había tres fallos debajo, y los
tres están arreglados:

1. **El perfil musical estaba roto**: leía una columna que no existía
   (`cancion_id` en vez de `id`), así que calcularlo fallaba SIEMPRE. Con ese
   arreglo, las recomendaciones vuelven a tener razones reales.
2. **El perfil ahora se calcula con los ÚLTIMOS 30 DÍAS**, no con todo el
   historial: si no has escuchado nada en 30 días, la app te lo dice («no hay
   datos suficientes») en vez de recomendarte de memoria.
3. **La música de fuera tarda ~30 s en resolverse**: la pantalla se quedaba en
   «buscando…». Ahora se pinta al instante lo de dentro que no has oído y,
   cuando llega la música de fuera (canciones que NO tienes), la sustituye.

Además, el porqué de cada canción se rellena de verdad («Es de Shakira, que
escuchas» en vez de «Es de {artista}, que escuchas»): el traductor no ponía
los datos en los huecos.

- Las razones salen de tus datos reales: artista que escuchas, género que te
  gusta, década de los últimos 30 días, o el origen de la canción de fuera
  (comunidad / novedades de hoy / tus artistas).
- Si no hay motivo claro, no se dice nada: no se inventa nunca.

```novedades-es
Funciones: «Sorpréndeme» usa también música de fuera (Descubrir ampliado) y da siempre resultado si has escuchado algo en los últimos 30 días
Mejoras: El perfil musical se calcula con los últimos 30 días (antes era todo el historial) y vuelve a funcionar: leía una columna que no existía y fallaba siempre; el panel pinta al instante y la música de fuera se añade cuando llega; las traducciones rellenan sus huecos ({artista}, {dias}…) de verdad
Correcciones: «Sorpréndeme» no daba nada porque el perfil musical estaba roto y la música de fuera tardaba 30 s sin verse; si en 30 días no se escucha nada, ahora lo dice claro
```

```novedades-ca
Funcions: «Sorprèn-me» fa servir també música de fora (Descobrir ampliat) i dóna sempre resultat si has escoltat alguna cosa els últims 30 dies
Millores: El perfil musical es calcula amb els últims 30 dies (abans era tot l’historial) i torna a funcionar: llegia una columna que no existia i fallava sempre; el panell pinta a l’instant i la música de fora s’afegeix quan arriba; les traduccions reomplen els seus buits ({artista}, {dias}…) de debò
Correccions: «Sorprèn-me» no donava res perquè el perfil musical estava trencat i la música de fora tardava 30 s sense veure’s; si en 30 dies no s’escolta res, ara ho diu clar
```

## 2.1.83 - «Sorpréndeme» ya funciona

Ayer se estrenó el botón y no hacía nada: la hoja del «+» tiene un manejador
genérico que hace navegar a todas sus filas, y se comía el manejador propio de
este botón.

- «Sorpréndeme» se salta de ese manejador genérico y abre su panel.
- Además ya no depende de dónde esté puesto el botón en el HTML.
- Probado de verdad en el navegador: abre el panel y responde.

```novedades-es
Funciones: —
Mejoras: —
Correcciones: El botón «Sorpréndeme» no hacía nada porque el manejador genérico de la hoja del «+» pisaba el suyo; ahora se salta y abre su panel
```

```novedades-ca
Funcions: —
Millores: —
Correccions: El botó «Sorprèn-me» no feia res perquè el manejador genèric del full del «+» trepitava el seu; ara se salta i obre el seu panell
```

## 2.1.82 - «Sorpréndeme»: una canción nueva, y por qué

En el menú «+» hay una opción nueva: **✨ Sorpréndeme**. Te pone una canción
que no has oído y, debajo, te dice el MOTIVO real: «porque escuchas a
Shakira», «porque te va la música de los 90», «porque encaja con lo que
estás haciendo». Si no hay motivo claro, no dice nada: no se inventa nunca.

- Toca una canción y empieza la sesión con ella (y sigue con las demás).
- Funciona con lo que ya sabes de ti (estadísticas reales): cero consultas
  nuevas, cero coste.

```novedades-es
Funciones: «Sorpréndeme»: canción que no has oído con el motivo dicho (porqué de la recomendación), en el menú «+»
Mejoras: —
Correcciones: —
```

```novedades-ca
Funcions: «Sorprèn-me»: cançó que no has sentit amb el motiu dit (perquè de la recomendació), al menú «+»
Millores: —
Correccions: —
```

## 2.1.81 - «Mezclar por tempo» al empezar una lista

Al darle a una lista se podía elegir el orden: normal, inverso o aleatorio. El
aleatorio mezcla los ritmos y de vez en cuando pega un frenazo (una balada
seguida de un temazo de discoteca). Nueva opción: **Mezclar por tempo**.

- Ordena las canciones **de la más lenta a la más rápida**, buscando siempre el
  pulso más parecido: la sesión arranca suave y va subiendo, sin cortes raros.
- Las canciones que aún no tienen el pulso medido se quedan al final, en su
  orden (nunca se inventa un ritmo).
- Funciona desde el mismo panel de siempre («¿Cómo quieres reproducir la
  lista?» → 🎚 Mezclar por tempo).

```novedades-es
Funciones: Opción «Mezclar por tempo» al empezar una lista: ordena de la más lenta a la más rápida, sin saltos de ritmo, y deja al final las canciones sin medir
Mejoras: —
Correcciones: —
```

```novedades-ca
Funcions: Opció «Mesclar per tempo» en començar una llista: ordena de la més lenta a la més ràpida, sense salts de ritme, i deixa al final les cançons sense mesurar
Millores: —
Correccions: —
```

## 2.1.80 - Radio continua: que la música no pare

Si tenías puesta una cola y se acababa, la música se paraba. Ahora puedes
decirle que siga sola, con canciones parecidas de TU biblioteca (nunca busca
nada fuera ni inventa canciones).

- Se activa en Configuración → «Que la música no pare» (sí/no).
- Al acabar la cola pide 20 canciones parecidas y las encola; nunca repite lo
  que ya ha sonado. Si no queda nada nuevo, para como antes.
- Funciona con la cola que tengas puesta (una lista, un aleatorio, una
  búsqueda); si la cola es la biblioteca entera, se hace una copia para no
  tocar el orden de siempre.

```novedades-es
Funciones: Radio continua: al acabar la cola sigue con canciones parecidas de tu biblioteca sin repetir lo ya escuchado; se enciende en Configuración
Mejoras: —
Correcciones: —
```

```novedades-ca
Funcions: Ràdio contínua: en acabar la cua segueix amb cançons paregudes de la teva biblioteca sense repetir el ja escoltat; s'encén a Configuració
Millores: —
Correccions: —
```

## 2.1.79 - Avisos de espacio y sacar la canción del móvil

Dos cosas que pediste el 08/12/2026: que avise antes de quedarse sin sitio, y
poder llevarse una canción descargada fuera de SoundDS.

- **Aviso de espacio del móvil**: antes de descargar se mira cuánto queda. Si
  queda poco pregunta; si queda muy poco, no deja. Los límites: avisa por
  debajo de 1 GB libre, no deja bajar por debajo de 300 MB.
- **Botón «⬆ Guardar fichero»** en cada descarga: abre el menú de compartir
  del móvil (guardar en Archivos, AirDrop, WhatsApp…) o la descarga normal
  donde aquello no exista.
- El botón de descargar ahora se ve: ancho y rosa, con «⬆ Descargar para
  escuchar sin internet».

```novedades-es
Funciones: Aviso antes de llenar el espacio del móvil (avisa < 1 GB libre, no deja < 300 MB) y botón «Guardar fichero» para sacar una canción descargada fuera de la app con el menú de compartir del sistema
Mejoras: El botón de descargar canción se ve mucho mejor (ancho y destacado) y explica para qué sirve
Correcciones: —
```

```novedades-ca
Funcions: Avís abans d'omplir l'espai del mòbil (avisa < 1 GB lliure, no deixa < 300 MB) i botó «Guardar fitxer» per treure una cançó descarregada fora de l'app amb el menú de compartir del sistema
Millores: El botó de descarregar cançó es veu molt millor (ample i destacat) i explica per a què serveix
Correccions: —
```

## 2.1.78 - Descargar canciones para sin conexión, con límites

Ya se podía con los pódcasts; ahora también con las canciones, y con límites
para que el móvil no se llene sin avisar.

- Se baja desde la pantalla de escucha, igual que los pódcasts: el servidor
  solo hace de tubería, **no guarda nada** (el fichero se queda en el móvil).
- Límites: **300 canciones** (unos 3 GB) y **30 MB por canción**. Si llegas al
  límite, te lo dice y no descarga.
- La vista de descargas ahora dice **cuánto queda**: «Quedan 248 canciones /
  1.2 GB».

```novedades-es
Funciones: Descargar cualquier canción para escucharla sin conexión, con límites de 300 canciones y 3 GB en total, y aviso de cuánto espacio queda
Mejoras: La vista de descargas dice cuántas canciones y cuántos megas quedan antes de llegar al límite
Correcciones: —
```

```novedades-ca
Funcions: Descarregar qualsevol cançó per escoltar-la sense connexió, amb límits de 300 cançons i 3 GB en total, i avís de quant espai queda
Millores: La vista de descarregues diu quantes cançons i quants megas resten abans d'arribar al límit
Correccions: —
```

## 2.1.77 - El panel de «Pruebas y auditoría» vuelve a funcionar

Al abrir la pestaña de pruebas del administrador salía «No se ha podido desar o
llegir la configuració» y no se veía nada. No era la configuración: la ruta
leía mal el nombre de la cuenta y el servidor se caía en esa petición.

- Corregido: la query se lee como toca (`.query`), y ya funciona.
- Revisadas las 30 rutas que leen la query: era la única que quedaba mal.
- Prueba nueva que revisa todas las rutas de un tirón, para que no se repita.

```novedades-es
Funciones: —
Mejoras: —
Correcciones: La pestaña «Pruebas y auditoría» del administrador no cargaba (daba error al leer el nombre de la cuenta); corregido y revisadas el resto de rutas que leen la query
```

```novedades-ca
Funcions: —
Millores: —
Correccions: La pestanya «Proves i auditoria» de l'administrador no carregava (donava error en llegir el nom del compte); corregit i revisades la resta de rutes que lligen la query
```

## 2.1.76 - El tempo se mide en tu móvil, no en el servidor

El AutoMix necesita saber el BPM y la tonalidad de cada canción. A partir de
ahora se miden MIENTRAS suena, en el propio navegador, usando el analizador de
sonido que la app ya tiene para el karaoke: no se descarga nada, no se gasta
disco ni CPU del servidor.

- La primera vez que suena una canción sin medir, se toman 50 medidas por
  segundo durante un rato y se calcula el tempo y la tonalidad. Se guardan en
  el servidor (dos números por canción) y no se vuelven a pedir.
- Si la medida no es clara, **no se guarda nada**: un tempo inventado
  estropearía la mezcla.
- Si alguna canción ya tenía una medida con más confianza, se respeta la vieja.

```novedades-es
Funciones: El tempo y la tonalidad de cada canción se miden en el navegador mientras suena (sin descargar audio) y se guardan para el AutoMix
Mejoras: El servidor solo guarda dos números por canción: el análisis no le cuesta ni disco ni CPU
Correcciones: —
```

```novedades-ca
Funcions: El tempo i la tonalitat de cada cançó es mesuren al navegador mentre sona (sense descarregar àudio) i es guarden per a l'AutoMix
Millores: El servidor només guarda dos números per cançó: l'anàlisi no li costa ni disc ni CPU
Correccions: —
```

## 2.1.75 - Que no se confundan «Denegar» y «Descartar»

Los dos botanes estaban juntos y se parecían: al descartar una solicitud sin
querer se podía acabar denegándola (que sí manda el correo de rechazo).

- «Descartar» ahora dice **«Descartar (sin correo)»**, para que se vea de lejos
  la diferencia con «Denegar».

```novedades-es
Funciones: —
Mejoras: El botón «Descartar» de las solicitudes dice ahora «Descartar (sin correo)», para que no se confunda con «Denegar» (que sí manda el correo de rechazo)
Correcciones: —
```

```novedades-ca
Funcions: —
Millores: El botó «Descartar» de les sol·licituds diu ara «Descartar (sense correu)», perquè no es confongui amb «Denegar» (que sí envia el correu de rebuig)
Correccions: —
```

## 2.1.74 - «Descartar» una solicitud, sin correo

Para los duplicados y los errores: a veces una persona se registra dos veces, o
ya está dentro, y su solicitud se queda colgada. Denegarla manda un correo de
rechazo a quien ya es de la casa, que solo confunde.

- Botón nuevo «Descartar» en cada solicitud pendiente: la resuelve SIN mandar
  ningún correo y queda anotada en la auditoría quién y cuándo.
- Con confirmación, para no pulsarlo sin querer.

```novedades-es
Funciones: Botón «Descartar» en las solicitudes de ingreso pendientes: las resuelve sin mandar ningún correo (pensado para duplicados y errores), y queda anotado en la auditoría
Mejoras: —
Correcciones: —
```

```novedades-ca
Funcions: Botó «Descartar» a les sol·licituds d'ingrés pendents: les resol sense enviar cap correu (pensat per a duplicats i errors), i queda anotat a l'auditoria
Millores: —
Correccions: —
```

## 2.1.73 - Solicitudes con el nombre ya cogido

Pasó con «didacmarques»: una cuenta ya tenía ese nombre y otra persona se
registró con el mismo. El servidor no dejaba aceptarla (decía «ese usuario ya
existe»), pero el panel no avisaba antes y parecía que había dos cuentas.

- En la lista de solicitudes, las que tienen el nombre YA COGIDO salen con un
  aviso en la propia fila, antes de aceptar.
- Al aceptar, si el nombre apareció mientras tanto, el error se explica: que
  se registre con otro nombre o que se le cambie la contraseña a la cuenta
  existente.
- Los mensajes están en castellano y catalán.

```novedades-es
Funciones: —
Mejoras: Las solicitudes de ingreso cuyo nombre de usuario ya está cogido por otra cuenta se avisan en la lista antes de aceptar, con instrucciones de qué hacer (registrarse con otro nombre o cambiar la contraseña de la cuenta existente)
Correcciones: —
```

```novedades-ca
Funcions: —
Millores: Les sol·licituds d'ingrés el nom d'usuari de les quals ja està agafat per un altre compte s'avisen a la lista abans d'acceptar, amb instruccions de què fer (registrar-se amb un altre nom o canviar la contrasenya del compte existent)
Correccions: —
```

## 2.1.72 - Aceptar invitaciones: que se vea el error de verdad

Al aceptar una solicitud de ingreso, si la contraseña provisional era corta el
panel decía solo «alguna cosa no ha salido bien» y no se sabía qué pasaba. El
servidor sí lo decía, pero el mensaje se perdía.

- El error del servidor se muestra tal cual (traducido), no el genérico.
- Si la contraseña es más corta que el mínimo, se avisa ANTES de enviarla.
- El mensaje del mínimo está en castellano y catalán, no solo en castellano.

```novedades-es
Funciones: —
Mejoras: Al aceptar una solicitud de ingreso se ve el error real (traducido) en vez de «alguna cosa no ha salido bien», y se avisa antes de enviar si la contraseña provisional es demasiado corta
Correcciones: —
```

```novedades-ca
Funcions: —
Millores: En acceptar una sol·licitud d'ingrés es veu l'error real (traduït) en comptes de «alguna cosa no ha sortit bé», i s'avisa abans d'enviar si la contrasenya provisional és massa curta
Correccions: —
```

## 2.1.71 - Volvemos a poder sacar el audio de YouTube

Todas las canciones daban «no se ha podido resolver»: el yt-dlp que viaja en
el paquete estaba roto. Su registro de extractores (la lista de sitios que
sabe leer) había quedado con referencias a clases que ya no existen, así que
petaba con un error de nombre en cuanto se usaba.

- El importador del registro «rápido» de yt-dlp solo saltaba cuando faltaba un
  fichero; ahora salta con CUALQUIER error y cae al registro completo, que es
  el que funciona. Es la diferencia entre no poder escuchar nada y escucharlo
  todo.
- Con el arreglo, una canción real vuelve a resolver con el audio COMPLETO
  (comprobado con la que fallaba: «La Guaracha»), no la audición de 30 s.

```novedades-es
Funciones: —
Mejoras: —
Correcciones: Ninguna canción se podía resolver («no se ha podido resolver»): el yt-dlp del paquete tenía el registro rápido de extractores roto, con referencias a clases que ya no existen, y petaba al usarlo; ahora cualquier error en ese registro hace que se use el completo y el audio de YouTube vuelve a funcionar entero
```

```novedades-ca
Funcions: —
Millores: —
Correccions: Cap cançó es podia resoldre («no s'ha pogut resoldre»): el yt-dlp del paquet tenia el registre ràpid d'extractors trencat, amb referències a classes que ja no existeixen, i petava en usar-lo; ara qualsevol error en aquell registre fa que s'usi el complet i l'àudio de YouTube torna a funcionar sencer
```

## 2.1.70 - Fotos de artista, AutoMix por tempo y resolvedor primero

Tres cosas que venían de la exploración de reproductores: los artistas con su
RETRATO (de Deezer o Wikipedia) en vez de la portada del disco, la cola que se
ordena por TEMPO para que no salte de una canción a otra, y el resolvedor de
casa que vuelve a ir PRIMERO en la cadena de respaldo.

- **Fotos de artista**: nueva fuente (Deezer, y si no Wikipedia) y nuevo
  retrato circular de 88 px en Biblioteca → Artistas. Se pide UNA vez por
  artista y se guarda; las que no tienen se quedan con la portada de siempre.
- **BPM y tonalidad en Rust**: binario propio (motor/soundds-audio, sin
  dependencias) que mide el tempo y la tonalidad. Verificado: 11 de 11 tempos
  de prueba acertados (de 60 a 185 BPM) y la tonalidad correcta. Se guarda por
  canción y la biblioteca ya lo sirve.
- **Ordenar por tempo**: botón nuevo en la cola de reproducción. No mueve la
  canción que está sonando y deja al final las que aún no tienen análisis.
- **Resolvedor de casa primero**: antes iba el cuarto en la cadena de respaldo
  y se perdían segundos; ahora se pregunta a casa lo primero, que es la IP que
  YouTube no estrangula.

```novedades-es
Funciones: Fotos de artista (retrato de Deezer o Wikipedia, retrato circular, guardadas una sola vez) en Biblioteca → Artistas; botón «Ordenar por tempo» en la cola de reproducción; análisis de BPM y tonalidad con un binario propio en Rust, guardado por canción
Mejoras: El resolvedor de casa se pregunta PRIMERO en la cadena de respaldo, antes que SoundCloud y las alternativas de YouTube, para no perder tiempo cuando YouTube estrangula la IP del servidor
Correcciones: —
```

```novedades-ca
Funcions: Fotos d'artista (retrat de Deezer o Wikipédia, circular, guardades un sol cop) a Biblioteca → Artistes; botó «Ordenar per tempo» a la cua de reproducció; anàlisi de BPM i tonalitat amb un binari propi en Rust, guardat per cançó
Millores: El resolvedor de casa es pregunta PRIMER a la cadena de respaldo, abans que SoundCloud i les alternatives de YouTube, per no perdre temps quan YouTube estrangula la IP del servidor
Correccions: —
```

## 2.1.69 - Dos fallos graves que se colaron en producción

Uno hacía que la canción NO pasara a la siguiente sola (había que darle al
botón) y el otro hacía imposible anunciar el resolvedor de casa, así que
YouTube estrangulaba la IP del servidor y la música se paraba.

- La función se llama `siguienteAutomatico` (con o) y se llamaba
  `siguienteAutomatica` (con a): al acabar una canción el navegador se
  encontraba con una función que no existe.
- La ruta que anuncia el resolvedor de casa escribía
  `fuentes._CASA_NO_RESPONDE` y `fuentes._CASA_FALLOS`, que no están en
  `fuentes` sino en el servidor: eso reventaba con AttributeError y el proxy
  contestaba 502, así que el Mac nunca conseguía registrar su dirección.

```novedades-es
Funciones: —
Mejoras: —
Correcciones: Al acabar una canción no pasaba a la siguiente porque la función `siguienteAutomatico` se llamaba con una erre de más (`siguienteAutomatica`); y el resolvedor de casa no podía anunciar su dirección porque la ruta escribía `fuentes._CASA_NO_RESPONDE` / `fuentes._CASA_FALLOS`, que no existen en `fuentes` (están en el servidor): el AttributeError dejaba el servidor en 502 y la música se paraba por estrangulamiento
```

```novedades-ca
Funcions: —
Millores: —
Correccions: En acabar una cançó no passava a la següent perquè la funció `siguienteAutomatico` es cridava amb una erra de més (`siguienteAutomatica`); i el resolvedor de casa no podia anunciar la seva adreça perquè la ruta escrivia `fuentes._CASA_NO_RESPONDE` / `fuentes._CASA_FALLOS`, que no existeixen a `fuentes` (són al servidor): l'AttributeError deixava el servidor en 502 i la música es parava per estrangulament
```

## 2.1.68 - Arreglo: la biblioteca salía vacía al abrir la app

```novedades-es
Funciones: —
Mejoras: Las fotos de los artistas en Biblioteca salen en CÍRCULO y más pequeñas, estilo Spotify: el `<span>` de la foto no tenía `display: block`, así que la caja se colapsaba y la imagen se salía a su tamaño natural (un cuadradón enorme). También se corrigen tres textos en catalán: «Obras la festa» → «Obres la festa i els altres hi afegeixen…» (el verbo estaba en español y faltaba el «hi») y «no es omplen» → «no s'omplen» (apóstrofe ante vocal)
Correcciones: Al abrir la app la biblioteca se quedaba vacía sin mostrar ningún aviso: las funciones del resolvedor de casa se habían declarado dentro de un `if` y `entrar()` no las alcanzaba (error «casaEstado is not defined» que el `catch` se tragaba en silencio); movidas fuera del `if`, la biblioteca, los favoritos y el historial vuelven a pintarse al entrar
Correcciones: El calendario de escucha se paraba en el ÚLTIMO DÍA CON MÚSICA en lugar de llegar hasta hoy, así que si hacía semanas que no escuchabas nada no se veía el mes en curso («aquí solo hay el calendario de octubre»); ahora la ventana son las 8 últimas semanas contadas desde hoy y los días sin música salen vacíos, como dice la leyenda
```

```novedades-ca
Funcions: —
Millores: Les fotos dels artistes a Biblioteca surten en CERCLE i més petites, estil Spotify: el `<span>` de la foto no tenia `display: block`, així que la caixa es col·lapsava i la imatge sortia a la seva mida natural (un quadrat enorme). També es corregeixen tres textos en català: «Obras la festa» → «Obres la festa i els altres hi afegeixen…» (el verb estava en espanyol i faltava el «hi») i «no es omplen» → «no s'omplen» (apòstrof davant vocal)
Correccions: En obrir l'app la biblioteca es quedava buida sense mostrar cap avís: les funcions del resolvedor de casa s'havien declarat dins d'un `if` i `entrar()` no les abastava («casaEstado is not defined», que el `catch` s'empassava en silenci); mogudes fora del `if`, la biblioteca, els preferits i l'historial tornen a pintar-se en entrar
Correccions: El calendari d'escolta es parava en l'ÚLTIM DIA AMB MÚSICA en lloc d'arribar fins avui, així que si feia setmanes que no escoltaves res no es veia el mes en curs («aquí solo hay el calendario de octubre»); ara la finestra són les 8 últimes setmanes comptades des d'avui i els dies sense música surten buits, com diu la llegenda
```

## 2.1.67 - La letra, también escuchando (pestaña «Letra»)

Hasta ahora la letra sincronizada solo se veía dentro del Karaoke. Ahora hay
una pestaña nueva, «Letra» (junto a Carátula), para verla mientras escuchas:
va resaltando la línea que suena, igual que en las apps grandes.

- La caja de letra se MUDA entre el karaoke y la pestaña nueva: hay una sola
  en todo el documento, así que no se duplica el texto ni se pierde el estado.
- El fondo (portada tenue + velo oscuro) viaja con ella, así el texto siempre
  se lee.
- La letra sigue siendo la misma de siempre: LRCLIB con tiempos, respaldo en
  lyrics.ovh y alineación en el aparato.
- Nada de esto toca el servidor: es solo la pantalla de escucha.

```novedades-es
Funciones: Pestaña «Letra» en la pantalla de escucha: la letra sincronizada con la canción, resaltando la línea que suena, también mientras solo escuchas
Mejoras: La caja de letra se comparte entre Karaoke y la pestaña Letra (un solo nodo, sin duplicar) y lleva su fondo para que el texto se lea siempre
Correcciones: —
```

```novedades-ca
Funcions: Pestanya «Lletra» a la pantalla d'escolta: la lletra sincronitzada amb la cançó, ressaltant la línia que sona, també mentre només escoltes
Millores: La capsa de lletra es comparteix entre Karaoke i la pestanya Lletra (un sol node, sense duplicar) i porta el seu fons perquè el text es llegeixi sempre
Correccions: —
```

## 2.1.66 - La ruta del resolvedor, completa (era a trozos)

Al mover la ruta `/api/resolver-casa-auto` para que no pidiera sesión, solo
moví la primera mitad: el resto (guardar la dirección y avisar) seguía detrás
del filtro. Por eso con clave mala decía «clave no válida», pero con la buena
se quedaba en «sesión no válida».

- La ruta entera (comprobar clave → guardar → responder) está ahora junta y
  **antes** del filtro de sesión.
- Probado con curl: clave mala → 403; clave buena → «guardado».

```novedades-es
Funciones: —
Mejoras: El aviso automático del resolvedor de casa va completo: comprueba la clave, guarda la dirección y responde en una sola pasada
Correcciones: Con la clave correcta el resolvedor seguía recibiendo «sesión no válida» porque solo se había movido la mitad de la ruta
```

```novedades-ca
Funcions: —
Millores: L'avís automàtic del resolvedor de casa va complet: comprova la clau, desa l'adreça i respon en una sola passada
Correccions: Amb la clau correcta el resolvedor seguia rebent «sessió no vàlida» perquè només s'havia mogut la meitat de la ruta
```

## 2.1.65 - La clave de autoarranque SÍ se guarda (y la versión, en el HTML)

Dos fallos reales de ayer por la noche, encontrados probando de verdad:

- Al darle a «Guardar» en el panel del resolvedor de casa se guardaban la
  dirección y el token, pero **no la clave de autoarranque**: por eso el Mac
  recibía «clave no válida». Ahora se guarda (si el campo viene vacío, se
  respeta la que hubiera).
- El número de versión va **escrito en el HTML** que sirve el servidor, así
  que ya no puede quedarse en «v—» aunque el navegador tenga código guardado.
- Textos en catalán corregidos: «Convidats» y «codis d'invitació» (antes
  «Convitats», «convitació»).

```novedades-es
Funciones: —
Mejoras: El resolvedor de casa queda automático de verdad: la clave de autoarranque se guarda y el túnel se actualiza solo cada vez que enciendes el Mac
Correcciones: «clave no válida» al registrar el resolvedor porque la clave no se guardaba; y la versión ya no se queda en «v—» porque la escribe el servidor en el HTML
```

```novedades-ca
Funcions: —
Millores: El resolvedor de casa queda automàtic de veritat: la clau d'autoarrencada es desa i el túnel s'actualitza tot sol cada vegada que encens el Mac
Correccions: «clau no vàlida» en registrar el resolvedor perquè la clau no es desava; i la versió ja no es queda a «v—» perquè l'escriu el servidor a l'HTML
```

## 2.1.64 - La versión va ESCRITA en el HTML (no depende del JavaScript)

Tercer y último intento para el «v—». Ahora el número de versión lo escribe el
servidor **dentro del HTML**, así que sale bien aunque el navegador tenga
guardado código viejo: no depende de nada más.

```novedades-es
Funciones: —
Mejoras: El número de versión viene incrustado en el HTML que sirve el servidor, así no puede quedarse en «v—» aunque el navegador tenga código guardado
Correcciones: La versión seguía saliendo «v—» en algunos navegadores
```

```novedades-ca
Funcions: —
Millores: El número de versió ve incrustat a l'HTML que serveix el servidor, així no pot quedar-se a «v—» encara que el navegador tingui codi guardat
Correccions: La versió seguia sortint «v—» en alguns navegadors
```

## 2.1.63 - El autoarranque del resolvedor YA funciona (ruta pública)

El aviso automático fallaba con «sesión no válida»: la ruta nueva se había
colocado DESPUÉS del filtro que exige sesión, y esa ruta es pública (se abre
con la clave de autoarranque, no con el login).

- La ruta `/api/resolver-casa-auto` va ahora **antes** del filtro, donde están
  las públicas.
- Con la clave válida, escribe la dirección del túnel y el token. Sin clave,
  no cambia nada (403).
- Probado con curl: con clave mala → 403; con la buena → «guardado».

```novedades-es
Funciones: —
Mejoras: El resolvedor de casa se anuncia solo al servidor sin necesidad de sesión: la clave de autoarranque es la que abre la puerta
Correcciones: «sesión no válida» al intentar registrar el túnel automáticamente: la ruta estaba después del filtro que exige sesión
```

```novedades-ca
Funcions: —
Millores: El resolvedor de casa s'anuncia tot sol al servidor sense necessitat de sessió: la clau d'autoarrencada és la que obre la porta
Correccions: «sessió no vàlida» en intentar registrar el túnel automàticament: la ruta estava després del filtre que exigeix sessió
```

## 2.1.62 - El resolvedor de casa se pone SOLO al encender el Mac

Albert (07/12/2026): «¿no hay nada que se pueda hacer automático, en segundo
plano?». Sí, y ya está.

- **Nueva clave de autoarranque** (Admin → Sistema → Resolvedor de casa): un
  texto largo y secreto que solo saben el panel y tu Mac.
- **Ruta nueva** `/api/resolver-casa-auto`: con esa clave, el programa del Mac
  le escribe al servidor la dirección nueva del túnel él solo. Sin clave
  válida no se cambia nada.
- **Instalador de autoarranque**: `utilidades/instalar-autoarranque-casa.sh`
  deja el resolvedor en el autoarranque de macOS (launchd): **cada vez que
  enciendas el Mac** arranca el resolvedor, abre el túnel y avisa al
  servidor. En segundo plano, sin terminal abierta ni copiar nada.
- `utilidades/quitar-autoarranque-casa.sh` lo desinstala si algún día quieres.
- Y si el Mac está apagado, la música no se vuelve lenta (2.1.61): no se
  insiste con el resolvedor.

```novedades-es
Funciones: El resolvedor de casa arranca solo al encender el Mac (launchd) y actualiza él solo la dirección del túnel en el servidor, con una clave de autoarranque
Mejoras: Nada que configurar a mano después de la primera vez: enciendes el Mac y el resolvedor de casa queda funcionando en segundo plano
Correcciones: Si el resolvedor no contesta, ya no se insiste en cada canción
```

```novedades-ca
Funcions: El resolvedor de casa arrenca sol en encendre el Mac (launchd) i actualitza tot sol l'adreça del túnel al servidor, amb una clau d'autoarrencada
Millores: Res per configurar a mà després de la primera vegada: encens el Mac i el resolvedor de casa queda funcionant en segon pla
Correccions: Si el resolvedor no contesta, ja no s'insisteix en cada cançó
```

## 2.1.61 - El resolvedor de casa no estorba cuando está apagado

Si el resolvedor de casa no contesta (Mac apagado, túnel cerrado), el servidor
le seguía preguntando en cada canción y se pasaba hasta 40 segundos esperando.

- **No se insiste**: si falla dos veces seguidas, no se vuelve a preguntar
  hasta dentro de 10 minutos (y vuelve a intentarlo solo, sin tocar nada).
- El timeout baja a 25 s.
- Mientras tanto, la cadena de respaldo sigue igual: SoundCloud, Innertube,
  archive.org y la audición de 30 s.

```novedades-es
Funciones: —
Mejoras: Si el resolvedor de casa está apagado, la música no se vuelve lenta: se deja de preguntar durante 10 minutos y se reintenta solo
Correcciones: Con el resolvedor apagado, cada canción esperaba hasta 40 segundos antes de rendirse
```

```novedades-ca
Funcions: —
Millores: Si el resolvedor de casa està apagat, la música no es torna lenta: es deixa de preguntar durant 10 minuts i es reintenta sol
Correccions: Amb el resolvedor apagat, cada cançó esperava fins a 40 segons abans de rendir-se
```

## 2.1.60 - El service worker se actualiza AL INSTANTE

Segunda parte del «v—» (Albert, 07/12/2026: probado en el móvil y en el Mac).

El arreglo del 2.1.59 (código por red primero) estaba bien, pero el service
worker **nuevo no llegaba a instalarse**: el navegador solo comprueba si hay
una versión nueva cada 24 horas.

- Ahora se registra con la **versión en la dirección** (`sw.js?v=2.1.60`), que
  es como «un service worker nuevo»: el navegador lo instala al abrir la app.
- Y se le llama `update()` al cargar, por si acaso.
- Si aun así se quedara colgado, se arregla borrando los datos del sitio web
  (Safari: Ajustes → Safari → Avanzado → Datos de sitios web; Chrome: borrar
  datos del sitio).

```novedades-es
Funciones: —
Mejoras: El service worker se sustituye al momento al abrir la app, sin esperar 24 horas ni borrar datos del navegador
Correcciones: La versión seguía saliendo «v—» porque el service worker antiguo seguía instalado y sirviendo el app.js guardado
```

```novedades-ca
Funcions: —
Millores: El service worker se substitueix al moment en obrir l'app, sense esperar 24 hores ni esborrar dades del navegador
Correccions: La versió seguia sortint «v—» perquè el service worker antic seguia instal·lat i servint l'app.js guardat
```

## 2.1.59 - El service worker ya NO sirve código viejo (aviso «v—» arreglado)

Albert (07/12/2026): «mira la versión de soundds» → salía «v—».

**Causa**: el service worker guardaba los `.js` con «caché primero». Las URLs
llevan la versión (`?v=`), pero la copia vieja de ESA misma URL se quedaba en
la caché y la seguía sirviendo para siempre: los arreglos nuevos no llegaban a
nadie (y los elementos nuevos del HTML se quedaban con su texto por defecto).

**Arreglo**: el código (`.js` y `.css`) va ahora por **red primero** y la caché
solo es el respaldo sin conexión. Las imágenes siguen por caché (pesan y no
cambian).

```novedades-es
Funciones: —
Mejoras: El código de la app se baja siempre de la red cuando hay conexión: los arreglos nuevos llegan en cuanto reinicias el servidor, sin depender de la caché del navegador
Correcciones: La versión se quedaba en «v—» y no se veían los elementos nuevos, porque el service worker servía un app.js antiguo guardado en caché
```

```novedades-ca
Funcions: —
Millores: El codi de l'app es baixa sempre de la xarxa quan hi ha connexió: els arregls nous arriben així que reinicies el servidor, sense dependre de la memòria cau del navegador
Correccions: La versió es quedava a «v—» i no es veien els elements nous, perquè el service worker servia un app.js antic guardat a la memòria cau
```

## 2.1.58 - Pódcasts: la opción estaba escondida

Albert (07/12/2026): «¿dónde está la opción de pódcasts? no lo encuentro».

La fila de **Pódcasts** en la hoja del «+» estaba oculta hasta tener algún
pódcast suscrito, así que no había manera de añadir el primero. Ahora está
**siempre visible**.

```novedades-es
Funciones: —
Mejoras: La sección de Pódcasts se ve siempre en la hoja del «+», incluso antes de tener ninguno
Correcciones: No se podía encontrar la opción de Pódcasts: la fila estaba oculta hasta tener alguno suscrito
```

```novedades-ca
Funcions: —
Millores: La secció de Pòdcasts es veu sempre al full del «+», fins i tot abans de tenir-ne cap
Correccions: No es podia trobar l'opció de Pòdcasts: la fila estava oculta fins a tenir-ne cap subscrit
```

## 2.1.57 - Pódcasts: 30 segundos y descarga sin conexión

Las dos mejoras que faltaban en los pódcasts (Albert, 07/12/2026).

- **⟲30 / 30⟫** en cada episodio: el salto de 30 segundos de toda la vida,
  también mientras suena.
- **⬇ Descargar** el episodio para oírlo sin conexión: se guarda en el
  dispositivo (IndexedDB, el mismo sitio que las canciones) y se marca con ✓.
  Al darle otra vez al episodio descargado, suena **del dispositivo** aunque
  no tengas red (comprobado: el audio pasa a `blob:`).
- El botón muestra el progreso de la descarga y vuelve a ⬇ si falla.

```novedades-es
Funciones: Los episodios de pódcast se pueden saltar 30 segundos adelante y atrás, y descargar para escucharlos sin conexión
Mejoras: Un episodio descargado suena desde el dispositivo (blob local) aunque no haya red
Correcciones: —
```

```novedades-ca
Funcions: Els episodis de pòdcast es poden saltar 30 segons endavant i enrere, i descarregar per escoltar-los sense connexió
Millores: Un episodi descarregat sona des del dispositiu (blob local) encara que no hi hagi xarxa
Correccions: —
```

## 2.1.56 - «1 cançó», no «1 cançons»

Detalle de texto que se veía en Vibraciones (y también en Biblioteca y
Pódcasts): los contadores no distinguían singular de plural.

- «Pop · 1 cançons» → ahora **«1 cançó»** (y en castellano, «1 canción»).
- Se aplica en los tres sitios donde se cuentan cosas: Vibraciones, las
  tarjetas de listas/artistas de Biblioteca y el recuento de episodios
  nuevos de los pódcasts.

```novedades-es
Funciones: —
Mejoras: Los contadores distinguen singular y plural («1 canción» en vez de «1 canciones») en Vibraciones, Biblioteca y Pódcasts
Correcciones: —
```

```novedades-ca
Funcions: —
Millores: Els comptadors distingeixen singular i plural («1 cançó» en lloc de «1 cançons») a Vibracions, Biblioteca i Pòdcasts
Correccions: —
```

## 2.1.55 - Los GÉNEROS, por artista (no canción por canción)

Albert (07/12/2026): «es imposible que haya tantas sin género». Tenía razón en
el fondo: casi todas venían de YouTube sin género. El problema era el CAMINO:
buscábamos canción por canción y muchas no coincidian (o salian ambiguas).

- **Vía nueva: el género del ARTISTA** (catálogo de Apple). Es **una consulta
  por artista**, así que rellena TODAS sus canciones de golpe: una biblioteca
  de 500 canciones se resuelve con unas pocas decenas de consultas.
- **Sin inventar**: solo se pone si el nombre del artista **coincide de
  verdad** (sin acentos ni mayúsculas). Si Apple no lo sabe, se queda vacío.
- Se aplica automáticamente dentro de «Completar metadatos», como último
  recurso cuando la canción por sí sola no da género.
- Arreglado de paso: si no había candidatas, el ayudado se saltaba la canción
  sin probar el artista.

Comprobado con datos reales: «Coldplay → Alternative», «Sopa de Cabra → Rock»,
«Rosalía → Pop», y un artista inexistente no da nada.

```novedades-es
Funciones: Los géneros se rellenan por artista (una consulta por artista, no por canción), con coincidencia estricta de nombre para no colar géneros de otros artistas
Mejoras: «Completar metadatos» ahora también prueba el género del artista cuando la canción no lo da
Correcciones: Si una canción no tenía candidatas en las fuentes, se saltaba sin probar la vía del artista
```

```novedades-ca
Funcions: Els gèneres s'omplen per artista (una consulta per artista, no per cançó), amb coincidència estricta de nom per no colar gèneres d'altres artistes
Millores: «Completar metadades» ara també prova el gènere de l'artista quan la cançó no el dóna
Correccions: Si una cançó no tenia candidates a les fonts, es saltava sense provar la via de l'artista
```

## 2.1.54 - «Completar metadatos»: que no se pare antes de tiempo

Dos correcciones de la versión anterior, vistas por Albert (07/12/2026).

- **El trabajo no se paraba en la primera tanda**: si las primeras 25
  canciones eran todas «sin coincidencia», dejaba el resto sin probar. Ahora
  hace falta **tres tandas seguidas** sin completar nada para darse cuenta de
  que lo que queda no se puede completar.
- **El mensaje final decía «no hay nada que cambiar»** cuando en realidad no
  se había podido completar ninguna. Ahora lo dice claro: «Ninguna de las
  revisadas se pudo completar: N ambiguas y M sin coincidencia».

```novedades-es
Funciones: —
Mejoras: El completado de metadatos ya no se para en la primera tanda sin resultados: hace falta que tres seguidas no completen nada para concluir
Correcciones: «No hay nada que cambiar» salía también cuando ninguna canción se había podido completar; ahora se explica qué ha pasado
```

```novedades-ca
Funcions: —
Millores: El completat de metadades ja no es para en la primera tanda sense resultats: cal que tres seguides no completin res per concloure
Correccions: «No hi ha res per canviar» sortia també quan cap cançó s'havia pogut completar; ara s'explica què ha passat
```

## 2.1.53 — «Completar metadatos» lo hace el servidor solo

Albert (07/12/2026, viendo la pantalla): «lleva mucho aquí». Tenía razón: el
recorrido entero lo hacía el NAVEGADOR, tanda a tanda, y si cerrabas la
pestaña se paraba.

- **Botón nuevo**: *Completar todo en el servidor*. Le das una vez y el
  servidor sigue con su propia conexión a la base: puedes cerrar la app,
  irte, apagar el móvil… él termina.
- **Avance en vivo**: cuántas revisadas, completadas y cuántas quedan, con
  botón de **Parar** si te arrepientes.
- **Ya no se queda dando vueltas**: si una tanda entera no completa nada, es
  que las que faltan no se pueden completar (ambiguas o sin coincidencia) y
  el trabajo para con un aviso honesto, en vez de reintentarlas para siempre.
- La vista previa («Veure què canviaria») sigue igual: no escribe nada.

```novedades-es
Funciones: «Completar todo en el servidor»: rellena los metadatos de toda la biblioteca en segundo plano, con avance en vivo y botón de parar, sin depender del navegador
Mejoras: El trabajo para cuando una tanda no completa nada (las que quedan no se pueden completar) en vez de reintentar sin parar
Correcciones: Antes, cerrar la pestaña dejaba el trabajo a medias
```

```novedades-ca
Funcions: «Completar-ho tot al servidor»: omple les metadades de tota la biblioteca en segon pla, amb avenç en viu i botó d'aturar, sense dependre del navegador
Millores: El treball para quan una tanda no completa res (les que queden no es poden completar) en comptes de reintentar sense parar
Correccions: Abans, tancar la pestanya deixava el treball a mitges
```

## 2.1.52 — El resolvedor de casa (listo para cuando lo quieras usar)

El plan que hablamos: cuando el servidor está estrangulado por YouTube, se le
puede pedir la dirección del audio a **un ordenador de tu casa** (IP
residencial). Gratis, y sin instalar nada en el Mac.

- **Nuevo**: `utilidades/resolvedor-casa.py` (un programa pequeño que solo
  resuelve, con el yt-dlp que ya viaja en el paquete) y
  `utilidades/arrancar-resolvedor-casa.sh`, que lo arranca, abre el **túnel
  gratuito de Cloudflare** y te da la dirección para pegarla.
- **Nuevo panel**: Admin → Sistema → **«Resolvedor de casa»**: dirección,
  token, botón de probar y de quitar. Se guarda en la configuración privada
  del servidor (nunca en el código ni en GitHub) y **surtе efecto sin
  reiniciar**.
- **En la cadena de respaldo**: se pregunta a casa **antes** de la audición de
  30 segundos, solo cuando todo lo demás ha fallado. Si no está configurado,
  no se usa y no pasa nada.
- Todo protegido con **token largo** y con prioridad baja en el Mac: un
  trabajo a la vez, nunca le quita CPU a lo que hagas.
- Prueba nueva: `tests/test_resolvedor_casa.py` (con un sirviente de mentira
  en 127.0.0.1: sin red, sin Mac encendido).

**Aviso honesto de hoy**: YouTube ahora también estrangula desde IPs
residenciales a ratos (probado desde tu Mac: a mediodía daba audio completo y
a las 22:00 caía a la audición de 30 s). El resolvedor de casa es un arma
más, no una garantía: cuando YouTube deja, da el audio entero.

```novedades-es
Funciones: Resolvedor de casa opcional (Admin → Sistema): un programa en el Mac resuelve el audio cuando el servidor está estrangulado, con túnel gratuito de Cloudflare y token; se activa sin reiniciar
Mejoras: La cadena de respaldo pregunta a casa antes de rendirse a la audición de 30 segundos
Correcciones: —
```

```novedades-ca
Funcions: Resolvedor de casa opcional (Admin → Sistema): un programa al Mac resol l'àudio quan el servidor està estrangulat, amb túnel gratuït de Cloudflare i token; s'activa sense reiniciar
Millores: La cadena de respal demana a casa abans de rendir-se a l'audió de 30 segons
Correccions: —
```

## 2.1.51 — PÓDCASTS (y IPv4 forzada para el motor)

La sección que faltaba: **pódcasts**.

- **Buscar**: por nombre en el catálogo de Apple (gratis, sin cuenta), o Pegar
  la dirección del feed si la tienes (`/api/podcasts/buscar`).
- **Suscribirse**: se lee el feed y se guardan los episodios. Si ya lo tenías,
  no se duplica (`/api/podcasts`).
- **Escuchar**: el audio se **transmite** desde el servidor del pódcast
  (nuevo fuente «podcast» en el motor): **no ocupa disco**. Con la duración
  real del feed.
- **Seguir por donde ibas**: la posición se guarda sola mientras suenas
  (cada 15 s) y se reanuda al abrir el episodio. También puedes **marcarlo
  como escuchado**.
- **Estadística honesta**: «nuevos» por pódcast y cuántos episodios tiene.
- Los episodios se refrescan solos (como mucho una vez cada 10 min).

Y una medida más contra el estrangulamiento: las peticiones a YouTube van
**por IPv4** (las IPv6 de centros de datos salen peor tratadas).

El lector de feeds es nuevo (`motor/podcasts.py`) y tiene su prueba
(`tests/test_podcasts.py`, con feeds RSS y Atom de mentira: sin red).

```novedades-es
Funciones: Pódcasts: buscar por nombre, suscribirse por dirección, escuchar con la duración real, seguir por donde ibas y marcar como escuchado; el audio se transmite y no ocupa disco
Mejoras: Las peticiones a YouTube van por IPv4 (las IPv6 de centros de datos salen peor tratadas por el estrangulamiento)
Correcciones: El reanudar de una ficha remota empezaba siempre en 0 (las fichas que no son de la biblioteca no sabían reanudar)
```

```novedades-ca
Funcions: Pòdcasts: cercar per nom, subscriure's per adreça, escoltar amb la durada real, seguir per on anaves i marcar com escoltat; l'àudio es transmet i no ocupa disc
Millores: Les peticions a YouTube van per IPv4 (les IPv6 de centres de dades surten pitjor tractades per l'estrangulament)
Correccions: El reprendre d'una fitxa remota començava sempre en 0 (les fitxes que no són de la biblioteca no sabien reprendre)
```

## 2.1.49 — Cuando YouTube estrangula, se deja de insistir

Albert (06/12/2026, 13:22): el aviso rojo y el correo de alarma avisaron de
que **YouTube está estrangulando la IP del servidor** (3 fallos en una hora).
La música sonaba igual por los motores de respaldo, pero cada canción se pasaba
decenas de segundos intentando YouTube antes de rendirse.

- **Atajo de estrangulamiento**: con varios fallos de YouTube seguidos, las
  siguientes canciones van **directas a la cadena de respaldo** (SoundCloud →
  archive.org → audición de 30 s) durante 5 minutos, y se vuelve a probar
  YouTube cuando toca. Se mide desde el propio motor (`motor/fuentes.py`), con
  prueba nueva (`tests/test_estrangulamiento.py`).
- Nada cambia cuando YouTube va bien: se intenta igual que siempre.

El aviso rojo y el correo siguen ahí, y ahora sí sirven para algo: **avisan de
que las canciones pueden sonar por respaldo** mientras dure.

```novedades-es
Funciones: —
Mejoras: Cuando YouTube estrangula la IP del servidor, las canciones ya no pierden decenas de segundos en intentos inútiles: se va directo al respaldo y se reintenta YouTube a los pocos minutos
Correcciones: —
```

```novedades-ca
Funcions: —
Millores: Quan YouTube estrangula la IP del servidor, les cançons ja no perden desenes de segons en intents inútils: es va directe al respal i es torna a provar YouTube als pocs minuts
Correccions: —
```

## 2.1.48 — Géneros de verdad (y la subida de música, por fin conectada)

Albert (06/12/2026): «vamos con los Hash/géneros». Las canciones no tenían
género, así que «Vibraciones» solo podía enseñar los ambientes. Ya no.

- **El buscador sabe el género**: iTunes lo da en su respuesta y Deezer con una
  consulta al álbum (solo cuando hace falta, para no frenar las búsquedas).
  Nunca se inventa: si ninguna fuente lo dice, se queda vacío.
- **«Completar les metadades» también rellena el género** (y ahora **«Aplicar»
  recorre TODAS** las canciones que faltan, de 100 en 100: antes había que
  darle al botón decenas de veces).
- **La lista de «Ver qué cambiaría» dice también el género**, canción por
  canción: «s'ompliria: àlbum, gènere · deezer».
- **Subir música desde Administración funcionaba a medias**: el HTML tenía la
  zona de subida y el formulario, y el servidor su endpoint, pero **nada los
  conectaba**: la pestaña «Música» no hacía nada. Ahora se sube (elegir
  ficheros o soltarlos), con **género y año a mano**, el nombre
  «Artista - Título.mp3» se separa solo y la biblioteca se refresca al
  terminar.

```novedades-es
Funciones: Los géneros ya se pueden poner y sacar de las fuentes (iTunes y Deezer); «Aplicar» completa la biblioteca entera de una vez; y subir música desde Administración funciona, con género y año
Mejoras: «Ver qué cambiaría» lista también el género que se rellenaría en cada canción
Correcciones: La pestaña «Música» de Administración no hacía nada al pulsarla: su formulario y su endpoint nunca estuvieron conectados
```

```novedades-ca
Funcions: Els gèneres ja es poden posar i treure de les fonts (iTunes i Deezer); «Aplicar» completa tota la biblioteca d'una vegada; i pujar música des d'Administració funciona, amb gènere i any
Millores: «Veure què canviaria» llista també el gènere que s'ompliria a cada cançó
Correccions: La pestanya «Música» d'Administració no feia res en prémer-la: el seu formulari i el seu endpoint mai van estar connectats
```

## 2.1.47 — Experience, Karaoke y «Amb els teus» se pasan a la v3

Con esto **todas las pantallas** llevan el sistema visual nuevo.

- **Experience**: los ambientes en tarjetas grandes con su foto, en dos
  columnas; el elegido se marca con un **aro rosa y un ✓**, y la barra de
  «estás en…» va en rosa. Los botones de ajuste son píldoras.
- **Amb els teus** (salas y modo fiesta): paneles como tarjetas redondeadas,
  botones principales con el degradado rosa → violeta y campos redondos.
- **Karaoke** (en el reproductor): pestañas y botones tipo píldora, la letra
  en su tarjeta translúcida, el marcador de puntos con degradado y el afinador
  con la aguja en rosa.

Nada de lógica tocada: solo color, esquinas y botones (`css/v3.css`).

```novedades-es
Funciones: —
Mejoras: Experience, Karaoke y «Amb els teus» usan el sistema visual v3: ambientes en tarjetas con foto y marca rosa en el elegido, paneles redondeados, botones píldora y letra del karaoke en tarjeta
Correcciones: —
```

```novedades-ca
Funcions: —
Millores: Experience, Karaoke i «Amb els teus» usen el sistema visual v3: ambients en targetes amb foto i marca rosa a l'escollit, panells arrodonits, botons píndola i lletra del karaoke en targeta
Correccions: —
```

## 2.1.46 — yt-dlp actualizado de verdad (2026.12.02 → 2026.12.06)

La alarma roja decía la verdad: **reiniciar el servidor no actualiza yt-dlp**,
porque yt-dlp viaja **vendido dentro del paquete** (`motor/yt_dlp/`). Ahora se
actualiza el paquete y con él el motor.

- **yt-dlp 2026.12.06**, comprobado: resuelve audio de YouTube igual que antes
  (verificado con una canción real: `resolver ok: True`).
- **Se ha vuelto a aplicar el arreglo local**: el extractor Shahid (que llevaba
  incrustada una clave de API de un tercero) sigue FUERA. Se ha comprobado que
  no queda ni una referencia a Shahid en el paquete.
- Documentado el procedimiento: al actualizar yt-dlp hay que repetir ese
  arreglo, o la clave de otro vuelve al paquete (`docs/PROBLEMAS-Y-SOLUCIONES.md`).

La alarma debería ponerse en verde en cuanto reinicies el servidor.

```novedades-es
Funciones: —
Mejoras: Motor de resolución actualizado a yt-dlp 2026.12.06 (las canciones de YouTube siguen sonando aunque cambien las reglas), manteniendo fuera el extractor Shahid con la clave ajena
Correcciones: La alarma avisaba de una versión más nueva y no se actualizaba: yt-dlp viaja dentro del paquete, así que solo cambiaba al publicar una versión nueva
```

```novedades-ca
Funcions: —
Millores: Motor de resolució actualitzat a yt-dlp 2026.12.06 (les cançons de YouTube segueixen sonant encara que canviïn les regles), mantenint fora l'extractor Shahid amb la clau aliena
Correccions: L'alarma avisava d'una versió més nova i no s'actualitzava: yt-dlp viatja dins del paquet, així que només canviava en publicar una versió nova
```

## 2.1.45 — «¿qué cambiará de qué?»: los avisos se explican

Albert (06/12/2026): el aviso rojo del motor y el botón «Ver qué cambiaría»
no se entendían. Ahora sí.

- **«Ver qué cambiaría»** (metadatos) ya no enseña solo números: **lista canción
  por canción** qué campos se rellenarían (álbum, portada, duración, artista) y
  de qué fuente salen, antes de escribir nada. La ayuda de la tarjeta dice
  también qué puede cambiar: solo lo que esté **vacío**; lo que ya tienes
  puesto no se toca.
- **El aviso del motor de resolución (yt-dlp)** explica de qué habla: es el
  programa con el que se baja el audio de YouTube, una versión nueva significa
  que las canciones siguen sonando aunque YouTube cambie las reglas, **no
  cambia nada de tu música ni de tus listas** y se actualiza solo al reiniciar
  el servidor con el paquete nuevo.
- El aviso de estrangulamiento aclara que **no se pierde ninguna canción**:
  suena la audición de 30 segundos y vuelve la completa en cuanto se puede.

```novedades-es
Funciones: «Ver qué cambiaría» lista canción por canción qué campos se rellenarían (álbum, portada, duración, artista) y de qué fuente salen
Mejoras: El aviso del motor de resolución explica qué es yt-dlp, qué cambia (nada de tu música) y cuándo se actualiza; y el aviso de estrangulamiento dice que no se pierde ninguna canción
Correcciones: —
```

```novedades-ca
Funcions: «Veure què canviaria» llista cançó per cançó quins camps s’omplirien (àlbum, portada, durada, artista) i de quina font surten
Millores: L’avís del motor de resolució explica què és yt-dlp, què canvia (res de la teva música) i quan s’actualitza; i l’avís d’estrangulament diu que no es perd cap cançó
Correccions: —
```

## 2.1.44 — el Shazam y los enlaces, a la vista (y los nombres en catalán)

Albert (06/12/2026, madrugada): «¿está el shazam nuestro? y lo de los enlaces
de las listas?». Las dos cosas existían, pero habían quedado **enterradas al
final** de la pantalla de Buscar y de la de listas.

- **Buscar**: dos cuadrados nuevos al principio de *Vibraciones*:
  **«¿Qué suena?»** (nuestro Shazam: escucha 8 segundos por el micro y dice la
  canción) y **«Pegar un enlace»** (Spotify, YouTube, Deezer, Apple Music).
  Son los paneles de siempre; el cuadrado los baja y los abre.
- **Biblioteca → Llistes**: cada lista lleva su botón de **compartir**, que
  abre la pantalla de listas con esa lista abierta, que es donde vive el
  reparto por correo (y se ve con quién está compartida).
- **Los nombres de ambiente volvían a salir en español** (fiesta,
  concentración…): usaban una clave de traducción que no existe. Ahora usan la
  buena (`experience.act.*`) y salen en catalán: Festa, Concentració, Estudi…

```novedades-es
Funciones: Buscar estrena dos accesos directos a la vista: «¿Qué suena?» (reconoce la canción por el micro) y «Pegar un enlace»; y cada lista de la Biblioteca tiene su botón de compartir
Mejoras: Los nombres de los ambientes ya no salen en español cuando la app está en catalán (usaban una clave inexistente y caían al nombre crudo)
Correcciones: —
```

```novedades-ca
Funcions: Cerca estrena dos accessos directes a la vista: «Què sona?» (reconeix la cançó pel micròfon) i «Enganxar un enllaç»; i cada llista de la Biblioteca té el seu botó de compartir
Millores: Els noms dels ambients ja no surten en castellà quan l'app està en català (feien servir una clau inexistent i queien al nom cru)
Correccions: —
```

## 2.1.43 — v3: las 4 pantallas que quedaban, y el «play» más rápido

Y sin datos NO se inventa nada: si la memoria musical todavía no tiene
suficiente, las Estadísticas lo dicen y ofrecen **empezar de cero** (el
reinicio de siempre), en vez de enseñar números que no significan nada.

Las cuatro pantallas que quedaban pasan al sistema visual nuevo **sin tocar
su lógica**: llevan la clase `v3-pantalla` en el HTML y el CSS de `css/v3.css`
hace el resto. Quitar la clase y vuelven a como estaban.

Y la lentitud al dar play, que se iba en el **resolver**: **memoria
corta de 10 minutos** en el servidor. Volver a poner una canción que acabas
de oír ya no espera 5-6 segundos: sale de la memoria. La primera vez de cada
canción sigue resolviéndose igual (es lo que tarda de verdad), y si una
dirección guardada caduca, la app reintenta sola como hasta ahora.

- Títulos grandes y en negrita, secciones con su cuadradito de color.
- Las filas pasan a **tarjetas redondeadas** semitransparentes, con el
  borde suave y la flecha de reproducir en rosa.
- Los botones son **píldoras**; el de acción principal va con el degradado
  rosa → violeta de la v3.
- Las carátulas grandes (Novedades, Favoritos) con esquinas amables y sombra
  de color.
- En Tu música, el número del top 10 va en degradado, como el podio de las
  Estadísticas.

```novedades-es
Funciones: —
Mejoras: Si la memoria musical no tiene datos suficientes, las Estadísticas lo dicen y ofrecen empezar de cero en vez de inventar números; Mejoras: Listas, Favoritos, Tu música y Novedades usan el sistema visual v3: títulos grandes, filas en tarjetas redondeadas, botones tipo píldora y carátulas con sombra de color; y volver a dar play a una canción recién oída ya no espera 5-6 segundos (memoria corta de resoluciones en el servidor)
Correcciones: —
```

```novedades-ca
Funcions: —
Millores: Si la memòria musical no té dades suficients, les Estadístiques ho diuen i ofereixen començar de zero en lloc d'inventar números; Millores: Llistes, Preferits, La teva música i Novetats usen el sistema visual v3: títols grans, files en targetes arrodonides, botons tipus píndola i caràtules amb ombra de color; i tornar a donar play a una canció tot just escoltada ja no espera 5-6 segons (memòria curta de resolucions al servidor)
Correccions: —
```

## 2.1.42 — v3: Biblioteca, Estadísticas y el Wrapped se visten de gala

- **Biblioteca en v3** (`js/biblioteca-v3.js`): tres pestañas —
  **Canciones / Listas / Artistas** — y una fila de «+» para añadir de verdad:
  *Añadir música* (buscar y guardar), *Importar lista* (el importador de
  siempre) y *Crear lista*. Los artistas salen en círculo con cuántas
  canciones tiene cada uno.
- **Estadísticas en v3** (`js/resumen-v3.js`): portada con **tus minutos bien
  grandes**, tus números en pastillas, el **podio** de tus 3 canciones (se
  pueden poner) y el botón de **«Tu año musical»** a un toque.
- **«Tu año musical» con la cara v3**: mismo visor, colores vivos (fondo
  degradado, etiquetas en píldora, números en degradado, fotos con sombra de
  color, botones redondos).
- **Las pantallas nuevas ya no se quedan con datos viejos**: se repintan cada
  vez que entras. Antes, si arrancabais la app sin sesión, los géneros de
  Buscar y las Estadísticas se quedaban a cero hasta recargar.

```novedades-es
Funciones: Biblioteca con pestañas Canciones / Listas / Artistas, fila de «+» para añadir música, importar una lista o crear una lista, y Estadísticas con portada, podio y botón del año musical
Mejoras: «Tu año musical» se viste con la paleta v3: fondo degradado, etiquetas en píldora, números en degradado y botones redondos; y las pantallas nuevas se repintan al entrar, sin quedarse con datos de cuando se abrió la app
Correcciones: Si se arrancaba sin sesión, los géneros de Buscar y las Estadísticas se quedaban a cero hasta recargar la página
```

```novedades-ca
Funcions: Biblioteca amb pestanyes Cançons / Llistes / Artistes, fila de «+» per afegir música, importar una llista o crear-ne una, i Estadístiques amb portada, podi i botó de l'any musical
Millores: «La teva any musical» es vesteix amb la paleta v3: fons degradat, etiquetes en píndola, números en degradat i botons rodons; i les pantalles noves es repinten en entrar, sense quedar-se amb dades de quan es va obrir l'app
Correccions: Si s'arrencava sense sessió, els gèneres de Cerca i les Estadístiques es quedaven a zero fins a recarregar la pàgina
```

## 2.1.41 — v3: una sola portada, Buscar y los botones que no hacían nada

Arreglos de la portada nueva y la pantalla de Buscar pasada al sistema v3.

- **Una sola portada**: bajo la nueva se veía también la clásica («Seguid
  escuchando», carruseles, «Ver toda la biblioteca») y las secciones 1.x.
  Ahora lo clásico se aparta mientras la v3 está activa; si se quita la clase
  `v3-portada` vuelve todo a como estaba.
- **Al arrancar se pintaba solo si sonaba música**: la llamada de arranque se
  había colado dentro del oyente de `play`, así que había que salir y volver
  a entrar para ver la portada.
- **Catalán**: el módulo se caía entero (`Cannot access 'T' before
  initialization`) porque las secciones usaban el traductor antes de
  definirlo; no se pintaba NADA.
- **El saludo**: la portada muestra el saludo con la hora y tu nombre en vez
  de un guion, y se conserva al repintar.
- **Buscar en v3**: buscador grande y **Vibraciones**: cuadrados de color con
  tus géneros de verdad (con cuántas canciones tiene cada uno; al tocar uno
  se ve la lista y se puede poner) y los ambientes de siempre con su foto
  (Estudio, Deporte, Viaje, Relax, Fiesta, Concentración), que se activan
  igual que en su pantalla. Debajo, tus artistas en círculo.
- **Los botones nuevos que no hacían nada**: los recuadros de artistas y
  «sigue escuchando» de la portada llamaban a `window.desdeInicio` y
  `window.buscarArtista`, que no existían. Ahora existen (más `window.irA`) y
  cada cosa lleva a su sitio.

```novedades-es
Funciones: Buscar en v3: buscador grande, «Vibraciones» con tus géneros reales y los ambientes de siempre con su foto, y tus artistas en círculo
Mejoras: Se ve una sola portada: lo clásico de Inicio («Seguid escuchando», carruseles y «Ver toda la biblioteca») se aparta mientras la v3 está activa, y con una clase se vuelve lo de antes
Correcciones: La portada nueva se pintaba al arrancar solo si sonaba música; en catalán el módulo entero se caía por usar el traductor antes de definirlo; y los recuadros de artistas y «sigue escuchando» no hacían nada al tocarlos porque llamaban a puentes que no existían
```

```novedades-ca
Funcions: Cerca en v3: cercador gran, «Vibracions» amb els teus gèneres reals i els ambients de sempre amb la seva foto, i els teus artistes en cercle
Mejoras: Es ve una sola portada: el clàssic d'Inici («Segueix escoltant», carrusells i «Veure tota la biblioteca») s'aparta mentre la v3 és activa, i amb una classe es torna l'abans
Correccions: La portada nova es pintava en arrencar només si sonava música; en català el mòdul enter queia per fer servir el traductor abans de definir-lo; i els requadres d'artistes i «segueix escoltant» no feien res al tocar-los perquè cridaven ponts que no existien
```

## 2.1.40 — v3: la app se lava la cara

Empieza la **v3**. Hoy la base y la pantalla que más se ve.

**Nuevo sistema visual** (`css/v3.css`): paleta viva (rosa, violeta, lima,
cian, naranja, azul) sobre un fondo con manchas de luz en vez de negro plano;
esquinas más amables, sombras con color, botones tipo píldora y efecto de
desenfoque en el menú de abajo.

**Portada de inicio nueva** (`js/inicio-v3.js`), con datos de verdad:

- Busacador protagonista: **«¿Qué te apetece escuchar?»**
- **Portada** con la foto de tu música y el título grande
- **Cuadrados de color** por sección (Tu música, Listas, Favoritos,
  Descubrir, Karaoke, Ambiente), cada uno con una foto asomando
- **Sigue escuchando**: bloque semitransparente con lo último
- **Tus artistas**: en fila, con su foto en círculo

El cambio va en un CSS aparte que se carga al final: si algo no convence, se
quita y vuelve lo de antes. La lógica de la app no se toca.

```novedades-es
Funciones: Portada de inicio nueva: buscador protagonista, foto de tu música, cuadrados de color por sección y tus artistas en círculo
Mejoras: Paleta viva, fondo con luz, esquinas amables y menú inferior con desenfoque: la app se ve juvenil y colorida
Correcciones: La portada de inicio se pinta también al arrancar la app, no solo al entrar y salir
```

```novedades-ca
Funcions: Portada d'inici nova: cercador protagonista, foto de la teva música, quadrats de color per secció i els teves artistes en cercle
Millores: Paleta viva, fons amb llum, cantonades amables i menú inferior amb desenfocament: l'app es veu jove i colorida
Correccions: La portada d'inici es pinta també en arrencar l'app, no només en entrar i sortir
```


## 2.1.39 — El ecualizador se ve, y Novedades avisa

- El panel de bandas del ecualizador se abría **por detrás** de los demás
  controles y había que deslizar para encontrarlo. Ahora va por delante y,
  al abrirlo, baja solo hasta verse entero.
- Novedades tarda de verdad en cargar (es mucha música). Antes se veía un
  «Cargando…» pequeñito que parecía un fallo. Ahora sale un mensaje claro y
  con buen ánimo, una sola vez, que desaparece en cuanto llegan los datos.

```novedades-es
Funciones: Al abrir las bandas del ecualizador, el panel baja solo hasta verse y ya no queda tapado por los otros controles
Mejoras: Novedades avisa de que está recuperando datos y que vale la pena esperar, en vez de un «cargando» que parecía un fallo
Correcciones: Las bandas del ecualizador quedaban por detrás del resto de controles al abrirse
```

```novedades-ca
Funcions: En obrir les bandes de l'equalitzador, el panell baixa sol fins a veure's i ja no queda tapabat pels altres controls
Millores: Novetats avisa que està recuperant dades i que val la pena esperar, en comptes d'un «carregant» que semblava una fallada
Correccions: Les bandes de l'equalitzador quedaven darrere dels altres controls en obrir-se
```


## 2.1.38 — Lo que compartes, centrado de verdad

Cinco arreglos, todos medidos en pantalla:

- En la **imagen** que se comparte (historia, publicación y mensajes) la foto
  caía demasiado abajo porque se colocaba a una altura fija. Ahora va justo
  debajo del texto, así el bloque entero queda centrado.
- En el **vídeo** pasaba lo contrario: el texto se quedaba en la mitad de
  arriba y la de abajo se veía vacía. Ahora se mide el bloque y se centra.
- El **calendario** por fin lleva el número del día en cada cuadro.
- Los **meses** del calendario salen en tu idioma («des» y no «dic» en catalán).
- El **vídeo** del «año musical» ya lleva un **pad ambiental** de fondo: un
  colchón de sonido sintetizado por la propia app (tres osciladores graves con
  envolvente) que sube y baja con el vídeo. Sin ficheros y sin derechos, así
  que ninguna plataforma lo silencia.

```novedades-es
Funciones: El calendario de escucha lleva el número del día en cada cuadro, y lo que compartes va centrado de verdad
Mejoras: El calendario y los meses usan tu idioma, no el del sistema
Correcciones: La imagen que compartías quedaba descentrada en historias, publicaciones y mensajes; ahora el bloque va centrado
Correcciones: En el vídeo del «año musical» el texto se quedaba demasiado alto y la mitad de abajo salía vacía
Correcciones: Los meses del calendario salían en español con la app en catalán
Mejoras: El vídeo del «año musical» lleva un pad ambiental de fondo, sintetizado por la app, que no depende de derechos de nadie
```

```novedades-ca
Funcions: El calendari d'escolta porta el número del dia a cada quadre, i el que comparteix va centrat de veritat
Millores: El calendari i els mesos usen el teu idioma, no el del sistema
Correccions: La imatge que comparties quedava descentrada en històries, publicacions i missatges; ara el bloc va centrat
Correccions: Al vídeo de «l'any musical» el text es quedava massa alt i la meitat de baix sortia buida
Correccions: Els mesos del calendari sortien en castellà amb l'app en català
Millores: El vídeo de «l'any musical» porta un pad ambiental de fons, sintetitzat per l'app, que no depèn de drets de ningú
```


## 2.1.37 — La barra de la canción ya no retrocede

Con los audios de internet, la duración que declara el stream no es la real:
al principio larga una ESTIMACIÓN y cuando llegan más datos la corrige. La
barra de tiempo avanzaba con la estimación y al corregirse RETROCABA y daba
saltos, aunque la canción siguiera sonando bien.

Ahora la duración se fija la primera vez que es fiable y ya no se mueve; si
cambia de verdad (otra canción), se acepta. La barra, el tiempo, el saltar al
pinchar y el salto automático usan todos esa misma duración fiable.

```novedades-es
Funciones: La duración de la canción se fija y ya no cambia a mitad, así que la barra avanza pareja de principio a fin
Correcciones: La barra de progreso de la canción retrocedía y daba saltos con audios de internet; ya avanza sola y pareja
Mejoras: El tiempo, la barra, buscar pinchando y el salto automático usan todos la misma duración fiable
Correcciones: El vídeo del «año musical» baja su tasa de bits a la que el móvil puede sostener de verdad
```

```novedades-ca
Funcions: La duració de la cançó es fixa i ja no canvia a mitjà, així que la barra avança regular de principi a final
Correccions: La barra de progrés de la cançó retrocedia i donava salts amb audios d'internet; ja avança sola i regular
Millores: El temps, la barra, cercar punxant i el salt automàtic utilitzen tots la mateixa durada fiable
Correccions: El vídeo de «l'any musical» baixa la seva taxa de bits a la que el mòbil pot sostenir de veritat
```


## 2.1.36 — Lo aprendido, explicado para quien venga detrás

Nuevo documento en docs/PROBLEMAS-Y-SOLUCIONES.md: los ocho fallos reales que
hemos arreglado esta semana, cada uno con el síntoma que se veía, la causa de
verdad y el arreglo probado en producción. No es teoría: es lo que le pasaba a
Albert con el móvil bloqueado, con la lista, con el vídeo y con el teclado.

Sirve para que cualquier persona que se encuentre lo mismo lo resuelva en
minutos en lugar de tardar un día.

```novedades-es
Funciones: Nuevo documento «Problemas y soluciones» con los ocho fallos reales arreglados y su arreglo paso a paso, para compartir con la comunidad
Mejoras: Cada lección viene con el síntoma que veía el usuario, la causa real y el código listo para copiar
Correcciones: Se han revisado también los caminos que quedaban sin documentar en el changelog anterior
```

```novedades-ca
Funcions: Nou document «Problemes i solucions» amb els vuit errors reals resolts i la seva solució pas a pas, per compartir amb la comunitat
Millores: Cada lliçó ve amb el símptoma que veia l'usuari, la causa real i el codi llest per copiar
Correccions: S'han revisat també els camins que quedaven sense documentar al changelog anterior
```


## 2.1.35 — La canción siguiente empieza antes, no cuando toca

Idea de Albert: como pulsar «siguiente» a mano con el móvil bloqueado funciona
sin problemas, ¿por qué no hacerlo solo un poco antes de que acabe?

Ahora, un segundo y medio antes del final, la canción baja de volumen suavemente
y pasa a la siguiente. El fundido respeta el volumen que tengas puesto (si lo
tienes al 50 %, baja desde ahí) y al empezar la nueva se restaura. Así se evita
el hueco entre canción y canción, que es justo el momento en que el iPhone
desconectaba el audio.

```novedades-es
Funciones: La canción siguiente empieza un segundo y medio antes, con un fundido suave, para que no se oiga ningún corte
Mejoras: El fundido respeta tu volumen y se restaura al empezar la canción nueva; si repites una sola canción, no se aplica
Correcciones: Con el móvil bloqueado ya no hay hueco de silencio entre una canción y la siguiente
```

```novedades-ca
Funcions: La cançó següent comença un segon i mig abans, amb un esvaïment suau, perquè no s'escoli cap tall
Millores: L'esvaïment respecta el teu volum i es restaura en començar la cançó nova; si repeteixes una sola cançó, no s'aplica
Correccions: Amb el mòbil bloquejat ja no hi ha buit de silenci entre una cançó i la següent
```


## 2.1.34 — La canción siguiente suena también con el móvil bloqueado

Con el iPhone bloqueado, al acabar una canción la siguiente empezaba sin
sonido y no se oía hasta desbloquear. Pasaba porque iOS le retira al
navegador el permiso de reproducir cuando lleva un rato sin audio.

Ahora, en cuanto suena la primera canción, la app pone de fondo una pista de
silencio de un segundo en bucle: es inaudible, pero mantiene el permiso
concedido y el cambio de canción suena siempre. No se anuncia como
«reproduciendo» hasta que no pones música tú.

```novedades-es
Funciones: Con el móvil bloqueado, la canción siguiente suena sin tener que desbloquear el iPhone
Mejoras: El permiso de audio se mantiene con una pista de silencio inaudible, que solo arranca cuando pones música
Correcciones: Al cambiar de canción con la pantalla bloqueada, el audio no empezaba hasta desbloquear
```

```novedades-ca
Funcions: Amb el mòbil bloquejat, la cançó següent sona sense haver de desbloquejar l'iPhone
Millores: El permís d'àudio es manté amb una pista de silenci inaudible, que només arrenca quan poses música
Correccions: En canviar de cançó amb la pantalla bloquejada, l'àudio no començava fins a desbloquejar
```


## 2.1.33 — La lista no se pierde por donde la abras, y el vídeo cierra bien

Dós arreglos:

- Al abrir una lista y tocar una canción suelta, el «siguiente» se volvía a
  perder y sonaba cualquiera. Esa ruta (la más usada) no recordaba la lista;
  ahora la recuerda igual que las demás.
- El vídeo del «año musical» se cierra ahora con medio segundo de margen:
  sin él, el MP4 que fabrica el navegador se queda con la duración mal
  calculada y la línea de tiempo del reproductor hace cosas raras.

```novedades-es
Funciones: La lista se recuerda en todas las formas de abrirla (entera, por una canción o por la ventana del orden)
Correcciones: Al abrir una lista y tocar una canción, el «siguiente» ya no se pierde y suena la que toca de esa lista
Correcciones: El vídeo del «año musical» se cierra con su duración bien calculada: la línea de tiempo ya avanza como debe
Mejoras: La lista se recuerda en todas las formas de abrirla (entera, por una canción o por la ventana del orden)
```

```novedades-ca
Funcions: La llista es recorda en totes les maneres d'obrir-la (sencera, per una cançó o per la finestra de l'ordre)
Correccions: En obrir una llista i tocar una cançó, el «següent» ja no es perd i sona la que toca d'aquesta llista
Correccions: El vídeo de «l'any musical» es tanca amb la seva durada ben calculada: la línia del temps ja avança com cal
Millores: La llista es recorda en totes les maneres d'obrir-la (sencera, per una cançó o per la finestra de l'ordre)
```


## 2.1.32 — La lista se defiende por la via que sea

El fallo seguía: al acabar una canción de una lista sonaba otra que no era
de la lista. La causa era que, por alguna ruta, la cola se cambiaba por el
camino y el «siguiente» se perdía.

Ahora, al empezar una lista, se RECUERDA tal cual era. Si algo la sustituye
mientras suena (una recomendación, un ajuste, la biblioteca entera), al dar
al siguiente se vuelve a la lista y se avisa de cuál es. Y cuando eliges ir
a la biblioteca a propósito, la lista recordada se suelta, para no molestarte.

```novedades-es
Funciones: La lista que eliges se defiende aunque algo intente cambiarla por el camino, y te avisa de cuál está sonando
Correcciones: Al acabar una canción de una lista podía sonar otra que no era de ella; ya no ocurre
Mejoras: Si eliges ir a la biblioteca a propósito, la lista recordada se suelta y no vuelve a molestarte
```

```novedades-ca
Funcions: La llista que tries es defensa encara que alguna cosa intenti canviar-la pel camí, i t'avisa de quina està sonant
Correccions: Quan acaba una cançó d'una llista podia sonar una altra que no era d'ella; ja no passa
Millores: Si tries anar a la biblioteca a propòsit, la llista recordada es deixa i no torna a molestar-te
```


## 2.1.31 — Cuatro fallos del año musical, uno serio

- **Fallo serio**: cada aviso del visor daba un error rojo («no va bien»).
  Culpa de un choque de nombres: en la página hay un aviso con id «aviso», así
  que el visor llamaba al dibujo en vez de a la función. Los avisos vuelven a
  funcionar.
- **Al compartir la lista de las 5 que más, la imagen salía VACÍA**: solo se
  dibujaba el texto grande. Ahora la imagen y el vídeo llevan las 5 filas con
  su número, su título y su artista.
- Los botones de abajo ya **no se desbordan**: envuelven y se acortan.
- El cartel rojo de emergencia ahora sale en **catalán** si la app está en
  catalán (antes siempre salía en español).

```novedades-es
Funciones: La tarjeta de «las 5 que más has puesto» se comparte completa, con sus 5 canciones
Correcciones: Los avisos del «año musical» daban un error rojo cada vez; ya funcionan
Correcciones: Al compartir la tarjeta de «las 5 que más has puesto» la imagen salía vacía; ahora lleva las 5 canciones
Mejoras: Los botones de abajo ya no se desbordan y el cartel de error sale en tu idioma
```

```novedades-ca
Funcions: La targeta de «les 5 que més has posat» es comparteix completa, amb les seves 5 cançons
Correccions: Els avisos de «l'any musical» donaven un error vermell cada vegada; ja funcionen
Correccions: En compartir la targeta de «les 5 que més has posat» la imatge sortia buida; ara porta les 5 cançons
Millores: Els botons de baix ja no es desborden i el cartell d'error surt en el teu idioma
```


## 2.1.30 — Buscar con el teclado abierto ya no tapa la biblioteca

Cuando tocabas «Buscar» en la biblioteca, el teclado del iPhone se comía las
ultimas filas y habia que andar deslizando para encontrarlas. Ahora la app
mide cuánto ocupa el teclado y hace sitio, y los resultados suben solos para
que se vean.

```novedades-es
Funciones: Al buscar en la biblioteca con el teclado abierto, la app hace sitio y sube los resultados para que se vean sin deslizar
Correcciones: Las últimas filas de la biblioteca quedaban debajo del teclado y no se podían alcanzar
Mejoras: La medida usa visualViewport, así que funciona también con el teclado partido o en horizontal
```

```novedades-ca
Funcions: En cercar a la biblioteca amb el teclat obert, l'app fa lloc i puja els resultats perquè es vegin sense lliscar
Correccions: Les últimes files de la biblioteca quedaven sota del teclat i no es podien assolir
Millores: La mesura usa visualViewport, així que funciona també amb el teclat partit o en horitzontal
```


## 2.1.29 — La lista ya no se pierde al acabar una canción

Dos fallos de la lista que se notaban sobre todo con el móvil bloqueado:

- Al acabar una canción podía sonar CUALQUIERA, no la siguiente de la lista.
  Pasaba porque el reproductor cambiaba la cola por la biblioteca entera en
  cuanto la canción era de casa. Ahora, si la canción ya está en la cola
  que suena, la cola se respeta y solo cambia el índice.
- El respaldo del salto (para cuando el iPhone con la pantalla bloqueada no
  avisa de que la canción acabó) saltaba en cadena si la duración del audio
  remoto no era fiable: una canción tras otra hasta perder el control.
  Ahora exige que la canción haya sonado de verdad antes de saltar.

```novedades-es
Funciones: La lista que eliges se mantiene de principio a fin, también con el móvil bloqueado
Correcciones: Al acabar una canción de una lista ya no salta a cualquier otra: sigue la lista que habías puesto
Correcciones: Con el móvil bloqueado ya no encadena saltos sin control cuando la duración del audio no es fiable
Mejoras: El reproductor respeta la cola de la lista aunque la canción que suene sea de la biblioteca
```

```novedades-ca
Funcions: La llista que tries es manté de principi a final, també amb el mòbil bloquejat
Correccions: Quan acaba una cançó d'una llista ja no salta a qualsevol altra: segueix la llista que havies posat
Correccions: Amb el mòbil bloquejat ja no encadena salts sense control quan la durada de l'àudio no és fiable
Millores: El reproductor respecta la cua de la llista encara que la cançó que soni sigui de la biblioteca
```


## 2.1.28 — Tu año musical, ahora en vídeo

El botón 🎬 Vídeo graba tu tarjeta del año durante 7 segundos: el fondo de
luz se mueve de verdad (el shader, no un vídeo de archivo), tus textos
encima y tu carátula si la tarjeta la lleva. Sale listo para mandarlo a
Instagram o WhatsApp como cualquier vídeo.

Si el navegador no sabe grabar (pasa en algunos iPhone), el botón lo dice y
entrega la imagen de siempre: nadie se queda sin nada.

```novedades-es
Funciones: Botón 🎬 Vídeo en «Tu año musical»: graba 7 segundos con el fondo de luz en movimiento y tus datos encima, listo para Instagram o WhatsApp
Mejoras: El botón indica el porcentaje mientras graba y, si el navegador no puede grabar vídeo, entrega la imagen automáticamente
Correcciones: Todo comprobado en el navegador antes de subir: el vídeo se genera, pesa poco y se comparte
```

```novedades-ca
Funcions: Botó 🎬 Vídeo a «El teu any musical»: grava 7 segons amb el fons de llum en moviment i les teves dades a sobre, llest per a Instagram o WhatsApp
Millores: El botó indica el percentatge mentre grava i, si el navegador no pot gravar vídeo, lliura la imatge automàticament
Correccions: Tot comprovat al navegador abans de pujar: el vídeo es genera, pesa poc i es comparteix
```


## 2.1.27 — El año musical lleva la dirección de la app

Lo que se comparte de «Tu año musical» ya enlaza con SoundDS: la imagen
lleva escrita la dirección abajo, y al compartirla el móvil manda también el
enlace (donde el navegador lo permite), para que quien la vea pueda entrar y
ver la suya.

```novedades-es
Funciones: Lo que compartes de «Tu año musical» lleva escrito el enlace a SoundDS y lo comparte como enlace, para que quien lo reciba pueda abrir la app
Mejoras: La firma de la tarjeta ahora es la dirección de la app, no un texto suelto, y se lee bien incluso pequeña
Correcciones: Al compartir la imagen en algunos móviles no se enviaba el enlace a la app; ahora viaja junto con la foto
```

```novedades-ca
Funcions: El que comparteixes d'«El teu any musical» porta escrit l'enllaç a SoundDS i el comparteix com a enllaç, perquè qui el rebi pugui obrir l'app
Millores: La signatura de la targeta ara és l'adreça de l'app, no un text sol, i es llegeix bé fins i tot petita
Correccions: En compartir la imatge en alguns mòbils no s'enviava l'enllaç a l'app; ara viatja juntament amb la foto
```


## 2.1.26 — Tu año musical, edición Wrapped

Mas tarjetas (rachas y records), un fondo nuevo que late con la música, un
narrador que lee cada tarjeta en voz alta y el podio de tus cinco primeras
como discos de verdad.

- **Rachas y records**: los días seguidos escuchando música, tu día más
  musical, tu hora sagrada y tu día de la semana campeón.
- **El podio**: tus cinco canciones mas puestas sobre tres discos que giran,
  cada uno a su velocidad.
- **Narrador**: un botón para que el año se lea solo, en español o catalán.
- **El fondo late con la música** que suena mientras lo miras.
- **Al final, confeti de luz** y un botón para volver a escuchar tu canción
  del año.
- Compartir en dos formatos: **post 4:5** e **historia 9:16**, con la foto de
  la canción y tus textos dentro.
- Preparado el botón para publicar el año en la cuenta de SoundDS cuando
  Albert conecte Instagram.

```novedades-es
Funciones: Rachas y récords del año (días seguidos, tu día más musical, tu hora sagrada, tu día de la semana) y el podio de tus 5 primeras sobre discos que giran
Mejoras: Narrador en voz alta por tarjeta (español o catalán), el fondo late con la música que suena, confeti de luz al final, botón para volver a escuchar tu canción del año y compartir en formato post e historia
Correcciones: Todo medido y comprobado en el navegador antes de subir: las tres escenas pintan, los datos salen y la imagen se genera
```

```novedades-ca
Funcions: Ratxes i rècords de l'any (dies seguits, el teu dia més musical, la teva hora sagrada, el teu dia de la setmana) i el podi de les teves 5 primeres sobre discs que giren
Millores: Narrador en veu alta per targeta (espanyol o català), el fons batega amb la música que sona, confeti de llum al final, botó per tornar a escoltar la teva cançó de l'any i compartir en format post i història
Correccions: Tot mesurat i comprovat al navegador abans de pujar: les tres escenes pinten, les dades surten i la imatge es genera
```


## 2.1.25 — Tu año musical, con datos y con luz de verdad

Dos fallos que se veían de inmediato, ya resueltos: los datos del resumen
salían todos a cero y el fondo se veía como una mancha borrosa.

- Los datos ya salen: tus minutos, tu artista, tu canción, las que más has
  puesto, tu mes, tus descubrimientos y tu comportamiento.
- La canción del año lleva su CARÁTULA de verdad, flotando.
- El fondo ya no es una mancha: filamentos de gas anisótropicos en la
  nébula y lámina arrugada con interferencia en la iridiscencia, con el
  cielo casi negro para que la luz explote.
- Compartir ya guarda una IMAGEN (PNG) de la tarjeta, lista para WhatsApp
  o Instagram; en el móvil se comparte directamente.
- Tarjeta nueva: «veces que te la acabaste / veces que saltaste».

```novedades-es
Funciones: «Tu año musical» ya muestra tus datos de verdad (minutos, artista, canción del año, tu mes, comportamiento) y la canción del año con su carátula
Mejoras: El fondo tiene filamentos y pliegues de verdad (nébula anisótropa y lámina arrugada), con cielos negros que hacen brillar la luz; compartir guarda la tarjeta como imagen PNG
Correcciones: Los datos del resumen salían a cero y el fondo se veía como una mancha borrosa
```

```novedades-ca
Funcions: «El teu any musical» ja mostra les teves dades de veritat (minuts, artista, cançó de l'any, el teu mes, comportament) i la cançó de l'any amb la seva portada
Millores: El fons té filaments i plecs de veritat (nebulosa anisotropa i làmina arrugada), amb cels negres que fan brillar la llum; compartir desa la targeta com a imatge PNG
Correccions: Les dades del resum sortien a zero i el fons es veia com una taca borrosa
```


## 2.1.24 — El año musical vuelve a verse

Un fallo nuestro de la versión anterior: al mover el dibujo del shader para
poder AVISAR si fallaba, el método se quedó sin nombre y «Tu año musical» se
quedaba en pantalla negra con un aviso rojo. Ya está: el motor pinta de nuevo
(comprobado en el navegador, con la nébula, el vinilo y la iridiscencia).

```novedades-es
Funciones: El fondo de luz de «Tu año musical» se dibuja otra vez, con sus tres escenas
Correcciones: «Tu año musical» se quedaba en pantalla negra por un fallo nuestro al revisar el motor; ya se ve
Mejoras: Si el shader fallara alguna vez, se anota el error en vez de dejar la pantalla a oscuras
```

```novedades-ca
Funcions: El fons de llum d'«El teu any musical» es dibuixa una altra vegada, amb les seves tres escenes
Correccions: «El teu any musical» es quedava en pantalla negra per un fallo nostre en revisar el motor; ja es veu
Millores: Si el shader fallés alguna vegada, s'anota l'error en comptes de deixar la pantalla a les fosques
```


## 2.1.23 — «Tu año musical»: tu memoria contada como una historia

La pantalla Experience estrena **«Tu año musical»**: tu año en SoundDS contado
en tarjetas a pantalla completa, como las historias de siempre (toca a la
derecha para avanzar, a la izquierda para retroceder, con su barra de progreso
y su botón de compartir).

El fondo no es un dibujo: es **luz de verdad**, calculada en la tarjeta gráfica
con un shader (WebGL). Tres escenas, una para cada tipo de tarjeta:

- **Nébula**: núcleo de luz, rayos volumétricos que barren el polvo, estrellas
  que parpadean y nebulosa de ruido fractal.
- **Vinilo**: un disco de verdad —surcos, rayas de desgaste, reflejo que barre
  la superficie, etiqueta de color y agujero central—.
- **Iridiscencia**: superficie de película fina, donde el color sale del espesor
  del material, con brillo especular y Fresnel.

Con post-proceso cinematográfico: bloom, aberración cromática de lente, grano
de película, viñeta y tonemapping filmico. Todo se mueve solo.

Las tarjetas salen de tus datos de verdad (los que ya se calculan para el
resumen musical): tus minutos, tus canciones, tu artista y tu canción del año,
las cinco que más has puesto, tu década, lo que descubriste y tu hora de
escuchar.

Y dos arreglos de paso: cualquier JavaScript de la app se sirve ahora con la
versión sustituida (antes solo app.js), y los ficheros nuevos entran en el
esqueleto sin conexión.

```novedades-es
Funciones: «Tu año musical» en Experience: tu año en tarjetas a pantalla completa, con fondo de luz real (WebGL), avance por toque y botón de compartir
Mejoras: El fondo tiene tres escenas distintas (nébula, vinilo e iridiscencia) con post-proceso de cine: bloom, grano, viñeta y aberración cromática
Correcciones: Los JavaScript de la app se sirven todos con la versión sustituida: los módulos que se importan entre sí ya no se quedan con la copia vieja
```

```novedades-ca
Funcions: «El teu any musical» a Experience: el teu any en targetes a pantalla completa, amb fons de llum real (WebGL), avanç per toc i botó de compartir
Millores: El fons té tres escenes distintes (nebulosa, vinil i iridescència) amb post-procés de cinema: bloom, gra, vinyeta i aberració cromàtica
Correccions: Els JavaScript de l'app es serveixen tots amb la versió substituïda: els mòduls que s'importen entre si ja no es queden amb la còpia vella
```


## 2.1.22 — Arreglado el aviso rojo del inicio

Un fallo nuestro de la versión de ayer: al añadir el arreglo de la pantalla de
bloqueo se borró sin querer la declaración de una variable, y al abrir la app
salía el aviso rojo **«Can't find variable: _guardadoT»**.

La app seguía funcionando (el aviso se cerraba con un toque), pero no debía
salir. Ya está: variable devuelta a su sitio y comprobado en el navegador de
verdad, no solo con el analizador de sintaxis.

```novedades-es
Funciones: La app abre limpia, sin avisos rojos al entrar
Correcciones: Al abrir la app salía un aviso rojo («Can't find variable: _guardadoT»); ya no sale
Mejoras: Revisadas también las variables de los arreglos de esta semana, para que no se repita
```

```novedades-ca
Funcions: L'appobre net, sense avisos vermells en entrar
Correccions: En obrir l'app sortia un avís vermell («Can't find variable: _guardadoT»); ja no surt
Millores: Revisades també les variables dels arranjaments d'aquesta setmana, perquè no es repeteixi
```


## 2.1.21 — La pantalla de bloqueo cuenta lo que cuenta la canción

Tres cosas raras que Albert vio con la pantalla bloqueada:

1. **La duración que se enseñaba no era la de la canción**: una de 4:44 salía
   como 8:31, y el tiempo restante llegaba a ponerse negativo («0:24 · -8:07»).
   En los directos el elemento de audio cuenta lo que cuenta la lista de
   segmentos, que no es la canción. Ahora la duración se saca de la ficha, que
   es la que sabe de verdad cuánto dura.
2. **Al acabar la canción, el reloj seguía corriendo**. iOS calcula la
   posición a partir de la última que se le diste: ahora se le refresca cada
   5 segundos y se pone en pausa en cuanto acaba la canción.
3. **«Arranca, corre el tiempo y no suena; desbloqueo y la vuelvo a poner y
   entonces sí»**. En el iPhone el sonido sale por el grafo de Web Audio e iOS
   lo suspende al blojar la pantalla: el reproductor sigue contando pero no se
   oye nada. Ahora se despierta solo al volver a la app, al darle a play y
   cada pocos segundos.

```novedades-es
Funciones: El sonido se reanuda solo si el iPhone lo suspende al blojar la pantalla: no hace falta desbloquear y volver a darle a play
Correcciones: La pantalla de bloqueo enseñaba una duración que no era la de la canción (una de 4:44 salía como 8:31) y el tiempo restante podía salir negativo; ahora usa la duración de verdad
Correcciones: Al acabar la canción el reloj de la pantalla de bloqueo seguía corriendo; ahora se para y se refresca cada 5 segundos
Correcciones: Con la pantalla bloqueada algunas canciones contaban el tiempo pero no se oían (iOS suspende el sonido); ahora se reanuda solo, sin tener que desbloquear y volver a darle a play
Mejoras: La posición de la pantalla de bloqueo se refresca cada 5 segundos, así su reloj no se separa del de la canción
```

```novedades-ca
Funcions: El so es repren sol si l'iPhone el suspende en blojar la pantalla: no cal desbloquejar i tornar a posar-ho en marxa
Correccions: La pantalla de bloqueo ensenyava una durada que no era la de la cançó (una de 4:44 sortia com 8:31) i el temps restant podia sortir negatiu; ara fa servir la durada de veritat
Correccions: En acabar la cançó el rellotge de la pantalla de bloqueo seguia corrent; ara es para i es refresca cada 5 segons
Correccions: Amb la pantalla bloquejada algunes cançons comptaven el temps però no se sentien (iOS suspende el so); ara es repren sol, sense haver de desbloquejar i tornar a posar-ho en marxa
Millores: La posició de la pantalla de bloqueo es refresca cada 5 segons, així el seu rellotge no se separa del de la cançó
```


## 2.1.20 — El ecualizador y el DJ de casa, a la vista

Albert preguntaba «¿dónde está la opción del ecualizador? ¿y todo lo de DJ de
casa?». Estaban, pero escondidos detrás de «⋯ → Opciones», que en el móvil no
se veía. Ahora, al entrar en la pestaña **Equalitzador**, se abren solos:

- el resto de opciones: **Bandas EQ**, radio de este artista, Descubrir,
  **DJ de casa**, DJ por energía, Dormir, muestras, velocidad y descarga.

Y un fallo de fondo que explicaba lo del ecualizador: al abrir el panel, las
**10 bandas no se pintaban** si no había canción identificada —el panel se
abría vacío y parecía que no funcionaba—. Ahora se pintan siempre.

El botón que abre las 10 bandas y los 8 presets se llama ahora **«Bandas EQ»**
(antes «Ecualizador», que era un lío estando ya dentro de esa pestaña). Al salir
de la pestaña las opciones se guardan, para que las demás vistas queden limpias.

De paso, dos cosas que se veían mal en las capturas:

- el álbum encontrado enseñaba «· {detalle}» en la cabecera (un hueco sin
  rellenar). Fuera;
- los textos largos se salían de la pantalla por la derecha. Ahora se parten.

```novedades-es
Funciones: Al entrar en la pestaña «Equalitzador» se abren solas las opciones de debajo (Bandas EQ, radio, DJ de casa, Dormir, velocidad…), y el botón de las bandas se llama ahora «Bandas EQ»
Correcciones: El panel del ecualizador se abría vacío (sin las 10 bandas) cuando no había canción identificada
Correcciones: La cabecera del álbum mostraba «· {detalle}», un hueco que nunca se rellenaba
Correcciones: Los textos de ayuda largos se salían de la pantalla por la derecha en el móvil; ahora se parten y se leen enteros
Mejoras: Las opciones de debajo se guardan al salir de la pestaña del ecualizador, para que las demás vistas queden limpias
```

```novedades-ca
Funcions: En entrar a la pestanya «Equalitzador» s'obren soles les opcions de sota (Bandes EQ, ràdio, DJ de casa, Dormir, velocitat…), i el botó de les bandes es diu ara «Bandes EQ»
Correccions: El panell de l'equalitzador s'obrava buit (sense les 10 bandes) quan no hi havia cançó identificada
Correccions: La capçalera de l'àlbum mostrava «· {detalle}», un buit que mai es reomplia
Correccions: Els textos d'ajuda llargs se sortien de la pantalla per la dreta al mòbil; ara es parteixen i es llegeixen sencers
Millores: Les opcions de sota es guarden en sortir de la pestanya de l'equalitzador, perquè les altres vistes quedin netes
```


## 2.1.19 — «Ver álbum» busca en internet de verdad (y siempre se ve)

Dos fallos que Albert cazó en su móvil:

1. **«Ver álbum» no abría nada cuando no encontraba el álbum**: el mensaje se
   escribía en una vista que nunca se llegaba a mostrar, así que la pantalla se
   quedaba en Inicio y no se veía nada. Ahora la vista del álbum se abre
   SIEMPRE, antes de buscar: se ve el «buscando» y, si no está, el aviso con un
   consejo para buscarla a mano.
2. **Solo miraba en un sitio**: cuando MusicBrainz falla (límite de ritmo, red
   cortada) o no tiene la canción, se decía «no encontrado». Ahora hay un
   RESPALDO: se pregunta también al catálogo de Deezer, que es comercial y
   tiene casi todo. Si el artista guardado está mal —pasa mucho al importar— se
   busca solo por el título y se avisa del artista bueno.

```novedades-es
Funciones: «Ver álbum» busca ahora también en el catálogo de Deezer cuando MusicBrainz no puede o no encuentra la canción: se abren muchos más álbumes
Correcciones: «Ver álbum» no mostraba nada cuando no encontraba el álbum: te quedabas en Inicio sin saber por qué. Ahora se ve el aviso y cómo buscarla a mano
Mejoras: La vista del álbum se abre desde el primer momento, así que mientras busca ya ves que está buscando
Mejoras: Si el artista guardado en la canción está mal, se busca por el título y se te dice cuál es el artista bueno
```

```novedades-ca
Funcions: «Veure àlbum» cerca ara també al catàleg de Deezer quan MusicBrainz no pot o no troba la cançó: s'obren molt més àlbums
Correccions: «Veure àlbum» no mostrava res quan no trobava l'àlbum: et quedaves a Inici sense saber per què. Ara es veu l'avís i com cercar-la a mà
Millores: La vista de l'àlbum s'obre des del primer moment, així que mentre cerca ja veus que està cercant
Millores: Si l'artista guardat a la cançó està malament, es cerca pel títol i es diu quin és l'artista bo
```


## 2.1.18 — La vista del disco estrenada: «Copos»

Albert eligió entre cuatro, y luego la afinó: en vez de estrellas que suben,
**copos de nieve que caen** alrededor de la carátula, con su halo frío.

La vista de la portada derritiéndose —la que encontraba fea, «como pixelada»,
«como barras»— deja paso a «Copos» (**Flocs** en catalán). Las otras tres
candidatas (vinilo, carátula flotando y olas) se probaron y se retiraron.

```novedades-es
Funciones: Vista nueva del modo disco, «Copos»: la carátula en el centro y copos de nieve cayendo a su alrededor al ritmo de la música
Correcciones: La vista de la portada derritiéndose se veía pixelada y con barras; se retira del modo disco
Mejoras: Su sitio lo ocupa «Copos», elegida entre cuatro candidatas
```

```novedades-ca
Funcions: Vista nova del mode disc, «Flocs»: la caràtula al centre i flocs de neu caient al seu voltant al ritme de la música
Correccions: La vista de la portada fent-se fons es veia pixelada i amb barres; es retira del mode disc
Millores: El seu lloc l'ocupa «Flocs», triada entre quatre candidates
```


## 2.1.17 — «Ver álbum» y «Ver artista» se ven, y devuelven a la música

Dos fallos que Albert cazó en su móvil nada más estrenar la 2.1.16:

1. **«Ver álbum» seguía sin mostrar nada.** La pantalla de escucha ocupa
   TODA la app: se apartaba solo cuando la búsqueda del álbum terminaba
   bien, así que si iba lenta o no encontraba nada, el usuario se quedaba
   mirando la escucha sin ver el resultado. Ahora se aparta SIEMPRE y antes
   de buscar: se ve el álbum, o el «no encontrado», pase lo que pase.
2. **El «‹ Volver» de la ficha te llevaba a Inicio.** Si habías abierto el
   álbum o el artista desde el menú «⋯» de la pantalla de escucha, volver te
   devolvía a Inicio y perdías de vista la canción que estaba sonando. Ahora
   vuelve A LA MÚSICA: la pantalla de escucha se reabre con la canción en
   marcha.

````novedades-es
Correcciones: «Ver álbum» ya muestra el resultado siempre: la pantalla de escucha se aparta antes de buscar, así se ve el álbum o el aviso de «no encontrado» aunque la búsqueda vaya lenta o falle
Correcciones: El botón «‹ Volver» de la ficha de álbum o artista vuelve a la pantalla de escucha con la canción sonando, en vez de llevarte a Inicio
Funciones: Desde el menú «⋯» de la pantalla de escucha puedes ir al álbum o al artista de la canción que suena, y volver a la música con un solo toque
Mejoras: Abrir el álbum o el artista desde el menú «⋯» funciona con un solo toque y sin perder la música de fondo
```

````novedades-ca
Correccions: «Veure àlbum» ja mostra el resultat sempre: la pantalla d'escolta s'aparta abans de cercar, així es veu l'àlbum o l'avís de «no trobat» encara que la cerca vagi lenta o falli
Correccions: El botó «‹ Tornar» de la fitxa d'àlbum o artista torna a la pantalla d'escolta amb la canció sonant, en comptes de portar-te a Inici
Funcions: Des del menú «⋯» de la pantalla d'escolta pots anar a l'àlbum o a l'artista de la canció que sona, i tornar a la música amb un sol toc
Millores: Obrir l'àlbum o l'artista des del menú «⋯» funciona amb un sol toc i sense perdre la música de fons
```


## 2.1.16 — El menú «⋯» por fin se ve y se usa (y tres encargos más)

Cuatro cosas, tres de ellas pedidas por Albert para esta misma noche:

**1. El menú «⋯» y lo que abre.** Dos fallos con el mismo síntoma («no se ve,
se queda detrás»): las opciones de debajo (ecualizador, radio, velocidad,
descarga) no salían NUNCA en la vista del disco y del cassette y en las demás
había que pulsar DOS veces; y «Ver álbum», «Ver artista» y «Escuchar parecida»
abrían el resultado tapado por la pantalla de escucha, o directamente no
empezaban. Ahora salen con un clic, la pantalla se aparta y la música sigue.

**2. La lámpara de lava de verdad.** La vista que había se llamaba «Lava» pero
parecía bolas que saltan: se ha renombrado a **Bolas** y se ha añadido una
vista nueva, **Lava**, con un quinqué de cristal y cera que sube, se une, se
enfía y baja, al ritmo de la música.

**3. Aviso al importar cuando una canción no se encuentra.** El resumen final
nombra ahora LAS QUE FALTAN y cada una lleva un botón para buscarla a mano y
añadirla. Además, el contador de «no encontradas» ya no se vuelve loco en el
flujo de lista nueva (sumaba textos en vez de números).

**4. Listas inteligentes que se actualizan solas.** Una lista inteligente
guarda su criterio (lo que más escucho, mis favoritas, descubrimientos…), se
recalcula sola cada pocas horas cuando la abres, y tiene un botón
«Actualizar ahora» para cuando quieras verlo ya. Si el criterio deja de dar
canciones, la lista no se vacía de golpe.

````novedades-es
Funciones: Al abrir «Ver álbum», «Ver artista» o «Escuchar parecida» desde el menú «⋯» el resultado se ve: la pantalla de escucha se aparta, la ficha se abre y la parecida empieza a sonar (la música no se corta)
Funciones: Vista nueva «Lava»: una lámpara de lava de verdad, con cera que sube, se une y baja con la música. La vista de antes se llama ahora «Bolas»
Funciones: Las listas inteligentes se actualizan solas: guardan su criterio, se recalculan cada pocas horas al abrirlas y tienen un botón «Actualizar ahora»
Funciones: Al importar una lista, el resumen final nombra las canciones que no se encontraron y ofrece buscarlas a mano una por una
Correcciones: Las opciones de debajo (ecualizador, radio, velocidad…) salen con UN clic en «⋯ → Opciones» también en la vista del disco y del cassette; antes no salían nunca ahí y en las demás hacía falta pulsar dos veces
Correcciones: Las pistas del álbum encontrado fuera se leían en blanco sobre el fondo claro del botón; ahora se ven con el fondo normal de la app
Correcciones: El título del álbum ocupaba la pantalla entera cuando el nombre era largo; ahora se ve en dos líneas como máximo
Correcciones: El triangulito de jugar de las pistas a veces no se veía (salía del color de la portada); ahora usa el color del texto
Correcciones: El número de canciones no encontradas al importar se contaba mal en el flujo de lista nueva (sumaba texto en vez de números)
Mejoras: El cassette tiene aire por arriba y ya no repite debajo el título y el artista, que están escritos en su etiqueta
Mejoras: El menú «⋯» recibe el foco al abrirlo y lo devuelve a su botón al cerrar, así se ve sin abrir y cerrar otra cosa
Correcciones: «Caràtula fent-se fon» es «Caràtula fent-se fons» (error de gramática)
```

````novedades-ca
Funcions: En obrir «Veure àlbum», «Veure artista» o «Escoltar semblant» des del menú «⋯» el resultat es veu: la pantalla d'escolta s'aparta, la fitxa s'obre i la semblant comença a sonar (la música no es talla)
Funcions: Vista nova «Lava»: una làmpada de lava de veritat, amb cera que puja, s'uneix i baixa amb la música. La vista d'abans es diu ara «Boles»
Funcions: Les llistes intel·ligents s'actualitzen soles: guarden el seu criteri, es recalculen cada poques hores en obrir-les i tenen un botó «Actualitza ara»
Funcions: En importar una llista, el resum final nomena les cançons que no s'han trobat i ofereix cercar-les a mà una per una
Correccions: Les opcions de sota (equalitzador, ràdio, velocitat…) surten amb UN clic a «⋯ → Opcions» també a la vista del disc i del cassette; abans no sortien mai allà i a les altres calia prémer dos cops
Correccions: Les pistes de l'àlbum trobat fora es llegien en blanc sobre el fons clar del botó; ara es veuen amb el fons normal de l'app
Correccions: El títol de l'àlbum ocupava tota la pantalla quan el nom era llarg; ara es veu en dues línies com a màxim
Correccions: El triangle de reproduir de les pistes a vegades no es veia (sortia del color de la portada); ara fa servir el color del text
Correccions: El nombre de cançons no trobades en importar es comptava malament al flux de llista nova (sumava text en comptes de números)
Millores: El cassette respira per dalt i ja no repeteix a baix el títol i l'artista, que estan escrits a la seva etiqueta
Millores: El menú «⋯» rep el focus en obrir-se i el torna al seu botó en tancar, així es veu sense obrir i tancar una altra cosa
Correccions: «Caràtula fent-se fon» és «Caràtula fent-se fons» (error de gramàtica)
```


## 2.1.15 — Si el motor de resolución falla, te llega un correo

La alarma del panel de administración solo se ve si alguien entra a mirarla.
Ahora, cuando el motor que resuelve el audio de YouTube falla 3 veces o más en
una hora, llega **un correo** a la dirección de la app (la misma donde llegan
los avisos), con un tope de uno por hora para no convertir el aviso en una pila.

El correo deja claro que no es una urgencia: mientras dure, las canciones
suenan igual por los motores de respaldo. Y si no hay correo configurado, no
se finge un aviso que no sale.

````novedades-es
Funciones: Aviso por correo si el motor de resolución falla varias veces en una hora (máximo uno por hora, para no acumular avisos)
Mejoras: El correo explica que la música sigue sonando por los motivos de respaldo, para que no cunda el pánico
Correcciones: La alarma de estrangulamiento solo se veía en el panel de administración; ahora también llega sola por correo
```

````novedades-ca
Funcions: Avís per correu si el motor de resolució falla diverses vegades en una hora (màxim un per hora, per no acumular avisos)
Millores: El correu explica que la música continua sonant pels motors de reserva, perquè no cundi el pànic
Correccions: L'alarma d'estrès només es veia al panell d'administració; ara també arriba sola per correu
```


## 2.1.14 — Crear una lista con nombre largo ya funciona


Al importar una lista de otra plataforma, el nombre suele ser largo (65 letras
la de Spotify que probó Albert). El servidor lo rechazaba con «ponle un nombre
(hasta 60 letras)» —un nombre largo se trataba como si no hubiera nombre— y la
persona se quedaba sin poder crear la lista. Ahora el nombre se recorta a 60
letras y la lista se crea. Si está vacío, sigue diciendo «ponle un nombre», que
eso sí es un fallo.

````novedades-es
Funciones: Al crear la lista desde el importador se ve su nombre tal y como quedará
Mejoras: El nombre de la lista se avisa antes de crearla, recortado si hace falta, para que sepas cómo quedará
Correcciones: No se podía crear una lista importando una de otra plataforma cuando su nombre pasaba de 60 letras: ahora se recorta y se crea
```

````novedades-ca
Funcions: En crear la llista des de l'importador es veu el seu nom tal com quedarà
Millores: El nom de la llista s'avisa abans de crear-la, retallat si cal, perquè sàpigues com quedarà
Correccions: No es podia crear una llista important una d'una altra plataforma quan el seu nom passava de 60 lletres: ara es retalla i es crea
```


## 2.1.13 — La letra se ve y el menú deja de esconderse


**El karaoke.** Con los botones del dúo y de cantar puestos ARRIBA de la
letra (2.1.10), la caja de la letra se salía del panel por debajo y no se
veía: la pantalla daba la carátula de fondo y nada más. Ahora el modo karaoke
tiene más alto y la letra se corta a lo que cabe, con desplazamiento dentro de
su caja: siempre se ve, con una línea o con ochenta.

**El menú del «⋯».** Las opciones se quedaban por detrás del contenido (había
que abrir y cerrar «Conoce esta canción» para que se repintaran). Sube el menú
por encima de todo y sus filas van sobre la tarjeta: se abre y se pulsa a la
primera.

````novedades-es
Correcciones: En el karaoke la letra no se veía: se quedaba por debajo del borde de la pantalla. Ahora se ve siempre, con desplazamiento si la canción es larga
Funciones: La pantalla del karaoke se adapta al alto del móvil para que la letra siempre quepa
Mejoras: La letra del karaoke se desplaza dentro de su caja, así la pantalla nunca se queda sin letra
Correcciones: El menú de opciones del «⋯» se quedaba detrás de la pantalla y no se podían pulsar sus opciones
```

````novedades-ca
Correccions: Al karaoke la lletra no es veia: es quedava per sota del cantó de la pantalla. Ara es veu sempre, amb desplaçament si la cançó és llarga
Funcions: La pantalla del karaoke s'adapta a l'alt del mòbil perquè la lletra sempre càpiga
Millores: La lletra del karaoke es desplaça dins de la seva caixa, així la pantalla mai es queda sense lletra
Correccions: El menú d'opcions del «⋯» es quedava darrere de la pantalla i no se'n podien pulsar les opcions
```


## 2.1.12 — Motores de respaldo: si uno falla, sigue el siguiente


La canción ya NO depende de un solo motor. Si yt-dlp se rompe (YouTube cambia
cosas cada pocas semanas), la canción suena IGUAL por otra vía y quien escucha
no se entera de nada.

**Cadena nueva**, en este orden, todas con el mismo resultado:

1. **yt-dlp** (YouTube, cinco clientes) — el de siempre, ahora con el motor de
   JavaScript que pide (QuickJS viaja en el paquete).
2. **SoundCloud por su propia API** (soundcloud-v2, vendida, sin yt-dlp):
   comprobado el 03/12/2026 —de 469 pistas probadas, 459 dan la canción
   ENTERA—. Es el respaldo independiente de verdad.
3. **SoundCloud por yt-dlp** (`scsearch`), por si la API falla.
4. **YouTube por su API interna** (youtubei.js, puente en Node): hoy YouTube
   está protegido y no suele resolver, pero el motor queda montado y medido:
   si mañana se relaja, empieza a sonar solo.
5. **NewPipe Extractor** (JVM): jar y puente listos y comprobados; hoy
   SoundCloud solo da HLS (no lo oye el navegador) y YouTube responde con
   página en lugar de datos, así que queda aparcado sin el JRE —encenderlo es
   añadir una carpeta—.
6. **archive.org** (audio completo y legal).
7. **Audición de 30 segundos** de Deezer o iTunes, y decir la verdad.

**Fallos arreglados de paso:** un motor que contesta «no pude» paraba la
cadena entera (un diccionario no vacío es «verdadero» en Python) y la canción
se quedaba muda; ahora solo sigue el que traiga audio de verdad.

````novedades-es
Funciones: Si YouTube o yt-dlp fallan, la canción sale por SoundCloud (motor propio e independiente) sin que el usuario note el cambio
Mejoras: yt-dlp lleva ya en el paquete su motor de JavaScript (QuickJS): menos canciones sin resolver cuando YouTube aprieta
Correcciones: Un motor que contestaba «no he podido» dejaba la canción muda en lugar de probar el siguiente: ahora la cadena sigue hasta encontrar audio
```

````novedades-ca
Funcions: Si YouTube o yt-dlp fallen, la cançó surt per SoundCloud (motor propi i independent) sense que l'usuari noti el canvi
Millores: yt-dlp porta ja al paquet el seu motor de JavaScript (QuickJS): menys cançons sense resoldre quan YouTube estreny
Correccions: Un motor que contestava «no he pogut» deixava la cançó muda en lloc de provar el següent: ara la cadena segueix fins a trobar àudio
```


## 2.1.11 — Motor de resolución al día


El motor que resuelve el audio (**yt-dlp**) pasa de la versión del 23/11/2026 a
la del **02/12/2026**. YouTube cambia cosas cada pocas semanas y el panel ya
avisaba: «¡Revisar! YouTube está estrangulando la IP del servidor: 3 fallos a
la última hora». Con el motor al día vuelve a resolver con normalidad; y
mientras YouTube apriete, la cadena de respaldo sigue haciendo su trabajo
(SoundCloud → archive.org → audición de 30 segundos).

Sin cambios de configuración: se instala solo con el reinicio.

````novedades-es
Funciones: Motor de resolución actualizado (yt-dlp del 02/12/2026): menos canciones que no se pueden resolver cuando YouTube apriete la IP del servidor
Mejoras: Mientras YouTube apriete, la cadena de respaldo (SoundCloud, archive.org, audición de 30 s) llega más lejos con el motor al día
Correcciones: Las canciones que se quedaban en «no se ha podido resolver» vuelven a sonar
```

````novedades-ca
Funcions: Motor de resolució actualitzat (yt-dlp del 02/12/2026): menys cançons que no es poden resoldre quan YouTube estreny la IP del servidor
Millores: Mentre YouTube estreny, la cadena de reserva (SoundCloud, archive.org, audició de 30 s) arriba més lluny amb el motor al dia
Correccions: Les cançons que es quedaven en «no s’ha pogut resoldre» tornen a sonar
```


## 2.1.10 — El disco llena la pantalla y el cassette es de verdad

Todo lo que pidió Albert vista por vista el 03/12/2026, arreglado y dejado
preparado para desplegar junto a la siguiente mejora.

**Las vistas del Disco ocupan la pantalla.** Las cuatro (carátula
derritiéndose, cubo, lava y rueda del temps) se quedaban en una columna
estrecha en medio de la pantalla —el panel centra a sus hijos y el bloque
del disco se encogía a su contenido, 200 px en un móvil de 390—. Ahora el
disco se estira al ancho entero y los lienzos llenan la pantalla de borde a
borde.

**El cubo va detrás de la letra y sin aro.** Se veía cortado y con el anillo
de progreso por detrás. Ahora es el fondo de toda la vista y el anillo
desaparece: el cubo ya es el centro.

**El cassette no se cuela en las otras vistas.** Al pasar de la vista del
cassette a la del derretido, las bobinas se quedaban flotando encima. Ahora
vuelven a su pestaña siempre.

**La carátula se actualiza al cambiar de canción.** En la vista del
derretido la foto se quedaba en la canción anterior hasta cambiar de vista.
Ahora se pone al día sola, como la lava y la rueda.

**Y el cassette parece un cassette de verdad.** Estaba descentrado —un
comentario sin cerrar en el CSS se comía sus reglas— y era muy de líneas.
Ahora tiene cuerpo de plástico con tornillos, etiqueta de papel, bobinas con
dientes y la cinta corriendo entre ellas. En la etiqueta, el **título y el
artista de la canción que suena, en letra escrita a mano** (Caveat,
licencia libre, incrustada para que funcione sin conexión y se vea igual en
todos los móviles).

````novedades-es
Mejoras: Las vistas del Disco (carátula derritiéndose, cubo, lava y rueda) ocupan toda la pantalla, ya no se ven en una columna estrecha
Mejoras: El cubo va detrás del título y del artista y ya no se ve cortado ni con el anillo detrás
Correcciones: Las bobinas del cassette dejaban de verse fuera de su pestaña y flotaban sobre la vista del derretido
Correcciones: La carátula de la vista derretida se quedaba en la canción anterior al pasar de canción
Funciones: El cassette parece de verdad: cuerpo, tornillos, etiqueta y bobinas con dientes; y la etiqueta escribe el título y el artista a mano
Mejoras: Los títulos ya no llevan los adornos de publicación («(Official Video)», «| Lyrics», «[HD]», «(Explicit)»…): la canción es la misma, se busca, se oye y se guarda igual. Lo que de verdad es parte del título («ft. Aitana», «(2011 Remaster)», «(Live)») se queda
Funciones: Buscador dentro de la Biblioteca: escribe unas letras y aparecen solo las canciones que coinciden (por título, artista o álbum). Con 200 canciones se encuentra cualquiera
Correcciones: En el dúo, tocar el campo del código saltaba a la vista siguiente y no dejaba escribir: ahora se puede poner el código sin salirse
Mejoras: El cassette deja de ser una pestaña aparte: vive como una vista dentro de Disco, donde estaba el sentido
```

````novedades-ca
Millores: Les vistes del Disc (caràtula fent-se fòn, cub, lava i roda) ocupen tota la pantalla, ja no es veuen en una columna estreta
Millores: El cub va darrere del títol i de l'artista i ja no es veu tallat ni amb l'anell darrere
Correccions: Les bobines del cassette deixaven de veure's fora de la seva pestanya i flotaven sobre la vista fent-se fòn
Correccions: La caràtula de la vista fent-se fòn es quedava a la cançó anterior en passar de cançó
Funcions: El cassette sembla de debò: cos, cargols, etiqueta i bobines amb dents; i l'etiqueta escriu el títol i l'artista a mà
Millores: Els títols ja no porten els adornos de publicació («(Official Video)», «| Lyrics», «[HD]», «(Explicit)»…): la cançó és la mateixa, es busca, s'ou i es guarda igual. El que de debò és part del títol («ft. Aitana», «(2011 Remaster)», «(Live)») es queda
Funcions: Cerca dins la Biblioteca: escriu unes lletres i apareixen només les cançons que coincideixen (per títol, artista o àlbum). Amb 200 cançons es troba qualsevol
Correccions: Al dúo, tocar el camp del codi saltava a la vista següent i no deixava escriure: ara es pot posar el codi sense sortir-ne
Millores: El cassette deixa de ser una pestanya a part: viu com una vista dins del Disc, on estava el sentit
```


## 2.1.9 — La canción que viene suena, y el Dúo se ve

Dos apaños de la noche del 03/12/2026, los dos con evidencia en los registros
del servidor.

**1. Al acabar una canción, la siguiente NO sonaba.** La dirección de audio
se envolvía dos veces: la precarga la guardaba ya envuelta y el reproductor
la envolvía otra vez, así que el navegador pedía
«/api/audio-remoto?url=/api/audio-remoto?url=…» y el servidor contestaba
**403 «dirección no permitida»** (309 veces en el registro de una sola
tarde). Con la pantalla bloqueada era peor: el reintento depende de un
temporizador, y con la pantalla bloqueada los temporizadores están
suspendidos, así que la canción no arrancaba NUNCA. Ahora la dirección se
envuelve **una sola vez** y la siguiente canción suena a la primera.

**2. El botón «Dúo» no se veía.** Estaba debajo de la letra, y la caja de la
letra crece al cargar: se llevaba los botones por debajo del borde y
desaparecían (con las canciones que tienen letra, que son casi todas). Los
tres botones del karaoke —**Dúo**, «Canta y puntúa» y «Poner la letra»— están
ahora **arriba de la letra**, siempre a la vista, y la caja del dúo se abre
justo debajo de su botón.

````novedades-es
Funciones: El karaoke en dúo ya se ve siempre: el botón está arriba de la letra, no escondido detrás
Correcciones: Al terminar una canción la siguiente no sonaba (la dirección se pedía dos veces y el servidor la rechazaba): ahora empieza a la primera, también con la pantalla bloqueada
Mejoras: Los botones del karaoke (Dúo, Canta y puntúa, Poner la letra) están arriba de la letra: ya no se los lleva la pantalla cuando la letra es larga
```

````novedades-ca
Funcions: El karaoke en dúo ja es veu sempre: el botó és a dalt de la lletra, no amagat darrere
Correccions: En acabar una cançó la següent no sonava (la direcció es demanava dues vegades i el servidor la rebutjava): ara comença a la primera, també amb la pantalla bloquejada
Millores: Els botons del karaoke (Dúo, Canta i puntua, Posa la lletra) són a dalt de la lletra: ja no se'ls emporta la pantalla quan la lletra és llarga
```


## 2.1.8 — La cadena de respaldo de YouTube y el dúo de karaoke

Dos cosas para la noche de Albert (02→03/12/2026).

**1. La cadena de respaldo.** A veces YouTube va lento o no da audio: la
canción se quedaba en un error. Ahora, si YouTube falla o va por debajo de
150 KB/s, se salta solo al siguiente eslabón sin que el usuario se entere:

1. YouTube con **cinco clientes** distintos (android, web, tv, mweb y el
   normal): si uno va lento, se prueba el siguiente.
2. **SoundCloud** (audio completo, sin clave).
3. **archive.org** (audio completo, legal).
4. Audición de 30 segundos de Deezer o iTunes.
5. Y solo si todo falla, un error claro.

Los adornos (`remix`, `live`, `karaoke`…) que no se pidieron siguen
rechazándose, también en los respaldos: mejor un «no encontrado» que
canción equivocada.

**2. El dúo de karaoke, en dos móviles.** Dos personas cantan la MISMA
canción al mismo tiempo, cada una con SU MITAD de frases (las pares a una,
las impares a la otra), y al final el servidor junta las DOS notas en una
sola: la misma pantalla en los dos aparatos.

- Código de 5 letras para unirse, como «Amb els teus».
- La hora de empezar la fija el SERVIDOR: los dos móviles arrancan juntos
  aunque sus relojes no coincidan.
- El anfitrión manda la posición; el otro se ajusta.
- En la letra, las frases de la otra mitad se apartan (se ven apagadas):
  cada móvil ve de un vistazo qué le toca cantar.
- Solo se puntúan LAS PROPIAS frases: la voz del otro no cuenta.

````novedades-es
Funciones: Dúo de karaoke en dos móviles: cada uno con su mitad de frases y la nota juntada al final
Mejoras: Si YouTube va lento o falla, la canción sale igual por SoundCloud o archive.org sin enterarse el usuario
Correcciones: La nota del dúo se mandaba sin el código de sala y nunca llegaba al servidor
```

````novedades-ca
Funcions: Dúo de karaoke en dos mòbils: cadascú amb la seva meitat de frases i la nota junta al final
Millores: Si YouTube va lent o falla, la cançó surt igual per SoundCloud o archive.org sense que se n’adoni l’usuari
Correccions: La nota del dúo s’enviava sense el codi de sala i mai arribava al servidor
```


## 2.1.7 — El correo de la app vuelve a entrar en «Recibidos»

Lo que notó Albert (02/12/2026): *«lo que me mandas tú lo recibo en correos
recibidos; los que se mandan desde la app se reciben en todos los correos pero
no en recibidos.»*

**La causa:** los envíos de la app llevaban las cabeceras de correo masivo
(`List-Unsubscribe`, `List-Unsubscribe-Post`, `List-Id`). Esas tres son
exactamente la señal con la que Gmail dice «esto es publicitario» y aparta el
mensaje de la pestaña principal: entraba en «Todos los correos», no en
«Recibidos». Se pusieron en su día para no acabar en spam, pero con las cuentas
de una familia hacen más daño que bien.

**El arreglo:** esas cabeceras se mandan **solo a partir de 25 destinatarios**,
que es cuando Gmail y Yahoo las piden de verdad a los remitentes de volumen.
Por debajo, el correo sale como uno normal y entra en el buzón. El enlace de
baja sigue en el texto, que es donde lo lee la gente.

````novedades-es
Funciones: Nada nuevo
Mejoras: Los correos de la app entran en «Recibidos» en vez de apartarse
Correcciones: Las cabeceras de correo masivo hacían que Gmail no los mostrara en el buzón principal
```

````novedades-ca
Funcions: Res de nou
Millores: Els correus de l'app entren a «Rebuts» en lloc d'apartar-se
Correccions: Les capçaleres de correu massiu feien que Gmail no els mostrés a la bústia principal
```


## 2.1.6 — La pantalla negra al pedir entrar, el correo con la provisional, y la pestaña Correo

Tres cosas que Albert vio el mismo día.

**1. Pantalla negra al crear la cuenta.** La pantalla de «solicitud enviada»
vive dentro del panel de registro y mi código ocultaba el panel entero: se
quedaba la pantalla en negro. Ahora solo se esconde el formulario, y la
pantalla se ve como una pantalla de verdad:logo, «Solicitud enviada», qué pasa
a continuación y el botón «Volver». El título «Crear cuenta» y el «Volver» de
debajo se apartan mientras tanto, que despistaban.

**2. «No sé dónde gestiono la cuenta, desde admin».** Las secciones de
solicitudes no tenían pestaña: existían pero no había forma de abrirlas.

- Pestañas **«Solicitudes»** y **«Cuentas Pro»** en la fila de arriba.
- La de Solicitudes lleva un **globo rojo con las pendientes**.
- Se cargan al abrir su pestaña.

**3. La pestaña «Correo» no abría nada.** El botón existe pero no tiene panel:
se quedaba en blanco. Ahora abre el editor de correos, que es lo que se quiere
al pulsarla.

**4. El correo de bienvenida, completo.** Al aceptar una solicitud:

- **Idioma**: quien pide entrar elige español o catalán en el registro, y el
  correo sale en ese idioma.
- **Contraseña provisional**: quien acepta la pone (o la genera el servidor) y
  el correo la da diciendo que hay que cambiarla: *«Cámbiala cuando entres
  (Ajustes → Contraseña): es tuya y nadie más la debe saber.»* La contraseña que
  se escribió al registrarse ya no vale: es solo para pedir entrar.

````novedades-es
Funciones: Pestañas de Solicitudes y Cuentas Pro; el correo de bienvenida sale en español o catalán y con la contraseña provisional
Mejoras: La pantalla de solicitud enviada se ve como una pantalla de verdad
Correcciones: Pantalla negra al pedir entrar; la pestaña Correo no abría nada; el inicio se descoraba con títulos largos
```

````novedades-ca
Funcions: Pestanyes de Sol·licituds i Comptes Pro; el correu de benvinguda surt en castellà o català i amb la contrasenya provisional
Millores: La pantalla de sol·licitud enviada es veu com una pantalla de debò
Correccions: Pantalla negra al demanar entrar; la pestanya Correu no obria res; l'inici s'escorava amb títols llargs
```


## 2.1.6 — La pantalla negra al pedir entrar, y el inicio que se descorra

Dos cosas que Albert vio nada mismo, el 02/12/2026.

**1. «Creo cuenta nueva, sale el mensaje de que un administrador revisará su
solicitud y pantalla negra. Es poco profesional.»**

La pantalla de «solicitud enviada» vive DENTRO del panel de registro, y mi
código ocultaba el panel entero: se quedaba la pantalla en negro con el aviso
flotante y nada más.

- Ya no se oculta el panel, solo el formulario.
- Y la pantalla se ve como debe:logo, «Solicitud enviada», las dos líneas de
  qué pasa ahora y el botón «Volver». Nada de texto pelaje sobre negro.
- Además, el título «Crear cuenta» y el «Volver» de debajo del formulario se
  apartan mientras se muestra, que despistaban.

**2. «He creado una cuenta de invitado pero no sé dónde la gestiono, desde
admin.»**

Las secciones nuevas de solicitudes no tenían **pestaña**: existían en el panel
pero no había forma de abrirlas.

- Pestañas **«Solicitudes»** y **«Cuentas Pro»** en la fila de arriba.
- La de Solicitudes lleva un **globo rojo con el número** de peticiones
  pendientes: una petición de ingreso ya no se queda escondida.
- Se cargan al abrir su pestaña (la lista se quedaba vacía).

**3. Y de paso, el inicio que se descoraba.** Con títulos de sección larguísimos
(los nombres de las listas de Deezer), la pantalla se desplazaba de lado y las
filas se veían cortadas por la izquierda con los botones fuera. Ahora los
títulos se parten y ni el cuerpo ni la caja de la app se desplazan en
horizontal.

````novedades-es
Funciones: Pestañas de Solicitudes y Cuentas Pro en el panel, con el número de pendientes
Mejoras: La pantalla de solicitud enviada se ve como una pantalla de verdad
Correcciones: Pantalla negra al pedir entrar; el inicio se descoraba y cortaba las filas
```

````novedades-ca
Funcions: Pestanyes de Sol·licituds i Comptes Pro al panell, amb el nombre de pendents
Millores: La pantalla de sol·licitud enviada es veu com una pantalla de debò
Correccions: Pantalla negra al demanar entrar; l'inici s'escorava i tallava les files
```


## 2.1.5 — La alarma vio un motor fantasma, y el panel familiar a tu gusto

Dos cosas.

**1. El motor fantasma (lo destapó la alarma).** La tarjeta de la 2.1.4 funcionó
a la primera y dijo «Revisar» con razón: el servidor tenía **otro yt-dlp
instalado** (octubre de 2026) y el código lo usaba ANTES que el del paquete.
Actualizar el paquete no cambiaba nada.

- Ahora **manda el yt-dlp del paquete**; el del sistema queda de respaldo.
  Comprobado: 1752 extractores, noviembre de 2026, resuelve.
- La alarma ya no miente: lee la versión del paquete de su fichero y enseña
  también **la que se usa de verdad**, por si vuelve a aparecer un motor
  fantasma.

**2. Panel familiar: visible o no, cuenta por cuenta.** En la lista de usuarios
del panel hay un **interruptor** por persona («Panel familiar»). Desmarcado, esa
persona **no ve el botón** en su app. Por omisión se ve, como hasta ahora.

````novedades-es
Funciones: Interruptor de panel familiar por usuario en el panel de administración
Mejoras: El motor de resolución del paquete es el que manda; la alarma distingue paquete y motor en uso
Correcciones: La alarma leía la versión del sistema y podía mentir
```

````novedades-ca
Funcions: Interruptor de panell familiar per usuari al panell d'administració
Millores: El motor de resolució del paquet és el que mana; l'alarma distingeix paquet i motor en ús
Correccions: L'alarma llegia la versió del sistema i podia mentir
```


## 2.1.5 — La alarma vio un motor fantasma y ya manda el nuestro

La alarma de la 2.1.4 funcionó a la primera… y destapó que el servidor tenía
**otro yt-dlp instalado** (el de octubre de 2026) y el código lo usaba ANTES
que el del paquete. Traducción: actualizar el paquete no cambiaba nada.

**Dos arreglos:**

1. **Manda el yt-dlp del paquete.** El que viaja con nosotros es el que se
   usa; el instalado en el sistema queda como respaldo. Comprobado: 1752
   extractores, versión de noviembre de 2026, resuelve.
2. **La alarma dice la verdad.** Antes leía la versión con un `import`, que
   daba la del sistema y mentía. Ahora lee la del paquete de su fichero y
   además enseña **la que se usa de verdad**, por si algún día vuelve a haber
   un motor fantasma: si una de las dos está vieja, salta.

````novedades-es
Funciones: La alarma distingue la versión del paquete de la que se usa de verdad
Mejoras: El motor de resolución del paquete es el que manda (no el del sistema)
Correcciones: La alarma leía la versión del sistema y podía mentir
```

````novedades-ca
Funcions: L'alarma distingeix la versió del paquet de la que s'usa de veritat
Millores: El motor de resolució del paquet és el que mana (no el del sistema)
Correccions: L'alarma llegia la versió del sistema i podia mentir
```


## 2.1.4 — yt-dlp al día, y una alarma para la próxima vez

Dos cosas del mismo tema: el motor de resolución.

**1. yt-dlp actualizado.** El que había era de agosto de 2026; YouTube rompe
los extractores cada pocas semanas y con una IP de centro de datos estrangula
más. Ahora va con la versión de noviembre de 2026 (1752 extractores). La copia
vieja queda guardada por si hubiera que volver atrás.

**2. La alarma (la «ficticia» que pidió Albert).** En el panel de
administración hay una tarjeta nueva, **«Motor de resolución»**, que se pone
ROJA y avisa cuando:

- la versión publicada de yt-dlp es **más nueva** que la que llevamos (se
  consulta cada 12 h, sin clave), o
- **YouTube está estrangulando** la IP del servidor: 3 o más fallos de
  resolución en la última hora.

Así se actualiza cuando toca, no cuando ya no suena nada. Si no se puede
consultar la red, no salta la alarma: no se inventa.

````novedades-es
Funciones: Alarma en el panel cuando yt-dlp se queda atrás o YouTube estrangula la IP
Funciones: Motor de resolución actualizado (yt-dlp del 02/12/2026): menos canciones que no se pueden resolver cuando YouTube apriete la IP del servidor
Mejoras: Mientras YouTube apriete, la cadena de respaldo (SoundCloud, archive.org, audición de 30 s) llega más lejos con el motor al día
Correcciones: Las canciones que se quedaban en «no se ha podido resolver» vuelven a sonar
Correcciones: Canciones que dejaban de sonar por extractores antiguos de YouTube
```

````novedades-ca
Funcions: Alarma al panell quan yt-dlp es queda enrere o YouTube estrangula la IP
Funcions: Motor de resolució actualitzat (yt-dlp del 02/12/2026): menys cançons que no es poden resoldre quan YouTube estreny la IP del servidor
Millores: Mentre YouTube estreny, la cadena de reserva (SoundCloud, archive.org, audició de 30 s) arriba més lluny amb el motor al dia
Correccions: Les cançons que es quedaven en «no s’ha pogut resoldre» tornen a sonar
Correccions: Cançons que deixaven de sonar per extractors antics de YouTube
```


## 2.1.4 — yt-dlp al día (de agosto a noviembre de 2026)

El motor de resolución de YouTube iba con la versión de **agosto de 2026**, y
YouTube rompe los extractores cada pocas semanas. Con una IP de centro de datos
(la de tu servidor) estrangula aún más, así que las canciones empezaron a dar
«no se ha podido resolver».

**Actualizado a la versión de noviembre de 2026** (`2026.11.23`, 1752
extractores). Comprobado de verdad antes de subirlo:

- yt-dlp importa y resuelve (mismo vídeo de prueba de siempre).
- El respaldo de la 2.1.3 (audición de Deezer/iTunes cuando YouTube no deja)
  sigue funcionando con el motor nuevo.

La copia vieja queda guardada por si hubiera que volver atrás.

````novedades-es
Funciones: Nada nuevo
Funciones: Motor de resolución actualizado (yt-dlp del 02/12/2026): menos canciones que no se pueden resolver cuando YouTube apriete la IP del servidor
Mejoras: Mientras YouTube apriete, la cadena de respaldo (SoundCloud, archive.org, audición de 30 s) llega más lejos con el motor al día
Correcciones: Las canciones que se quedaban en «no se ha podido resolver» vuelven a sonar
Correcciones: Canciones que dejaban de sonar por extractores antiguos de YouTube
```

````novedades-ca
Funcions: Res de nou
Funcions: Motor de resolució actualitzat (yt-dlp del 02/12/2026): menys cançons que no es poden resoldre quan YouTube estreny la IP del servidor
Millores: Mentre YouTube estreny, la cadena de reserva (SoundCloud, archive.org, audició de 30 s) arriba més lluny amb el motor al dia
Correccions: Les cançons que es quedaven en «no s’ha pogut resoldre» tornen a sonar
Correccions: Cançons que deixaven de sonar per extractors antics de YouTube
```


## 2.1.3 — Si YouTube no deja, la canción suena igual (30 s)

Incidencia del 02/12/2026, en producción: de pronto todas las canciones daban
«no se ha podido resolver». El servidor está en un centro de datos y **YouTube
estrangula esas IPs**: `yt-dlp` se queda sin dirección de audio y la app no
sonaba nada. Desde el móvil de Albert había funcionado toda la mañana.

**Arreglado, en dos pasos:**

1. `yt-dlp` se intenta con **más clientes** (android, web, tv, mweb) antes de
   darse por vencido: el que funciona hoy en YouTube puede no funcionar mañana.
2. Si aun así no se puede, se busca la **MISMA canción** en Deezer o iTunes
   (catálogos abiertos, sin clave) y se ofrece su **audición de 30 segundos**,
   diciéndolo con una nota. No se inventa nada: es el fragmento que legalmente
   se puede oír. Suena algo en lugar de nada.

````novedades-es
Funciones: Nada nuevo
Mejoras: La resolución de YouTube se reintenta con más clientes y, si falla, suena la audición de 30 s de la misma canción
Correcciones: Las canciones dejaban de sonar con «no se ha podido resolver» cuando YouTube estrangula la IP del servidor
```

````novedades-ca
Funcions: Res de nou
Millores: La resolució de YouTube es reintenta amb més clients i, si falla, sona l'audiència de 30 s de la mateixa cançó
Correccions: Les cançons deixaven de sonar amb «no s'ha pogut resoldre» quan YouTube estrangula la IP del servidor
```


## 2.1.2 — El fallo que dejó la app sin arrancar (cuentas Pro y admin)

Lo vio Albert nada más reiniciar: «⚠ SoundDS no va bien (1): "null is not an
object" (evaluating 'r.prueba.dias')». Con eso la app no terminaba de entrar.

**La causa:** al pedir el estado de la cuenta Pro se leía `r.prueba.dias` sin
mirar si `prueba` existía. Solo la tienen las cuentas en período de prueba: una
cuenta Pro o un administrador **no la tienen**, así que para ellas la lectura
reventaba. Como esa función se llama al entrar, **les pasaba a todas las
cuentas Pro y de administración**.

**Arreglado:** se mira si está, y si no hay prueba se dice solo «Cuenta Pro
activa», sin inventar días.

````novedades-es
Funciones: Nada nuevo
Mejoras: Nada
Correcciones: La app no arrancaba para cuentas Pro y de administración
```

````novedades-ca
Funcions: Res de nou
Millores: Res
Correccions: L'app no arrancava per a comptes Pro i d'administració
```


## 2.1.1 — La pantalla de bloqueo ya no se queda sin la siguiente canción

Incidencia de Albert (02/12/2026): «muchas veces cuando pasas de canción pone
reintentando. Esto es genial porque si no encuentra la canción a la primera
vuelve a buscar. El problema es cuando pasa con la pantalla bloqueada: pierde el
foco cuando termina la canción y hasta que no desbloqueas no hace el reintento,
ya no puedes escuchar la siguiente. En la pantalla de bloqueo ni aparecen los
botones ni la carátula».

**La causa:** con el móvil bloqueado iOS suspende la red y los temporizadores de
la app. La canción siguiente se resolvía con una petición al servidor más una
espera de 900 ms entre intentos: las dos se congelaban hasta desbloquear. Y
mientras, el reproductor se vaciaba, así que la pantalla de bloqueo se quedaba
en «Sin contenido».

**Arreglado:**

- Los datos de la canción que viene (título y artista) se publican en la sesión
  de medios **ANTES** de buscar su dirección: la pantalla de bloqueo y CarPlay
  enseñan la canción correcta mientras carga, no un hueco vacío.
- Ese estado es `paused`, no `playing`: no aparece «en marcha» algo que todavía
  no suena.
- Al volver a verse la app, la canción que se había quedado a medias **se
  reintenta sola**: no hay que desbloquear y darle a nada.
- Si la canción no se puede resolver, la sesión de medios vuelve a la anterior,
  que sí sonaba.

````novedades-es
Funciones: Nada nuevo
Mejoras: La pantalla de bloqueo enseña la canción que viene y sigue sola al desbloquear
Correcciones: La siguiente canción se quedaba colgada con el móvil bloqueado
```

````novedades-ca
Funcions: Res de nou
Millores: La pantalla de bloqueo ensenya la cançó que ve i segueix sola al desbloquejar
Correccions: La cançó següent es quedava penjada amb el mòbil bloquejat
```


## 2.1.0 — La puerta con cerradura: nadie entra sin que un admin lo autorice

Lo que pidió Albert (02/12/2026): «ahora cualquiera puede crearse una cuenta y
entrar a la app sin restricción. No debe entrar cualquiera: para entrar debe
darle permiso un admin». Patrón copiado de LibraryDS, que lo tiene resuelto.

### Registrarse ahora es PEDIR ENTRAR

- Ya no se crea la cuenta al registrarse: se guarda una **solicitud** con el
  usuario, el **correo** y la clave que la persona eligió (hasheada).
- Un usuario que ya existe recibe **la misma respuesta** que uno nuevo: nadie
  puede saber desde fuera si una cuenta existe.
- La beta privada (código de invitación) se respeta **además**: hacen falta las
  dos cosas.

### Panel de administración: dos listas nuevas

- **«Solicitudes de ingreso»**: usuario, correo y cuándo.
  **Aceptar** crea la cuenta con **7 días de prueba** (como LibraryDS) y manda
  el **correo de bienvenida** (el del icono en Android e iPhone y lo que hace
  la app). **Denegar** manda el correo de rechazo: formal pero desenfadado, con
  `detect.studio.pro@gmail.com`, y **sin pie de baja**.
- **«Solicitudes de cuenta Pro»**: quien pide Pro desde su perfil aparece aquí.
  «Marcar como pagado y aprobar» deja la cuenta en Pro **un año entero**; si ya
  tenía Pro, los días se **suman** desde la fecha de fin (no se pierde lo
  pagado). «Rechazar» avisa por correo.

### Cuenta Pro: 15 € al año

- En el **perfil** de cada persona: «Hacerme Pro (15 €/año)». Se **pide**, nunca
  se concede uno mismo.
- Con Pro se tienen todas las funciones; sin límites.

### El correo de los usuarios, por fin visible

En la tabla de usuarios del panel va **debajo del nombre**, para que quepa en
el móvil sin tener que desplazar la tabla (antes era una columna aparte que
costaba encontrar). El rol se sigue cambiando desde el ✎.

### También, de paso

- Las rutas de administración **sin sesión** ya no revientan: sin sesión → 401,
  con sesión pero sin rol de administrador → 403. (Antes el servidor cerraba la
  conexión sin responder.)

````novedades-es
Funciones: Registro con aprobación del administrador; solicitudes de ingreso y de cuenta Pro en el panel; correo de bienvenida y de rechazo automáticos; cuenta Pro de 15 €/año
Mejoras: El correo de cada usuario se ve en el panel; las cuentas nuevas empiezan con 7 días de prueba
Correcciones: Las rutas de administración sin sesión ya no dejan la conexión colgada
```

````novedades-ca
Funcions: Registre amb aprovació de l'administrador; sol·licituds d'ingrés i de compte Pro al panell; correu de benvinguda i de rebuig automàtics; compte Pro de 15 €/any
Millores: El correu de cada usuari es veu al panell; els comptes nous comencen amb 7 dies de prova
Correccions: Les rutes d'administració sense sessió ja no deixen la connexió penjada
```


## 2.0.0 — Cinco vistas, descubrimientos y el salto de número

Versión grande, no de número: todo lo de dentro se ha escrito y probado
hoy. Albert pidió «mejoras tan grandes que te cuesten de verdad», y estas son.

### Las CINCO VISTAS del modo Disco (como las pidió el 01/12)

Tocando dentro se pasa de una a otra; el nombre sale abajo.

1. **Dalí** — solo la carátula derritiéndose y goteando.
2. **Cubo** — la carátula en el anillo y debajo un cubo 3D de verdad: tres
   caras a la vista, nueve baldosas de color en cada una, la de arriba con más
   luz que la de lado, girando y encendiéndose cada baldosa con SU banda del
   espectro.
3. **Lava** — el panel entero es un mar de lava (tres capas de olas, costra
   brillante) y la carátula flota encima: la lava **salpica la carátula** y
   gotea por ella.
4. **Rueda del tiempo** — la carátula dentro de un círculo y el aro **va
   cambiando de color con el tiempo de la canción**, con las marcas de minuto
   y lo que falta como hilo de luz.
5. **Cassette** — el cassette de siempre, como una vista más.

### DESCUBRIMIENTOS: lo que no sabías que tenías en casa

Sección nueva en el Inicio:

- **Joyas escondidas** — de tus artistas de siempre, lo que menos has
  escuchado, hasta lo que no has oído NUNCA. Cada fila dice por qué está.
- **Descubre esta semana** — una lista que **se renueva sola cada lunes** (la
  semilla es la semana ISO), con botón para ponerla entera.
- **Tu día musical** — lo que más sonaba el día que abriste la cuenta.
- **Décadas** — tu música década a década, y la década donde andas flojo se
  MARCA. Tocas una y busca **fuera** música de esa década.
- **Banda sonora del mes** — lo que más ha sonado en casa este mes.
- **Lo que escucháis juntos** — las canciones que han escuchado dos o más de
  casa; de los demás solo se ve cuántos, nunca quién.

### Karaoke: tu nota te sigue a cualquier aparato

La mejor nota por canción se guarda **en el servidor** (antes vivía en el
navegador y se perdía al cambiar de móvil) y hay **ranking de la casa**
(nombre y nota, nada más). Además, la línea de la letra **se enciende
cuando la cantas afinada**.

### Callejón sin salida

Si te pones tres canciones seguidas del mismo artista, el automático salta a
otra y te lo dice. No molesta: solo cambia.

### Arreglos que iban con esto

- **Spotify SÍ se lee en el Buscador** (página embed, sin clave): canción,
  lista o álbum. El letrero de «Spotify no se puede» era falso y llevaba años
  ahí.
- **Cambio de cuenta ya no deja datos de la otra**: la memoria musical, los
  gustos, la biblioteca, los favoritos y el historial se vacían al volver al
  acceso, y al entrar la app recarga entera. Era el fallo que vió Albert con
  la cuenta nueva de Eric.
- Ninguna cuenta puede nacer con un id repetido.
- El correo con «Tus datos» ya salta de línea (enseñaba `<br>` escrito).
- `tests/test_enlace_cliente.js` estaba en rojo por un marcador viejo.

````novedades-es
Funciones: Cinco vistas en el modo Disco (Dalí, Cubo, Lava, Rueda del tiempo, Cassette); Descubre esta semana, Joyas escondidas, Décadas, Tu día musical; ranking de karaoke de la casa
Mejoras: La letra se enciende cuando cantas afinado; Spotify se lee en el Buscador; la nota del karaoke se guarda en el servidor
Correcciones: Una cuenta nueva ya no ve los datos de la anterior; ninguna cuenta nace con id repetido
```

````novedades-ca
Funcions: Cinc vistes al mode Disc (Dalí, Cub, Lava, Roda del temps, Cassette); Descobreix aquesta setmana, Joies amagades, Dècades, El teu dia musical; rànquing de karaoke de casa
Millores: La lletra s'encén quan cantes afinat; Spotify es llegeix al Cercador; la nota del karaoke es guarda al servidor
Correccions: Un compte nou ja no veu les dades de l'anterior; cap compte neix amb id repetit
```


## 1.6.14 — El derretido como fondo, y el disco se ve entero

Correcciones sobre la marcha, con lo que Albert fue viendo en su móvil:

- **El derretido ya se queda con la carátula que suena.** Iba turnando con
  otras de la biblioteca y cambiaba de canción por su cuenta. Ahora es la que
  suena, sin más.
- **El derretido ya no tapa el disco.** Es el fondo, no el protagonista: ha
  bajado de opacidad, y la lava y las escenas han subido por encima de él (un
  elemento absoluto con z-index gana a cualquiera que no lo tenga, y por eso
  solo se veía el derretido y «ninguna vista más»).
- **El aro ya no se ve cortado por arriba.** El lienzo nuevo medía el alto
  ENTERO del panel y entraba en el cálculo del tamaño del anillo, que salía
  desbaratado. Ahora se descuenta, como la lava.
- **Las siete escenas del disco se ven otra vez** —disolución, anillo, vertido,
  gota, **cubo**, **marcos** (la puerta) y **vinilo**— y se cambian tocando
  dentro.

````novedades-es
Funciones: Nada nuevo
Mejoras: El derretido es el fondo; el disco se ve entero con sus escenas
Correcciones: La carátula cambiaba sola; el aro salía cortado
```

````novedades-ca
Funcions: Res de nou
Millores: El derretiment és el fons; el disc es veu sencer amb les seves escenes
Correccions: La caràtula canviava sola; l'arc sortia tallat
```


## 1.6.13 — La carátula derritiéndose, en el modo Disco

Albert pasó las imágenes de referencia y la dirección era clara: «la imagen de
la cabeza sería la carátula, el resto así. Pero no en una pestaña aparte que se
llame Dalí: esto es lo que debe verse de forma DINÁMICA en la pestaña Disco».

- **El efecto vive en el modo Disco.** Ya no hay una pestaña «Dalí»: la
  carátula se derrite como **fondo de todo el panel**, y el anillo de progreso
  con la carátula dentro va **encima**. Es la composición de la referencia:
  arco, carátula dentro, y alrededor la pintura fluyendo.
- **Ya no deja hueco arriba.** El escurrido *desplazaba* la imagen hacia abajo,
  así que a los pocos segundos la parte de arriba se quedaba vacía y parecía un
  fallo. Ahora la franja se **estira** hacia abajo, en un ciclo de 4,5 s: se
  descuelga, se suelta y vuelve a empezar.
- **Ondas de energía.** Tres bandas de color en los colores del acento de la
  app que fluyen por abajo y por los bordes, subiendo y bajando. Es lo que
  separa «una mancha» de las imágenes de referencia.
- Relativo al alto del lienzo, no en píxeles: se ve igual en un móvil y en una
  pantalla grande.

**Honestidad:** no es un render 3D fotorrealista — eso no se hace en tiempo real
en un navegador—. Es la carátula real estirándose y goteando, con ondas de
color alrededor. Si al verlo quieres más o menos derretido, se cambia en cuatro
números.

````novedades-es
Funciones: Nada nuevo
Mejoras: La carátula se derrite en el modo Disco, como en las imágenes de referencia
Correcciones: La vista dejaba huecos vacíos al escurrirse
```

````novedades-ca
Funcions: Res de nou
Millores: La caràtula es derriteix al mode Disc, com a les imatges de referència
Correccions: La vista deixava buits buits en relliscar
```


## 1.6.12 — El Dalí ya se ve

- **El modo Dalí no pintaba nada: la carátula salía de donde tenía que salir.**
  El motor tenía dos caminos para avanzar el tiempo —`requestAnimationFrame` y
  un temporizador de respaldo— y cada uno leía el reloj a su manera: uno da
  los segundos desde que se abrió la página y el otro la fecha completa. Al
  restarlos salía un número de millones, y multiplicado por la velocidad del
  derretido la franja se dibujaba **miles de píxeles más abajo**, fuera del
  lienzo. El lienzo se quedaba negro sin mostrar ningún error, que es lo peor
  que le puede pasar a una animación.
- **Ahora los dos caminos usan el mismo reloj y el salto de tiempo está
  acotado** (ni negativo ni exagerado). Verificado: el tiempo se mantiene
  sano y el lienzo pinta de verdad.

````novedades-es
Funciones: Nada nuevo
Mejoras: El modo Dalí ya funciona
Correcciones: La vista Dalí se quedaba en negro
```

````novedades-ca
Funcions: Res de nou
Millores: El mode Dalí ja funciona
Correccions: La vista Dalí es quedava en negre
```


## 1.6.11 — Que el álbum salga el álbum, no un recopilatorio

- **El álbum de una canción ahora es el álbum de verdad.** Antes salía a
  menudo un recopilatorio: con «Here Comes the Sun» daba *Alphabessential* (54
  pistas) y con «Malamente» no la encontraba de ninguna manera. Ahora:
  - el título de casa que esté **dentro** del de fuera cuenta como el mismo
    (MusicBrainz llama a «Malamente» *«MALAMENTE (Cap.1: Augurio)»*, y sin eso
    la canción se descartaba);
  - los recopilatorios, directos y remezclas se descartan;
  - si el álbum tiene **más de dos artistas**, es un recopilatorio disfrazado y
    también se descarta;
  - de lo que queda se prefiere el que tenga **pinta de álbum** (entre 9 y 20
    pistas) y que contenga la canción, no el primero que llegue.

  **Cómo queda ahora, sin adornos:** con Els Catarres sale el álbum correcto
  (*Cançons 2011*, 13 pistas). Con Rosalía sale el **single** de «Malamente»
  de 2018 —que es real y está fechado, pero no es el disco—. Con The Beatles
  sigue saliendo un recopilatorio de 19 pistas. No está perfecto; está mejor y
  dice la verdad de lo que enseña.
- **«Música parecida» buscaba siempre el top cuando MusicBrainz no tenía
  relaciones.** Con artista propio muy conocido eso daba resultados raros. Se
  mantiene como segunda vía —es mejor música de fuera que nada— pero ahora se
  dice claramente en la respuesta («deezer-fuera»), para saber de dónde salió.

````novedades-es
Funciones: Nada nuevo
Mejoras: El álbum de cada canción es el álbum real, no un recopilatorio
Correcciones: «Malamente» no encontraba su álbum
```

````novedades-ca
Funcions: Res de nou
Millores: L'àlbum de cada cançó és l'àlbum real, no un recopilatori
Correccions: «Malamente» no trobava el seu àlbum
```


## 1.6.10 — Buscar fuera: música parecida y el álbum de cada canción

- **«Escoltar música semblant» busca FUERA.** Hasta ahora solo miraba en tu
  biblioteca, así que con un artista poco habitual la cola se quedaba en dos
  canciones. Ahora, si en casa hay pocos, busca artistas parecidos y canciones
  de verdad fuera y las resuelve enteras —como hace «Descobrir»—. Si
  MusicBrainz no tiene relaciones para ese artista, se tira del top del día,
  que siempre responde. Verificado: 30 canciones.
- **«Veure àlbum» ya no está muerto.** De tus 110 canciones ninguna tenía
  álbum guardado, así que el botón siempre decía «no té àlbum». Ahora, si la
  canción no tiene álbum en casa, se pregunta fuera a qué álbum pertenece y se
  muestran sus pistas con su número y su duración; tocando una se busca la
  canción entera y suena. Verificado con «Jenifer» → *Cançons 2011*, 13 pistas.
  Tiene límites, y están anotados abajo.
- **MusicBrainz deja de rendirse a la primera.** Pide una consulta por segundo
  y cuando te pasas contesta 503; con eso, funciones enteras se quedaban sin
  datos y parecían no hacer nada. Ahora se reintenta dos veces con margen
  creciente.
- **Modo Dalí (en pruebas).** Una vista nueva en la pantalla de escucha donde
  la propia carátula se derrite y se va turnando con otras, en el estilo de los
  relojes de Dalí. **Está a medias**: el motor funciona pero la versión que
  llega hoy no lo pinta; lo termino en la siguiente. No rompe nada más.

````novedades-es
Funciones: Nada nuevo
Mejoras: «Música parecida» busca fuera; el álbum se busca desde la canción
Correcciones: «Veure àlbum» no servía de nada
```

````novedades-ca
Funcions: Res de nou
Millores: «Música semblant» busca fora; l'àlbum es busca des de la cançó
Correccions: «Veure àlbum» no servia de res
```


## 1.6.9 — Lo que se veía mal, y los botones que no explicaban nada

- **El texto de ayuda de la pantalla de escucha se cortaba.** En una ventana
  baja la caja no se podía desplazar y el último párrafo —dos líneas— se
  quedaba fuera, sin poder llegar a leerlo. Ahora se desplaza.
- **Los filtros del Inicio no hacían nada visible.** De las catorce secciones
  que tiene el Inicio, solo cuatro se filtraban: las otras diez salían
  siempre, así que darle a «Popular» o «Tendencias» no cambiaba la pantalla.
  Ahora cada filtro enseña lo suyo:
  - **Todo** — todas las secciones.
  - **Popular** — lo que suena, lo más escuchado, artistas que te gustan y más
    del artista de turno.
  - **Tendencias** — lo que suena, lo que retomas y las canciones que hace
    tiempo no suenan.
  - **Novedades** — lo que se ha añadido últimamente a la biblioteca y lo que
    todavía no has escuchado. Antes «Novedades» enseñaba los favoritos, que no
    es lo que dice su nombre.
- **«Descobrir» ahora se ve lo que hace.** Se abre la cola con la lista de
  canciones que van a sonar —que no se borra a los tres segundos como el aviso
  flotante— y mientras busca dice que está buscando. Antaño no quedaba claro
  si la música empezaría al terminar la canción actual o ya.
- **«Ràdio d'aquest artista» ya no pide tener algo sonando.** Si no suena nada
  él mismo coge una canción para empezar y dice con cuál. Antes se negaba con
  «primer posa alguna cosa a sonar», que es justo lo que la radio tendría que
  evitar.
- **La ventana de la cola se titula con lo que suena**, no con un título
  genérico: así se entiende de dónde ha salido esa lista.

````novedades-es
Funciones: Nada nuevo
Mejoras: Los filtros del Inicio ya se notan; «Descobrir» y «Ràdio» se entienden
Correcciones: El texto de ayuda se cortaba en una ventana baja
```

````novedades-ca
Funcions: Res de nou
Millores: Els filtres de l'Inici ja es noten; «Descobrir» i «Ràdio» s'entenen
Correccions: El text d'ajuda es tallava en una finestra baixa
```


## 1.6.8 — El disco sin cortar, y buscar fuera cuando en casa no hay

### Lo que arregla esta versión (todo comprobado en producción, con el móvil)

- **El botón ▶ de una lista la reproduce DIRECTA.** Antes abría siempre la
  ventana de «¿cómo quieres reproducir la lista?» y había que pasar por ahí
  cada vez. Eligir el orden es ahora la excepción, con su propio botón dentro
  de la lista («Elegir orden»). *«Debería ponerse automático, solo pongo en
  cola con el botón si quiero un orden personalizado.»*
- **Una lista ya pasa sola a la siguiente canción, también con la pantalla
  bloqueada.** En el iPhone el evento «ended» no siempre llega: la canción se
  paraba y la lista se quedaba en esa para siempre. Ahora, si la canción está a
  menos de medio segundo del final y sigue sonando, se pasa a la siguiente por
  otro camino, sin que salte dos veces.
- **La Ayuda se quedaba con las Novedades dentro.** El botón de cerrar estaba
  asignado DOS veces y el segundo pisaba al primero: al cerrar las novedades no
  se devolvía el contenido anterior, y al volver a abrir la Ayuda se seguían
  viendo las novedades. Un solo cierre para las dos.
- **La Configuración no rellenaba sus desplegables.** El mismo patrón: un
  «envoltorio» sobre el botón de abrir, pisado por otra asignación más abajo.
  Ahora es una sola función y los desplegables sí muestran lo guardado.
- **Dos grises no llegaban al mínimo de legibilidad** (4,3:1 y 3,9:1, por
  debajo del 4,5:1 que hace falta). Eran el color de los botones de navegación
  de abajo y de las etiquetas pequeñas de los paneles. Aclarados a 5,1:1 y
  5,8:1.
- **Lo de 1.6.8 anterior, que no llegó a publicarse junto**: el modo Disc que
  quedaba cortado por abajo, «Descobrir» buscando fuera aunque no tengas
  biblioteca, y «Coneix aquesta cançó» con el resumen de la Wikipedia del
  artista en lugar de una pantalla en blanco.

````novedades-es
Funciones: Nada nuevo
Mejoras: ▶ reproduce la lista directa; «Conoce esta canción» te cuenta algo
Correcciones: La lista no pasaba a la siguiente; la Ayuda se quedaba con las novedades
```

````novedades-ca
Funcions: Res de nou
Millores: ▶ reprodueix la llista directa; «Coneix aquesta cançó» t'explica alguna cosa
Correccions: La llista no passava a la següent; l'Ajuda es quedava amb les novetats
```

- **El modo Disc quedaba cortado por abajo.** El panel forzaba
  `overflow: hidden` y esa regla, más específica, anulaba la de
  `overflow-y: auto` que había justo debajo: en una ventana baja la lava y las
  barras se quedaban fuera. Ahora se desplaza y no se corta nada.
- **«Descobrir» funciona aunque no tengas nada en la biblioteca.** Si las tres
  fuentes de siempre no dan candidatos, se tira de las novedades de fuera
  (otra puerta a lo mismo) antes de decir que no hay nada.
- **«Coneix aquesta cançó» ya no deja la pantalla en blanco.** Cuando la
  canción no está en la base de casa, se enseña el título y el artista y, si
  se puede, el resumen de la Wikipedia de ese artista con un enlace para
  seguir leyendo. Antes salía una línea sola y parecía que la app se había
  roto.
- **Prueba nueva** (`tests/test_disc_descubrir.js`) para los tres.

````novedades-es
Funciones: Nada nuevo
Mejoras: «Descubrir» busca aunque no tengas biblioteca; «Conoce esta canción» te cuenta algo
Correcciones: La vista «Disco» quedaba cortada por abajo
```

````novedades-ca
Funcions: Res de nou
Millores: «Descobrir» busca encara que no tinguis biblioteca; «Coneix aquesta cançó» t'explica alguna cosa
Correccions: La vista «Disc» quedava tallada per avall
```


## 1.6.7 — Lo que se veía mal en el móvil, arreglado

Todo esto lo encontró Albert en el iPhone el 01/12/2026, uno por uno.

- **El radar se veía con las claves crudas** («radar.eje.novedad»,
  «radar.eje.profundidad»…). No faltaban traducciones: el radar de
  descubrimientos las tiene con otro prefijo (`radarDesc.eje.*`), pero el
  código las pedía con `t('radar.eje.' + clave) || t('radarDesc.eje.' + clave)`
  y ese `||` **nunca llegaba a funcionar**, porque `t()` cuando una clave no
  existe devuelve la propia clave, no vacío. Ahora se compara el resultado con
  la clave pedida para saber si ha fallado de verdad. El mismo patrón estaba
  en los avisos de «Experience».
- **La voz del DJ no se oía**. Desde 1.6.3 se preferían las voces «mejoradas»
  del sistema (`localService === false`), y en el iPhone esas se aceptan y no
  suenan: el DJ se quedaba mudo sin dar ningún error. Se vuelve a la voz local
  de siempre y, por si acaso, si en medio segundo no ha empezado se reintenta
  con la voz por defecto del navegador.
- **El botón «Jugar» no se leía**: texto blanco sobre fondo gris del navegador.
  El juego no tenía CSS propio. Ahora tiene el mismo aspecto que el resto de la
  app, al igual que las cuatro opciones para elegir canción.
- **El ecualizador no se podía cerrar**. Al abrirse el panel, el botón que lo
  abría quedaba debajo y fuera de la vista. Lleva su propia ✕. Y de paso, al
  abrirlo queda marcado el preset que corresponde (antes no había ninguno
  marcado), el ecualizador en reposo se ve como un ecualizador de verdad y las
  barras se cuentan de verdad: eran 1024 barras de 0,2 px, una masa uniforme.
- **Desborde de pantalla en Inicio y en el resumen musical**. Dos causas: los
  subtítulos de las filas no se truncaban, y el nombre accesible del
  calendario —que lista los 56 días uno a uno— se veía en pantalla porque la
  clase `.sr` que debía ocultarlo no estaba definida en ninguna hoja de
  estilos. Ahora se trunca, la clase existe y el nombre accesible es un
  resumen de una línea.
- **Cuatro pruebas nuevas** para que nada de esto se vuelva a colar: la voz
  del DJ y los botones, el radar y las claves crudas, y el nombre accesible
  del calendario.

````novedades-es
Funciones: Nada nuevo
Mejoras: El radar se lee con palabras; el ecualizador abre marcado y se cierra; el botón «Jugar» se lee
Correcciones: La voz del DJ no sonaba; la pantalla se desbordaba con textos largos
```

````novedades-ca
Funcions: Res de nou
Millores: El radar es llegeix amb paraules; l'equalitzador obre marcat i es tanca; el botó «Jugar» es llegeix
Correccions: La veu del DJ no sonava; la pantalla es desbordava amb textos llargs
```


## 1.6.6 — Los diálogos y los avisos se ven otra vez

- **«Dormir» y «Ràdio d'aquest artista» (y todas las demás ventanas) no se
  veían desde la pantalla de escucha.** No es que no hicieran nada: la
  pantalla de escucha es una capa a pantalla completa con `z-index: 95`, por
  encima de la capa de los diálogos (90) y del mensaje flotante (80). Todo lo
  que se abriera desde dentro —el reloj de «Dormir», «Ayuda», «Config», el
  juego, la cola— nacía **detrás**. Ahora la escucha se apila en 60: sigue
  tapando la app de detrás y deja ver los diálogos. Y el mensaje flotante
  sube a 400, para que se lea desde cualquier pantalla.
- **El mensaje flotante ya no se queda en el sitio del reproductor** cuando
  la pantalla de escucha está abierta: baja abajo del todo.
- **Prueba nueva** (`tests/test_capas.js`): vigila el orden de apilamiento
  para que la pantalla de escucha no vuelva a tapar los diálogos.

````novedades-es
Funciones: Nada nuevo
Mejoras: Las ventanas y los avisos se ven otra vez desde la pantalla de escucha
Correcciones: «Dormir» y «Ràdio de este artista» parecían no hacer nada
```

````novedades-ca
Funcions: Res de nou
Millores: Les finestres i els avisos es veuen una altra vegada des de la pantalla d'escolta
Correccions: «Dormir» i «Ràdio d'aquest artista» semblava que no feien res
```


## 1.6.5 — El error que dejaba la pantalla de escucha muda

- **La pantalla de escucha se quedaba a medias en el iPhone** (carátula sin
  pestañas, y «Radio de este artista», «Descubrir» y «Dormir» que no hacían
  nada). La causa era UN carácter: `letraMarcada` estaba declarada con
  `const` y `letraMarcarPalabra` la reasignaba. Reasignar una constante es un
  error que Safari anuncia como *"Attempted to assign to readonly property"*
  y que saltaba en **cada avance de la canción** que tuviera letra palabra por
  palabra — o sea, en cuanto sonaba cualquier canción de verdad.
- **La fila de pestañas ya no depende del scroll horizontal.** El cambio de
  1.6.3 (`overflow-x: auto` + `scroll-snap`) hacía que en el iPhone la fila
  ENTERA desapareciera. Ahora usa `flex-wrap: wrap`: la pestaña que no cabe
  baja a la segunda fila y se ve, que es lo que importa.
- **La app detecta cuando el navegador le da un `app.js` viejo.** Si el
  service worker sirve código guardado de otra versión, se recarga sola (como
  máximo dos veces, no entra en bucle) y, si sigue, avisa con un mensaje claro
  en lugar de quedarse muda. Esto es lo que hizo que Albert viera un error de
  una versión que ya estaba arreglada.
- **Arreglo de raíz protegido con prueba**: `tests/test_arranque_costantes.js`
  impide que una constante de nivel superior se pueda reasignar (Node no lo
  ve: `node --check` solo mira sintaxis) y que la fila de pestañas vuelva a
  depender del scroll.

````novedades-es
Funciones: Nada nuevo
Mejoras: La app se da cuenta si el navegador le guarda una versión antigua y se arregla sola
Correcciones: La pantalla de escucha se quedaba a medias y varios botones no hacían nada
```

````novedades-ca
Funcions: Res de nou
Millores: L'aplicació s'adona si el navegador li desa una versió antiga i s'arregla sola
Correccions: La pantalla d'escolta es quedava a mitges i diversos botons no feien res
```


## 1.6.4 — Karaoke legible, cassette de verdad y arranque vigilado

- **Karaoke**: las palabras se pegaban («Vayvieneelsilencio»). La línea de la
  letra es `display: flex` y en flex los espacios entre los `<span>` no se
  pintan: ahora el hueco entre palabras es un `gap` y la letra se lee.
- **Cassette**: antes solo se veía la foto y no hacía nada. El manejador del
  modo vivía en su propio `onclick`, que la línea general de las pestañas
  pisaba después, y la aguja del VU leía `window.analizarNivel`, una función
  que no existe en ningún sitio. Ahora las bobinas giran, la cinta corre y la
  aguja se mueve con el sonido de verdad, y todo se apaga al salir del modo o
  de la pantalla de escucha.
- **Arranque vigilado**: si el navegador sirve un `index.html` guardado de una
  versión anterior, la página se recarga sola antes de que nada falle; y si el
  JavaScript se rompe de todas formas, se pinta un aviso en pantalla con el
  motivo (15 segundos, se cierra tocándolo) en lugar de dejar la app muda.
- **«¿Qué suena?» ya no puede tumbar el servidor**: las tres bibliotecas que
  usa el reconocimiento de Shazam (`requests`, `numpy`, `typing_extensions`)
  se cargaban de forma obligatoria, así que si faltaba una, SoundDS no
  arrancaba ENTERO. Ahora son opcionales y el reconocimiento dice «no lo
  conozco» en lugar de dejar la app caída. Además `typing_extensions` sobraba
  del todo (Python la tiene dentro).
- **Pruebas**: test nuevo del cassette y la suite completa ya se ejecuta con
  `tests/correr_suite.sh`, que corre un fichero de pruebas por proceso y ahora
  también las de JavaScript. (Con `unittest discover` varios ficheros se
  pisaban entre ellos y salían rojos sin estarlo.)

````novedades-es
Funciones: Nada nuevo
Mejoras: La app se recarga sola si el navegador la tenía guardada de una versión anterior
Correcciones: La letra del karaoke salía pegada; la pestaña «Cassette» no hacía nada
```

````novedades-ca
Funcions: Res de nou
Millores: L'aplicació es recarrega sola si el navegador la tenia desada d'una versió anterior
Correccions: La lletra del karaoke eixia enganxada; la pestanya «Cassette» no feia res
```


## 1.6.3 — Las pestañas y la voz del DJ

- **Pestañas de la pantalla de escucha**: ya caben todas («Cassette» incluida);
  la barra se desliza en horizontal, como en cualquier app. Antes, con seis
  pestañas, la última quedaba **recortada** y no se podía usar.
- **Voz del DJ**: menos robótica. Se elige la buena voz del sistema (la
  neural, no la local de mentira) y se habla algo más despacio y grave.

````novedades-es
Funciones: Nada nuevo
Mejoras: Las pestañas de la pantalla de escucha se deslizan; la voz del DJ suena mejor
Correcciones: La pestaña «Cassette» quedaba cortada
```

````novedades-ca
Funcions: Res de nou
Millores: Les pestanyes de la pantalla d'escolta es llisquen; la veu del DJ sona millor
Correccions: La pestanya «Cassette» quedava tallada
```


## 1.6.2 — El DJ de casa ahora sí habla

Arreglo: había dos funciones «DJ» pisándose el mismo botón y el de casa (el
que habla) no llegaba a ejecutarse.

- **DJ de casa** tiene ya su botón propio: lo enciendes y **presenta
  al momento** la canción que está sonando (antes había que esperar a la
  siguiente).
- El otro DJ pasa a llamarse **«DJ por energía»**, con su propio botón.

````novedades-es
Funciones: Nada nuevo
Mejoras: El «DJ de casa» presenta la canción en cuanto se enciende
Correcciones: Había dos botones de DJ y el de casa no hacía nada
```

````novedades-ca
Funcions: Res de nou
Millores: El «DJ de casa» presenta la cançó en quant s'encén
Correccions: Hi havia dos botons de DJ i el de casa no feia res
```


## 1.6.1 — Arreglos de la 1.6.0

Correcciones menores tras probar la 1.6.0:

- El botón «Dormir» y la biografía del artista faltaban en el HTML (el JS los
  pedía y no los encontraba).
- Falta la traducción de «Cancelar» en los diálogos nuevos (es y ca).
- La prueba de descargas se ejecutaba por dos caminos distintos y una ruta
  relativa no valía para los dos.

````novedades-es
Funciones: Nada nuevo
Mejoras: Nada que mejorar
Correcciones: El botón «Dormir» y la biografía a veces no aparecían; faltaba «Cancelar» traducido
```

````novedades-ca
Funcions: Res de nou
Millores: Res a millorar
Correccions: El botó «Dormir» i la biografia de vegades no apareixien; faltava «Cancel·lar» traduït
```


## 1.6.0 — Lo que ninguna otra app tiene

La ronda larga: primero lo nuestro, que es lo que ninguna app de música hace, y
detrás lo que hacen todas menos nosotros.

### 🎙️ DJ de casa

Alguien te presenta la canción que entra. Usa **la voz del navegador**, así que
es gratis y no hace falta ninguna clave. Dice solo lo que sabemos de verdad:
título, artista, álbum y año si están guardados. Si no se sabe, no lo dice.

Se enciende y se apaga con un botón en la pantalla de escucha, y **recuerda la
decisión** para la próxima vez. No presenta dos veces la misma canción.

### 📼 Modo cassette

Un modo nuevo en la pantalla de escucha: dos bobinas que giran, la cinta que
corre y un VU que se mueve con el sonido. No cambia el audio: es la misma
música con otra piel.

### 💬 Comentarios en las canciones

Un libro de visitas por canción: *«esta la ponía papá»*. Se ve en la ficha de
cada canción, con el nombre de quien lo escribió y cuándo. Máximo 300 letras.

### 👨‍👩‍👧 Panel familiar

Un botón en «Amb els teus» que dice **cuánto** escucha cada persona y cuántas
veces. **Nunca dice qué canciones**: esto no es para espiar a nadie. Queríamos
transparencia familiar sin convertir la app en un vigilante.

### 📡 Sintonizar lo que oye otro

Alguien publica lo que está oyendo y otra persona lo sintoniza: suena la misma
canción en el mismo punto. Caduca a los 5 minutos (si no, estaría diciendo que
oyes algo que ya terminó).

### 🗓️ Cápsula del tiempo

Al crear una lista puedes decir «ábrela solo cuando llegue su fecha». La lista
existe, pero no se ve hasta entonces. En la vista de listas salen las que
esperan con su fecha.

### 📻 Banda sonora de un año

Pon un año y suena lo que había en casa entonces. Pensado para cumpleaños y
aniversarios. Si no hay nada de ese año, **se dice** — no se inventa nada.

### 🖼️ Biografía del artista

En la ficha de cada artista, su biografía y su foto **de la Wikipedia**, en
castellano o catalán según el idioma de la app. Si no hay artículo, se dice y
la ficha se queda como estaba.

### 🌙 Dormir

Temporizador con cuenta atrás (15, 30, 45, 60 o 90 minutos) y apagado suave de
la música. Se puede parar antes.

### ↗️ Compartir

Comparte la canción que suena con un texto ya escrito, por WhatsApp o lo que
sea; si el navegador no deja compartir, copia el enlace.

````novedades-es
Funciones: «DJ de casa»: la app te presenta cada canción con la voz del navegador
Funciones: «Modo cassette»: bobinas que giran y aguja que se mueve con la música
Funciones: comentarios en las canciones («esta la ponía papá»)
Funciones: «Panel familiar»: cuánto escucha cada persona, sin espiar canciones
Funciones: «Sintonizar»: oír lo mismo que otra persona, en el mismo punto
Funciones: «Cápsula del tiempo»: listas que no se abren hasta su fecha
Funciones: «Banda sonora de un año»: lo que había en casa ese año
Funciones: biografía y foto del artista, de la Wikipedia
Funciones: «Dormir»: temporizador con cuenta atrás
Funciones: Compartir una canción con texto ya escrito
Mejoras: Nada más cambia
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: «DJ de casa»: l'app et presenta cada cançó amb la veu del navegador
Funcions: «Mode cassette»: bobines que giren i agulla que es mou amb la música
Funcions: comentaris a les cançons («aquesta la posava el pare»)
Funcions: «Panell familiar»: quant escolta cada persona, sense espiar cançons
Funcions: «Sintonitzar»: sentir el mateix que una altra persona, al mateix punt
Funcions: «Càpsula del temps»: llistes que no sobren fins a la seva data
Funcions: «Banda sonora d'un any»: el que hi havia a casa aquell any
Funcions: biografia i foto de l'artista, de la Viquipèdia
Funcions: «Dormir»: temporitzador amb compte enrere
Funcions: Compartir una cançó amb text ja escrit
Millores: Res més canvia
Correccions: Res a corregir
```


## 1.5.2 — Documentado el fallo para que no se repita

Nada que instalar: esta versión es **documentación**, que es lo que Albert pidió
al ver lo que costó encontrar el fallo del reconocimiento.

Está en dos sitios:

- **`docs/LECCIONES-INTEGRACIONES.md`** — la historia entera: los dos fallos,
  por qué pasaron, y el rodeo que se dio para poder mirar (respuesta cruda,
  proxy de audio, SFTP, `node --check` en modo módulo).
- **`CONTRIBUTING.md`** — las **seis reglas** para la próxima función que hable
  con un servicio de fuera. Cortas, para que se lean:

| # | Regla |
|---|---|
| 1 | Los valores del protocolo se copian tal cuales |
| 2 | Los errores se distinguen, no se aplastan |
| 3 | Se prueba con datos reales |
| 4 | Se registra la respuesta cruda cuando algo va mal |
| 5 | El JS se comprueba como script **y** como módulo |
| 6 | El botón se abre en el navegador y se mira |

La sexta no es de servicios externos, pero pasó el mismo día: el botón de
Invitaciones se quedó en un panel que nadie abre, con el servidor verde.

````novedades-es
Mejoras: documentado el fallo del reconocimiento para que no se repita
- docs/LECCIONES-INTEGRACIONES.md: la historia y el cómo se depura
- CONTRIBUTING.md: seis reglas para funciones con servicios externos
Correcciones: Nada que corregir
Funciones: Nada nuevo
```

````novedades-ca
Millores: documentat el fall del reconeixement perquè no es repeteixi
- docs/LECCIONES-INTEGRACIONES.md: la història i com es depura
- CONTRIBUTING.md: sis regles per a funcions amb serveis externs
Correccions: Res a corregir
Funcions: Res de nou
```


## 1.5.1 — «¿Qué suena?» reconoce de verdad (y por qué no lo hacía)

Probado con Albert en el Mac y en el iPhone: no reconocía ni *Hung Up* de
Madonna ni *Jo vull ser rei* dels Pets. **Había dos fallos, los dos míos.**

**1. El audio se fabricaba a la velocidad equivocada.** El algoritmo de Shazam
trabaja a **16 000 Hz** y la app le mandaba el audio a **44 100 Hz**. La firma
salía con los tiempos 2,7 veces mayores: decía que un clip de 12 segundos
duraba 33. Shazam contestaba bien, pero no encontraba nada. **Nunca podría
haber funcionado.**

**2. Se cogían los primeros segundos.** En una canción, el principio es intro,
silencio o respiración: Shazam no tiene nada que comparar. Comprobado con audio
real: los 12 primeros segundos de un vídeo de YouTube → **cero**; desde el
segundo 30 → ***Hung Up*, Madonna**, a la primera.

**Cómo se ha probado.** No con un tono sintético (que no reconoce nada, claro):
se ha bajado el audio real de una canción por el proxy de nuestro servidor, se
ha fabricado el WAV como lo fabrica la app, y se ha mandado a reconocer. Con
16 000 Hz y un trozo de verdad, acierta. Quedan cuatro pruebas nuevas que
fijan las dos cosas para que no se vuelvan a romper.

**Qué se mejora además:** al elegir una grabación (la vía del iPhone) ya no se
toma desde el principio, sino **desde un cuarto del audio**, que es donde
suele estar la canción.

**Lo que sigue siendo límite, no fallo:** si grabas mientras suena una intro o
hablando, Shazam no va a reconocerlo. Es límite del motor, no nuestro.

````novedades-es
Correcciones: «¿Qué suena?» reconoce: el audio iba a 44100 Hz y debe ir a 16000
- La firma salía 2,7 veces más larga y Shazam no encontraba nada
Correcciones: la grabación elegida ya no se toma del principio
- Los primeros segundos son intro: no se reconocía nada
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: «Què sona?» reconeix: l'àudio anava a 44100 Hz i ha d'anar a 16000
- La signatura sortia 2,7 vegades més llarga i Shazam no trobava res
Correccions: la gravació triada ja no es pren del principi
- Els primers segons són introducció: no es reconeixia res
Millores: Res més canvia
Funcions: Res de nou
```


## 1.5.0 — «¿Qué suena?» reconoce canciones de VERDAD

Crítica de Albert, y lleva razón: *«si la has escuchado antes, no necesitas
detectarla, ya la tienes en tu radar»*. Tenía toda la razón. Lo de antes
reconocía entre lo que ya habías escuchado **en ese aparato**, o sea que no
servía para nada.

**Ahora reconoce cualquier canción del mundo**, igual que Shazam.

**Cómo funciona.** El navegador manda unos segundos de audio al **servidor**, y
el servidor lo identifica con el catálogo de Shazam. No es una base de datos
nuestra: es la suya, con todo dentro. Después se busca la canción **entera** en
nuestras fuentes y suena completa.

**Y esto arregla el iPhone de paso.** iOS no deja que una app web use el
micrófono, pero sí que elijas un archivo. Como el que reconoce es el
**servidor**, da igual de dónde venga el audio:

| Aparato | Cómo se graba |
|---|---|
| Mac, Android | **9 segundos por el micrófono**, como Shazam |
| **iPhone** | **Notas de Voz** → eliges la grabación → el servidor la reconoce |

**Sobre lo legal, dicho claro.** Hablar con el catálogo de Shazam sin clave es
jurídicamente gris, igual que bajar audio de YouTube. Es uso familiar y
privado, no un servicio público. Si algún día se quiere la vía 100 % legal
(AcoustID), pide registro con token y ya no serían 0 € de esfuerzo.

**Lo que se quita.** El motor viejo de huellas acústicas locales: su fichero
(`js/reconocer.js`), su prueba y su carga en `index.html`. Ya no aportaba nada.

**Dos fallos que pillaron las pruebas mientras se hacía:**

1. Mi cálculo de la duración del WAV leía el sitio equivocado del bloque `fmt `
   y devolvía el doble. Con eso, un audio de 6 segundos parecía de 12 y el filtro
   de «demasiado corto» no filtraba nada.
2. La prueba del audio gigante se rompía porque el servidor corta la conexión
   antes de leer 7 MB: eso **es** rechazarlo, y la prueba ahora lo acepta.

````novedades-es
Funciones: «¿Qué suena?» reconoce cualquier canción, no solo lo que has oído
- El servidor la identifica con el catálogo de Shazam y la busca entera
- En el iPhone funciona con una grabación de Notas de Voz
Correcciones: la duración del audio ya se mide bien (filtraba mal lo corto)
Correcciones: la beta privada viene APAGADA por defecto (la 1.3.0 la anunciaba encendida)
- Encendida de fábrica rompía la suite de pruebas: crea cuentas por docenas
- Se enciende con un clic en Administración → Invitaciones
Mejoras: fuera el motor viejo de huellas: ocupaba sitio y mentía
```

````novedades-ca
Funcions: «Què sona?» reconeix qualsevol cançó, no només el que has escoltat
- El servidor la identifica amb el catàleg de Shazam i la cerca sencera
- A l'iPhone funciona amb una gravació de Notes de Veu
Correccions: la duració de l'àudio ja es mesura bé (filtrava malament el curt)
Correccions: la beta privada ve APAGADA per defecte (la 1.3.0 l'anunciava encesa)
- Encesa de fàbrica trencava la suite de proves: crea comptes per desenes
- S'encén amb un clic a Administració → Convitats
Millores: fora el motor vell d'empremtes: ocupava lloc i mentia
```


## 1.4.1 — La pestaña de Invitaciones estaba en el panel equivocado

**Fallaron mis pruebas esta vez, no las de Albert.** Él entró con su usuario, yo
abrí Administración y busqué la pestaña «Convitats»… y **no estaba**.

**Qué pasó.** SoundDS tiene **dos** paneles de Administración: la vista amplia
(de la que se entra desde el menú del +) y la **ventana modal** (la del
engranaje, que es la que se usa de verdad). Yo metí la pestaña nueva en la
vista amplia, que nadie abre. Durante un día entero el botón de «Crear código»
no existió para nadie.

Las pruebas que había escrito solo miraban el **servidor** (que funciona: crear,
gastar, revocar, borrar…todo en verde). Ninguna miraba **dónde acababa el
botón en la pantalla**. Esa era la falta.

**Ahora:** la pestaña y el panel están en el modal que se ve, junto a
«Usuarios», y hay **cuatro pruebas nuevas** que comprueban que siguen ahí: una
mira que el botón esté dentro del modal, otra que el panel esté, otra que no
haya duplicados en los dos paneles, y otra que al abrir la pestaña se cargue la
lista de códigos.

````novedades-es
Correcciones: la pestaña «Invitaciones» ya se ve en Administración
- Estaba en el panel amplio, que no es el que se abre: no había forma de llegar
- Ahora está junto a «Usuarios», en la ventana que se usa
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: la pestanya «Convitats» ja es veu a Administració
- Era al panell ampli, que no és el que s'obre: no hi havia forma d'arribar
- Ara és al costat de «Usuaris», a la finestra que es fa servir
Millores: Res més canvia
Funcions: Res de nou
```


## 1.4.0 — Editar una cuenta sinprompts, y roles que no se inventan

Pregunta de Albert: *«¿puedo cambiar un usuario beta a usuario pro o admin?»*
**Sí, y ahora es más difícil equivocarse.**

**Antes:** dos `prompt` seguidos (primero el correo, luego el rol escrito a
mano). Se colaba «Admin» con mayúsculas, un espacio de más, o un rol que no
existe.

**Ahora:** en Administración → Usuarios, el botón de editar abre un **diálogo**
con el correo y un **desplegable** con los dos roles de verdad (`pro` y
`admin`). Elige, guarda, y ya. Debajo se explica qué es cada uno, para que
nadie se quite a sí mismo el rol de administrador sin querer.

**Y un fallo que pillaron las pruebas:** si escribías un rol que no existe
(`superusuario`, por ejemplo), el servidor **decía «ok» y no cambiaba nada**.
Quien administraba creía que lo había puesto. Ahora se rechaza con un error
claro.

````novedades-es
Mejoras: editar una cuenta es un diálogo, no dos ventanas emergentes
- El rol se elige de una lista: admin o pro, no se puede escribir mal
- Debajo se explica qué hace cada rol
Correcciones: un rol que no existe ya no se acepta en silencio
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Millores: editar un compte és un diàleg, no dues finestres emergents
- El rol s'elegeix d'una llista: admin o pro, no es pot escriure malament
- A sota s'explica què fa cada rol
Correccions: un rol que no existeix ja no s'accepta en silenci
Millores: Res més canvia
Funcions: Res de nou
```


## 1.3.0 — Beta privada: nadie entra sin invitación

La capa 2, la que pediste. **Para crear cuenta hace falta un código de
invitación**, como las claves Pro de SkateDS: las genera el administrador, son
de un solo uso (o de los que tú digas) y quedan anotadas.

**Dónde está:** Administración → pestaña **Invitaciones**.

| Se puede | Cómo |
|---|---|
| **Crear código** | eliges cuántos usos (1 por defecto) y una nota («para Marta») |
| **Revocar** | el código deja de valer al instante, aunque queden usos |
| **Borrar** | desaparece de la lista |
| **Apagar la beta** | un interruptor: con él, cualquiera puede crear cuenta como antes |

**Detalles que importan:**

- El código se genera con el **generador de secretos del sistema**: no hay
  «1234» ni nada que se pueda adivinar.
- La pantalla de registro **pregunta antes** si hace falta código, y solo
  enseña el campo cuando sí. Si la beta está apagada, nadie ve el campo.
- El código **solo se gasta si la cuenta se crea de verdad**: un registro
  fallido no lo consume.
- Cuando se gasta, queda anotado **quién** lo usó. Quien administra ve la
  lista completa.
- Revocado, gastado o borrado: el servidor lo dice con su error, no con un
  «no se puede» genérico.

````novedades-es
Funciones: registro por invitación (beta privada)
- Códigos de un solo uso o de varios, con nota de para quién son
- Se pueden revocar y borrar; queda anotado quién usó cada uno
- Un interruptor en Administración apaga o enciende la beta
Mejoras: el campo del código solo aparece cuando hace falta
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: registre per convitació (beta privada)
- Codis d'un sol ús o de diversos, amb nota de per a qui són
- Es poden revocar i esborrar; queda anotat qui va fer servir cada un
- Un interruptor a Administració apaga o encén la beta
Millores: el camp del codi només apareix quan cal
Correccions: Res a corregir
```


## 1.2.0 — Radar semanal, «nunca has oído a…» y la puerta pública

Tres cosas que pediste tras ver la sección Novedades.

**1. RADAR DE LA SEMANA.** Una lista que **se renueva sola cada lunes**. No es
un top fijo: la semana entra dentro del orden con el que se barajan las piezas
(comunidad, tops del día y **géneros que no has tocado nunca**), así que cada
lunes toca una lista distinta. Dentro de la misma semana es estable: dos veces
seguidas dan la misma lista, que es lo que hace falta para seguir una canción
de un día para otro.

**2. NUNCA HAS OÍDO A…** De cada artista que escuchas, la canción suya que
menos has oído (o ninguna). No busca lo parecido: busca lo que está justo al
lado de lo que te gusta y no has puesto nunca.

**3. La puerta pública.** Ya existía `info.html`, pero nadie la enlazaba. Ahora
hay un enlace visible en la pantalla de entrada («¿Qué es SoundDS?»), y
**`robots.txt` y `sitemap.xml`** para que los buscadores la encuentren. El
robots deja claro qué se indexa y qué no:

- se indexa **`info.html`** (la presentación);
- **no** se indexa la app (`/index.html`, `/api/`, `/musica/`): hace falta
  usuario y contraseña, así que un buscador no vería nada útil y solo molesta.

````novedades-es
Funciones: «Radar de la semana», que cambia solo cada lunes
- Comunidad, tops del día y géneros que no has tocado nunca
Funciones: «Nunca has oído a…»: joyas escondidas de tus artistas
Mejoras: enlace público a «¿Qué es SoundDS?» desde la pantalla de entrada
- robots.txt y sitemap.xml: la presentación se indexa, la app no
Correcciones: el radar ya no repite la misma canción por dos caminos
```

````novedades-ca
Funcions: «Radar de la setmana», que canvia sol cada dilluns
- Comunitat, tops del dia i gèneres que no has tocat mai
Funcions: «No has escoltat mai a…»: joies amagades dels teus artistes
Millores: enllaç públic a «Què és SoundDS?» des de la pantalla d'entrada
- robots.txt i sitemap.xml: la presentació s'indexa, l'app no
Correccions: el radar ja no repeteix la mateixa cançó per dos camins
```


## 1.1.0 — NOVEDADES: música nueva, sin haber escuchado nada

Lo que pediste: *«sobretodo lo que me interesa es que dé frescura, cosas nuevas
a escuchar a los usuarios, tops, etc.»*. Nueva sección **Novedades** en el menú
del **+**, con cinco bloques:

| Bloque | Qué es |
|---|---|
| **Las 10 de hoy** | el top de Deezer, ya resuelto a versión **entera** |
| **Álbumes del día** | los álbumes que suenan hoy, con su portada |
| **Artistas de moda** | los artistas del día; tócalos y ves sus canciones |
| **Géneros para explorar** | Pop, Rock, Rap… con tres canciones de cada uno, de verdad y enteras |
| **La comunidad** | lo que escuchan los demás de esta SoundDS. **Nunca dice de quién** |

Nada de esto depende de tu historial: entras y ya hay cosas nuevas. Y si un
bloque está vacío, se dice que está vacío —no se rellena con lo que haya.

**De propina:** los géneros se cruzan con la lista de géneros de verdad de
Deezer, porque su lista de radios trae festivales y marcas («Forbes España»,
«tuenti»). Eso no es música.

````novedades-es
Funciones: sección «Novedades» con tops, álbumes, artistas y géneros
- Las 10 de hoy, los álbumes del día y los artistas de moda de Deezer
- Géneros para explorar con canciones de verdad, enteras
- Lo que escucha la comunidad, sin decir de quién
Mejoras: los géneros se cruzan con la lista real: se han quitado festivales y marcas
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: secció «Novetats» amb tops, àlbums, artistes i gèneres
- Les 10 d'avui, els àlbums del dia i els artistes de moda de Deezer
- Gèneres per explorar amb cançons de debò, senceres
- El que escolta la comunitat, sense dir de qui
Millores: els gèneres es creuen amb la llista real: s'han tret festivals i marques
Correccions: Res a corregir
```


## 1.0.3 — DESCUBRIR: música que no tienes, sonando entera

La mejora que pidió Albert: *«debería mostrarme algo que no tenga»*. El
recomendador de siempre solo miraba dentro de la biblioteca, así que siempre
acababa sonando lo que ya estaba.

**Nuevo botón «Descubrir»** en la pantalla de escucha. Pide canciones de tres
sitios, en este orden de idea:

| De dónde | Cómo se elige |
|---|---|
| **Comunidad** | los artistas que más escuchan los demás usuarios de esta SoundDS. **Nunca sale de quién**: solo el artista |
| **Deezer** | el top del día. Se marca como «lista de Deezer», pero se busca en YouTube y suena **entera** |
| **Tus artistas** | los tuyos de siempre, con canciones suyas que no tienes |

**Y lo de los 30 segundos, arreglado en general.** Antes, tocar una canción del
top de Deezer hacía sonar el adelanto de 30 segundos. Ahora se busca la versión
completa antes de darle al play: si no se encuentra, se dice y no se hace sonar
un adelanto como si fuera la canción. Esto vale para cualquier resultado de
esas fuentes, no solo para el top.

**Sobre equivocarse:** buscar en YouTube puede colar una versión que no es (un
directo, un remix). Es un riesgo que se asume, como pediste: no se pregunta
cada vez. La ficha siempre dice de dónde viene.

````novedades-es
Funciones: «Descubrir» te busca música que NO tienes
- De la comunidad (sin decir de quién), del top de Deezer y de tus artistas
- Lo de Deezer se busca en YouTube y suena ENTERO, no 30 segundos
Correcciones: cualquier canción de esas fuentes suena entera, no el adelanto
Mejoras: Nada más cambia
```

````novedades-ca
Funcions: «Descobrir» et busca música que NO tens
- De la comunitat (sense dir de qui), del top de Deezer i dels teus artistes
- El de Deezer es cerca a YouTube i sona SENCER, no 30 segons
Correccions: qualsevol cançó d'aquestes fonts sona sencera, no l'avanç
Millores: Res més canvia
```


## 1.0.2 — La carátula del mini-reproduct, y la letra que se lee

Dos fallos que vio Albert en su iPhone, los dos con la misma clase de causa:
datos que no llegaban o colores que no contrastaban.

**1. Se veía el icono de la app en vez de la carátula.** En el Resum Musical y
en el mini-reproduct salía el dibujo del ecualizador. El motivo: el ranking de
lo más escuchado (`motor/memoria.py`) mandaba solo título, artista, álbum,
género, veces y segundos — **le faltaba la portada y la duración**, así que la
app no tenía con qué pintar. Ahora viajan las dos.

**2. La letra del karaoke no se leía.** Iba en gris claro sobre una portada
tenue y desaparecía. Ahora va en **blanco de verdad** con sombra, y la frase
que suena lleva **fondo del color de la portada** con la tinta que ese color
pida (oscura sobre claro, blanca sobre oscuro).

**3. La letra estaba quieta.** Con una canción cuya letra no trae tiempos, el
karaoke no avanzaba: se quedaba estática para siempre. La app prometía que
«ira señalando verso a verso» y no lo hacía. Ahora, si no se puede
sincronizar, **los versos se reparten por la duración de la canción** y la
letra avanza con ella. No es el tiempo exacto de cada verso, pero se puede
cantar.

````novedades-es
Correcciones: la carátula ya sale en el mini-reproduct y en el Resum
- El ranking no mandaba la portada ni la duración de cada canción
Correcciones: la letra del karaoke se lee (blanco, no gris)
- La frase que suena lleva fondo de color para no perderse
Correcciones: la letra avanza aunque no traiga tiempos
- Se reparten los versos por la duración de la canción
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: la caràtula ja surt al mini-reproductor i al Resum
- El rànquing no enviava la portada ni la duració de cada cançó
Correccions: la lletra del karaoke es llegeix (blanc, no gris)
- La frase que sona porta fons de color per no perdre's
Correccions: la lletra avança encara que no porti temps
- Es reparteixen els versos per la duració de la cançó
Millores: Res més canvia
Funcions: Res de nou
```


## 1.0.1 — «¿Qué suena?»: el fallo del iPhone, y decir la verdad

Dos cosas, ambas aprendidas de Albert probándolo en su iPhone.

**1. El camino del fichero estaba roto.** «O elegir una grabación» no
funcionaba en el iPhone por un fallo nuestro: al crear el `AudioContext` para
decodificar el audio, el iPhone lo entrega **suspendido**, y decodificar sobre
un contexto suspendido **falla**. Ahora se reanuda antes de decodificar. Es una
línea, pero era la diferencia entre no hacer nada y funcionar.

**2. Decir la verdad sobre el micrófono.** Albert probó abriendo la app en una
pestaña de Safari, como sugerí yo, y **tampoco funcionaba**. Me equivoqué: me
fié de hilos antiguos de la comunidad (StackOverflow, WebKit #185448 y #273938)
que describen iOS de hace años. En las versiones actuales de iOS el micrófono
también está cerrado en Safari; hay un hilo propio de Apple (Developer Forums
#733229 y el de la beta de iOS 26.1) que lo confirma.

Así que la app ya no promete lo que no cumple. **Ahora dice el error exacto** que
le da el sistema (`NotAllowedError`, `NotFoundError`, `sin mediaDevices`…), para
que sepamos de verdad qué pasa en cada aparato en vez de adivinar.

**Lo que funciona hoje:** en Android y en el ordenador, el micro. En el iPhone,
elegir una grabación de Notas de Voz (ahora sí, con el fallo arreglado).

````novedades-es
Correcciones: «elegir una grabación» ya funciona en el iPhone
- El AudioContext llegaba suspendido y no se decodificaba nada
- Ahora se reanuda antes de decodificar
Correcciones: «¿Qué suena?» dice el error real en vez de un genérico
- Antes los tres fallos decían lo mismo y no se podía diagnosticar
Mejoras: en el iPhone ya no se promete el micro en Safari: no funciona
Funciones: Nada nuevo
```

````novedades-ca
Correccions: «triar una gravació» ja funciona a l'iPhone
- L'AudioContext arribava suspès i no es decodificava res
- Ara es reprèn abans de decodificar
Correccions: «Què sona?» diu l'error real en lloc d'un genèric
- Abans els tres errors deien el mateix i no es podia diagnosticar
Millores: a l'iPhone ja no es promet el micròfon a Safari: no funciona
Funcions: Res de nou
```


## 1.0.0 — La primera versión con número redondo

Cambio de número, no de código: **se acabaron los 0.xx.xx**. Del 0.26.70 se
pasa al 1.0.0 porque la app ya hace lo que se pidió que hiciera y tiene
pruebas que lo demuestran: una biblioteca, karaoke con puntuación, escuchar
juntos, fiesta, cola, radio, reconocimiento entre lo tuyo, letra palabra por
palabra, color de la portada, ola en la barra, enlaces de Spotify/YouTube/
Deezer/Apple y buscar música parecida.

**Qué cambia a partir de ahora.** El primer número (1) solo subirá cuando
cambie algo grande de verdad; el segundo (0) con cada funcionalidad nueva; el
tercero (0) con arreglos. Así, un 1.0.5 es un arreglo y un 1.2.0 trae cosa
nueva.

Las versiones de antes quedan en este registro tal cual: la historia no se
borra.

````novedades-es
Funciones: SoundDS llega a la 1.0.0
- Once funcionalidades nuevas desde la 0.26.50, todas con prueba propia
- A partir de aquí: 1.0.x arreglos, 1.x.0 cosas nuevas
Mejoras: Nada más cambia
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: SoundDS arriba a la 1.0.0
- Onze funcionalitats noves des de la 0.26.50, totes amb prova pròpia
- A partir d'aquí: 1.0.x correccions, 1.x.0 coses noves
Millores: Res més canvia
Correccions: Res a corregir
```


## 0.26.70 — Karaoke con la carátula detrás, y las tres acciones «pro»

Dos mejoras que pidió Albert, con un vídeo de Spotify de referencia.

**1. La carátula por detrás de la letra.** En el karaoke se ve la portada de
la canción, muy tenue (22 % de opacidad, desenfocada) y con un velo oscuro
encima. Se nota que está la canción, pero la letra **siempre** se lee: el velo
es un degradado que oscurece justo por donde va el texto, y cada línea lleva
una sombra suave. Si la portada es la genérica, no se pone nada.

**2. Ver álbum · Ver artista · Escuchar música parecida.** En el menú del
«⋯» de la pantalla de escucha, donde estaban «Opciones» y «Conoce esta
canción». Las tres Actions operan sobre la canción que suena:

- **Ver álbum** y **Ver artista** abren las fichas de siempre (lo de casa
  primero, y lo de MusicBrainz al lado si encaja de verdad).
- **Escuchar música parecida** es nueva: `/api/parecida` pregunta a
  MusicBrainz qué artistas se le parecen y se queda **solo con las canciones
  que están en la biblioteca de casa**. Si no hay red, lo dice y ofrece más
  del mismo artista. Nunca inventa una canción que no tenemos.

La cola de parecidas lleva su origen, así que la radio infinita sigue
alargándola por ese camino.

````novedades-es
Funciones: la carátula se ve detrás de la letra del karaoke
- Muy tenue y con velo: la letra siempre se lee
Funciones: «Ver álbum», «Ver artista» y «Escuchar música parecida» en el menú «⋯»
- Lo parecido sale de MusicBrainz pero suena solo lo que está en casa
Mejoras: la radio infinita sigue también por una cola de parecidas
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: la caràtula es veu darrere de la lletra del karaoke
- Molt tènue i amb vel: la lletra sempre es llegeix
Funcions: «Veure àlbum», «Veure artista» i «Escoltar música semblant» al menú «⋯»
- El semblant surt de MusicBrainz però sona només el que és a casa
Millores: la ràdio infinita segueix també per una cua de semblants
Correccions: Res a corregir
```


## 0.26.69 — «¿Qué suena?»: las dos puertas que de verdad hay

Pregunta de Albert: *«¿no se puede hacer nada?»*. Respuesta corta: grabar el
micro en silencio, no (y es bueno que no se pueda). Pero sí hay dos puertas, y
ahora la app las dice en vez de dejarte ante un callejón sin salida.

| Puerta | Cómo | Dónde funciona |
|---|---|---|
| Abrir SoundDS en una **pestaña de Safari** | `soundds.duckdns.org` en Safari, sin instalarla | iPhone y iPad |
| **Elegir una grabación** | grabas unos segundos en Notas de Voz y los eliges | iPhone, iPad, Android, ordenador |

La comunidad lo tiene documentado desde hace años: **WebKit #185448** y
**#273938** — `getUserMedia` funciona en una pestaña de Safari y se rompe al
lanzar la app desde la pantalla de inicio. EE. UU.: Apple Developer Forums
#733229, «Microphone stops working in PWA».

**Qué se ha corregido:** el aviso de iOS saltaba también dentro de una pestaña
de Safari, donde el micro funciona. Ahora solo salta con la app **instalada**
(`navigator.standalone` o `display-mode: standalone`), y el mensaje da las dos
salidas en vez de decir «en el iPhone no se puede».

**Lo nuevo:** botón «O elegir una grabación» en Buscar. Elige el audio, se
calcula la misma huella y se compara igual. La app no puede borrar el archivo
que has elegido: se queda en Notas de Voz hasta que lo borres tú.

````novedades-es
Funciones: «¿Qué suena?» acepta una grabación de Notas de Voz
- Se elige el audio y se hace la misma huella: mismo resultado que el micro
- En iPhone da las dos salidas reales en vez de un «no se puede»
Correcciones: el aviso de iOS saltaba donde el micro sí funciona
Mejoras: Nada más cambia
```

````novedades-ca
Funcions: «Què sona?» accepta una gravació de Notes de Veu
- Es tria l'àudio i es fa la mateixa empremta: mateix resultat que el micròfon
- A l'iPhone dóna les dues sortides reals en lloc d'un «no es pot»
Correccions: l'avís d'iOS saltava on el micròfon sí que funciona
Millores: Res més canvia
```


## 0.26.68 — «¿Qué suena?»: en el iPhone no se puede, y se dice

Apple no deja que una app web instalada use el micrófono: el permiso ni
siquiera aparece en los Ajustes del iPhone. No es un fallo de SoundDS: es un
límite de iOS. En Android y en el ordenador sí funciona entero.

Como seguís trovando el mensaje confuso, ahora la app lo dice claro en vez de
dejar que pulses y esperes.

````novedades-es
Correcciones: En el iPhone, «¿Qué suena?» dice por qué no puede
- iOS no deja usar el micrófono a las apps web
- En Android y ordenador funciona igual que antes
Mejoras: El mensaje es claro en vez de confuso
Funciones: Nada nuevo
```

````novedades-ca
Correccions: A l'iPhone, «Què sona?» diu per què no pot
- iOS no deixa fer servir el micròfon a les apps web
- A Android i ordinador funciona com abans
Millores: El missatge és clar en lloc de confús
Funcions: Res de nou
```

## 0.26.67 — «¿Qué suena?» está donde se busca

Corrección de sitio aprendida de Albert: *«ahora no encuentro dónde está el
shazam nuestro»*. Estaba enterrado en «Amb els teus», que es de grupo, y un
reconocedor se busca junto a la lupa.

Ahora está en **Buscar**, debajo de los resultados, al lado de «Pegar un
enlace». Mismo botón, mismo comportamiento.

````novedades-es
Mejoras: «¿Qué suena?» está en Buscar, no en «Amb els teus»
Correcciones: Nada que corregir
Funciones: Nada nuevo
```

````novedades-ca
Millores: «Què sona?» és a Cercar, no a «Amb els teus»
Correccions: Res a corregir
Funcions: Res de nou
```

## 0.26.66 — «¿Qué suena?» de verdad: ya guarda las huellas

Corrección de la 0.26.65, que no funcionaba: al pulsar salía enseguida «no la
trobo entre lo que has escolto» y no se oía el micro.

**Qué pasaba.** Dos cosas:

1. **Nunca se llegaba a guardar ninguna huella.** La función que la calcula
   existía, pero no la llamaba nadie: no había nada que comparar, así que
   siempre salía el mismo mensaje. Ahora se calcula cuando una canción lleva
   más de 25 segundos sonando, una sola vez por canción.
2. **El mensaje no distinguía los casos.** Ahora dice cuál es:
   *no puedo usar el micrófono* / *todavía no hay huellas* / *no la encuentro*.
   Antes los tres decían lo mismo y no había forma de saber qué pasaba.

Y la prueba cubre los cuatro caminos.

````novedades-es
Correcciones: «¿Qué suena?» guarda la huella de lo que escuchas
- Antes no guardaba nada: por eso nunca encontraba la canción
- El mensaje ahora dice si es el micro, la falta de huellas o que no está
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: «Què sona?» desa l'empremta del que escoltes
- Abans no desava res: per això mai no trobava la cançó
- El missatge ara diu si és el micròfon, la manca d'empremtes o que no hi és
Millores: Res més canvia
Funcions: Res de nou
```
## 0.26.64 — Pegar un enlace y elegir entre alternativas

La mejora 3. Pegas un enlace y SoundDS te enseña las canciones que encajan,
**ordenadas por confianza**, para que elijas tú: la primera se ve destacada,
puedes decir «no es esta» y pasa a la siguiente. Nunca se queda con la primera
coincidencia dudosa.

**De dónde sale el título del enlace** (todo gratis y sin clave):

| Sitio | Cómo se lee |
|---|---|
| YouTube | el motor yt-dlp que ya viene con SoundDS |
| Deezer | su API pública |
| Apple Music | el lookup público de iTunes |
| **Spotify** | **no se puede**: su oEmbed público devuelve 404 desde 2025 y su página de embed sirve una genérica. Hace falta clave. Queda anotado en `motor/enlaces.py` para no volver a perder el tiempo |

Si el enlace no se sabe leer, la app lo dice y no inventa nada.

````novedades-es
Funciones: «Pegar un enlace» en Buscar, con alternativas
- YouTube, Deezer y Apple Music: se lee el título sin pagar
- La primera coincidencia se ve destacada y se puede descartar
- Spotify no se puede leer sin clave (anotado en el código)
Mejoras: Buscar por enlace es más rápido que escribir el nombre
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: «Enganxar un enllaç» a Cercar, amb alternatives
- YouTube, Deezer i Apple Music: es llegeix el títol sense pagar
- La primera coincidència es veu destacada i es pot descartar
- Spotify no es pot llegir sense clau (anotat al codi)
Millores: Cercar per enllaç és més ràpid que escriure el nom
Correccions: Res a corregir
```

## 0.26.63 — Modo fiesta y automix

Dos mejoras más de la cola:

**6 · Modo fiesta (cola colaborativa).** Abres la fiesta y los demás añaden
canciones a **tu misma cola** desde su móvil, sin entrar en la app de nadie.
Quien la abre lleva el reproductor y adopta la cola compartida sin perder el
sitio: la canción que suena sigue siendo la que suena. Los demás escriben una
canción de su biblioteca y se añade. Se ve quién ha puesto cada canción.

Vive en el servidor, en memoria. Si el servidor se reinicia, la fiesta se
pierde y se vuelve a abrir: ningún dato en peligro.

**7 · Automix.** Una canción ya no se corta de golpe: al final se **funde** con
la siguiente. Falta poco y se carga la canción que viene en un segundo
elemento de audio en silencio; cuando quedan ~3 segundos, la que suena baja y
la nueva sube. Si algo falla —no se puede cargar, el navegador no deja dos
audios a la vez— el puente se para y la música sigue su camino normal: el
automix nunca puede dejar la app sin sonido.

````novedades-es
Funciones: «Modo fiesta» — los demás añaden canciones a tu cola
- Abres la fiesta, pasas el código y cada uno añade desde su móvil
- Se ve quién ha puesto cada canción
Mejoras: Las canciones se funden al final en vez de cortarse
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: «Mode festa» — els altres afegeixen cançons a la teva cua
- Obras la festa, passes el codi i cadascú hi afegeix des del seu mòbil
- Es veu qui ha posat cada cançó
Millores: Les cançons es funden al final en lloc de tallar-se
Correccions: Res a corregir
```

## 0.26.62 — Color de la portada, ola en la barra, letra palabra por palabra, radio que no se acaba y mezcla de gustos

Cinco mejoras de la cola, seguidas en el orden acordado (de la 10 a la 8,
que eran las que se podían hacer seguidas sin diseñar nada nuevo):

**10 · El color de la portada.** La interfaz se tiñe con los colores de la
carátula de la canción que suena. Sale de leer la propia imagen en un lienzo
diminuto y elegir el color más vivo; de ahí se calculan el de hover, la tinta
que se lee encima y el fondo translúcido. Si la portada no se puede leer, la
app se queda con sus colores de siempre: no hay error ni pantalla rara.

**11 · La ola en la barra de progreso.** La onda de la canción, dibujada
dentro de la barra: se ve por dónde va el sonido y se intuye dónde buscar un
momento. Sale del analizador que la app ya tenía (el del ecualizador, la lava
y el karaoke), así que no cuesta nada. Donde ese analizador no recibe sonido
—el iPhone, donde el audio va directo al sistema— la ola no se dibuja y la
barra se queda como siempre: mejor una barra honesta que una onda plana.

**12 · Letra palabra por palabra.** El karaoke marcaba la frase; ahora marca
cada palabra. Si la letra viene en LRC enriquecido (el estándar, con las
marcas `<mm:ss.cc>` dentro de la línea) se usan esos tiempos; si no, las
palabras se reparten dentro de la frase según lo que ocupa cada una. No es el
tiempo real de cada palabra, pero se lee como un karaoke de verdad.

**9 · Radio infinita.** Cuando se acaba la cola de una radio, en vez de parar
se piden más canciones parecidas y se sigue. La semilla es la última que ha
sonado y se le dice al servidor cuáles ya están en la cola, para que no se
repitan. Solo actúa con colas de radio: una lista que tú has hecho no se
alarga sola.

**8 · Mezcla de gustos.** Escribes el nombre de otra persona de la casa y
SoundDS arma una lista con lo que os gusta a los dos. Puntúa lo que cada uno
ha escuchado y ha marcado, y da un empujón extra a lo que los dos tenéis en
común, que es la gracia de la mezcla. Está en «Amb els teus», con las demás
cosas de grupo.

````novedades-es
Mejoras: La app se tiñe con los colores de la carátula
Mejoras: La barra de progreso enseña la onda de la canción
Mejoras: El karaoke marca cada palabra, no solo la frase
Mejoras: La radio no se acaba: pide más canciones y sigue
Mejoras: «Mezcla de gustos»: una lista con lo que os gusta a los dos
Correcciones: Nada que corregir
Funciones: Las cinco mejoras de arriba
```

````novedades-ca
Millores: L'app es teny amb els colors de la caràtula
Millores: La barra de progrés ensenya l'onada de la cançó
Millores: El karaoke marca cada paraula, no només la frase
Millores: La ràdio no s'acaba: demana més cançons i segueix
Millores: «Barreja de gustos»: una llista amb el que us agrada als dos
Correccions: Res a corregir
Funcions: Les cinc millores de dalt
```

## 0.26.60 — «Amb els teus»: compartir la música en directo

La función número 1 de la cola de mejoras, y la que la comunidad pone en 8 de
cada 16 apps de música: **escuchar la misma canción al mismo tiempo** entre
varias personas, cada una con su móvil.

**Cómo funciona.** Uno crea una sala y le pasan el código de 5 letras. Los
demás se unen con ese código. Quien creó la sala lleva la voz: pone la canción
y los demás la siguen, con un margen de holgura (clavar el segundo exacto por
internet daría tirones). Si la canción cambia, cambia en todos. Si el anfitrión
pausa, paran todos. Y en la pantalla hay una etiqueta flotante que dice en qué
sala estás y te deja salir.

**Dónde está.** Sección nueva en el «+», la primera de todas: **«Amb els
teus»** (en castellano, «Con los tuyos»).

**Decisiones de diseño, a propósito:**

- **Salas en memoria, no en la base de datos.** Son de usar y tirar. Si el
  servidor se reinicia, la sala se pierde y se vuelve a crear: ningún dato en
  peligro.
- **El anfitrión manda, los invitados escuchan.** Sin relojes sincronizados ni
  WebSockets: con dos peticiones cada 2,5 segundos por persona basta y sobra.
- **El código es la llave.** Para leer una sala basta tener su código.
- Si una canción no está en la biblioteca de un invitado, se le avisa y sale de
  la sala: no se la puede poner y no se le deja en una sala muerta.

**Sin coste:** ni servicios externos ni dependencias nuevas. Solo el servidor
de casa, que ya tenemos.

````novedades-es
Funciones: «Amb els teus» — escuchad la misma canción a la vez
- Crea una sala y pasa el código de 5 letras
- Quien crea la sala lleva la voz: los demás la siguen
- Cambio de canción, pausa y seguir: se sincroniza en todos
- Etiqueta flotante para saber en qué sala estás y salir
Mejoras: Nada de servicios externos: tira del servidor de casa
Correcciones: Nada que corregir
```

````novedades-ca
Funcions: «Amb els teus» — escolteu la mateixa cançó alhora
- Crea una sala i passa el codi de 5 lletres
- Qui crea la sala porta la veu: els altres la segueixen
- Canvi de cançó, pausa i seguir: se sincronitza en tots
- Etiqueta flotant per saber en quina sala ets i sortir
Millores: Res de serveis externs: tira del servidor de casa
Correccions: Res a corregir
```

## 0.26.59 — Fuera el ±10 s: el reproductor enseña solo anterior/siguiente

A petición de Albert. El «saltar 10 segundos» (`seekforward`/`seekbackward`)
se ha quitado del sistema: iOS se quedaba con ese juego de botones y no había
forma de cambiarlo en caliente, ni recargando. Con un solo juego, el
minirreproductor enseña siempre *canción anterior/siguiente*.

- Se quita la opción «Saltar 10 segundos» del perfil.
- Se quita el recargo automático de la app al guardar (ya no hacía falta).
- La preferencia guardada (`bloqueo: 'saltos'`) se ignora: manda el de canción.

**Prueba en rojo a propósito:** `tests/test_media_session.js` comprueba que se
registren `seekbackward`/`seekforward`. Comprueba una función que ya no existe.
No se borra: cuando se recupere el ±10 s, hay que devolverle la vida.

Para recuperarlo: el bloque comentado en `publicarMediaSession` (js/app.js) y
la opción «saltos» del perfil (index.html).

````novedades-es
Correcciones: El reproductor de la pantalla de bloqueo enseña anterior/siguiente
- Fuera el ±10 s, que era el que iOS siempre enseñaba
- Ya no se recarga la app al guardar el ajuste
Mejoras: Nada más cambia
Funciones: Se quita la opción de saltar 10 segundos (a petición vuestra)
```

````novedades-ca
Correccions: El reproductor de la pantalla de bloqueig ensenya anterior/següent
- Fora els ±10 s, que era el que iOS sempre ensenyava
- Ja no es recarrega l'app en desar l'ajust
Millores: Res més canvia
Funcions: Es treu l'opció de saltar 10 segons (a petició vostra)
```

## 0.26.58 — Cambiar los botones del minirreproductor se aplica (recargando)

iOS se queda con el juego de botones con el que nació la sesión multimedia.
Ni pausar y seguir, ni volver a publicar los metadatos lo cambian: el sistema
no refresca los controles de una sesión que ya está viva.

Así que al guardar el ajuste, la app se recarga. Es la única forma de que
iOS vuelva a leer los botones. La canción se corta un instante, que es el
precio que Albert ha preferido pagar a que el ajuste no se aplique.

````novedades-es
Correcciones: Cambiar los botones se aplica de verdad
- La app se recarga al guardar: es lo único que hace cambiar a iOS
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: Canviar els botons s'aplica de debò
- L'app es recarrega en desar: és l'únic que fa canviar iOS
Millores: Res més canvia
Funcions: Res de nou
```

## 0.26.57 — Cambiar los botones del minirreproductor se aplica ya

iOS se quedaba con el juego de botones con el que se creó la sesión
multimedia. Cambiar «Botones con la pantalla bloqueada» no cambiaba el
minirreproductor hasta que se creaba una sesión nueva (otra canción, o abrir la
app otra vez).

Ahora, al guardar el ajuste, se recrea la sesión: se limpian los metadatos, se
publican con el juego elegido y se da un respiro a la canción. Puede pararse un
instante: es el precio para que el cambio se aplique sin tener que salir de
Configuración.

````novedades-es
Correcciones: Cambiar los botones se aplica sin salir de Configuración
- Se recrea la sesión multimedia al guardar el ajuste
- La canción puede pararse un instante: es el precio del cambio
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: Canviar els botons s'aplica sense sortir de Configuració
- Es recrea la sessió multimèdia en desar l'ajust
- La cançó pot parar-se un instant: és el preu del canvi
Millores: Res més canvia
Funcions: Res de nou
```

## 0.26.56 — Cambiar los botones del minirreproductor sí cambia

Registrar un juego de botones NO quitaba el otro: iOS se quedaba con los dos y
enseñaba siempre los de saltar ±10 s, aunque en Configuración se eligiera
*canción anterior/siguiente*. Ahora se **borran** (handler a `null`) los que no
se quieren antes de registrar los elegidos.

````novedades-es
Correcciones: Elegir «anterior/siguiente» o «±10 s» funciona de verdad
- Se borran los botones que no se usan, no solo se añaden los nuevos
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: Triar «anterior/següent» o «±10 s» funciona de debò
- Es borren els botons que no s'usen, no només s'afegeixen els nous
Millores: Res més canvia
Funcions: Res de nou
```

## 0.26.55 — El ajuste de botones del minirreproductor se aplica

Corrección de la 0.26.54. Al cambiar «Botones con la pantalla bloqueada»
entre *canción anterior/siguiente* y *saltar 10 segundos*, el ajuste se guardaba
pero el minirreproductor no cambiaba: el código volvía a publicar la sesión
buscando la canción en la biblioteca o la cola, y con las canciones que vienen
de una búsqueda o de una referencia no la encontraba, así que no re-registraba
los botones. Ahora usa la canción que está sonando de verdad.

````novedades-es
Correcciones: Cambiar los botones del minirreproductor surte efecto
- Se usa la canción que suena, no la que esté en la biblioteca
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: Canviar els botons del minirreproductor fa efecte
- S'usa la cançó que sona, no la que sigui a la biblioteca
Millores: Res més canvia
Funcions: Res de nou
```

## 0.26.54 — Las carátulas de casa vuelven a verse en el reproductor

Corrección de la 0.26.53. Al filtrar las portadas para que el iPhone no se
fuera a otra app, se coló una Condición de más: todo lo que no empezara por «/»
acababa en el icono de la app. Y es que **todas** nuestras carátulas son rutas
relativas («img/…», «musica/…»). Ahora se mandan tal cual: se resuelven contra
nuestro servidor, la dirección es nuestra, y se ve la portada de verdad.

````novedades-es
Correcciones: Las carátulas de la biblioteca se ven otra vez
- Se mandan tal cual, no el icono de la app
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: Les caràtules de la biblioteca es tornen a veure
- Es manden tal qual, no la icona de l'app
Millores: Res més canvia
Funcions: Res de nou
```

## 0.26.53 — El minirreproductor vuelve a enseñar la canción

Dos cosas que salieron de la incidencia del 29/11/2026:

- **Sesión fantasma.** `publicarMediaSession` ponía siempre el estado a
  «playing», incluso cuando la canción no sonaba. Al reabrir la app desde el
  minirreproductor del iPhone (donde iOS no deja reproducir sola) quedaba una
  sesión que decía «playing» sin haber audio: era eso lo que liaba al sistema
  y abría otra app al tocar el reproductor. Ahora el estado dice la verdad.
- **Reproductor vacío.** Al reabrir, la sesión arrancaba sin título ni
  carátula. Ahora se publica la última canción oída, en pausa, con la carátula
  servida por nuestro propio servidor (`/api/caratula`).

````novedades-es
Correcciones: El minirreproductor enseña el título y la carátula otra vez
- La sesión ya no dice «playing» cuando no suena nada
- Al reabrir la app se ve la última canción, no un reproductor vacío
Mejoras: Nada más cambia
Funciones: Nada nuevo
```

````novedades-ca
Correccions: El minirreproductor ensenya el títol i la caràtula un altre cop
- La sessió ja no diu «playing» quan no sona res
- En reobrir l'app es veu l'última cançó, no un reproductor buit
Millores: Res més canvia
Funcions: Res de nou
```

## 0.26.52 — La carátula de verdad y los ajustes que se guardan

**Carátula en el reproductor del sistema.** La portada de las canciones que
vienen de fuentes externas es una dirección de internet. Mandada tal cual al
«suena ahora», el iPhone intentaba **abrirla** y se iba a otra app en lugar de
volver a SoundDS (incidencia del 29/11/2026, reproducida en dos iPhone). Ahora
pasa por nuestro servidor (`/api/caratula?url=…`), igual que el audio: la
dirección es nuestra, iOS abre SoundDS, y se ve la portada de la canción en
lugar del icono de la app.

**Ajustes de Perfil.** Dos fallos que se arrastraban:

- «Botones extra en la notificación» se volvía a «No» sin guardar nada cuando
  iOS no daba el permiso. Ahora se guarda siempre lo que se elige y se avisa
  qué tocar en el iPhone si falta el permiso.
- Los desplegables no mostraban lo guardado al abrir la app: solo se ponían al
  abrir el panel de Configuración y además con una condición. Ahora se
  restauran al entrar, con los demás ajustes de la cuenta.

````novedades-es
Correcciones: La carátula ya no manda al iPhone a otra app
- La portada pasa por nuestro servidor: dirección propia, app propia
- Los ajustes de Perfil se guardan y se muestran al abrir la app
- El de la notificación ya no se vuelve a «No» sin permiso
Mejoras: /api/caratula cachea la portada un día en el aparato
Funciones: Nada nuevo: se arregla lo que ya estaba
```

````novedades-ca
Correccions: La caràtula ja no envia l'iPhone a una altra app
- La portada passa pel nostre servidor: adreça pròpia, app pròpia
- Els ajustos del Perfil es guarden i es mostren en obrir l'app
- El de la notificació ja no torna a «No» sense permís
Millores: /api/caratula desa la portada un dia a l'aparell
Funcions: Res de nou: s'arregla el que ja hi havia
```

## 0.26.51 — Ajustes que se guardan y versión que se renueva

Dos fallos vistos por Albert el 29/11/2026:

- **«Botones extra en la notificación» se volvía a «No»** sin guardar nada.
  Si iOS no daba el permiso, el código devolvía el desplegable a «No» y se
  iba. Ahora se guarda siempre lo que se elige, y si falta el permiso del
  sistema se dice qué tocar en el iPhone.
- **Los desplegables de Perfil no mostraban lo guardado** al abrir la app:
  solo se ponían al abrir el panel de Configuración y además con una
  condición. Ahora se restauran al entrar, junto a los demás ajustes.

Y una cosa que explica por qué los cambios de ayer no llegaban a los móviles:
el servidor escribe `?v=` con la versión con la que arrancó (0.26.48), así que
las URLs no cambiaban y los navegadores seguían sirviendo la caché. Subir la
versión cambia **todas** las direcciones de golpe.

````novedades-es
Correcciones: Los ajustes de Perfil se guardan y se muestran bien
- El de la notificación ya no se vuelve a «No» sin permiso
- Los desplegables muestran lo que hay guardado al abrir la app
Mejoras: Subir la versión renueva todas las direcciones de la app
Funciones: Nada nuevo: se arreglan dos ajustes que no se guardaban
```

````novedades-ca
Correccions: Els ajustes del Perfil es guarden i es mostren bé
- El de la notificació ja no torna a «No» sense permís
- Els desplegables mostren el que hi ha guardat en obrir l'app
Millores: Pujar la versió renova totes les adreces de l'app
Funcions: Res de nou: s'arreglen dos ajustos que no es guardaven
```

## 0.26.50 — Flight Recorder: registrador de diagnóstico (temporal)

Para la incidencia del iPhone de Albert (con la PWA instalada, al pulsar el
título del reproductor de la Isla Dinámica se abre otro contexto web en lugar
de SoundDS, y al cerrarlo se corta la música) hace falta **ver** qué pasa, no
suponerlo. Esta versión añade un registrador que SOLO observa:

- Guarda una cronología con marcas de tiempo de: arranque, visibilidad, foco,
  `pagehide`/`pageshow`/`freeze`/`resume`, cambios de URL (solo la ruta),
  eventos del elemento de audio (play, pause, playing, waiting, stalled,
  ended, error, abort…), llamadas del sistema a los manejadores de Media
  Session, estado y metadatos de la sesión, service worker y errores de JS.
- **No cambia nada**: envuelve `setActionHandler` para anotar cuándo lo llama
  el sistema, pero el manejador original se ejecuta igual. No toca el motor de
  reproducción, el audio, la navegación, el manifiesto ni el service worker.
- Solo se activa para la sesión de `albert` (o con `?diag=1`). Ninguna otra
  persona genera ni una línea. No se guardan contraseñas, cookies, tokens ni
  credenciales; de la URL solo la ruta, nunca la consulta ni el fragmento.
- La cronología se guarda en `localStorage` (sobrevive a recargas y a que iOS
  cierre la página) y se envía al servidor con `sendBeacon`: queda en el log,
  que se descarga por SFTP. Lo que no llegó se reenvía al abrir la app.

**Fuera del alcance de JavaScript** (por eso se documenta): el toque nativo
sobre la Isla Dinámica o el reproductor del sistema no llega a la página; qué
app decide abrir iOS y por qué; y cualquier cosa mientras la página está
congelada.

Para desactivarlo: quitar la línea `<script src="js/diag.js…">` de index.html
(o `?diag=0`), sin necesidad de reiniciar nada.

````novedades-es
Mejoras: Registrador de diagnóstico para entender un fallo del iPhone
- Solo mira: no cambia la música, los controles, CarPlay ni la pantalla bloqueada
- Solo graba la sesión de Albert; de las demás, nada
- La cronología se recupera aunque iOS cierre la página
Funciones: Un botón «DIAG» en la esquina para leer el registro a mano
Correcciones: Nada que corregir: esta versión solo añade un registrador temporal
```

````novedades-ca
Millores: Registrador de diagnòstic per entendre una fallada de l'iPhone
- Només mira: no canvia la música, els controls, CarPlay ni la pantalla de bloqueig
- Només grava la sessió d'en Albert; de les altres, res
- La cronologia es recupera encara que iOS tanque la pàgina
Funcions: Un botó «DIAG» a la cantonada per llegir el registre a mà
```

## 0.26.49 — Identidad inequívoca de la app web (incidencia del icono del iPhone)

Incidcia: desde el icono de la PWA, al pulsar el título de la canción en el
minirreproductor de la Isla Dinámica se abría **otra cosa** (en el iPhone de
Albert, una web de Home Assistant) en lugar de volver a SoundDS, y al cerrarla
se cortaba la música. Desde Safari y con otras apps (Spotify) el mismo gesto
funcionaba correctamente, así que el teléfono estaba sano.

**Cambio:** el manifiesto lleva ahora un **`id` explícito y único**
(`https://soundds.duckdns.org/`), además del `start_url` y el `scope`
absolutos que ya tenía. Con el `id` puesto a mano, la app web de SoundDS es
*sin ninguna duda* una app distinta de cualquier otra que haya en el teléfono:
iOS no puede confundir el «suena ahora» con otro acceso directo.

````novedades-es
Mejoras: La app web de SoundDS tiene ahora una identidad única e inequívoca
- El icono del iPhone vuelve a abrir SoundDS al tocar el reproductor
Correcciones: No arrastraba identidad propia: dependía de cómo la resolviera el teléfono
Funciones: Nada más cambia: misma música, mismos controles, misma sesión multimedia
```

````novedades-ca
Millores: L'app web de SoundDS té ara una identitat única i inequívoca
- La icona de l'iPhone torna a obrir SoundDS en tocar el reproductor
Correccions: No arrossegava identitat pròpia: depenia de com la resolia el telèfon
Funcions: Res més canvia: mateixa música, mateixos controls, mateixa sessió multimèdia
```

## 0.26.48 — Prueba: el service worker ya no abre las páginas

En el iPhone de Albert, al tocar el minirreproductor de la pantalla de bloqueo
se abría **otro sitio** en lugar de SoundDS. Hemos comprobado todo lo nuestro
(manifiesto, sesión multimedia, carátulas, DNS, log del servidor) y con
Spotify el teléfono funciona bien.

Esta versión es una **prueba**: el service worker ya no interviene cuando se
abre la app (las navegaciones las hace el navegador). Los css, js e imágenes
siguen en caché, así que la app arranca igual sin conexión.

- Si al tocar el minirreproductor **se abre SoundDS**: era el worker y lo
  corrijo.
- Si **sigue abriendo lo otro**: es del teléfono, y usaremos SoundDS desde
  Safari, que va bien.

````novedades-es
Mejoras: Prueba: la app ya no la abre el service worker, la abre el navegador
- Si el minirreproductor de la pantalla de bloqueo abría otro sitio, esto lo resuelve
Funciones: Los css, js e imágenes siguen en caché: arranca sin conexión igual
Correcciones: Nada que corregir aquí: es una prueba para acotar un fallo del icono
```

````novedades-ca
Millores: Prova: l'app ja no la obre el service worker, l'obre el navegador
- Si el minireproductor de la pantalla de bloqueig obria un altre lloc, això ho resol
Funcions: Els css, js i imatges segueixen en memòria: arranca sense connexió igual
Correccions: Res a corregir ací: és una prova per acotar una fallada de la icona
```

## 0.26.47 — La portada que se publica es solo la nuestra

En la PWA, al tocar el minirreproductor de la pantalla de bloqueo se abría
**otra dirección** en lugar de SoundDS. Desde Safari (la web directamente) iba
bien, y con Spotify también: el teléfono estaba bien.

**Causa:** la app publicaba para la pantalla de bloqueo, el coche y la
notificación la **dirección de internet de la carátula** de la canción. Si esa
dirección no era de SoundDS, el sistema se iba a buscarla a ese otro sitio —
y al tocar el minirreproductor abría ese sitio en lugar de la app.

**Arreglo:** la portada que sepublica tiene que ser **de nuestra dirección**
(las que empiezan por `/`). Si la carátula está en otro sitio, se usa el icono
de SoundDS. Nada de direcciones ajenas sale ya de la app hacia el sistema.

````novedades-es
Correcciones: La PWA ya abre SoundDS al tocar el reproductor de la pantalla de bloqueo
- Se publicaba la dirección de internet de la carátula: si no era nuestra, el sistema iba a ese sitio
- Ahora solo se publican portadas de nuestra dirección; si no, el icono de SoundDS
- En la pantalla de bloqueo y el coche se ve el icono de SoundDS en esas canciones
Mejoras: Ninguna dirección ajena a SoundDS sale ya hacia el sistema
Funciones: Nada nuevo: esta versión solo quita esa fuga de direcciones
```

````novedades-ca
Correccions: La PWA ja obre SoundDS en tocar el reproductor de la pantalla de bloqueig
- Es publicava l'adreça d'internet de la portada: si no era nostra, el sistema anava a eixe lloc
- Ara només es publiquen portades de la nostra adreça; si no, la icona de SoundDS
- En la pantalla de bloqueig i el cotxe es veu la icona de SoundDS en eixes cançons
Millores: Cap adreça aliena a SoundDS ja no ix cap al sistema
Funcions: Res de nou: aquesta versió només trau eixa fuga d'adreces
```

## 0.26.46 — El icono apunta a SoundDS de verdad (URL absoluta en el manifiesto)

Síntoma: al tocar el minirreproductor de la pantalla de bloqueo se abría
**otra cosa** (en el iPhone de Albert, una dirección de duckdns ajena a
SoundDS), mientras que con Spotify se abría Spotify: o sea, el teléfono iba
bien y el que resolvía mal era nuestro icono.

Causa: el manifiesto de la PWA llevaba direcciones **relativas**
(`start_url: "./index.html"`). Según desde dónde las resolviera el teléfono,
el icono podía acabar apuntando a otro dominio `.duckdns.org`. Ahora van
**absolutas**, así que no hay nada que resolver:

```json
"start_url": "https://soundds.duckdns.org/index.html",
"scope":     "https://soundds.duckdns.org/"
```

Para que el icono lo coja hay que **borrarlo y crearlo otra vez** desde Safari.

````novedades-es
Correcciones: El icono del iPhone abre SoundDS al tocar el reproductor
- El manifiesto llevaba direcciones relativas que se resolvían a otro sitio
- Ahora la dirección es absoluta: el icono solo puede apuntar a SoundDS
Mejoras: El alcance de la PWA también queda fijado con la dirección completa
Funciones: Nada nuevo: esta versión solo arregla a dónde apunta el icono
```

````novedades-ca
Correccions: La icona de l'iPhone obre SoundDS en tocar el reproductor
- El manifest portava adreces relatives que es resolvien a un altre lloc
- Ara l'adreça és absoluta: la icona només pot apuntar a SoundDS
Millores: L'abast de la PWA també queda fixat amb l'adreça completa
Funcions: Res de nou: aquesta versió només arregla on apunta la icona
```

## 0.26.45 — Vuelta al manifiesto de siempre (icono del iPhone)

El manifiesto de la PWA se había cambiado en la 0.26.42 (`start_url: "/"` y un
`id` nuevo). Eso es lo que decide **qué app abre el iPhone cuando tocas el
minirreproductor de la pantalla de bloqueo**, y lo dejó apuntando a otro sitio.
Se vuelve a los valores de siempre (`start_url: "./index.html"`, sin `id`),
que son los que funcionaban.

Si tenías el icono creado, bórralo y crea uno nuevo desde Safari: cojerá el
manifiesto bueno.

````novedades-es
Correcciones: El icono del iPhone vuelve a abrir SoundDS desde la pantalla de bloqueo
- Al tocar el minirreproductor se abría otra cosa: vuelve a salir SoundDS
Mejoras: El manifiesto de la app queda como estaba, que era el que funcionaba
Funciones: Nada nuevo: esta versión solo vuelve a dejar el icono como antes
```

````novedades-ca
Correccions: La icona de l'iPhone torna a obrir SoundDS des de la pantalla de bloqueig
- En tocar el minireproductor s'obria una altra cosa: torna a eixir SoundDS
Millores: El manifest de l'app queda com estava, que era el que funcionava
Funcions: Res de nou: aquesta versió només torna a deixar la icona com abans
```

## 0.26.44 — Android: la música ya NO se para al bloquear la pantalla

### La regresión (traída por la 0.26.35, días atrás)

Albert no había probado Android desde que se arregló lo de Android Auto, así
que no se vio hasta ahora. **En Android la canción se paraba de golpe al
bloquear la pantalla**: el reproductor de la pantalla de bloqueo parecía estar
sonando, pero no se oía nada, y ni pausa+play lo recuperaba.

**Causa:** desde la 0.26.35 el vigilá de medidas encendía el procesador de
audio (Web Audio) con la primera canción. El reproductor pasaba ENTERO por
ese procesador —hacía falta para dibujar la lava y medir el sonido— y
Android **suspende el procesador en cuanto la página se esconde** (pantalla
bloqueada): la canción se quedaba muda y no volvía.

### El arreglo: el sonido se COPIA, no se desvía

En Chrome y Android el reproductor se puede **copiar** (`captureStream`) sin
entrar en su camino:

- la canción sigue saliendo **directa a los altavoces**, fuera del procesador:
  nadie puede suspenderla, la pantalla se bloquee o no;
- la copia es la que leen la lava, el karaoke, el ecualizador y las medidas:
  **todo sigue viendo el sonido de verdad**;
- en el iPhone no existe `captureStream`, así que allí el reproductor entra en
  el procesador como siempre: el iPhone seguía funcionando y sigue igual.

Comprobado en local: con el modo Análisis abierto se siguen midiendo energía y
bandas de la canción que suena, y al cambiar de canción las medidas cambian.

### Un aviso honesto: el ecualizador en Android

Para que el sonido no se pueda parar, en Android ya no se procesa el audio:
**el ecualizador se ve y se mueve, pero no cambia lo que se oye** (cambiarlo
obligaría a pasar el sonido por el procesador). Es el precio de que la música
no se corte al bloquear la pantalla. Si se prefiere el ecualizador de verdad,
se puede volver a procesar el sonido y aceptar el corte.

````novedades-es
Correcciones: En Android la música ya no se para al bloquear la pantalla
- La canción se paraba de golpe y no volvía ni con pausa y play: arreglado
- El sonido sale directo a los altavoces: nada lo puede suspender
- La lava, el karaoke y las medidas siguen viendo el sonido de verdad
Mejoras: El vigilá de medidas ya no enciende el procesador de audio al escuchar
Funciones: En Android el sonido se copia para analizarlo en vez de desviarlo
```

````novedades-ca
Correccions: A l'Android la música ja no es talla en bloquejar la pantalla
- La cançó es tallava de cop i no tornava ni amb pausa i play: arreglat
- El so surt directe als altaveus: res no pot suspendre'l
- La lava, el karaoke i les mesures segueixen veient el so de veritat
Millores: El vigilant de mesures ja no encén el processador d'àudio en escoltar
Funcions: A l'Android el so es copia per analitzar-lo en lloc de desviar-lo
```

## 0.26.43 — La música se PARA al bloquear la pantalla (iPhone y Android)

### Lo que pasaba (incidencia del 29/11/2026, noche)

Con la pantalla bloqueada la canción se paraba DEL TODO, no se quedaba muda:
se cortaba. Pasaba en el iPhone y en Android. Antes la música seguía sonando.

**Causa:** el servidor pasa el audio de las canciones de internet al móvil
(proxy de audio). Si el móvil dejaba de leer —que es lo que hace el sistema
en cuanto se bloquea la pantalla, porque congela la página—, nuestro proxy
se quedaba esperando y la conexión con la fuente **caducaba a los 30
segundos**: cerrábamos la respuesta y el móvil se quedaba sin canción.

### Arreglos

1. **La transmisión de audio ya no caduca nunca.** Una vez conectada con la
   fuente, la lectura espera lo que haga falta: si el móvil vuelve a leer
   (al desbloquear), la canción sigue exactamente donde estaba. Es el arreglo
   principal de este corte.
2. **El sonido también se recupera solo al desbloquear.** Safari deja el
   procesador de audio en un estado propio («interrupted») que antes no se
   miraba: por eso en el iPhone no volvía el sonido ni al desbloquear. Ahora
   se reanuda, y si el sistema dejó la canción en pausa sin que nadie se lo
   pidiera, se vuelve a poner en marcha sola.
3. De paso, el vigilá de medidas ya no enciende el procesador de audio al
   poner una canción (0.26.42): quien solo escucha música no lo necesita.

````novedades-es
Correcciones: La música ya NO se para al bloquear la pantalla del móvil
- En el iPhone y en Android la canción se cortaba del todo al bloquear: arreglado
- Al desbloquear, el sonido vuelve solo (no hace falta darle otra vez al play)
- En el iPhone la canción se reanuda sola si el sistema la dejó en pausa
Mejoras: El vigilá de medidas ya no enciende el procesador de audio al escuchar
Funciones: El audio de internet se transmite sin caducidad, aunque el móvil deje de leer un rato
```

````novedades-ca
Correccions: La música ja NO es talla en bloquejar la pantalla del mòbil
- A l'iPhone i a l'Android la cançó es tallava del tot en bloquejar: arreglat
- En desbloquejar, el so torna sol (no cal donar-li una altra vegada al play)
- A l'iPhone la cançó es repren sola si el sistema l'ha deixada en pausa
Millores: El vigilant de mesures ja no encén el processador d'àudio en escoltar
Funcions: L'àudio d'internet es transmet sense caducitat, encara que el mòbil deixi de llegir una estona
```

## 0.26.42 — Cinco cosas que había que arreglar ya (29/11/2026, noche)

### Graves: la música y el iPhone

1. **La música se cortaba al bloquear la pantalla del iPhone.** Desde la
   0.26.35 el vigilá de medidas creaba el grafo de audio (Web Audio) con la
   primera canción: el sonido pasaba por él y iOS **suspende** ese contexto en
   cuanto se bloquea la pantalla, así que la canción se quedaba muda hasta
   volver a darle al play. Ahora el vigilá mide solo si el grafo ya existe
   (alguien está usando el ecualizador, el karaoke o el análisis): quien solo
   escucha sigue teniendo el sonido de siempre, que no se corta.
2. **La pantalla se apagaba casi al bloquearla**, en vez de esperar su
   minuto. El bloqueo de pantalla (Wake Lock) de las importaciones se soltaba
   tarde: ahora se suelta en el acto al esconderse la pestaña.
3. **«Error d'audio: The operation is not supported.» y la canción no sonaba**
   al pasar a la siguiente. Dos causas: las rutas `/api/medir` y `/api/dj`
   respondían y seguían ejecutando (faltaba un `return`), así que dejaban una
   segunda respuesta 404 colgada en la misma conexión; y cuando la fuente
   (YouTube) rechaza la petición, la canción se quedaba muda. Ahora cada ruta
   termina bien, el servidor reintenta el audio tres veces antes de darse por
   vencido, y si el audio falla la canción **se vuelve a resolver y a poner**
   (dos intentos) con un mensaje en español.

### Lo que no se veía o se veía mal

4. **El karaoke y «Poner la letra» no hacían NADA si no había canción
   sonando**: ahora lo dicen («Primero pon algo a sonar.») y el karaoke pone
   la canción en marcha si estaba parada.
5. **El modo Disco se veía sin lava**: el anillo se comía todo el alto del
   panel y el lienzo de la lava se quedaba a cero píxeles. El disco ahora se
   mide contra sus hermanos reales y le reserva sitio a la lava. Además, las
   portadas anchas (16:9) ya no se recortan dentro del disco: se ven enteras.

Y una prueba nueva (`tests/test_rutas_return.py`) que impide que una ruta sin
`return` vuelva a salir en un paquete: habría cazado el fallo del audio.

````novedades-es
Correcciones: La música ya no se corta al bloquear la pantalla
- En el iPhone, la canción seguía sonando con la pantalla bloqueada, como antes
- La pantalla ya no se apaga de golpe al bloquearla
- Si una canción no suena, se reintenta sola y se explica en español
- El karaoke avisa cuando no hay ninguna canción sonando
- El modo Disco vuelve a tener la lava, y las portadas anchas ya no se cortan
Mejoras: Revisión de la PWA para vaciar la caché sin reiniciar el servidor
Funciones: Prueba nueva que impide que una ruta del servidor se quede sin return
- Revisa las 136 rutas de la API: una sin return dejaba una respuesta de más
```

````novedades-ca
Correccions: La música ja no es talla en bloquejar la pantalla
- A l'iPhone, la cançó seguia sonant amb la pantalla bloquejada, com abans
- La pantalla ja no s'apaga de cop en bloquejar-la
- Si una cançó no sona, es reintenta sola i s'explica en castellà
- El karaoke avisa quan no hi ha cap cançó sonant
- El mode Disc torna a tenir la lava, i les portades amples ja no es tallen
Millores: Revisió de la PWA per buidar la memòria cau sense reiniciar el servidor
Funcions: Prova nova que impedeix que una ruta del servidor es quedi sense return
- Revisa les 136 rutes de l'API: una sense return deixava una resposta de més
```

## 0.26.41 — Nadie podía entrar: el botón de acceso no mandaba nada

### Lo que pasaba (incidente del 29/11/2026, 07:28–08:00)

Al pulsar «Entrar» la página se recargaba y volvía a enseñar el acceso, sin
ningún mensaje. Le pasaba a todos: Albert y todos los clientes.

**Causa:** en la 0.26.40, `app.js` hacía
`import { KaraokePuntos } from './karaoke-puntos.js'`, pero ese fichero se
carga como script normal y deja el objeto en `window`: **no tiene `export`**.
Un import así no falla al parsear (por eso las pruebas de parseo seguían en
verde): falla al **enlazar**, y el `SyntaxError` deja `app.js` **entero sin
ejecutarse**. Sin manejador, el formulario hacía su envío nativo, la página se
recargaba y salía el acceso otra vez.

**Por qué tardó en verse:** el *service worker* sirve `app.js` desde su caché
(clave = la versión). El servidor ya estaba sirviendo el fichero bueno, pero
los navegadores seguían ejecutando el guardado.

### Arreglos

1. `app.js` ya no importa el karaoke: usa `window.KaraokePuntos`, igual que el
   ecualizador y el juego (patrón de la casa: scripts normales + `window`).
2. **Nueva prueba** `test_08_cada_import_apunta_a_un_export_real`: revisa que
   cada nombre importado exista de verdad en el fichero del que se importa.
   Habría cazado este incidente antes de empaquetar.
3. `sw.js` gana una **revisión de caché** (`REV`) que se cambia a mano para
   vaciar la caché a la fuerza sin esperar a un reinicio: era lo que permitió
   desbloquear el acceso subiendo dos ficheros, sin tocar producción.

````novedades-es
Mejoras: La caché de la PWA se vacía sola cuando un fichero estaba roto
- Nueva revisión de caché: se puede limpiar a la fuerza sin reiniciar el servidor
Funciones: Prueba nueva que impide que salga un paquete con un import roto
- Revisa que cada nombre importado exista de verdad en su fichero
Correcciones: Arreglado el acceso: nadie podía entrar
- Al pulsar Entrar la página se recargaba sin entrar ni dar ningún motivo
- La causa estaba en un fichero mal importado que dejaba la app entera parada
- La caché de la PWA guardaba el fichero malo: ya se vacía sola
```

````novedades-ca
Millores: La memòria cau de la PWA es buida sola quan un fitxer estava trencat
- Nova revisió de memòria: es pot netejar a la força sense reiniciar el servidor
Funcions: Prova nova que impedeix que ixca un paquet amb un import trencat
- Comprova que cada nom importat existisca de veritat en el seu fitxer
Correccions: Arreglat l'accés: ningú no podia entrar
- En prémer Entrar la pàgina es tornava a carregar sense entrar ni dir res
- La causa estava en un fitxer mal importat que deixava l'app aturada
- La memòria cau de la PWA guardava el fitxer malament: ja es buida sola
```

## 0.26.40 — El motor de gustos, y el karaoke que no funcionaba

### 1. Motor de gustos: SoundDS aprende qué te gusta y te dice por qué

`/api/gustos` calcula, con tu historial de verdad, una puntuación para cada
canción de tu biblioteca. Pesan cuatro cosas:

| Señal | Peso |
|---|---|
| Repetición | cada escucha suma |
| Minutos | escucharla entera pesa más que empezar y quitarla |
| Recencia | esta semana ×3, este mes ×2, lo demás ×1 |
| Favoritos | señal explícita: pesa mucho |

Lo que ya te sabes de memoria puntúa **menos** que lo que encaja contigo y
todavía no has escuchado: así «Para ti» descubre sin convertirse en un bucle
de siempre las mismas. Y cada fila explica el motivo: *«En tus favoritos»*,
*«Porque escuchas a X»* o *«Encaja con la energía que sueles elegir»*.

### 2. Arreglado: el karaoke puntuado no hacía nada

En la 0.26.39 el botón «Canta y puntúa» se quedaba mudo: la distancia entre
notas se llamaba de una forma en un sitio y de otra en el otro. Ahora funciona
(y hay prueba que lo vigila).

### 3. Arreglado: la letra sincronizada salía desordenada

Las líneas se generaban en el orden en que se habían medido, no en el
cronológico. Un karaoke con las líneas fuera de orden se ve roto aunque los
tiempos estén bien. Ahora el LRC sale ordenado por tiempo.

### 4. Fal taban cuatro textos del motor de gustos

Las razones de cada recomendación (`gustos.*`) no estaban en los dos idiomas:
se habrían visto las claves crudas en pantalla.

````novedades-es
Mejoras: SoundDS aprende qué te gusta y te dice por qué
- Recomendaciones con el motivo: favoritos, artistas que escuchas o energía
- Lo que ya te sabes de memoria pesa menos: «Para ti» descubre música nueva
Correcciones: El karaoke puntuado funcionaba mal
- El botón de cantar y puntuar no hacía nada: arreglado
- La letra sincronizada salía desordenada: ahora va por orden
- Faltaban cuatro textos traducidos
```

````novedades-ca
Millores: SoundDS aprèn què t’agrada i et diu per què
- Recomanacions amb el motiu: favorits, artistes que escoltes o energia
- El que ja te saps de memòria pesa menys: «Per a tu» descobreix música nova
Correccions: El karaoke puntuat funcionava malament
- El botó de cantar i puntuar no feia res: arreglat
- La lletra sincronitzada sortia desordenada: ara va per ordre
- Faltaven quatre textos traduïts
```

## 0.26.39 — Karaoke con puntuación, letra que se sincroniza y memoria musical viva

### 1. Karaoke puntuado: cantas y se te dice cómo vas

Ninguna app de música lo hace: enseñan la letra y ya.

- El micrófono se analiza en el propio aparato y se saca la frecuencia
  de tu voz por autocorrelación (como un afinador de guitarra).
- Se compara con la frecuencia dominante de la canción, en **cientos**:
  100 centos = 1 semitono. Cada fotograma suma puntos.
- Al final: nota sobre 100, afinación, puntería, frases cantadas,
  racha y récord por canción.

### 2. La letra se sincroniza sola cuando no trae tiempos

Se encuentra el texto, pero viene sin los `[mm:ss.xx]`. SoundDS:

1. pasa la canción por un filtro de banda de voz y mide la envolvente;
2. busca las **frases** donde hay alguien cantando;
3. reparte las líneas entre las frases por orden y por tamaño.

En un par de segundos la letra queda sincronizada y se guarda en el
servidor: la siguiente vez ya viene lista. Si no se puede medir, se
marca como reparto por tiempo (estimación honesta, no dato inventado).

### 3. Memoria musical viva y máquina del tiempo

No un resumen de diciembre: cifras de verdad consultables cuando
quieras (minutos hoy y esta semana, racha de días, artistas que has
descubierto, tu hora de escuchar) y un botón que pone **lo que
escuchabas hace justo un año**.

### 4. Ecualizador de diez bandas, guardado por canción

Spotify no tiene ecualizador en su app; Apple Music solo deja el del
sistema. Aquí son 10 filtros de verdad (peaking, ±12 dB) con presets
(plano, graves, voz, coche, noche, fiesta, acústico, podcast) y un
ajuste propio para cada canción, que sigue a la cuenta.

### 5. Juego «Adivina la canción»

Suena un trozo de una canción de tu biblioteca y hay que acertarla
entre cuatro. Puntos, racha y récord. Con tu música, no con catálogo.

### 6. Sin silencios entre canción y canción

El hueco no estaba en el reproductor: estaba en los segundos que
tardaba en resolverse la siguiente. Ahora se resuelve mientras suena
la anterior, así «siguiente» es instantáneo.

### 7. Correcciones y la cola de esta noche

- La letra se busca también en una segunda fuente si lrclib no la tiene.
- Las dudas al importar que llevan «vídeo oficial» se resuelven solas.
- Un solo correo de aviso por dirección que no se puede entregar.
- Cabeceras y cuerpo de correo preparados para no acabar en spam.
- robots.txt, sitemap.xml y datos estructurados para los buscadores.
````novedades-es
Mejoras: La pantalla ya no se apaga mientras se importa una lista
- SoundDS mantiene la pantalla encendida durante la importación
- La barra de arriba rediseñada: la versión bajo el título y los botones centrados
- El botón de salir ya no se sale de la pantalla en un móvil estrecho
- La radio y el DJ de la casa empiezan a sonar ellos solos
Funciones: Karaoke con puntuación y letra que se sincroniza sola
- Cantas y se te puntúa la afinación, las frases y la racha
- Si una canción no trae los tiempos, la letra se sincroniza con el sonido en segundos
- El disco está completo: anillo de progreso, barras y nombre de la canción
- Ecualizador de diez bandas con presets, que se guarda para cada canción
- Juego «Adivina la canción» con tu propia biblioteca
- Memoria musical viva y máquina del tiempo: lo que escuchabas hace un año
- Sin silencios entre canción y canción: la siguiente ya está lista cuando toca
Correcciones: La letra se busca en dos fuentes
- Si lrclib no tiene la canción, se busca en otra fuente antes de rendirse
```

````novedades-ca
Millores: La pantalla ja no s’apaga mentre s’importa una llista
- SoundDS manté la pantalla encesa durant la importació
- La barra de dalt, redissenyada: la versió sota el títol i els botons centrats
- El botó de sortir ja no surt de la pantalla en un mòbil estret
- La ràdio i el DJ de la casa comencen a sonar tots sols
Noves funcions: Karaoke amb puntuació i lletra que se sincronitza sola
- Cantes i et puntuen l’afinació, les frases i la ratxa
- Si una cançó no porta els temps, la lletra es sincronitza amb el so en segons
- El disc està complet: anell de progrés, barres i nom de la cançó
- Equalitzador de deu bandes amb presets, que es desa per a cada cançó
- Joc «Endivina la cançó» amb la teva pròpia biblioteca
- Memòria musical viva i màquina del temps: el que escoltaves fa un any
- Sense silencis entre cançó i cançó: la següent ja és llesta quan toca
Correccions: La lletra es busca en dues fonts
- Si lrclib no té la cançó, es busca en una altra font abans de rendir-se
```

````novedades-ca
Millores: La pantalla ja no s’apaga mentre s’importa una llista
- SoundDS manté la pantalla encesa durant la importació
- La barra de dalt, redissenyada: la versió sota el títol i els botons centrats
- El botó de sortir ja no surt de la pantalla en un mòbil estret
- La ràdio i el DJ de la casa comencen a sonar tots sols
Noves funcions: Karaoke amb puntuació i lletra que se sincronitza sola
- Cantes i et puntuen l’afinació, les frases i la ratxa
- Si una cançó no porta els temps, la lletra es sincronitza amb el so en segons
- El disc està complet: anell de progrés, barres i nom de la cançó
- Equalitzador de deu bandes amb presets, que es desa per a cada cançó
- Joc «Endivina la cançó» amb la teva pròpia biblioteca
- Memòria musical viva i màquina del temps: el que escoltaves fa un any
- Sense silencis entre cançó i cançó: la següent ja és llesta quan toca
Correccions: La lletra es busca en dues fonts
- Si lrclib no té la cançó, es busca en una altra font abans de rendir-se
```



## 0.26.38 — La pantalla que se apagaba a media lista

### 1. Importar una lista sin que el iPhone se duerma

Si la pantalla del móvil se bloqueaba mientras se cargaba una lista larga, el
navegador **congelaba la pestaña** y la importación se paraba hasta que
volvías a abrir la app. Se veía rotura de todo lo que llevaba hecho.

Ahora, mientras dura la importación, SoundDS le pide al sistema
**mantener la pantalla encendida** (Wake Lock). Se suelta sola al terminar,
también si cancelas o si algo falla. Si el navegador no lo permite, se avisa
de que toques la pantalla de vez en cuando.

### 2. La barra de arriba, rediseñada

La versión (**v0.26.38**) estaba en la misma línea que el logo y el título, y
ese hueco empujaba los botones: **«salir» se quedaba fuera de la pantalla** en
un móvil estrecho.

- La versión va ahora **debajo del título, centrada con él**.
- Los botones quedan **centrados en alto** respecto a las dos filas (antes
  llevaban un margen que los descolgaba hacia abajo).
- En pantallas de 320 px se aprietan los huecos antes de que algo se salga.

### 3. La radio y el DJ arrancan ellos solos

Al darle a «Radio» la cola cambiaba pero **no sonaba nada**: parecía que el
botón no hacía nada. Ahora, si no hay ninguna canción sonando, la radio (y el
DJ de la casa) empiezan a sonar; si ya hay algo, la cola pasa a ser la radio y
«siguiente» lleva a la primera parecida, como antes.

### 4. El disco, completo: anillo, barras y título

El modo disco se había quedado sin su maqueta: el JS buscaba el anillo de
progreso, las barras del espectro y el título/artista, y no existían en el
HTML, así que no se veían. Reconstruido igual que el CSS lo tenía definido
—anillo de progreso real con la carátula girando dentro, barras con el
espectro de verdad, nombre y artista debajo— y ahora el anillo se mide contra
el alto real del panel para no salirse en una ventana baja.

### 5. El aviso flotante de Novedades ya existe

El servidor publica el aviso de cada versión, pero el panel donde se pinta
**no estaba en el HTML**: nunca aparecía. Reconstruido con sus clases y sus
dos botones (cerrar y «ver todas las novedades»), flotando por encima del
reproductor y de la barra de abajo sin taparlos.

### 6. Repaso de textos en los dos idiomas

Auditoría nueva (`python3 tests/auditar_idiomas.py`) que cruza todas las
claves que se piden con las que están definidas:

- **0 claves sin traducir** en español y en catalán (1113 en cada idioma).
- Corregidos los nombres de los filtros del inicio, que salían crudos
  (`x.filtroTendencia`, `x.filtroNovedad`).
- «Invitar» en catalán es **«Convidar»**: corregido allí donde se veía.

````novedades-es
Mejoras: Importar una lista sin que el iPhone se duerma
- La pantalla se mantiene encendida mientras se carga la lista
- La barra de arriba rediseñada: la versión bajo el título y los botones centrados
- El botón de salir ya no se sale de la pantalla
- La radio y el DJ de la casa empiezan a sonar ellos solos
Funciones: El disco está completo
- Anillo de progreso con la carátula girando dentro
- Barras con el sonido de verdad y el nombre de la canción
Correcciones: Repaso de textos en los dos idiomas
- Ninguna frase se queda sin traducción
```

````novedades-ca
Millores: Importar una llista sense que el mòbil s'adormi
- La pantalla es manté encesa mentre es carrega la llista
- La barra de dalt, redissenyada: la versió sota el títol i els botons centrats
- El botó de sortir ja no surt de la pantalla
- La ràdio i el DJ de la casa comencen a sonar tots sols
Noves funcions: El disc està complet
- Anell de progrés amb la caràtula girant dins
- Barres amb el so de veritat i el nom de la cançó
Correccions: Repàs de textos als dos idiomes
- Cap frase es queda sense traducció
```


## 0.26.37 — El importador que perdía canciones, y el inicio que pediste

### 1. De una lista de 132 canciones entraban 7; ahora entran 115

Medido con la lista real que pasó Albert (`PL2VYHvEEtsQ5UH5Voh3lSjF_FMbhIcn21`):

| | Antes | Ahora |
|---|---|---|
| Añadidas | **7** | **115** |
| Sin encontrar | 0 | 2 |
| Dudas | se perdían | 15, al final y todas juntas |

La causa: **una tanda con una sola duda se paraba**. Las 24 canciones claras
de esa tanda se descartaban y el bucle nunca avanzaba, así que de 132 se
guardaban 24 y el resto desaparecía en silencio.

Ahora:
- las que están claras se guardan **siempre**, la tanda avanza;
- las dudas se reúnen y se preguntan **al final**, todas juntas
  (`/api/importar-lista-dudosas`);
- la segunda pasada solo guarda lo que se ha elegido a mano (`soloElegidas`),
  para no duplicar lo que ya estaba claro.

También se comprobó que la lista se lee **entera** (132 entradas en 9 s).

### 2. La carátula del disco ya es la de la canción que suena

Había dos caminos para darle al play y uno de ellos no apuntaba la canción:
el disco, la lava y la tarjeta de «Suena ahora» se quedaban con la anterior.

### 3. El disco, hacia las capturas de referencia

- Cuatro vistas nuevas en el shader, las de las imágenes: **Vertido** (chorro
  que cae y salpica), **Cubo** (dados fundiéndose), **Marcos** (marcos que
  gotean) y **Vinilo** (disco que se derrite). Siete en total.
- Efectos nuevos: **caústicas** (la luz que el líquido concentra en el suelo),
  **bokeh** (las gotas suspendidas) e **iridiscencia** (el reflejo de
  película de aceite). Es lo que en las capturas de referencia hace que parezca
  render de estudio y no plástico de un color.

Sobre el hiperrealismo exacto de esas imágenes: el generador de imágenes de
esta cuenta no tiene créditos (**coste 0 €**: no se puede usar), así que el
mismo aspecto se está construyendo en el shader. Si me pasas esas seis
imágenes como ficheros, las uso tal cual de base para cada vista.

### 4. Pestañas: el ciclo ya llega a Disco y Análisis

Antes tocar la carátula o el ecualizador solo rotaba entre Carátula,
Ecualizador y Karaoke.

### 5. «Conoce esta canción»: se puede volver

El panel tapaba la app entera y su botón de volver quedaba debajo del notch
del iPhone, donde no se ve ni se pulsa. Ahora el botón es grande, lleva
texto y respeta el hueco del notch.

### 6. La pestaña Análisis se puede desplazar

Con la lona, las seis cifras y los controles no cabía todo en una pantalla de
móvil y las últimas opciones quedaban cortadas y sin forma de llegar.

### 7. Inicio 1.x: las secciones que pediste

| Sección | Con qué se llena |
|---|---|
| Suena ahora | la canción que suena, en grande; si no suena nada, la número 1 |
| Empezar a escuchar | la más escuchada de la semana |
| Hecho para ti, [nombre] | favoritos + lo último escuchado |
| Más como… [artista] | del mismo artista |
| Artistas que te gustan | los artistas de tu biblioteca, con cuántas canciones |
| Nostalgia | lo que hace tiempo que no suena |
| Prueba otras cosas | lo que no has escuchado nunca |
| Canta tú también | karaoke |
| Ambientes | relax, fiesta, concentración… (los de Experience) |

Todo con datos reales de la cuenta: si no hay nada que poner, la sección no
sale. Y el botón de la tarjeta grande **pausa** si está sonando.

### 8. Textos mezclados entre idiomas

Los nombres de las vistas del disco («Disolución», «Charco», «Cubo»…) estaban
en español fijo: ahora se traducen. También los filtros del inicio (Popular,
Tendencias, Novedades), los indicadores del resumen y un par de avisos de la
administración.

## 0.26.36 — iPhone, iPad y CarPlay: la música ya no se muere al bloquear

Investiga en la documentación (caniuse, MDN) y en el hilo de howler.js
(goldfire/howler.js#1234), el resultado es este.

### 1. Lo que iOS SÍ tiene (comprobado con datos)

| Función | iPhone |
|---|---|
| Carátula, título, artista, álbum en CarPlay | ✅ (ya funcionaba) |
| Play, pausa, anterior/siguiente | ✅ |
| **Línea de tiempo con el tiempo total** | ✅ desde iOS 15 |
| Acciones en notificaciones (favorito, DJ) | ❌ Safari no las soporta en ninguna versión |

### 2. El fallo de verdad en iPhone: el sonido se quedaba mudo

En iOS el `AudioContext` se **suspende** cuando la página se va al fondo o la
pantalla se bloquea. SoundDS pasa el sonido por el grafo de Web Audio para
poder medirlo y dibujar la lava: si el contexto se quedaba suspendido, la
canción se paraba y no había forma de recuperarla, porque con la pantalla
bloqueada no hay toques. Antes solo se reanudaba al tocar la pantalla, que en
el coche no sirve de nada.

Ahora, al volver a verse la página, al pedir play desde el coche o la pantalla
de bloqueo, se comprueba y se reanuda si hacía falta. `tests/test_ios_audio.js`
(12 comprobaciones) prueba los cuatro casos: suspendido con música, en pausa,
contexto sano y sin contexto.

### 3. La línea de tiempo, más fiable que nunca

`setPositionState` se publica ahora también al conocerse la duración, al darle
al play, al saltar y al cambiar la velocidad. Antes solo se publicaba al entrar
en una canción, así que con audio por streaming (que tarda un par de segundos
en decir cuánto dura) no aparecía en el coche.

## 0.26.35 — El DJ de la casa, la vigía de medidas y botones extra

### 1. La vigía: SoundDS aprende cómo es cada canción

Mientras suena una canción, cada 5 segundos se mide de verdad lo que está
sonando (energía, reparto en graves/medios/agudos, pulso) y se manda al
servidor. Con eso:

- «Conoce esta canción» ahora tiene un bloque **«Medido al escucharla»**: la
  media de lo medido, con el número de medidas que hay detrás. Si no hay
  medidas, no se enseña nada;
- el DJ ya no tiene que adivinar.

Cuesta cuatro lecturas por minuto del analizador y un envío cada 30 s: no
dibuja nada con ellas, así que no gasta batería de más. En la base se guardan
las últimas 100 medidas **de cada canción** (antes la limpieza se llevaba por
delante las medidas de las demás canciones).

### 2. El DJ de la casa (botón junto a «Radio de este artista»)

Arma una cola con lo que se ha **medido** de cada canción, para que la sesión
no dé saltos: la siguiente es la que más se parece a la que suena, sin repetir
artista dos veces seguidas. Si no hay medidas suficientes, rellena con la
biblioteca y **lo dice** («cola estimada»): nunca lo vende como ciencia.

### 3. Pantalla de bloqueo y coche: la línea de tiempo va en serio

La barra con el tiempo que lleva y el total sale de `setPositionState`.
Antes solo se publicaba al entrar en una canción, así que con audio por
streaming —que tarda un par de segundos en decir cuánto dura— no aparecía.
Ahora se publica también al conocerse la duración, al darle al play, al
saltar y al cambiar la velocidad.

De paso, dos falles dormidos: `publicarPosicion()` se llamaba y no existía
(cada cambio de velocidad petaba el manejador) y la posición se publicaba sin
comprobar que la duración fuera real.

### 4. Botones extra en la notificación (Configuración, por omisión en «No»)

Si los activas, aparece además una notificación con tres acciones: **marcar
favorito**, **arrancar el DJ** y **pasar a la siguiente**. La tiene que crear
el service worker (es el único que puede recibir los clics), así que la
página le manda lo que suena y las acciones vuelven a la ventana abierta. No
se pide permiso a nadie sin que lo pida.

### 5. Pruebas

- `tests/test_dj_medidas.py` (9): medidas, medias, límite por canción y cola.
- `tests/test_vigia_dj.js` (21): la vigía mide y envía de 6 en 6, y sin
  audio no inventa nada.
- `tests/test_notif_controles.js` (26): el worker, el ajuste y las acciones.

## 0.26.33 — Modo «Análisis»: lo que se puede medir de verdad de lo que suena

La pantalla de escucha estrena un quinto modo: **Análisis**. No es una opinión
ni un dato copiado de internet: son medidas del sonido de ESTE momento.

| Medida | Qué es |
|---|---|
| Energía | el nivel general del sonido, en porcentaje de la ventana de escucha |
| Brillo | la parte de la energía que está en los agudos |
| Graves · Medios · Agudos | el reparto de la energía entre las tres bandas; suman el 100 % |
| Pulso | pulsos por minuto, estimados de los golpes que se detectan |

Ninguna medida se inventa: si no se puede medir (el navegador no deja analizar
el audio, o los golpes no son regulares), se dice «midiendo» y no se rellena con
humo.

### Cómo se mide

- el espectro sale del analizador de Web Audio, el mismo que ya usaban el
  ecualizador y la lava;
- los **golpes** se detectan por *flujo espectral*: cuánto SUBE el sonido de un
  fotograma al siguiente, por encima de lo normal en ese tramo de la canción
  (el umbral se adapta solo: una canción suave y una bestia no se miden igual);
- el **pulso** se calcula con la mediana del tiempo entre golpes y solo se
  enseña si los intervalos se parecen entre sí: si lo que hay es ruido, se dice
  «midiendo» en vez de dar un número bonito;
- mientras se analiza, el suavizado del analizador baja de 0.78 a 0.45 para que
  la envolvente no borre los golpes; al salir vuelve a su sitio.

### De paso

- la ventana de decibelios del analizador es ahora de música (-75 a -12 dB):
  con la de por omisión todo saturaba y las tres bandas salían al 100 %;
- las bandas se muestran como **porcentaje de la energía**, no como tres
  volúmenes que no se podían comparar;
- `tests/test_analisis.js` (36 comprobaciones) prueba la matemática sin
  necesidad de sonido.

## 0.26.32 — «Conoce esta canción» y dos fallos reales encontrados al probarlo

La pantalla de escucha estrena el «Conoce esta canción» que faltaba, y de paso
se han caído dos fallos que llevaban meses ahí.

### 1. «⋯» → «Conoce esta canción»

El menú del «⋯» está en el HTML (no se fabrica en JS): «Opciones», que es lo
de siempre, y «Conoce esta canción». El panel enseña, sin inventar nada:

- lo guardado de verdad (título, artista, duración, año);
- lo que ESTA cuenta ha escuchado de ella (veces, tiempo total, cuándo);
- más canciones del mismo artista y del mismo álbum, si las hay;
- lo que MusicBrainz sepa del artista, si lo reconoce con seguridad.

MusicBrainz va en una segunda petición a propósito: consultar tarda y la
pantalla no se queda cargando.

### 2. El artista de verdad sale del título

El campo «artista» de una importación de YouTube suele ser el canal
(«LatinHype», «Kapo», «LyricHype») o un «… and 2 more». Nuevo
`_artistas_reales()`: si el título trae la lista de nombres
(«Abraham Mateo, Maria Becerra, Big One - Así (Video Oficial)»), se usan esos
para buscar más del mismo artista y para preguntar a MusicBrainz. Nada de esto
se guarda en la ficha: solo se usa para enseñar y para buscar.

### 3. «Del mismo álbum» ya no devuelve media biblioteca

Buscar por álbum vacío devolvía 20 canciones cualquiera: eso no era información
sobre la canción que sonaba. Sin álbum, simplemente no se enseña nada.

### 4. Recuperado el correo de la administración

Al limpiar el HTML de los bloques viejos de OAuth se fue con ellos el botón de
«Escribir a los usuarios» y el `<form>` del correo de salida, y eso detenía
todo el JavaScript de la página (nada funcionaba). Los dos están de vuelta en su
sitio, y los campos del OAuth se leen con seguridad por si no están.

### 5. Corregido un fallo que dormía desde 0.26.31

`_partir_artista_titulo` vive en `motor.fuentes`: llamarlo sin el módulo habría
roto la importación de las entradas pendientes (las que el motor no identifica).

## 0.26.31 — Importar más rápido y sin perderse, botón de renombrar y buscador ágil

Cinco cosas que pidió Albert el 28/11, todas sobre la importación y el buscador.

### 1. La importación ya no va a rastras (el cuello de botella)

Las 25 canciones de cada tanda se resolvían **una detrás de otra**, y cada una
pregunta a cinco fuentes por red. Ahora:

- la **búsqueda** de las 25 se lanza a la vez (grupo de hilos);
- la **escritura** en la base de datos se hace después y **en el orden del
  fichero**, para no romper el orden de la lista ni tener carreras.

La búsqueda en sí (las cinco fuentes) ya era paralela desde 0.26.19.

### 2. Encuentra muchas más canciones

Los títulos que llegan de YouTube vienen con sucidad («Por Pedir Pedí ft. Mario
Domm — Antonio Orozco», «(Video Oficial)», números del final). Buscar tal cual
eso no encontraba nada. Nuevo `_limpiar_texto_cancion()`: quita «ft./feat.»,
paréntesis de vídeo, rayas de más y números sueltos; si con el texto limpio no
hay nada, se vuelve a probar con el original. No cambia ninguna canción: solo
permite buscarla.

### 3. Durante una duda se sigue viendo el progreso

Antes, al parar a preguntar, el texto «50 / 132 · añadidas 26» se perdía y no se
sabía por dónde iba la importación. Ahora se mantiene.

### 4. Al terminar, vuelve a la pantalla de listas con el resumen

«Lista cargada: se añadieron 26 canciones de 132.» La ventana de importar se
cierra y se vuelve a «Listas», que es donde está lo que se acaba de crear.

### 5. Botón ✎ para renombrar la lista, junto a ▼ ▶ 🗑

Antes había que abrir la lista entera para cambiarle el nombre.

### 6. Buscador más ágil y con menos avalancha

- **Espera a que dejes de escribir** (320 ms) y cancela la búsqueda anterior:
  antes cada letra lanzaba una búsqueda completa.
- 12 resultados por página en vez de 20, y el servidor pide 60 en vez de 120:
  la pared de carátulas bajaba lentísima.

## 0.26.29 — El lenguaje 1.x llega a todas las pantallas

Con esto, **toda** la app usa el mismo sistema de diseño: cristal oscuro,
degradado rosa→violeta en lo que se pulsa, carátulas que mandan y tipografía
granda. No se ha cambiado ningún manejador ni ninguna ruta: es la capa visual.

- Biblioteca y Favoritos: carátulas de 26 px de esquina, título a dos líneas,
  sin marcos grises. 2 columnas en móvil, 4 en escritorio, 6 en pantalla ancha.
- Experience, Resumen musical e Hitos: títulos de sección grandes y tarjetas de
  cristal.
- Interruptores, selectores y conmutadores de vista con el mismo aspecto.
- Reproductor y barra de destinos: cristal, botón de jugar con degradado y
  barra de progreso brillando.
- Buscador: campo redondo que se ilumina al escribir.

## 0.26.28 — Fichas de artista y álbum con el lenguaje 1.x

- Título del artista/álbum en grande (hasta 40 px) y botón «Volver» como
  pastilla de cristal.
- Los álbumes se ven como carátulas grandes sin marco gris.
- **Fuera el título duplicado**: al abrir una ficha salían dos títulos, uno
  encima de otro («SoundDS» y el nombre del artista). El de la sección se
  oculta en las fichas, que ya tienen el suyo.

## 0.26.27 — «Tu música» y «Listas» con el lenguaje visual 1.x

- **Tu música**: subtítulo limpio («Artista · hace 2 h» en vez de la fecha
  entera y «segundos: 3:14»), títulos de sección grandes, carátulas redondas,
  filas que responden al tacto.
- **Listas**: formulario en cristal con esquinas de 26 px, botón «Crear» con el
  degradado de SoundDS, «Crear una lista inteligente» como panel plegable, y
  las filas de lista con acciones claras (▼ · ▶ · 🗑).
- **Hoja del «+»**: filas grandes con la activa tintada.

## 0.26.24 — Botón «Crear» arreglado, dudas de importar delante y LAVA de verdad (WebGL)

### 1. El botón «Crear» de la pantalla de Listas no hacía nada

Era `type="button"` dentro de un `<form>`, y el manejador está en `onsubmit`:
un botón de tipo «button» no envía el formulario, así que no pasaba nada (con
Enter sí funcionaba, que es lo que lo disimulaba). Ahora es `type="submit"`.

### 2. Las dudas de la importación ya se pueden resolver

- **La ventana salía DETRÁS de la de importar**: era un problema de orden en el
  HTML (iba antes) y de z-index. Ahora va después y con `z-index` por encima:
  se ve y se puede usar.
- **Se pueden elegir VARIAS opciones por duda**: pinchar una alternativa la
  marca; volver a pincharla la desmarca; «Ninguna de estas» descarta la duda
  entera. Lo que viaja al servidor es una lista por duda, y el servidor guarda
  todas las elegidas (acepta también la forma antigua de una sola).
- Al continuar, la ventana se cierra y **la importación sigue** donde estaba.

### 3. La importación ya no va a rastras

- Las cinco fuentes (YouTube, Deezer, iTunes, MusicBrainz, archive.org) se
  consultan **a la vez** con un grupo de hilos, no una detrás de otra: con 100
  canciones eran 500 búsquedas seguidas, ahora el tiempo es el de la más lenta.
- Las tandas pasan de 10 a 25 canciones: menos viajes de ida y vuelta.

### 4. LAVA de verdad (WebGL), no líneas y cuadrados

Nuevo `js/lava-gl.js`: un sombreador que calcula el fluido en la tarjeta
gráfica.

- ruido fractal con **guerra de dominios** (la forma del líquido, no humo);
- **superficie especular**: la normal se saca del ruido, con luz y difusa;
- **refracción** bajo la lava y la carátula **deshaciéndose** por el borde al
  ritmo de la música (nivel, graves, medios y agudos mandan);
- temperatura por altura: rojo → naranja → amarillo, con brillo propio;
- gotas que se desprenden y destellos con los agudos.
- Tres vistas con el **clic dentro**: Disolución · Anillo de lava · Charco.
- Si el navegador no da WebGL, se sigue con la de canvas 2D de antes: la
  función nunca se pierde.

### 5. Pruebas

- `tests/test_importar_dudas_flujo.js` (nuevo, 15 comprobaciones): extrae el
  manejador real y comprueba varias opciones por duda, desmarcar, «ninguna»,
  cancelar, y que la ventana vaya delante.
- `tests/test_importar_flujo.js`: su DOM falso ya entiende la lista de elegidas
  y los selectores que usa el manejador real.
- Suite completa: **18 ficheros, 477 pruebas, todo en verde**.

## 0.26.19 — Correo: sin copia al remitente, STARTTLS de verdad y la ventana arreglada

Albert: «Cuando mando un correo a un usuario o varios, recibo copia de todos los
mensajes, esto me crea un spam al tener muchos usuarios. El mail a un usuario no
debe generar una copia hacia mi correo. A parte que debemos configurarlo para
que el mensaje al usuario no se le vaya a la carpeta spam. Y la pantalla de
enviar correos aparece ilegible, con los botones en vertical y es imposible
entender lo que estoy haciendo.»

### 1. Quien envía ya no recibe copia (la raíz del spam)

La campaña «a todos» elegía **todas** las cuentas, incluidas las del
administrador. Ahora se quitan:

- la cuenta de quien manda, y
- cualquier cuenta que use **el mismo buzón de salida** (porque ese buzón es el
  remitente: mandarle sería copiarse a uno mismo).

Si de los elegidos solo quedaba el propio remitente, la respuesta es «ok» con
cero envíos y la explicación («no se te manda una copia a ti mismo»), no un error.

### 2. «SMTP AUTH extension not supported by server» — no era la contraseña

La prueba de conexión (y el envío) solo negociaba STARTTLS si `datos/smtp.json`
tenía la clave `tls`. El fichero de producción **no la tiene**, así que se
autenticaba **en claro** y Gmail no ofrece AUTH hasta cifrar: de ahí el mensaje.

- El valor de `tls` ahora es **por omisión activado** (`smtp_tls()`), y se lee
  igual si viene como `0`/`no`/`false`.
- El orden es explícito y se comprueba: EHLO → STARTTLS → EHLO → ¿ofrece AUTH?
  → login. Si falta algo, el mensaje lo dice en palabras.
- El panel enseña el valor **efectivo**, no el que estuviera escrito.

### 3. Para no acabar en spam

- `List-Unsubscribe` y `List-Unsubscribe-Post` (baja en un clic) en cada correo.
- `List-Id` y `X-Mailer`: los filtros los usan para saber que es una lista a la
  que uno se puede dar de baja.
- **Pausa entre correos** (2 s, configurable en `correo_pausa_segundos`): las
  tandas seguidas desde una cuenta gratuita hacen que Gmail las trate como
  sospechas.
- **Sin reintentos inútiles**: un «SMTP sin configurar» ya no se reintenta dos
  veces con esperas (dejaba la ventana colgada segundos por persona).

### 4. La ventana de enviar correos, reconstruida

Estaba ilegible por una etiqueta sin cerrar: el `<div class="admin-form-fila">`
de «Vista previa» no se cerraaba nunca, así que TODO lo de después (historial,
programar, campañas, bajas) quedaba dentro de una fila horizontal y salía
apretado en vertical. Reescrita de arriba abajo:

- remitente, idioma, a quién (+ segmento) · asunto · cuerpo;
- **Vista previa / Enviar** juntos, y debajo el interruptor de simular;
- programar, campañas, historial y bajas, cada cosa en su bloque.
- Se ha quitado de ahí el bloque de «Completar los metadatos», que estaba
  colado por error: ahora vive en el panel «Recopilación de datos».

### 5. Pruebas

`tests/test_servidor.py`: `PruebasSMTP` (STARTTLS antes de login, EHLO repetido,
configuración antigua sin `tls`, cabeceras antispam, sin fingir el envío) y
`PruebasCorreoMasivo` (quien envía no recibe copia; si solo quedaba el
remitente, ok con explicación).

## 0.26.18 — Revisión de textos: erratas, catalán roto y claves tapadas

Albert encontró textos mal traducidos y con erratas («Se n'trauran les seves
cançons», «la configuraci'»). Revisión completa de los diccionarios con un
revisor nuevo que queda en la suite.

1. **Falló structural real**: había **textos catalanes metidos dentro del bloque
   español** de `js/i18n.js`. En JavaScript la clave repetida gana la última, así
   que en español se veía «Desar» en el botón de guardar y el aviso de
   diagnóstico salía en catalán. Ahora cada idioma tiene sus claves y ninguna
   pisa a la otra.
2. **Catalán corregido**: «Se n'trauran» → «Se'n trauren», «la configuraci'»
   (palabra cortada) → «la configuració», «preferits» → «favorits» (favoritos),
   «grafiques» → «gràfiques», «Menos repetida» → «Menys repetida», y las
   credenciales OAuth sin traducir.
3. **Español corregido**: «Todavia» → «Todavía», «Ningun numero» → «Ningún
   número», « Pon un numero de dias valido» con tildes, «tu musica» → «tu
   música», y «created by» → «creado por» / «creat per».
4. **Revisor nuevo** (`tests/comprobar_idiomas.py`, enganchado a
   `tests/test_idiomas.py`): compara los dos idiomas clave por clave y avisa de
   las que faltan, de las erratas típicas de cada idioma y de las claves
   repetidas con texto distinto —que es justo el fallo que hubo—.

## 0.26.17 — «Preparar propuestas» ya hace algo (y el panel se termina)

Albert: «El botón: Preparar propostes, de la pestaña propostes, no devuelve
nada». Tenía razón: **el botón no tenía manejador**. Existía en el HTML, la
API también (`/api/admin/propuestas-generar`), pero en `js/app.js` no había
nada que lo enganchara: se pulsaba y no pasaba absolutamente nada.

1. **«Preparar propuestas» funciona**: pide al servidor que prepare las
   propuestas de cada cuenta con datos reales, dice cuántas han salido
   («Preparadas: 3. Ya puedes revisarlas.») y recarga la lista. Si no hay nada
   nuevo —todas las cuentas con datos ya tienen su propuesta pendiente— se
   dice claro en vez de dejarlo en silencio.
2. **Mientras prepara**, el botón se deshabilita y se ve «Preparando…» (evita
   pulsarlo dos veces). Si el servidor falla, el error se ve en el panel.
3. **La pestaña «Propuestas» carga su lista al abrirse**: antes había que
   aprobar o descartar algo para ver nada.
4. **Los cuatro botones de decisión funcionan**: guardar, aprobar (crea la
   lista para esa persona y le deja el aviso dentro de la app), dejar
   programada y descartar. Tras decidir se bloquean, porque una propuesta
   resuelta ya no se toca.
5. Prueba real (`tests/test_propuestas_panel.js`, 30 comprobaciones): extrae
   `generarPropuestas()` de `js/app.js` y lo ejecuta contra un DOM y un
   servidor falsos con las tres respuestas (con propuestas, sin nada nuevo y
   con error). Enlazada a `tests/test_servidor.py::PruebasSintaxisFrontal`.
6. Probado de extremo a extremo en la instancia local con una cuenta de
   prueba: se prepararon 2 propuestas, se abrió una, se aprobó y la persona
   recibió su lista con el aviso correspondiente.

## 0.26.16 — Botón de borrar lista en cada fila (con confirmación)

Albert: «igual que hay un desplegable para ver las canciones de las listas y
otro botón para el orden que quiero de reproducción, falta el botón de
eliminar lista, al lado».

1. **Botón 🗑 en cada fila de lista**, al lado del desplegable ▼ y del botón
   ▶ del orden: antes había que abrir la lista entera para llegar al de
   borrar. Solo sale en las listas propias (una lista compartida contigo no
   se puede borrar, y el servidor también lo rechaza).
2. **Borrar pregunta siempre**, con el nombre de la lista en la pregunta:
   «¿Borrar la lista «X»? Se quitarán sus canciones y no se puede deshacer.»
   Si se dice que no, no se toca nada. El botón de dentro de la lista
   abierta tampoco borraba sin preguntar: ahora también lo hace.
3. Si algo falla al borrar, se ve el error en pantalla en vez de dejar la
   lista medio desaparecida.
4. **Al entrar en «Listas» la pantalla se repinta siempre**: si no, se
   quedaba con lo de la última visita y una lista creada desde otro sitio
   (el móvil, otra pestaña) no se veía hasta recargar la página entera.
   Detectado montando esta misma versión.
5. Prueba real del flujo (`tests/test_lista_borrar_flujo.js`, 28
   comprobaciones): extrae el manejador de `js/app.js` y lo ejecuta contra un
   DOM y un servidor falsos, comprobando las dos respuestas (sí y no), el
   error del servidor, los dos botones y los dos idiomas. Enlazada a
   `tests/test_servidor.py::PruebasSintaxisFrontal`.

## 0.26.15 — Suite en verde, importador de radio arreglado y tres mandados de Albert

Tercera vuelta de la revisión en local. Esta versión **no se ha desplegado**:
queda pendiente del visto bueno de Albert para el único reinicio en
producción.

### La suite queda en verde (de 10 rojos a 0)

1. **Causa de los 10 rojos: la «higiene del arnés»**, no la importación. Los
   ficheros de prueba compartían proceso, así que el primero que ponía
   `tests/simulado` en el `sys.path` (o `test_buscador_real.py`, que carga el
   motor real) obligaba a los demás a usar ESE motor. Arreglo documentado en
   `docs/COLA-TRABAJO.md` hecho por fin: **`tests/correr_suite.sh`**, que corre
   un fichero de pruebas por proceso. `SKIP_RED=1 tests/correr_suite.sh` se
   salta el que habla con la red de verdad.
2. **Las listas de radio ya no se cuelan como canciones** (fallo real, con el
   M3U de 1.400 emisoras que enseñó Albert): el motor distinguía la emisora
   por la línea siguiente, pero las direcciones que no acababan en
   `/?/stream` (`.pls`, `laut.fm`, `shoutcast.…`) se colaban. Ahora `motor/
   fuentes.py` solo acepta una dirección http(s) como canción si el camino
   acaba en extensión de audio **y** el servidor no huele a emisora; y si el
   M3U apunta a un fichero remoto, el nombre del `#EXTINF` tiene además que
   tener forma de canción («Artista - Título»). El doble de pruebas
   (`tests/simulado/motor/fuentes.py`) copia la misma regla, que para eso
   está.
3. **El límite de importación ya no miente**: el techo real del cuerpo HTTP
   (`MAX_CUERPO`, 2 MB) hacía que un fichero «admitido» nunca llegase. Ahora
   `MAX_IMPORTAR_BYTES` es 1,5 MB —por debajo del techo y por encima de la
   lista de radio de 1,05 MB—, y los textos de la interfaz dicen lo mismo
   que el código.
4. **Cero canciones se contesta con un 200 claro**, no con un 400 que parecía
   un enlace roto: «no hay canciones que añadir» y sin ofrecer destino ni
   «Sí, añadirlas» (no había nada que añadir).
5. `tests/test_servidor.py::test_limite_de_tamano` actualizado al límite real.

### Lo que pidió Albert en la revisión (todo comprobado en el navegador)

6. **«Salir» ya no cae a la segunda fila**: la fila de la cabecera
   (idioma · ayuda · configuración · admin · salir) ahora es `nowrap` y el
   selector de idioma es el primero en encogerse. Antes, con 296 px útiles,
   los cinco botones necesitaban 297 y «salir» se iba debajo de «Admin».
7. **El modal se llama «Importar lista»** (antes «Importar a esta lista»),
   en español y en catalán.
8. **Las listas creadas se ven** justo debajo de «Crear una lista
   inteligente», con su desplegable ▼ para ver las canciones de dentro. De
   paso: **con cero listas la caja ya no se queda en blanco** —faltaba un
   `return` y el mensaje «aún no tienes listas» se borraba solo.

### Estado

- Suite: **473 pruebas en verde** salvo `test_buscador_real.py`, que depende
  de la red y pasó al repetirlo.
- Producción: **sigue en 0.26.4**, sin reiniciar. Este paquete es 0.26.15.

## 0.26.11 — Segunda vuelta de la revisión en local (incidencia de importar + gráficas vivas)

Albert lo probó en ventana de incógnito sobre la instancia local. Lo que se ve
en el registro del servidor es la pista: la vista previa (`POST /api/importar`)
respondía 200 y **no salía ninguna petición más**: el proceso se quedaba sin
forma de seguir. Corregido y comprobado:

1. **Importar una lista ya se ve y se termina**:
   - Tras leer el enlace se **listan las canciones que entrarían** (hasta 15,
     «título — artista»): ya no es un número y un silencio.
   - El destino viene **preseleccionado en «Crear una lista nueva»** (con el
     nombre original de la plataforma), así que con un solo clic se crea.
   - El botón «Sí, añadirlas» recibe el foco y el progreso avanza tanda a
     tanda hasta el resumen final. La ventana no se cierra en ningún momento.
2. **Gráficas dinámicas de verdad**: al mover el ratón por encima de
   «Reproducciones por día», «Horas escuchadas» o «Usuarios activos» aparece la
   fecha y el **valor exacto** de ese día (lector bajo la gráfica); los
   tooltips de cada barra ya llevaban fecha y valor.
3. **Cambiar el periodo ya vale**: elegir 7/30/90/180 días, semanas, meses o
   años recarga la gráfica sin pulsar «Cargar».
4. Incluye todo lo de 0.26.10 (cuadro grande, interruptores en su propia fila,
   cierre de Configuración, botones de Sistema, diagnóstico con su nota).

## 0.26.10 — Arreglos de la revisión en local (encargo del 26/11/2026) — Arreglos de la revisión en local (encargo del 26/11/2026)

Ocho cosas que Albert vio al probar la instancia local, todas corregidas:

1. **Importar una lista ya no se queda a medias ni parece que no hace nada**:
   el progreso se actualiza tanda a tanda («23 / 100… (12)») en lugar de
   quedarse en «0 / 100…» minutos, y la ventana no se cierra hasta terminar.
2. **La caja de pegar el enlace es grande** (mínimo 132 px en móvil, 168 px en
   escritorio, redimensionable y con letra monoespaciada) — antes era un cuadro
   diminuto.
3. **Los interruptores ya no pisan el texto de arriba** (TLS, buscar letras…):
   cada uno es una fila con su propia caja y su espacio, imposible que se
   solape con los campos.
4. **Diagnóstico**: «4 de 4 responden correctamente · «Reiniciar memoria» no se
   prueba: lo haría de verdad». Antes decía solo «4 de 4» junto a seis tarjetas
   y parecía un fallo.
5. **El botón «Cerrar» de Configuración ya cierra**: consultaba una lista de
   cambios que ya no existía y el clic se moría con un error.
6. **Los botones sueltos de los paneles** (Sistema: recargar biblioteca,
   enviar correo de prueba…) tenían el aspecto blanco del navegador y el texto
   no se leía; ahora son botones de verdad, cómodos y con estado al pasar el
   ratón.
7. **Gráficas y propuestas verificables**: la instancia local de prueba se ha
   sembrado con escuchas reales (131 eventos de los últimos 24 días, 16
   intervalos de Experience), así se ven las gráficas comparativas, las seis
   tarjetas del diagnóstico y las propuestas preparadas con datos.
8. Sin cambios de esquina: se mantiene todo lo de 0.26.9.

## 0.26.9 — Centro de administración: rediseño visual + aviso en móvil — Centro de administración: rediseño visual + aviso en móvil

Encargo del 26/11/2026: «sigue con el rediseño» (sobre las cincoreferencias
visuales: cuadro de mando musical en neón).

- **Ventana** (`css/acceso.css`): la administración pasa a 1140 px de ancho en
  escritorio, con fondo degradado oscuro, halo exterior, esquinas grandes y
  sombra profunda; la cabecera lleva título en degradado cian→violeta→rosa.
- **Pestañas**: pastillas con borde suave; la activa se rellena con degradado
  violeta→azul y brillo, y ya no depende de la línea de subrayado.
- **Tarjetas de indicadores**: cuadrícula `auto-fill` (mínimo 190 px), superficie
  con degradado, hilo de luz en el borde superior, número grande en degradado
  con cifras tabulares, etiqueta en versalitas y separación clara entrevalor y
  etiqueta. Al pasar el ratón se elevan y cogen halo.
- **Estados**: chips con color (activo = cian, bloqueado = rojo, pendiente =
  rosa) en lugar de fondos planos.
- **Tablas**: cabecera fija y translúcida, filas con fondo al pasar el ratón,
  esquinas redondeadas y barra de desplazamiento fina propia.
- **Formularios**: campos con foco en cian (halo de 3 px) y botón principal con
  degradado violeta→azul y sombra de color.
- **Aviso en móvil**: por debajo de 860 px aparece un aviso claro («La
  administración se hace desde un ordenador») dentro de la ventana. Es solo
  informative: los permisos los sigue comprobando el servidor.
- Todo con las variables de color de la casa (`--acento`, `--neon-*`), así que
  el cambio de tema y el resto de la app no se ven afectados. No se ha tocado
  ni una función: solo la capa visual.

## 0.26.8 — Propuestas personalizadas: SoundDS prepara, el administrador decide — Propuestas personalizadas: SoundDS prepara, el administrador decide

Bloque 6 de la misión: listas que SoundDS prepara para cada persona con sus
datos reales y que el administrador revisa antes de que lleguen a nadie.

- **Preparar**: `/api/admin/propuestas-generar` repasa las cuentas y, con lo
  que cada una ha escuchado de verdad, prepara hasta tres propuestas: **Tu mes
  en música** (lo más escuchado), **Descubrimientos del mes** (lo nuevo) y
  **Para <actividad de Experience>** — elegida con SU música, sin suponer nunca
  que una actividad es un género. Si no hay datos suficientes, no hay
  propuesta: no se inventa ninguna.
- **Numeración**: correlativa POR USUARIO (`propuestas.numero`, con cerrojo),
  protegida frente a peticiones simultáneas.
- **Revisar**: en Administración → **Propuestas** se ve la lista con su cuenta,
  su número y su estado; al abrir una se ven sus canciones reales, se puede
  cambiar el título y el mensaje, quitar o reordenar canciones.
- **Decidir**: **Aprobar** (crea la lista para esa persona y le deja un aviso
  DENTRO de la aplicación — `/api/avisos`, ni un correo), **Descartar** o
  **Dejar programada**. Una propuesta resuelta no se reabre, y aprobar no
  duplica ni borra nada.
- **Auditoría**: cada edición y decisión queda registrada (administrador,
  cuenta, acción, fecha).
- **Pruebas**: `tests/test_propuestas.py` (8, en verde): sin datos no se
  inventa nada, con datos se preparan, numeración correlativa por usuario,
  solo administración las ve, aprobar crea la lista y avisa, descartar no crea
  nada, no se resuelve dos veces y la auditoría deja rastro.

## 0.26.7 — Importar listas desde la pantalla de listas (pregunta dónde guardarlas) — Importar listas desde la pantalla de listas (pregunta dónde guardarlas)

Encargo de Albert: «Busco una lista de Spotify y no aparecen las canciones en
ningún sitio. Debería pedirme si crear una lista nueva o añadir a una ya creada».

- **`js/app.js` / `index.html`**: la pantalla de **Llistes** tiene un botón
  **«Importar una lista»**. Se pega el enlace, se ve cuántas canciones traería
  y SoundDS **pregunta dónde guardarlas**: «Crear una lista nueva» (con el
  nombre original de la plataforma) o «una lista que ya tengas». Nada se
  guarda sin elegir destino, y el destino se respeta tal cual.
- **`servidor.py` / `motor/identificar.py`**: al importar, las **subidas
  repetidas de la misma canción** («Dai Dai (Official Audio)», «Dai Dai
  (Lyrics)…») ya no se tratan como alternativas: se reconoce que son la misma
  pista (mismo artista y título, duración parecida) y se queda con la mejor
  (la oficial y la que mejor encaja con la duración). Las versiones que duran
  el doble (remix, zumba, directo largo) dejan de aparecer como opción.
  Con la lista de ejemplo de Albert (100 canciones) pasó de 99 preguntas a
  unas pocas y las canciones entran en tandas.
- **Aviso fantasma al entrar**: «No s'ha pogut connectar amb el servidor» solo
  aparece si de verdad no hay red (`navigator.onLine === false`); antes saltaba
  al abrir la página aunque todo funcionara.
- Pruebas: `tests/test_identificar.py` (11, en verde) y las de importación
  existentes; regresión de roles/listas/login intacta.

## 0.26.5 — Roles Admin/Pro, privacidad de cuentas y listas privadas, públicas e invitaciones — Roles Admin/Pro, privacidad de cuentas y listas privadas, públicas e invitaciones

**Modelo definitivo de cuentas** (acordado el 26/11/2026):

| Concepto | Valores |
|---|---|
| Rol | `admin` · `pro` (ya no existe «familiar») |
| Modalidad | `pro` (prestaciones completas) · `free` (límites propios) |
| Prueba | estado temporal con inicio y vencimiento («Pro en prueba») |
| Estado | activo · vencido · bloqueado (bloquear nunca borra datos) |

- **`servidor.py`**: `_ROLES_VALIDOS = ("admin", "pro")`; las cuentas «familiar»
  migradas a «pro» manteniendo sal, hash, listas, biblioteca y preferencias;
  las «free» pasan a rol `pro` con **modalidad** `free` (Free NO se convierte en
  Pro). `_prueba_estado()` funciona para cualquier cuenta con `prueba_vence`;
  una Free vencida se bloquea sin perder nada; una Pro con prueba vencida sigue
  entrando pero sin prestaciones Pro (`_tiene_pro`).
- **Privacidad**: `/api/usuarios` ya no lista cuentas a los usuarios Pro (403).
  Compartir una lista se hace **escribiendo los correos** que ya se conocen.
  Ningún endpoint de usuario devuelve directorios a una cuenta Pro.
- **Listas**: todas nacen **privadas** (`publica=0`). `/api/lista-visibilidad`
  (solo el dueño) permite hacerla pública y volver a ocultarla sin tocar
  canciones ni orden. Las públicas se ven por cualquiera, en solo lectura.
- **Invitaciones internas** (sin correo, sin SMTP): `lista_invitaciones`,
  `/api/lista-invitar` (comprueba qué correos tienen cuenta y dice cuáles no;
  si alguno no existe, no se guarda nada), `/api/invitaciones` (las mías) y
  `/api/invitacion-responder` (aceptar/rechazar; en el servidor se comprueba
  que la invitación sea del que responde). Aceptar da acceso SOLO a esa lista.
  Tope de 20 direcciones por vez y 40 por minuto para que no se use como
  buscador de personas.
- **Interfaz** (`js/app.js`, `js/i18n.js`, `index.html`, `css/soundds.css`):
  «Familiar» desaparece de toda la interfaz; panel de listas con visibilidad,
  chips de destinatarios por correo y resultado de la invitación; panel de
  «listas que te han recomendado» con «Sí, abrir lista» / «No, gracias»;
  administración con tarjetas de Pro, Free, Pro en prueba y Free bloqueados
  (sin confundir categorías) y columna de rol/modalidad/prueba.
- **Pruebas nuevas**: `tests/test_roles_listas.py` (18: migración de roles,
  datos intactos, Free vencida, privacidad del listado, ficha ajena, lista
  privada por URL directa, invitación válida/inexistente, aceptar, rechazar,
  invitación de otra persona, sin duplicados, pública/privada, visibilidad
  que no mueve las canciones). Comprobado también en navegador real: la
  destinataria ve su invitación, la acepta y la lista aparece; el dueño añade
  destinatarios por correo (chips), invita y ve el resultado; la lista pública
  se ve en «Listas públicas de otros».
- **Regresión**: 287 pruebas (`test_servidor`, `test_roles_listas`,
  `test_login_flujo`, `test_arranque_js`) → **1 error, el de siempre** del
  importador de listas (`test_buscar_aparta_fragmentos_y_canciones_cortas`),
  que ya fallaba antes de este trabajo y no tiene que ver con roles ni listas.
- **Auditoría de la administración** (punto 4.5 del encargo): cada apertura
  de ficha, bloqueo/activación, cambio de rol o modalidad, ampliación de
  prueba y restablecimiento de queda registrado en `datos/auditoria.log` con
  **administrador, cuenta afectada, acción, detalle y fecha**; el panel
  «Proves i auditoria» muestra las dos columnas nuevas y el registro se
  recorta a las últimas 500 líneas. Nunca guarda contraseñas ni hashes.
  Pruebas: `tests/test_admin_auditoria.py` (8, en verde).
- **Paquete**: `despliegue/soundds-paquete-0.26.5.tar.gz`
  (SHA-256 `2de3e620bbebb7051f5dcba46c264a51e2e58b6b78b889d3dbad4b255e728240`),
  sin `datos/`, sin BD de usuarios y sin audio; listo para desplegar cuando
  Albert lo autorice.
- Incluye todo lo de la 0.26.4 (gráficas comparativas, tarjeta desplegable,
  desbordamientos, diagnóstico con datos y catalán corregido).

## 0.26.4 — Gráficas de administración dinámicas + arreglos de la incidencia de acceso — Gráficas de administración dinámicas + arreglos de la incidencia de acceso

**Causa del retorno mudo al login (0.26.1):** el paquete llevaba `js/app.js` con
`pintarResumenImportacion` declarada dos veces; al cargarse como `<script
type="module">` eso es un `SyntaxError` que anula el fichero entero: sin
JavaScript el formulario hacía envío nativo y recargaba el acceso sin mensaje.

- **`js/app.js`**: una sola `pintarResumenImportacion`. `api(ruta, datos,
  {sinAcceso})` ya no confunde un 401 de `/api/entrar` con sesión caducada, y
  `mostrarAcceso(motivo)` explica la vuelta al acceso (caducidad).
- **`servidor.py`**: `/api/entrar` devuelve `clave: "err.usuarioClave"`;
  `/api/salir` revoca el token en el servidor; las sesiones caducadas se
  purgaran al crear otra.
- **Pruebas nuevas**: `tests/test_arranque_js.py` (7) y
  `tests/test_login_flujo.py` (13, los 10 casos exigidos).

### Gráficas de administración (tarea del 25/11/2026, parte 2)

- **Periodos**: 7 días, 30 días, 12 semanas, 90 días, 6 meses, 1 año y 2 años
  (`index.html`, traducidos es/ca).
- **Tooltips con dato exacto**: cada barra, punto y trozo muestra la fecha y el
  valor con su unidad (veces, horas, usuarios, eventos).
- **Comparación con el periodo anterior**: `servidor.py` manda la misma ventana
  desplazada (`_series_diarias(dias, desplazar=dias)`); la interfaz la dibuja
  como línea discontinua y la leyenda indica delta («sube 542,7 %»). Si el
  servidor todavía no la manda, no se inventa ninguna comparación.
- **Leyenda interactiva**: una fila por serie, con unidad; se pulsa para
  ocultar o mostrar esa serie (filtrar sin recargar).
- **Tarjeta «Usuari sense dades» desplegable**: al pulsarla se ven todas las
  cuentas; si no se pulsa, cuatro y «+N».
- **Desbordamientos**: la hoja «Més» y la cabecera ya no se salen de la
  pantalla (`max-height + scroll`, `flex-wrap: wrap`); los valores largos de
  las tarjetas bajan de línea dentro del cuadro.
- **Diagnóstico**: las seis tarjetas pasan de «—» a «Responde/No responde»
  con datos reales; corregida la ruta (`/api/estadisticas-globales`).
- **Catalán**: «Només veu aquesta pantalla…» (era «ve»).
- **Aviso fantasma al entrar**: «No s'ha pogut connectar amb el servidor» solo
  si de verdad no hay red.

## 0.26.3 — Captura de reproducciones: por defecto activada — Captura de reproducciones: por defecto activada

**Causa raíz del problema anterior:** el reproductor registra una reproducción
solo si el servidor le dice que lo haga. El servidor leía `pref.captura_musica`
y asumía False si la clave no existía, mientras que el cliente asumía
activado. Resultado: nada se registraba (la tabla `escucha_detalle` de
producción estaba vacía y las gráficas de administración mostraban ceros).

- `servidor.py`: `_captura_activa()` asume **activada** si no existe la clave
  (0.26.2 por defecto). Usuarios sin la clave de «No» registran ahora su
  música: búsquedas, lista, aleatoria, direceto, tiempo y número de plays
  → pobladas las series diarias deAdministración.
- Datos: no se ha modificado ninguna cuenta ni preferencia existente; solo
  cambia el valor por defecto. Usuarios que pusieron «No» siguen excluidos.

## 0.26.2 — INCIDENCIA DE PRODUCCIÓN: el acceso devolvía al login sin decir nada

Síntoma: en producción se veía la pantalla de acceso, se escribían las
credenciales correctas y **volvía a salir el acceso, sin ningún mensaje**.
También en una pestaña privada de Safari. Las cuentas eran correctas y
`/api/entrar` respondía 200: el fallo no estaba ni en la contraseña ni en la
cookie.

Causa raíz demostrada: el paquete de 0.26.1 llevaba `js/app.js` con la función
`pintarResumenImportacion` **declarada dos veces** (la versión vieja y la
nueva). `index.html` carga ese fichero como módulo
(`<script type="module">`), y en un módulo las declaraciones de nivel superior
son léxicas: repetir el nombre es un `SyntaxError` que impide ejecutar **todo**
el fichero. Sin JavaScript no se enganchaba el `onsubmit` del formulario, el
navegador hacía el envío nativo, recargaba `/` y volvía a pintar el acceso. De
ahí el retorno mudo, en cualquier navegador y también en ventana privada.

- **`js/app.js`**: una sola implementación de `pintarResumenImportacion` (la
  nueva, con plataforma y `esc()`). `node --input-type=module --check` pasa.
- **Mensajes de acceso**: `api()` acepta `{ sinAcceso: true }` para que un 401
  de `/api/entrar` no se confunda con una sesión caducada; el formulario lee el
  cuerpo y enseña «Usuario o contraseña incorrectos.». `mostrarAcceso(motivo)`
  explica la vuelta al acceso cuando es por caducidad de sesión: ya no hay
  retornos mudos.
- **`servidor.py`**: `/api/entrar` devuelve `clave: "err.usuarioClave"` (el
  frontend lo traduce a es/ca) y `/api/salir` **revoca el token** en el
  servidor, no solo borra la cookie; las sesiones caducadas se limpian al
  crear una nueva.
- **Pruebas nuevas**: `tests/test_arranque_js.py` (7) — parseo de todos los
  `.js` como módulo, cero declaraciones duplicadas, HTML y formulario atados,
  claves es/ca — y `tests/test_login_flujo.py` (13) — login correcto e
  incorrecto, cookie httpOnly/Path/SameSite/Max-Age, token guardado como hash,
  persistencia, recarga, ruta protegida, cierre con revocación, caducidad,
  dos dispositivos y cuentas existentes con la forma real de `usuarios.json`.
- **Comprobado en navegador real (Chromium)**: con el paquete 0.26.1 se
  reproduce el `SyntaxError` y el retorno mudo al acceso; con 0.26.2 se entra,
  se recarga y se sigue dentro, la contraseña incorrecta muestra su mensaje y
  al caducar la sesión se vuelve al acceso avisando.
- Detalle completo: `docs/INCIDENCIA-LOGIN-0.26.2.md`.

## 0.26.1 — Importador universal de listas: identificación sin descartar nada + gráficas conectadas

### Importación de listas (encargo del 24/11/2026)

Encargo: SoundDS identifica las canciones mediante búsqueda y comparación
probando todas las formas de escribir una línea («Título - Artista», «Artista
- Título», barras, guiones largos…), sin imponer una convención: cuando hay
ambigüedad el motor propone varias interpretaciones y búsquedas alternativas
y las compara con las fuentes reales de SoundDS; si hay empatas, la persona
elige; si no hay identificación, la entrada queda pendiente con su texto
original.

- **Motor nuevo `motor/identificar.py`**: `identificar_linea()` y
  `identificar_muchas()` — identifica una línea probando las orientaciones
  posibles, buscando en las fuentes de SoundDS, y devuelve mejor candidato,
  alternativas empatadas o pendiente con motivo y texto original conservado.
- **Parser M3U y texto pegado ahora usan este motor**: no se descarta ninguna
  línea; las URLs de emisora se apartan porque no son canciones.
- **Resultado en la interfaz**: pendientes con su texto original
  (`impLista.pendientesAqui`) y resumen final distinguiendo identificadas
  / confirmadas / pendientes / inválidas (`impLista.resumen.*`, es y ca).
- `MAX_IMPORTAR_ENTRADAS` unificado a 1000 (texto y pruebas iguales).

### Gráficas del Resumen Musical conectadas

Los bloques 5.3 (calendario), 5.5 (comparativa), 5.6 (hábitos) y 5.4
(radar de descubrimientos) se conectan con la respuesta real
`/api/musica/graficas` (todo calculado en el servidor); `graficasCargar()`
se llama al abrir la vista del Resumen Musical y cada bloque declara sus
estados vacíos en lugar de inventar datos.

### Suites y pruebas

- Nuevo `tests/test_identificar.py` (10 pruebas): interpretaciones,
  identificación, alternativas, pendientes, órdenes, metadatos EXTINF.
- Suites existentes: los rojos que decían ser de importación M3U están
  documentados en `docs/COLA-TRABAJO.md` y `docs/IMPORTADOR-UNIVERSAL.md`.

### Corrección del arranque combinado (25/11/2026, sin cambio de versión de la app)

El Startup Command de producción ya apunta a
`/soundds/despliegue/inicio-combinado.sh`, pero el primer arranque falló:
«No such file or directory» al escribir en `logs/soundds.log` y paquete sin
descomprimir. Causa: el script escribía en `$AQUI/../logs`
(`/home/container/soundds/logs`, que no existe) mientras que el lanzador
`inicio.sh` usa `$RAIZ/logs` (`/home/container/logs`). Bash resuelve la
redirección antes de ejecutar el comando, así que `tar` nunca llegó a correr.

- `despliegue/inicio-combinado.sh`: el registro se resuelve con el mismo
  criterio que `inicio.sh` (`$RAIZ/logs`), con respaldo a `$AQUI/../logs` y a
  `/tmp`, y sin redirección si no hay carpeta escribible. La extracción
  informa de su código de salida y excluye explícitamente `datos/`. La versión
  del paquete se lee probando `./version.txt` y `version.txt`.
- Verificado en local con un paquete de prueba que incluye `./datos/`: el
  fichero de datos del destino queda intacto, `version.txt` pasa a 0.26.1,
  el log se crea en `$RAIZ/logs` y se ejecuta `inicio.sh`.
- Guion corregido subido por SFTP y comparado byte a byte:
  `/soundds/despliegue/inicio-combinado.sh`, 3.399 B, SHA-256
  `9edf0008d6e87ad6c7f1118ee9dcb079330f61e6c0bca5f98dead2cff055d79b`.
- **No probado en el contenedor**: no se ha reiniciado ni extraído nada en
  producción (a la espera de autorización). Detalle en
  `docs/INFORME-CORRECCION-INICIO-COMBINADO.md`.

## 0.26.0 — Importador universal de listas + un interruptor de privacidad que cambiaba de sentido

### Importador universal de listas (encargo del 24/11/2026)

Antes solo se podía importar una lista de **Deezer**, un texto pegado o un
M3U. Ahora se pega el enlace de la lista de otra plataforma y SoundDS se
encarga del resto, **sin descargar audio de nadie**: solo se leen los metadatos
(título, artista, duración) y cada canción se identifica después con las
fuentes de SoundDS, como siempre.

**Arquitectura de adaptadores** (`motor/plataformas/`): cada plataforma tiene
su fichero independiente con el mismo contrato (reconocer el enlace, leer la
lista, normalizar). Añadir una plataforma nueva es añadir un fichero y una
línea en el registro: el motor de identificación, la creación de listas y la
interfaz no se tocan. Documentación completa, con las pruebas reales de cada
plataforma, en `docs/IMPORTADOR-UNIVERSAL.md`.

**Plataformas que funcionan hoy, sin cuenta y sin coste:**

| Plataforma | Cómo se lee |
|---|---|
| **Spotify** | La página embed pública de la lista (el reproductor que Spotify da para incrustar). Sin clave, sin cuenta. Da nombre, título, artistas y duración |
| **YouTube / YouTube Music** | `yt-dlp`, que ya viajaba dentro de SoundDS, usado solo en modo lectura (sin descargar vídeo). Da nombre, título, canal y duración |
| **Deezer** | La que ya funcionaba (API pública sin clave), envuelta en el nuevo adaptador |

**Plataformas que hoy no se pueden, y se dice el porqué** (en vez de simular
nada): Apple Music (exige cuenta de desarrollador de Apple, de pago), Amazon
Music (sin API pública de listas), Tidal (credenciales de socio),
SoundCloud (clave de API) y Qobuz (sin API pública). Al elegirlas, la
importación se detiene con el motivo traducido a español y catalán.

**Qué ve la persona:** el desplegable de importar de siempre, ampliado. Pega
el enlace, se le dice cuántas canciones entrarían y el **nombre original** de
la lista; se ofrece crear una lista nueva con ese nombre (opción por omisión)
y, al terminar, un resumen: nombre, plataforma, total, identificadas solas,
las que hubo que confirmar una a una y las que no se encontraron.

**Sin cambiar nada de lo que ya funcionaba:** las tandas, la ventana de
coincidencias ambiguas (que la persona elija), el orden original, las listas
privadas y familiares y la reproducción siguen siendo las mismas.

**Pruebas** (26 nuevas en `tests/test_plataformas.py` + 3 casos nuevos en el
arnés del flujo real `tests/test_importar_flujo.js`, ahora en 56
comprobaciones): el contrato de los adaptadores, Spotify y YouTube con la red
mockeada (una prueba que dependa de Internet no es una prueba), el motivo
traducible de cada plataforma sin salida, el formato sin audio, y el flujo
entero del cliente contra servidor falso, incluido crear la lista con el
nombre original y no crearla cuando no hay nombre que traer.

### Privacidad: una cuenta nueva nace con todo activado

Por decisión del propietario (24/11/2026: «por defecto en privacidad y mis
datos esté todo activado; que sea el usuario que si no quiere que se recogan
datos lo tenga que desactivar»). Antes ocurría al revés: sin registro previo
el consentimiento se daba por sin confirmar y la casilla salía desmarcada, así
que había que dar seis clics para algo que la mayoría deja puesto.

Ahora personalización, resúmenes y comunicaciones nacen activados, queda
registrado con fecha y versión de los textos en cada cuenta nueva, y quien
quiera lo quita a mano en «Privacidad y mis datos» cuando quiera. «servicio»
no es una elección: sin ella la aplicación no funciona.

Pruebas en `tests/test_consentimientos.py` (5), incluida la cuenta que no
tiene registro previo: la regla es del servicio, no de cuándo se creó la
cuenta.

### Hallazgo de higiene del arnés de pruebas (sin arreglar, a propósito)

`test_importar_archivo.py` ejecuta sus pruebas del parser con el motor
**real** o el **simulado** según el orden alfabético de los ficheros: el de red
real (`test_buscador_real.py`, que necesita hablar con YouTube y Deezer de
verdad) deja `motor` cargado en el proceso y los ficheros siguientes lo
heredan. Eso hace que dos pruebas sin relación fallen unas veces sí y otras no.

Se intentó forzar la recarga del doble y **empeoró**: rompía
`tests/test_servidor.py`, que comparte el módulo `servidor` ya cargado con el
motor real. Se revirtió. El arreglo de verdad es que cada fichero de prueba
corra en su propio proceso; queda anotado en `docs/COLA-TRABAJO.md`.

Consecuencia práctica, para no llevarse sustantos: **las pruebas del parser
solas** (`python3 -m pytest tests/test_importar_archivo.py`) usan el doble y
pasan; dentro de la suite entera pueden fallar dos sin relación. El recuento
honesto de rojos en la suite completa está en `docs/SOUNDDS-ESTADO.md`.

## 0.25.9 — INCIDENCIA DE PRODUCCIÓN: el servidor no arrancaba (502)

**Qué pasó.** `motor/auth_microsoft.py` importaba `cryptography` a nivel de
módulo. Ese módulo lo importa `servidor.py` al arrancar, así que en un sistema
sin esa biblioteca el servidor no levantaba: **502 Bad Gateway y los usuarios
fuera de la aplicación**. No era un fallo de Microsoft ni del despliegue: era un
fallo de arranque.

**Arreglo.** `cryptography` solo hace falta para verificar la firma de los
tokens de Microsoft, una función concreta. Ahora se importa de forma opcional y,
si no está, `_validar_id_token` lo dice con su motivo en lugar de dejar que el
proceso se caiga. SoundDS arranca igual y el acceso con Microsoft queda
desactivado hasta que la biblioteca esté.

**Comprobado de verdad**, no de palabra: en un subproceso con `cryptography`
bloqueado de verdad (no solo ausente del entorno), `import servidor` funciona,
`CRYPTO_DISPONIBLE` queda a `False` y el token se rechaza con el motivo claro.

**Prueba de regresión** (`tests/test_arranque_sin_dependencias.py`), que es la
que debería haber existido desde que se añadió OAuth:

1. el servidor importa y arranca con `cryptography` bloqueado;
2. ningún módulo de `motor/` tiene un import externo OBLIGATORIO (los que van
   dentro de un `try` son opcionales y no cuentan; `yt_dlp` viaja en el paquete
   y su import ya estaba protegido).

Con la segunda, si el día de mañana alguien añade un import de una biblioteca
que no está en el servidor, la suite lo dice antes de desplegar.

**También se corrigió el lanzador del despliegue**, que era la causa de que las
subidas anteriores «funcionaran» sin efecto: deducía la carpeta de SoundDS como
`$RAIZ/soundds`, y en este servidor SoundDS vive en `/soundds/`
(`/home/container/soundds` no existe). Ahora se deduce de la posición del propio
script. Verificado en local antes de subirlo.

## 0.25.8 — Barra de cinco destinos, hoja del «+» y dos fallos de legibilidad

**Navegación rediseñada (patrón Spotify).** La barra de abajo tenía nueve
botones y las etiquetas se comían unas a otras en pantallas estrechas. Ahora
son **cinco**: Inicio · Buscar · **Tu música** (centro, con la marca) ·
Biblioteca · **«+»**. El resto de secciones vive en una hoja que abre el «+»
(`#mas`), con su nombre y una línea de qué hace cada una: Experience, Tu
resumen musical, Hitos y calendario, Listas y Favoritos. Se cierra al elegir,
al pulsar el fondo, al ✕ y con Escape; el «+» se convierte en «✕» mientras
está abierta.

**Nombres que abarcan lo que de verdad contienen.**
- «Hitos» → **«Hitos y calendario»**: la vista tiene las dos cosas y el nombre
  antiguo solo enseñaba media.
- Los bloques del Resumen decían «Resumen mensual» y «Resumen anual» aunque el
  periodo se elige aparte: ahora son **«Tu mes»** y **«Tu año»**.
- «Resumen musical» → **«Tu resumen musical»** (la sección sigue llamándose
  SoundDS Resumen Musical, que es su denominación).

**Icono propio para el Resumen Musical.** Se va el emoji de barras de
estadística, que comunicaba «gráfico» en lugar de «música». Entra un SVG
propio —disco con una nota— incrustado en el HTML para que herede el color del
botón igual que los demás iconos (en un `<img>` el `currentColor` no funciona).

**Fallo de seguridad: «Administración» se veía sin ser administrador.** La
clase `.nav-btn` pone `display: flex`, y el estilo del autor gana al `[hidden]`
del navegador: el botón de Administración se veía y se podía abrir desde
cuentas Familiar y Free. El servidor seguía rechazando las rutas (403), así que
no había fuga de datos, pero se enseñaba una puerta cerrada. Arreglado con
`[hidden] { display: none !important; }`, que vale para todas las clases.
Aplicado también al bloque de Administración de la **Ayuda** (no se puede
describir una puerta que no se abre) y a los tres puntos por los que se
mostraba.

**Texto negro en media aplicación.** Dos causas de raíz, no síntomas: ni
`body` ni los `<button>` declaraban color, así que todo lo que no lo ponía
heredaba el NEGRO del navegador sobre el fondo oscuro. La lista «Viaje» del
Inicio se veía así. Con `body { color: var(--texto) }` y
`button { color: inherit }` queda resuelto de golpe. Además, `.hito-detalle`
usaba la tinta oscura del botón violeta (`--acento-texto`) sobre tarjeta
oscura: invisible.

**Cambiar de idioma ahora traduce lo que hay en pantalla.** `aplicarTextos()`
solo traduce el HTML estático; lo que pinta el JavaScript se quedaba en el
idioma anterior hasta salir de la vista y volver a entrar. Ahora
`cambiarIdioma()` avisa y la aplicación repinta la vista abierta (hitos,
resumen, tu música, biblioteca, listas —la lista abierta sigue abierta—,
favoritos, búsqueda y el reproductor). También se han traducido cinco
`aria-label="Favorito"` que estaban en español fijo.

**Prueba nueva: `tests/test_claves.js`.** Comprueba que las 458 claves
`data-i18n` de `index.html` y las 18 que se construyen en tiempo de ejecución
(`experience.act.X`, `hitos.X`, `radar.eje.X`) existen en español Y en catalán,
que ninguna está vacía y que los huecos (`{n}`, `{lista}`…) coinciden. Verificada
saboteándola a propósito: al borrar `experience.act.ninguna` falla, que es
exactamente el fallo que encontró el dueño. También se han normalizado 32
apóstrofos escapados al tipográfico, que es la convención del fichero.

**Suite**: 357 pruebas en verde. Las 12 que fallan son todas de la importación
de listas, **aparcada por decisión del dueño** (ver `docs/COLA-TRABAJO.md`).

**Copia recuperable** de este estado
(`soundds-nav-radar-0.25.8-20261123.tar.gz`) y paquete de despliegue
reconstruido, subido a OuiHeberg y comprobado tamaño a tamaño.

## 0.25.1 — Gráficas del usuario y corrección de fallos reales

Bloque de gráficas dinámicas (radar musical) y arreglo de nueve fallos
encontrados revisando el proyecto entero. Todo local, sin desplegar.

**Nuevo: radar musical** (`motor/radar.py`, vista Resumen Musical)

- Seis ejes calculados en el servidor a partir de los eventos reales de la
  cuenta: variedad, fidelidad, repetición, descubrimiento, décadas y géneros.
  El navegador solo pinta el SVG: ni un número se calcula allí.
- Cada eje lleva su explicación en la interfaz (`radar.eje.<clave>.explica`),
  en español y catalán, y se advierte de que SoundDS **no analiza el audio**:
  no se mide energía ni ritmo, se mide cómo escucha la cuenta. No se presenta
  ninguna inferencia como medición objetiva.
- Un eje que no se puede calcular con los datos que hay se declara **no
  disponible con su motivo**, no se rellena con un 0: un cero afirmaría algo
  («nunca repites») que los datos no sostienen. Si faltan tres o más, el radar
  no se dibuja y se enseña un estado vacío que dice qué información falta.
- Pruebas: `tests/test_radar.py` (motor, 8 comprobaciones) y
  `tests/test_radar.js` (textos es/ca, 9 comprobaciones), enganchadas a la
  suite de Python.

**Fichas de usuario: la ficha de Admin no se veía**

- `index.html` tenía `id="ficha-contenido"` DUPLICADO (vista `artista` y panel
  de Admin). `getElementById` devuelve el primero, así que la ficha completa se
  escribía en el `div` oculto de la vista de artista y el panel de
  Administración se quedaba en blanco. Renombrado a `artista-contenido`
  (contenedor propio de la ficha de artista) y `abrirArtista` apunta allí.

**Hitos y calendario (Bloque 3): el tiempo efectivo estaba mal contado**

- «Seguir escuchando» reanuda a mitad de canción y manda `inicio` con esa
  posición; el cierre manda la posición TOTAL. Sumar todos los eventos contaba
  dos veces el tramo ya escuchado. Ahora `_escuchas()` apareja cada `inicio`
  con su cierre y se queda con la diferencia.
- `veces` contaba eventos, no escuchas: cada reproducción manda `inicio` +
  cierre, así que duplicaba. Y un hito se afirmaba con UNA sola escucha
  (`cancion_repetida` y `artista_fiel` con `veces: 1`). Ahora exigen dos.
- Empate en `artista_fiel`: gana quien tiene más canciones distintas oídas.
- 18 pruebas en `tests/test_hitos.py`, en verde, con datos que imitan de
  verdad lo que manda el reproductor.

**Seguridad: las cuentas de Google/Microsoft se abrían con clave vacía**

- `crear_usuario_sin_clave` guardaba el hash de la cadena vacía, así que
  `verificar_clave("", …)` daba igual y esas cuentas se podían abrir
  escribiendo una contraseña en blanco. Ahora no se les calcula hash.
  Prueba de regresión en `tests/test_auth_externo.py`.

**SMTP: tres fallos reales**

- La contraseña de aplicación de Google se pega con espacios («abcd efgh…»).
  El bloque vivo había perdido la lógica que los quita: Gmail responde «530
  Authentication Required». Recuperada.
- Un `datos/smtp.json` escrito por la versión antigua guarda `password` y nada
  más; las funciones nuevas leían `clave` y decían que faltaba la contraseña.
  Ahora `smtp_clave()` acepta los dos nombres.
- El bloque antiguo de `/api/admin/smtp` (línea ~6058) queda **identificado y
  documentado**: es inalcanzable porque el router de arriba ya responde, y es
  la versión anterior con el contrato plano. No se borra, por si acaso, pero
  ya no puede colarse.

**Administración: el diagnóstico decía «OK» siempre**

- Comprobaba tres rutas que no existen (`/api/resumen-mensual`, etc.) y `api()`
  solo lanza excepción en el 401, así que un 404 contaba como acierto. Ahora
  usa las rutas reales, exige `ok` en la respuesta y dice CUÁL falla.
- Quitado `/api/memoria-reiniciar` del diagnóstico: reinicia de verdad la
  memoria del usuario. Un diagnóstico no borra datos para probar.

**La ventana «Configuración» se quedaba en blanco**

- Los paneles de Administración y de la ventana de Configuración comparten la
  clase `.admin-pan`. Los dos manejadores hacían `querySelectorAll` sobre todo
  el documento y se borraban el panel activo el uno al otro. Acotado cada uno a
  su contenedor.

**Traducciones y textos**

- `js/i18n.js` tenía SEIS claves en catalán con la comilla mal escapada
  («d'aplicació»): partían la cadena y el módulo entero no se evaluaba, es
  decir, la interfaz se quedaba sin textos. Ahora usa el apóstrofo tipográfico,
  como las otras 87 claves del catalán.
- Las tarjetas del Resumen Musical se etiquetaban con
  `t('resumen.titulo').split(' ')[0]` → «SoundDS». Y tres etiquetas estaban en
  español fijo. Todo traducido (es/ca).
- `data-i18n-placeholder` no lo procesaba nadie: el procesado es
  `data-i18n-ph`. Corregido en el HTML.
- `.exp-nombre` no tenía ninguna regla CSS y `.adn-vacío` se escribía con
  acento en el CSS y sin acento en el JS.

**Décadas: el año no se guardaba**

- El endpoint de subida leía `anio` de la URL pero no lo guardaba, así que el
  eje de décadas no se podía calcular nunca. Corregido.

**Conocido y aparcado, a la espera de tu decisión**: la importación de listas
deja 8 pruebas en rojo (ver `docs/COLA-TRABAJO.md`).

## 0.25.0 — Bloque 12: estabilización y aceptación

- **Encontrado y corregido un fallo real**: `js/i18n.js` usaba una variable que
  no existía (`AP`) en una traducción. `node --check` no lo detecta (es de
  sintaxis, no de evaluación) y el navegador se habría quedado SIN interfaz
  entera. Ahora `tests/test_i18n_modulo.js` importa el módulo de verdad y
  comprueba que se evalúa, que es y ca tienen las mismas 703 claves, que
  ninguna está vacía y que los huecos (`{n}`, `{artista}`…) coinciden.
- **Rendimiento medido** con una biblioteca de 2.000 canciones y 8.000
  escuchas: biblioteca 198 ms, listas 7 ms, radio 14 ms, lista inteligente
  120 ms, historial 18 ms. Sin consultas que crezcan con el número de usuarios
  ajenos (las listas inteligentes y la radio solo miran la cuenta que pregunta).
- **Paquete de despliegue reconstruido** (23 MB, 1.181 ficheros, sin `datos/`
  ni `.git`) y **probado arrancando** desde una carpeta vacía: contesta
  `version: 0.24.14` en `/api/estado`.
- **Copia recuperable** de este estado en
  `~/albertai-manteniment/backups-soundds/soundds-bloque11-0.24.14-20261122.tar.gz`
  (3,8 MB; la anterior incluía 105 MB de copias viejas y se regeneró).
- CarPlay/Safari/iOS **intactos**: los cambios de esta serie son añadidos
  (handlers que iOS ignora) y ninguno toca rutas compartidas de iOS.
- **Sin desplegar**: producción sigue en 0.23.0 y no se ha tocado. El
  procedimiento de actualización y reversión está en
  `docs/DESPLIEGUE-PENDIENTE-AUTORIZACION.md`, a la espera de tu visto bueno.

**Sigue pendiente y no se puede verificar aquí**: las comprobaciones físicas
(teléfono Android, coche, capturas de pantalla, correo real) y la incidencia #3
de la carátula, que espera tu captura.

## 0.24.14 — Bloque 11 (1ª parte): listas inteligentes y radio

- **Listas inteligentes** (`POST /api/lista-inteligente`): cinco criterios
  calculados con lo que esa cuenta ha escuchado de verdad —lo que más suena,
  descubrimientos de los últimos 30 días, favoritas, canciones que aún no se
  han escuchado y todo el artista de siempre—. La lista nace **privada** y
  después es una lista normal (se renombra, se comparte, se edita). Nunca
  mezcla cuentas y no inventa canciones: solo fichas de la biblioteca.
- **Radio de una canción** (`GET /api/radio`): la semilla, lo del mismo
  artista y disco, y el resto de la biblioteca al azar, sin repetir. Cada
  escucha se marca con origen `radio`. No pide nada a internet.
- Interfaz: desplegable «Crear una lista inteligente» en Listas y botón
  «Radio de este artista» en la vista de escucha, en castellano y catalán.
- 15 pruebas nuevas (9 de listas inteligentes con aislamiento entre cuentas,
  6 de radio con límites, sin repetidos y sin sesión).

**Pendiente del Bloque 11**: integraciones externas gratuitas (Last.fm,
MusicBrainz) necesitan red y, en algún caso, clave: no se activa nada que no
se pueda probar. Quedan en la cola el resto de fichas de artista/álbum,
velocidad/tono y la cola compartida entre dispositivos.

## 0.24.13 — Android: controles completos y dossier Android Auto

- **`stop` y `seekto` en los controles del sistema** (pantalla de bloqueo de
  Android y Android Auto): antes solo había play/pause y anterior/siguiente.
  iOS ignora lo que no usa: **CarPlay no cambia**.
- **`tests/test_media_session.js`** (13 comprobaciones) ejecuta el
  `publicarMediaSession` de verdad y verifica cada handler, la posición y
  los metadatos publicados.
- **`docs/ANDROID-AUTO.md`**: por qué Android corta al bloquear la pantalla
  (congelación de la pestaña y suspensión de red, optimizaciones de batería
  del fabricante), por qué Android Auto exige app nativa
  (`MediaBrowserService`), la arquitectura mínima propuesta y la sesión de
  validación física.
- **Pendiente por falta de SDK**: el componente nativo no se puede compilar
  en este Mac (no hay `gradle`/`sdkmanager`/`adb`). Queda diseñado y con el
  contrato de API listo; no se declara compatible con Android Auto.

## 0.24.12 — Bloque 10 (primera parte): accesibilidad y reproductor

- **Contraste auditado y medido**: todos los pares de color del tema (texto,
  texto suave, acento, peligro, exito sobre fondo/tarjeta) pasan WCAG AA
  (el más justo, `acento-texto` sobre `acento`, 5.38). Script de auditoría
  documentado en el changelog de desarrollo.
- **Caratula del reproductor con forma fija**: `aspect-ratio: 1/1` y
  `flex: none`, para que el hueco no se deforme ni cambie de tamaño mientras
  carga la imagen (la vista de escucha conserva su `object-fit: contain`,
  que es una decision tomada y documentada).
- **Barra de progreso mas comoda**: 22 px de area tactil (antes 16).
- **Movimiento reducido** (`prefers-reduced-motion`): quien lo pide en su
  sistema no recibe animaciones ni transiciones.
- Prueba de correo blindada contra la entrega asincrónica del SMTP de
  mentira (mismas comprobaciones, espera tolerable).

**Pendiente del Bloque 10**: la revision visual completa (tipografia,
 tarjetas, botones, biblioteca, listas, Experience, Resumen Musical,
 administracion) necesita verse en pantalla; no se puede verificar sin
 capturas ni dispositivo. Queda anotada para la siguiente version.

## 0.24.11 — Bloque 9: correo simulado, historial, privacidad y mis datos

- **Envío simulado**: la ventana de correo tiene «Simular el envío»: recorre
  el flujo entero (destinatarios, idioma, plantilla, enlace de baja) sin tocar
  el SMTP. Permite probarlo sin proveedor decidido.
- **Historial de envíos** (`/api/admin/envios`): qué se mandó, a cuánta
  gente, cuántos fallaron y en qué modo (real o simulado). Se ve en la
  propia ventana de correo.
- **Consentimientos por finalidad** (servicio, personalización, resúmenes,
  comunicaciones): el usuario los acepta o revoca desde Configuración, con la
  versión del texto y la fecha. «Servicio» no se puede revocar (sin ello la
  app no funciona). Los textos legales definitivos necesitan revisión
  profesional: está anotado.
- **Mis datos**: consulta (`/api/mis-datos`) y descarga (`/api/mis-datos.json`)
  de todo lo que SoundDS guarda de la cuenta — nunca la sal ni el hash.
- **Enlace de aceptación de listas** en los correos de lista compartida:
  token firmado por el servidor, con caducidad de 7 días, **de un solo uso** e
  idempotente (aceptar dos veces no rompe nada). Página nueva
  `lista-aceptar.html` en español y catalán.

## 0.24.10 — Prueba gratuita de 30 días, auditoría y letras que aciertan más

### Prueba Free de 30 dias (Bloque 8)
- **Rol Free** ademas de admin y familiar. Al crear la cuenta se registran
  inicio, vencimiento (30 dias), dias restantes e historial de ampliaciones.
- **Al vencer se bloquea el acceso** (login y sesion), pero **no se borra
  nada**: cuenta, listas, biblioteca e historial siguen intactos.
- **Ampliacion desde administracion**: pide confirmacion, suma dias (desde
  hoy si estaba vencida), registra dia, administrador responsable y fecha,
  con cerrojo para que dos ampliaciones seguidas no se pisen.
- **Auditoria** (`/api/admin/auditoria`): quien hizo que y cuando, en un
  fichero de solo-anadir. Nueva pestana «Pruebas y auditoria» en el panel.

### I-4: karaoke, letras de la cancion correcta
- La busqueda en lrclib **ya no se queda con el primer resultado que traiga
  letra**: puntua titulo, artista y duracion de cada candidato y solo acepta
  uno que parezca de verdad esta cancion. Se acabó devolver la letra de la
  version en directo o de una cancion con titulo parecido.
- **Variantes de busqueda** (quitar `feat.`, `(Remasterizado)`, acentos,
  `&`) y cortocircuito solo con coincidencia total y duracion confirmada.
- 12 pruebas con lrclib mockeado: sin red, sin sincronizada, duracion que
  desempata, resultado que no es el nuestro, letra plana...

### I-3: «Anadir a lista» con crear lista nueva
- **No se pudo reproducir el fallo** en 0.24.8: el flujo funciona (verificado
  ejecutando los handlers de verdad). Lo que se ha hecho es **fijarlo** y
  **hacerlo visible**: rotulo «O crea una lista nueva...» sobre el bloque de
  crear, que antes iba al final sin decir que era.
- `tests/test_anadir_a_lista_flujo.js` (14 comprobaciones reales) + prueba
  HTTP del viaje completo con aislamiento entre usuarios.

## 0.24.8 — I-2 resuelta: importar canciones a mano ya funciona (y en orden)

Dos defectos encontrados al reproducir el flujo real del usuario (pegar
titulos uno por linea en Listas → Importar → «Si, anadirlas»):

- **La tanda se daba por terminada antes de resolver las canciones con varias
  coincidencias.** Al elegir la cancion correcta, el bucle ya habia avanzado:
  la eleccion nunca se enviaba y el resultado era «Anadida · 0», con las
  canciones sin incorporar. Ahora la tanda solo avanza cuando queda resuelta.
- **`pintarListaDetalle` llevaba meses sin existir** (se perdio al renombrar
  la funcion a `abrirLista`; ya estaba roto en 0.24.4). El camino de exito
  lanzaba `ReferenceError` DESPUES de guardar: las canciones quedaban en la
  base de datos pero la interfaz no se enteraba nunca. Sustituida por
  `abrirLista`.
- **Orden de la lista**: con una tanda que mezclaba canciones seguras y
  ambiguas, las resueltas por eleccion caian despues de las automaticas. El
  servidor resuelve ahora la tanda ENTERA y solo la inserta cuando no queda
  ninguna ambigua, en el orden del fichero.
- **Sin duplicados** y con el numero real de canciones en el aviso final.
- Prueba de regresion real: `tests/test_importar_flujo.js` (24
  comprobaciones) ejecta los handlers de verdad contra un servidor falso con
  la misma semantica; enganchada a `PruebasSintaxisFrontal`.

## 0.24.7 — Importar listas desde un archivo del dispositivo

**Qué se puede hacer ahora**: en Listas, al importar, hay un selector de
archivos del propio aparato (ordenador, iPhone, iPad, Android). Se lee en el
navegador y su contenido entra por el mismo camino que el texto pegado, así
que nada cambia en el flujo que ya funcionaba.

- **Formatos**: `.m3u`, `.m3u8` y texto (`.txt` y otros, una canción por
  línea). El M3U se lee con `#EXTINF` y también SIN EXTINF (la lista de rutas
  que exportan muchas apps móviles): se saca el nombre del fichero, sin ruta,
  sin extensión y sin el número de pista.
- **El BOM ya no rompe la primera línea** (los `.m3u8` van en UTF-8 y pueden
  traerlo: si no se quita, `\ufeff#EXTM3U` se colaba como una canción).
- **Formato no admitido se rechaza con claro** («Ese formato de lista no está
  admitido»), en vez de leerlo a la fuerza como texto.
- **Coincidencias ambiguas, al descubierto**: si una canción tiene varias
  opciones buenas (dos candidatos por debajo de 0,10 de confianza), la
  importación SE PARA y pregunta cuál es la correcta, con el artista, el
  álbum y la duración de cada alternativa, o la opción «ninguna de estas».
  Antes se guardaba la primera en silencio. Nuevo endpoint
  `/api/importar-alternativas` y `descartadas` en la tanda.
- **Límites honestos**: 1 MB de texto y 1000 entradas por importación, con
  mensaje traducido. Suficiente para una lista de verdad y nada más.
- **Traducción al catalán COMPLETA de la ventana de importar**: faltaba
  entera (las claves `impLista.*` no existían en catalán y caían al
  castellano).
- La previa sigue sin guardar nada, las tandas siguen mostrando el avance y
  las listas de otros usuarios siguen prohibidas.

### Pruebas
- Clase nueva `PruebasImportarArchivo` (21 pruebas): parser real (EXTINF,
  rutas sin EXTINF, mixto, BOM y tildes, vacío, basura, rutas de Windows,
  texto numerado, orden) y flujo completo (previa, ambiguas, elección,
  alternativa inventada, descartadas, sin duplicados, aislamiento, lista
  compartida sin edición, límites, formato, i18n es/ca).

## 0.24.6 — OAuth administrable: credenciales de Google y Microsoft desde el panel

**Qué se podía hacer y qué no**: la autenticación con Google y Microsoft
(0.24.3) se configuraba SOLO por variables de entorno. Ahora el
administrador las gestiona desde el panel, sin tocar `.env` ni reiniciar el
servidor.

- **Pestaña nueva «Google y Microsoft»** en Administración, con un bloque por
  proveedor: Client ID, Client Secret, y Tenant (opcional) para Microsoft.
- **Estados distinguidos y honestos**: `Sin configurar` → `Guardada (sin
  verificar)` → `Verificada`. «Verificada» la pone el servidor cuando un
  acceso REAL completa el flujo; al sustituir credenciales se reinicia, no se
  hereda.
- **El secreto nunca sale del servidor**: no se devuelve al navegador ni al
  recargar el panel; aquí solo se ve una pista de los últimos caracteres del
  Client ID. Se guarda en `datos/oauth.json` (mismo patrón que `smtp.json`).
- **Efecto inmediato**: al guardar o borrar, los adaptadores se reconstruyen
  sin reiniciar; el acceso externo arranca o se apaga en el momento.
- **Solo administración**: 403 sin rol de admin, 401 sin sesión.
- endpoint `GET/POST /api/admin/oauth` (POST con `accion`: `guardar` o
  `borrar`), con auditoría de la acción.
- Traducción es/ca completa y distintivos de estado en CSS.

**Ojo**: guardar credenciales NO activa ningún acceso real con Google ni
Microsoft. Para eso hace falta autorización expresa del dueño.

## 0.24.5 — Administración con gráficas y fichas (frontal completo)

**Frontal de los paneles de JCode, de verdad funcional.** El backend de
`/api/admin/graficas` y `/api/admin/ficha-usuario` estaba escrito pero sin
cablear: los botones no hacían nada y las claves de traducción no existían.

- **Panel «Gráficas»** (`js/app.js`, `cargarAdminGraficas`): seis gráficos
  SVG dibujados a mano (reproducciones por día, horas escuchadas, usuarios
  activos, uso por función de origen, actividad en Experience, y completas /
  saltos / parciales) con tooltips, ejes y mensaje de «sin datos» traducido.
  Todas las series vienen del servidor; en el navegador no se calcula ni un
  número.
- **Panel «Ficha de usuario»** (`cargarAdminFichas`, `verFichaUsuario`,
  `pintarFichaUsuario`): selector con las cuentas reales y la ficha completa
  en 9 bloques (cuenta sin sal ni hash, resumen, top canciones, artistas,
  actividad, memoria, recomendaciones, listas e historial reciente), con
  estados de carga, error y vacío.
- **Traducción es/ca completa**: 68 claves nuevas en los dos idiomas, todas
  las funciones nuevas nacen traducidas; los orígenes y tipos de evento se
  traducen con `t()` en lugar de mostrarse como identificadores internos.
- **CSS** de lienzos y fichas (`css/acceso.css`).

### Correcciones de fondo (encontradas al verificar, no al programar)

- **`esc()` estaba roto en git**: mapeaba `&` a `&` y `<` a `<`, así que no
  se escapaba NADA salvo el apóstrofo, y cualquier texto de usuario entraba
  crudo en el HTML y el SVG. Corregido en su origen y cubierto por prueba
  de regresión (`test_esc_escapa_de_verdad`, ejecuta el `esc()` real).
- **El servidor no arrancaba con `SOUNDDS_MOTOR_SIMULADO`** (como hace la
  suite de pruebas y como arrancan las instancias de validación): `motor`
  caía en el paquete simulado, que no tiene los módulos de OAuth
  (`auth_externo`, `auth_google`, `auth_microsoft`) y el import moría.
  `tests/simulado/motor/__init__.py` ahora es una superposición: cubre
  `fuentes` y `recomendador` con el doble y el resto lo sirve el motor real.
- **`js/i18n.js` no parseaba**: una clave catalana nueva llevaba un apóstrofo
  recto dentro de una cadena con comillas simples, y el módulo entero fallaba
  (el frontal no cargaba). Corregido con apóstrofo tipográfico.

### Pruebas
- Clase nueva `PruebasAdminGraficasFichas` (7 pruebas): solo admin, series
  reales, acote del periodo, ficha completa sin sal ni hash, usuario
  desconocido, sin sesión.

## 0.24.3 — Autenticación con Google y Microsoft (OAuth / OIDC)

### Autenticación externa
- Nuevo núcleo compartido `motor/auth_externo.py`: gestión de estado y nonce (anti-CSRF y anti-repetición), tabla `auth_identidades_externas`, vinculación/desvinculación de identidades externas, creación de cuentas SoundDS sin clave (solo proveedor externo), creación de sesión `soundds_sesion` y auditoría.
- Nuevo adaptador `motor/auth_google.py`: flujo `authorization_code` de Google, validación de `id_token` vía endpoint `tokeninfo` de Google, alcance mínimo `openid email profile`.
- Nuevo adaptador `motor/auth_microsoft.py`: flujo `authorization_code` de Microsoft Entra ID, validación criptográfica JWT RS256/EC256 con JWKS de Microsoft usando `cryptography`, tenant configurable (`MICROSOFT_TENANT_ID` o `common`).
- Nuevos endpoints en `servidor.py`:
  - Públicos: `/api/auth/google/iniciar`, `/api/auth/google/callback`, `/api/auth/microsoft/iniciar`, `/api/auth/microsoft/callback` (crean sesión `soundds_sesion`).
  - Con sesión: `/api/auth/metodos`, `/api/auth/vincular`, `/api/auth/desvincular`.
- Modelo de una sola cuenta por persona: las identidades externas se vinculan explícitamente; no se vincula automáticamente por correo coincidente (evita suplantaciones).
- Si faltan credenciales OAuth, el servidor arranca igual con usuario/contraseña (los adaptadores sin configurar no están disponibles).
- Migración aditiva e idempotente en SQLite (`auth_estados`, `auth_nonces`, `auth_identidades_externas`); no se pierden usuarios, sesiones ni datos existentes.

### Frontend
- `index.html`: botones «Continuar con Google» y «Continuar con Microsoft», separador «o», ocultables si no hay credenciales.
- `css/acceso.css`: estilos responsivos para botones de proveedores y separador.
- `js/i18n.js`: claves `acceso.o`, `acceso.google`, `acceso.microsoft`, `auth.entrado_ok`, `auth.error_proveedor`, `auth.google`, `auth.microsoft` en español y catalán.
- `js/app.js`: `configurarProveedoresExternos()` y `manejarResultadoAuthExterno()` con cableado en arranque.

### Seguridad y variables de entorno
- Variables: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `MICROSOFT_TENANT_ID` (opcional, por defecto `common`), `SOUNDDS_URL_BASE` (opcional).
- Cookies `soundds_sesion`: `HttpOnly`, `SameSite=Lax`, `Max-Age=30 días` (en producción añadir `Secure` con HTTPS).
- No se registran tokens ni secretos en la auditoría. Las credenciales solo viven en variables de entorno.
- Documentación completa en `docs/AUTHENTICACION_EXTERNA.md` (arquitectura, callbacks exactos, variables de entorno, pasos en Google Cloud Console y Microsoft Entra ID).

### Backend y base de datos
- `servidor.py`: imports de auth externa, variables globales (`NUCLEO_AUTH_EXTERNO`, `ADAPTADOR_GOOGLE`, `ADAPTADOR_MICROSOFT`), función `inicializar_auth_externo(base_url)`, llamada a inicialización en `main()`.
- `crear_usuario` permite clave vacía para usuarios solo de autenticación externa (no pueden entrar por el formulario tradicional).

### Pruebas
- `tests/test_auth_externo.py` (nuevo): 33 pruebas funcionales de Google y Microsoft con mocks (URLs de autorización, callbacks válidos, estado inválido, token caducado, audience incorrecta, error del proveedor, JWKS sin red, vinculación, desvinculación, métodos vinculados, login tradicional, registro, recuperación).
- `py_compile` y `node --check` pasan en todos los archivos.

## 0.24.2 — Experience integrado: ajustes de música, IA central y motor convencional

### Experience: ajustes y libertad musical
- Panel de ajustes rápido en Experience: «Más energía», «Más tranquila», «Cambiar un poco», «Menos repetida», «Más de mi estilo». Cada ajuste modula la puntuación del recomendador sin reiniciar la sesión.
- Petición de texto libre («más energía», «más tranquila», «cambia un poco»…): se interpreta con la IA central si está disponible; si no, responde el motor convencional.
- Los ajustes se aplican a la cola actual insertando canciones recomendadas justo después de la que suena, sin interrumpir la reproducción.
- Nunca se obliga a un género por actividad: la actividad orienta, el gusto del usuario manda.

### Integración con IA central (FreeLLMAPI / orquestador)
- Nueva capa `motor/ia_central.py`: cliente opcional que interpreta peticiones y devuelve una intención estructurada (actividad, energía, novedad, repetición, estilo, exclusiones, confianza).
- La IA nunca inventa canciones ni devuelve títulos inexistentes: solo devuelve intenciones que SoundDS valida antes de usar.
- Si la IA no está configurada, no responde, devuelve datos inválidos o agota cuota, se activa automáticamente el motor convencional. Experience nunca se detiene por culpa de la IA.
- Endpoint `POST /api/musica/recomendar` acepta `peticion` y devuelve `ia_usada` e `intencion`.

### Motor de recomendación
- `motor/recomendador.py` extiende `puntuacion_cancion` y `recomendar` con ajustes de Experience (energía, novedad, repetición, estilo, exclusiones).
- Pesos reajustados: afinidad del usuario (0.35), actividad (0.20), novedad (0.15), fiabilidad de fuente (0.10), referencia resoluble (0.05).
- Penalización de repeticiones recientes y diversidad de artistas mantendas.

### Frontend y diseño
- `index.html`: panel `experience-ajustes` con botones de ajuste rápido, entrada de texto libre y estado de la IA central.
- `css/experience.css`: estilos `.experience-ajustes`, `.ajuste-btn`, `.ajustes-rejilla`, `.ajuste-peticion`, responsive.
- `js/i18n.js`: claves `experience.ajuste.*` y `experience.ia*` en español y catalán.
- `js/app.js`: `pintarAjustes`, `aplicarAjuste`, `enviarPeticionIA`, `mapearAjusteIntencion`, controles conectados.

### Backend y base de datos
- `servidor.py`: endpoint `/api/musica/recomendar` integra IA central y ajustes rápidos con fallback automático al motor convencional.
- `motor/ia_central.py`: nuevo archivo (opcional, controlado por `SOUNDDS_IA_ENDPOINT`).

### Traducciones
- Español y catalán cubiertos para todos los elementos nuevos de Experience.

### Pruebas
- Sintaxis JS válida (`node --check` en i18n.js y app.js).
- Sintaxis Python válida (`py_compile` en servidor.py, recomendador.py, ia_central.py).
- `tests/test_resumen_musical.py`: 9 OK.
- `tests/test_servidor.py`: suite ejecutada.
- `tests/test_experience_ia.py` (nuevo): 15 pruebas funcionales de Experience + IA
  (capa IA central, recomendador con intenciones, integración servidor con
  fallback al motor convencional). Todas OK.

## 0.24.1 — Área de Administración amplia (separada del Resumen Musical personal)

### Vista de administración amplia (`data-vista="admin"`)
- Nueva sección de pantalla completa accesible desde la barra de navegación (`⚙️ Administración`), solo visible para usuarios con rol `admin`.
- Pestañas: Estado general, Recopilación de datos, Memoria musical, Resúmenes y privacidad, Diagnóstico.
- Estado general: versión, usuarios registrados, administradores, activos, bloqueados, motor de memoria.
- Recopilación de datos: eventos detallados, legado, canciones registradas, usuarios con escucha, eventos última semana, persistencia, eventos por tipo.
- Memoria musical: estado del motor MemoriaMusical y tabla agregada por usuario (sin historiales privados).
- Resúmenes y privacidad: usuarios con/sin datos, motor disponible, aviso de privacidad (agregado y seudonimizado).
- Diagnóstico: prueba de conexión con todas las APIs (memoria, resumen mensual/anual, estadísticas globales, reinicio de memoria).

### Backend y base de datos
- 4 nuevas rutas de administración (solo rol admin, vía `_solo_admin`):
  - `GET /api/admin/estado`: estado general del sistema.
  - `GET /api/admin/datos`: recopilación de datos y eventos.
  - `GET /api/admin/memoria-estado`: estado del motor de memoria por usuario.
  - `GET /api/admin/resumen-estado`: resúmenes y privacidad.
- Incluido `motor/memoria.py` en control de versiones.

### Frontend y diseño
- `index.html`: sección `data-vista="admin"` con pestañas dinámicas y paneles ocultables.
- `css/soundds.css`: estilos `.admin-*` (grid, tarjetas, tabla con scroll, pestañas, aviso de privacidad) y media queries para móvil (≤640px).
- `js/i18n.js`: claves `admin.*` y `nav.admin` en español y catalán.
- `js/app.js`: `irA('admin')`, `cargarAdminEstado/Datos/Memoria/Resumen`, `probarAPIsAdmin`, pestañas dinámicas, botón de nav oculto para no-admin.

### Privacidad
- Las estadísticas de administración son agregadas y seudonimizadas: no se exponen búsquedas privadas, canciones concretas de otros usuarios ni perfiles musicales individuales.
- El botón de administración solo se muestra a usuarios con rol `admin`; las APIs rechazan a no-admin con 403.

### Pruebas
- Login admin OK (200 en `/api/admin/estado`, `/api/admin/datos`, `/api/admin/memoria-estado`, `/api/admin/resumen-estado`).
- Usuario familiar recibe 403 en todas las rutas de administración (separación de acceso verificada).
- Usuario de prueba temporal creado y borrado sin dejar datos.
- `tests/test_resumen_musical.py`: 9 tests OK.
- `tests/test_servidor.py`: suite ejecutada (fallos preexistentes en traducciones `ayuda.importarArchivo`, no relacionados con este cambio).

## 0.24.0 — SoundDS Resumen Musical: memoria individual, resúmenes mensual/anual, ADN musical y estadísticas globales

### Resumen musical individual (Experience fase 3)
- Nueva sección `data-vista="resumen-musical"` dentro de Experience: acceso desde la barra de navegación (`📊 Resumen musical`) y desde la barra de Experience.
- Selector de periodo **mes / año** con tarjetas de métricas (minutos, canciones distintas, escuchas completas, descubrimientos).
- Top 10 canciones del mes / Top 20 del año con carátula, artista, álbum, veces y segundos.
- Top artistas con afinidad normalizada (0 a 100 %).
- «Cómo escuchaste»: escuchas completas, repeticiones y saltos tempranos.
- «Tus actividades»: escucha por ambiente de Experience con minutos.
- Evolución mensual del año en curso.
- «Tu ADN musical»: géneros, décadas y álbumes más fuertes.
- Botón **Reiniciar mi memoria musical**: borra `escucha_detalle`, `escucha_eventos`, `musica_preferencia_expresa` y `musica_busquedas` de la cuenta propia (requiere confirmación explícita). Solo afecta a quien lo pide.

### Backend y base de datos
- Nueva ruta `POST /api/musica/evento`: guarda evento detallado de escucha (duración, porcentaje, dispositivo, sesión, origen, actividad) respetando `captura_musica`.
- Nueva ruta `GET /api/musica/memoria`: perfil extendido calculado por `motor.memoria.MemoriaMusical` (mezcla eventos detallados y legacy de fase 2).
- Nueva ruta `POST /api/musica/preferencia`: corrección explícita de afinidades del usuario (artista/género/álbum).
- Nuevas rutas `POST /api/musica/resumen-mensual` y `POST /api/musica/resumen-anual`.
- Nueva ruta `POST /api/musica/memoria-reiniciar`: borrado total de la memoria de la cuenta propia.
- `GET /api/estadisticas-globales`: actividad general, rankings de canciones/artistas/géneros, búsquedas, actividades, abandonos/completas. Solo administrador, agregado y seudonimizado.
- Migraciones aditivas e idempotentes (`IF NOT EXISTS`): tablas `escucha_detalle`, `musica_resumen_mensual`, `musica_preferencia_expresa`, `estadisticas_diarias`.
- No se duplican archivos de audio: solo eventos, identificadores y metadatos.

### Frontend y diseño
- `js/app.js`: lógica de `pintarResumenMusical` y helpers (`pintarResumenCards`, `pintarTopCanciones`, `pintarTopArtistas`, `pintarComportamiento`, `pintarActividades`, `pintarEvolucion`, `pintarADN`, `resumenConectarBotones`).
- `css/soundds.css`: estilos propios de `.resumen-*` y `.adn-*`.
- `js/i18n.js`: claves `resumen.*`, `nav.resumen`, `nav.volver` en español y catalán.

### Privacidad
- `captura_musica` independiente de `experience_registro`: se activan por separado.
- Estadísticas globales agregadas y seudonimizadas, acceso limitado a roles de administrador.
- Reinicio de memoria borra todos los eventos y preferencias de la cuenta propia.

### Pruebas
- `tests/test_resumen_musical.py`: `PruebasResumenMusical` — memoria/perfil, preferencia expresa, resumen mensual, resumen anual, aislamiento sin sesión, reinicio de memoria, evento detallado, estadísticas globales solo admin.

## 0.23.2 — Captura musical general, perfil y recomendación propia (Experience fase 2)

### Captura musical general (consentimiento explícito)
- Nueva ruta `POST /api/musica/captura`: guarda eventos de escucha (inicio, fin, salto, repetición) con origen de la canción. Solo se registra si el usuario activa `captura_musica` en sus preferencias.
- Nueva ruta `POST /api/musica/busqueda`: registra búsquedas, resultados y selección para construir el perfil sin IA.
- Aislamiento por usuario: cada perfil se calcula solo con los eventos de ese usuario.
- `captura_musica` es independiente de `experience_registro`: se pueden activar por separado.

### Perfil musical y recomendación propia
- `motor/recomendador.py`: `PerfilMusical` construye afinidades de artista/género/álbum a partir de eventos reales de escucha; `Recomendador` puntúa canciones con contexto de actividad, novedad, diversidad y fiabilidad de fuente, sin IA obligatoria.
- Nuevas rutas `POST /api/musica/perfil` y `POST /api/musica/recomendar`.
- Umbral orientativo: 200 canciones distintas son una base útil, nunca un requisito.

### Base de datos
- Migraciones aditivas e idempotentes: `genero` en `canciones`, `origen` en `escucha_eventos`, tablas `musica_busquedas` y `musica_perfil`.
- No se duplican archivos de audio: solo eventos, identificadores y metadatos.

### Pruebas
- `PruebasCapturaGeneral`: consentimiento, eventos guardados/no guardados, búsquedas, aislamiento.
- `PruebasPerfilYRecomendador`: perfil calculable y recomendación devuelve lista.

## 0.23.1 — correos sin spam, barra de 6 y arreglos del día a día

### Correos (pedido al ver uno en el móvil)
- **El logo ya no queda más bajo que el nombre.** La marca iba en un `flex`,
  y Gmail (y casi todos los clientes) no entienden flexbox: la imagen se
  apoyaba en la línea base del texto. Ahora va en una tabla con
  `vertical-align:middle`, que es universal.
- **Cabecera de baja en un clic** (`List-Unsubscribe` + `List-Unsubscribe-Post`)
  con el enlace personal de cada cuenta: es la señal que usan Gmail y Outlook
  para no tratar un correo como spam. Antes no iba.
- **Cada cual ve su propia dirección en «Para»**, no la cuenta que envía.
- **`Reply-To`** a la cuenta que envía: si alguien contesta, contesta aquí.
- Los enlaces largos ya no se parten: el correo se manda con una política sin
  envoltorio, así que el enlace de baja llega entero.

### Barra de abajo: SEIS botones
- En el móvil y la tablet la barra lleva **Inicio · Buscar · Biblioteca ·
  Listas · Tu música · Experience**. Se probó con siete y el dueño lo vio
  apretado; se quitó «Favoritos», que se alcanza desde el bloque «Favoritos»
  de la pantalla de inicio. Medido a 390 px: cada botón ~65 px y la etiqueta
  más ancha ~58 px, sin cortes.
- En el escritorio no cambia nada: siguen los siete en la barra lateral.

### Pantalla de inicio, en cinco bloques
- Orden nuevo: **Seguir escuchando · Mi música · Mis listas · Favoritos ·
  Biblioteca**, cada uno con su «ver más». «Tu música» y «Favoritos» se
  alcanzan desde aquí.
- Se quitó el atajo `bib-accesos` que había sobre la Biblioteca (sobraba).

### Arreglos
- **La barra de «Terminar» de Experience ya no se queda en pantalla**: la
  clase ponía `display:flex` y el `[hidden]` del navegador no ganaba. Mismo
  arreglo que antes en la etiqueta del reproductor.
- **Importar listas de texto pegado con números** («1. Radio Futura - Escuela
  de Calor»): el número se quita antes de partir artista/título, así el
  artista sale «Radio Futura» y no «1. Radio Futura».
- **«Añadir a lista» permite crear una lista nueva aunque ya tengas listas**:
  el bloque de crear va siempre debajo de la lista, no solo cuando no hay
  ninguna.
- **La ventana de una lista respeta la vista de iconos/lista** y lleva su
  propio selector; la preferencia se guarda.

## 0.23.0 — SoundDS Experience (fase 1) y escritorio de verdad

Dos cosas grandes: la app deja de parecer un móvil estirado en el Mac, y
nace **Experience**, la pestaña de ambientes que desde el primer día guarda
los datos que harán falta para la fase 2 (memoria musical y Wrapped).

### Escritorio, tablet y móvil (sin romper nada)
- **Barra lateral a partir de 1024 px.** La barra de abajo se convierte en un
  menú vertical fijo a la izquierda (con la marca arriba), el contenido pasa a
  la zona ancha y las rejillas y listas usan VARIAS columnas. A partir de
  1600 px se ensancha un poco más.
- **Reproductor en barra ancha** abajo del todo, con la carátula, el título,
  los controles y la barra de progreso bien repartidos.
- **Vista de escucha con forma de ventana** en escritorio (no se estira de
  lado a lado) y la carátula centrada.
- **Tablet (768-1023)**: rejillas de tres columnas y listas a dos, sin perder
  la barra de abajo.
- **Móvil (por debajo de 1024)**: exactamente igual que siempre. La barra de
  abajo se queda en **cinco** sitios (Inicio · Buscar · Biblioteca · Listas ·
  Experience) para no saturarse; «Tu música» y «Favoritos» quedan como dos
  botones arriba de la Biblioteca, a un toque.

### Experience (fase 1)
- **Seis ambientes con fotografía realista**: Estudio, Deporte, Viaje, Relax,
  Fiesta y Concentración. Las fotos están generadas con IA (FLUX.2, gratuita)
  y viven en `img/experience/` (710 KB en total, optimizadas para web).
- **Botones grandes** con la foto, el nombre y una línea; el elegido se marca
  con el color de la casa y una marca de verificado.
- **Funcionan de verdad**: elegir un ambiente lo guarda en el servidor con la
  hora de inicio, se ve una barra de «estás en…» con «Escuchar ahora» y
  «Terminar», y **el reproductor muestra el ambiente activo** desde cualquier
  pestaña.
- **Cambiar de ambiente cierra el intervalo anterior** (nunca quedan dos
  abiertos) y también se cierra al salir de la app.

### Los datos de la fase 2, desde el primer día
- Tablas nuevas en la MISMA base de datos: `actividad_intervalos` (quién,
  qué ambiente, cuándo empieza y acaba) y `escucha_eventos` (canción,
  ambiente activo, segundos y tipo: inicio / fin / salto / repetición).
- El tiempo de escucha se calcula de los eventos (posición alcanzada), no se
  inventa: menos de 5 segundos no se cuenta.
- **Aislamiento por usuario comprobado** con pruebas: nadie ve ni toca los
  eventos de otro.
- **Persistencia real**: sobrevive al reinicio del servidor (comprobado con
  un servidor parado y vuelto a arrancar sobre los mismos datos).
- **Resumen honesto** en la pestaña: «minutos escuchados con X activado», que
  es lo que se puede demostrar, no lo que se supone.
- **Privacidad**: aviso en la pestaña y un ajuste en Configuración
  («Guardar mi actividad musical»). Si se dice que no, no se guarda nada y
  Experience sigue funcionando igual.

### Dos fallos de los correos que se ven en cuanto envías
- **Al escribir a varios, al administrador le llegaba una copia de cada
  mensaje.** El «Para» que se ve es la propia cuenta (para que el correo se
  reconozca), pero el SOBRE llevaba también esa dirección, así que Gmail
  entregaba una copia a quien envía. Ahora el sobre lleva solo a la gente de
  la copia oculta (igual que hace SkateDS): escribes a tres y te llegan tres
  a ellos, ninguna a ti.
- **El logo se veía dos veces** en los correos de novedades: la onda animada
  de la cabecera y además el GIF de debajo. Se queda solo el animado.

### Otras cosas de esta vuelta
- **El logo del correo ya no se ve dos veces** (la onda animada de la cabecera
  y el GIF pequeño de debajo): se queda solo el animado.
- 138 pruebas automáticas en verde (11 nuevas de Experience).

## 0.22.23 — los correos ya funcionan (y tres cosillas más de la familia)

Lo importante primero: **el correo no salía por un fallo nuestro, no de
Gmail**. El formulario de Administración guardaba el usuario como `usuario`
y el enviador lo buscaba como `user`: no lo encontraba, NO hacía login y
Gmail contestaba «530 5.7.0 Authentication Required» con cualquier
contraseña que se pusiera. Comparado con el código de LibraryDS y SkateDS,
que sí envían, y arreglado: ahora se leen las dos claves.

- **Corregido el envío de correos** (el de arriba). Es el mismo fallo que
  hacía que no llegaran ni los avisos masivos ni el de lista compartida.
- **Contraseña de aplicación sin sustos.** Google la muestra con espacios
  («abcd efgh ijkl mnop»): si se pega tal cual, Gmail la rechaza. Ahora se
  guardan sin espacios, venga como venga. La etiqueta y la ayuda del campo
  lo dicen claro y al guardar aparece «Datos guardados correctamente», con la
  confirmación de si la contraseña entró de verdad en el servidor.
- **El «Enviar correo de prueba» dice POR QUÉ falla** (ya venía de la
  0.22.22): con el fallo de este mensaje fue lo que permitió encontrarlo.
- **El logo del correo es el animado**, con su URL pública y completa
  (`https://soundds.duckdns.org/img/onda-logo.gif?v=…`): los programas de
  correo no muestran imágenes con ruta relativa ni incrustadas a ciegas.
- **Vista previa a la vista:** la ventana de vista previa se abría DETRÁS de
  la de correos y de la de Administración, así que el botón parecía no hacer
  nada. Ya va por encima de las dos.
- **Novedades en los dos idiomas.** El administrador puede escribir las
  novedades de cada versión en castellano y en catalán (selector nuevo en el
  panel); el correo y la ventana de correo cogen las del idioma que toque, y
  si ese idioma no está escrito se cae al castellano en vez de dejar el
  correo vacío.
- **La carátula se ve ENTERA.** En la vista de escucha se recortaba a
  cuadrado y las portadas de internet (16:9 o 4:3) salían cortadas. Ahora
  manda la proporción de la imagen, con un tope de alto para que quepa.
- **Icono de «Tu música» ajustado:** la onda de la marca se centra con los
  demás iconos de la barra en castellano y en catalán (en catalán la
  etiqueta va a dos líneas y desplazaba el icono).
- **128 pruebas en verde** (3 nuevas: el login con el usuario guardado, las
  novedades por idioma y la confirmación de que la vista previa no envía
  nada).

## 0.22.22 — los cinco avisos de la familia, arreglados

Cinco cosas que habéis visto en producción, todas con la misma raíz en
algunos casos:

- **«A uno» ya envía de verdad.** La ventana manda el NOMBRE de la persona y
  el servidor solo buscaba por identificador: no encontraba a nadie y
  respondía «ninguno de los elegidos tiene correo» aunque la tuviera. Ahora
  se resuelve por nombre (y por id, por si acaso). *Este era el motivo de
  «No envía correos. Aunque el usuario tenga correo, no lo envía».*
- **Todos los avisos van a TODOS los usuarios.** Regla nueva, decidida por
  el dueño de la casa: novedades, errores, reinicios programados o un
  mensaje sin plantilla llegan a todo el mundo con correo, sea cual sea su
  rol (si hay un problema del servidor o un reinicio, todos tienen que
  enterarse). Solo quedan fuera quien no tiene correo y quien se ha dado de
  baja. La única filtración es de CONTENIDO en «Novedades»: el mensaje
  llega **sin las viñetas de correcciones** (arreglos, código interno,
  cambios de programación). En la ventana hay una línea de ayuda que lo
  explica.
- **Los textos sin idioma se acaban.** `i18n.js` se servía de la caché del
  navegador: `app.js` lo importaba SIN versión mientras él sí la llevaba, así
  que en cada actualización seguía usando las traducciones viejas. Ahora los
  imports de `app.js` (`i18n.js`, `offline.js`, `SoundDSPlayer.js`) y el
  precache del service worker llevan `?v=` con la versión, `app.js` se sirve
  por el camino con sustitución de versión y las hojas `.css` pasan a
  `no-cache`. Se veían sin traducir en «Escribir a los usuarios» y en
  Configuración.
- **El motivo del fallo se escribe en el idioma de quien envía.** Mensajes
  nuevos en castellano y catalán (`_TEXTOS_ENVIO`), elegidos según el idioma
  del administrador, no siempre en español.
- **Ya no se ve un fondo detrás del logo.** El GIF de la onda llevaba una
  «tarjeta» oscura redondeada: se ha regenerado con fondo negro puro y el CSS
  usa `mix-blend-mode: screen`, así que el negro no se pinta y la onda queda
  flotando sobre el fondo de la página (acceso, cabecera y página de baja).
- **Los iconos del móvil se renuevan con la versión.** `favicon`,
  `apple-touch-icon` y los del manifiesto llevan `?v=` (y el manifiesto se
  sirve con la sustitución): cada actualización es una URL nueva y el
  sistema operativo se ve obligado a bajar el icono nuevo en lugar de
  quedarse con el de siempre.
- **El «Enviar correo de prueba» dice POR QUÉ falla.** Antes respondía solo
  `ok: false` y el motivo se quedaba en el registro del contenedor: imposible
  saber si era la contraseña, la red o el servidor. Ahora la respuesta lleva
  el motivo y se enseña en el aviso de la pantalla (sin la contraseña).

### Segunda tanda de esta misma versión (avisos de la familia del 19/11)

- **Se descargaba OTRA canción.** El botón «Usar sin conexión» miraba
  `biblioteca[indice]` en lugar de la canción que suena: con una cola que no
  es la biblioteca (una búsqueda, un aleatorio, una lista) descargaba la
  canción que estuviera en esa posición. Y `cancionSonando()` apartaba las
  canciones de internet porque no tienen id de base, así que volvía a caer
  en la de la biblioteca. Ahora baja la que suena, y las de internet se
  guardan con su propia clave (`fuente:id_externo`, la misma con la que las
  identifica el reproductor).
- **Tocar una canción descargada no hacía nada.** En «Baixades» las filas
  parecían pinchables pero no tenían acción. Ahora suenan desde el aparato
  (sin gastar datos y sin conexión), la cola pasa a ser las descargas y
  «siguiente»/«anterior» las recorren.
- **La pestaña «Baixades» no se marcaba.** La marca de la pestaña activa se
  pintaba después de volver de las descargas, así que el botón se quedaba
  sin marcar y no se sabía dónde se estaba. Cada descarga lleva además su
  marca de «ya está en el aparato».
- **Si una canción ya está descargada, suena desde el aparato** en vez de
  volver a pedir el audio por la red.
- **Botón «Vista previa» en los correos.** Abre el correo TAL CUAL saldría
  (mismo nombre puesto, mismo pie con su enlace de baja, mismo estilo de
  plantilla, HTML incluido) sin enviar nada a nadie. Se compone con el mismo
  ayudante que el envío real, así que lo que se ve es lo que se manda.
- **Formulario de SMTP preparado para contraseña de aplicación.** La
  etiqueta y la ayuda lo dicen claro (en Gmail no vale la contraseña de la
  cuenta) y al guardar aparece «Datos guardados correctamente», con la
  confirmación de si la contraseña de aplicación entró de verdad en el
  servidor.
- **Icono de marca en «Tu música».** La barra de abajo llevaba un emoji de
  gráfica que no decía nada de SoundDS: ahora lleva el logotipo animado de la
  casa (la onda de colores), del tamaño de la cabecera y alineado con los
  demás iconos en castellano y en catalán. El GIF se ha regenerado sobre
  fondo TRANSPARENTE (antes arrastraba una tarjeta) y su URL lleva `?v=`,
  como el resto de ficheros, para que se renueve al actualizar.
- **125 pruebas en verde** (3 nuevas de la vista previa y 2 de las
  descargas al aparato, con un IndexedDB de mentira en `tests/test_offline.js`).

## 0.22.21 — se va el verde: paleta violeta en toda la app

- **Acento nuevo** (`--acento: #8f74ff`, violeta del logo): todos los botones
  primarios, toggles, barras de progreso, favoritos y enlaces de acento pasan
  del verde tipo Spotify al violeta de la paleta de la onda. El texto sobre el
  botón es tinta violeta oscura (`#17093a`, contraste ≈5,4:1, cumple AA).
- **Derivados**: `--acento-osc` (títulos y pasar el ratón), `--acento-claro`,
  `--acento-oscuro`, el tinte del panel de novedades (`--novedad-de`) y los
  fondos de los favoritos, todos en violeta; el visualizador del reproductor
  (`js/app.js`) también.
- **Carátulas de reserva sin verde**: `img/sin-caratula.svg` ahora es el
  violeta de la marca (`#7c5cff → #1a1033`) y `img/caratula-t1.svg` pasa a
  rosa (`#ff5fa8 → #331024`); `t2` ya era violeta y `t3` naranja.
- Se quedan en verde los verdes **semánticos** de «todo correcto» (el
  laboratorio `lab/` y la página de pruebas de mediaSession): son de
  pass/fail, no de marca.
- `CHANGELOG.md`, `docs/SOUNDDS-ESTADO.md` al día; 115 pruebas en verde.

## 0.22.20 — correos con diseño nuevo y logo de onda en movimiento

- **Dos temas de correo sobre la misma estructura** (logo, texto aireado, pie
  de baja): «vivo» con fondo oscuro, GIF de onda de sonido animado y botón
  grande de degradado rosa→naranja con esquinas redondeadas y texto en
  mayúsculas; «sereno» con fondo claro, colores tranquilos y sin animaciones,
  para los avisos. El estilo lo decide la plantilla: novedades y lista
  compartida van «vivo», errores y reinicios «sereno».
- **El HTML se pinta del MISMO texto que se envía** (`_html_aviso`): si el
  administrador edita el cuerpo, lo que se ve en el correo cambia igual y nunca
  se contradicen. Todo el texto va escapado.
- **Plantillas nuevas en castellano y catalán**: novedades (se alimenta de las
  novedades de la última versión en viñetas), errores o caídas y reinicios
  programados, todas con el enlace y el pie de darse de baja.
- **Horas del reinicio en campos propios**: inicio, fin y zona horaria se
  rellenan en tres campos que se meten solos en el texto; si falta alguno se
  avisa antes de enviar. Solo se ven con esa plantilla.
- **Aviso al compartir una lista**: al guardar con quién está compartida se
  escribe solo a los recién llegados (a los que ya la tenían no se les repite),
  en su idioma y con su enlace de baja. Quien está de baja se excluye y quien
  no tiene correo se dice. La interfaz ya no comparte al marcar: hay un botón
  «Guardar y avisar por correo» por lista y aviso al cerrar con cambios sin
  guardar.
- **Nuevo logo de SoundDS**: se va el fondo verde con la onda blanca fija. Los
  iconos del sistema (favicon, instalar la app, mediaSession) ahora son la
  onda de cinco colores sobre fondo oscuro, y **el logo de la app se anima**
  (`img/onda-logo.gif`) junto al nombre, tanto en el acceso como en la
  cabecera y en la página de baja. El `theme_color` del manifiesto dejó de
  ser verde.
- **Pruebas**: 115 (eran 109), con la clase de correos ampliada a 22.

## 0.22.19 — bajas y reactivación de los avisos por correo

- **Enlace personal de baja en cada correo**: cada mensaje lleva al final su
  propio enlace (`correo-baja.html?token=…`), asociado a la cuenta que lo
  recibe. Como el enlace es personal, los correos ya no van en una copia
  común: se envían de uno en uno, que además era lo que pedía la privacidad.
- **Página pública de baja** (`correo-baja.html`): valida el token, pide
  confirmación y guarda el cambio. Abrir el enlace NO da de baja por sí solo
  (los escáneres de los proveedores de correo abren los enlaces solos), y si
  el token no vale lo dice en lugar de fingir una baja.
- **Persistencia real**: el estado vive en la ficha del usuario
  (`datos/usuarios.json`), que no se sobrescribe al desplegar. Sobrevive a
  reinicios, actualizaciones y despliegues.
- **Exclusión automática en los envíos**: antes de tocar el SMTP se descarta
  a quien está de baja, y el resumen distingue enviados, excluidos por baja,
  sin correo y fallos del servidor. El motivo del fallo se ve.
- **Tres vías de reactivación**: desde el propio enlace, desde Administración
  (nueva sección «Usuarios que no quieren recibir correos» con su botón) o
  cuando el usuario lo pida.
- **Auditoría** de cada baja y reactivación en la base de datos: cuándo,
  quién, acción y origen. Sin tokens en claro.
- **Seguridad**: tokens generados con el generador seguro, comparados con
  `compare_digest` (tarda lo mismo acierte o no), sin aparecer en los logs.
- **Corregido un fallo grave del envío**: `replace_header("Bcc", …)` revienta
  porque el mensaje sale sin esa cabecera. **Ningún correo enviado con copia
  oculta llegaba a salir nunca.** Ahora la cabecera se pone.
- **16 pruebas nuevas** (108 en total) más una prueba manual del recorrido
  completo: envío → enlace → GET que no baja → POST que sí baja → exclusión
  del siguiente envío → reactivación → token falso.


## 0.22.18 — los navegadores reciben la versión nueva (esta vez sí)

- **El service worker se guardaba a sí mismo en la caché**, así que el
  navegador pedía la versión nueva de `sw.js` y el propio service worker le
  respondía con la vieja: nunca se enteraba de que había una versión nueva y
  seguía sirviendo el JavaScript antiguo. Por eso se veían fallos ya
  corregidos: el error del apóstrofo, «Escribir a los usuarios» detrás de
  Admin y los textos sin traducir. Ahora `sw.js` sale siempre de la red.
- **Además, las rutas de los ficheros llevan la versión dentro**
  (`app.js?v=0.22.18`): aunque un navegador conserve una caché antigua, la
  dirección nueva no la conoce y la tiene que bajar. Comprobado en el
  servidor: `index.html` y `sw.js` salen con la versión escrita.
- **92 pruebas** en verde.


## 0.22.17 — los navegadores por fin reciben la versión nueva

- **El service worker llevaba tres versiones sin cambiar**, así que los
  navegadores nunca lo reinstalaban y seguían sirviendo el JavaScript antiguo
  de su caché. Por eso se veían fallos ya corregidos (los botones apilados, el
  error del apóstrofo…). Ahora el número de versión se escribe dentro de
  `sw.js` al servirlo: al cambiar la versión cambia el fichero, el navegador
  reinstala el service worker, vacía la caché vieja y baja el código nuevo.
  Comprobado: el fichero servido dice `VERSION = '0.22.17'`.
- **92 pruebas** en verde.


## 0.22.16 — el apóstrofo, los botones del móvil y el resolvedor

- **Las canciones catalanas no se podían reproducir ni guardar**: los atributos
  HTML van con comillas simples y un título como «Ja t'ho diré» cortaba el
  atributo, así que el JSON de dentro quedaba inválido. Los dos errores que se
  veían salían de ahí: «No se ha podido conectar con el servidor» al darle al
  play y «falta título o fuente» al darle a «Desar». Ahora `esc()` también
  escapa la comilla simple. Probado con apóstrofos, comillas, signos ¿¡,
  cirílico y símbolos.
- **Botones de la pantalla de bloqueo que se pueden elegir**: iOS solo muestra
  un juego de botones, y al añadir los de ±10 s desaparecieron «anterior» y
  «siguiente». En Configuración hay un desplegable para elegir cuáles salen
  (por omisión, canción anterior y siguiente). Los dos modos quedan probados.
- **Caché de resolución** (20 min): resolver cuesta segundos y memoria;
  repetir una canción ahora es inmediato y el servidor no se satura.
- **Reintento al reproducir**: si la petición se corta, se reintenta una vez
  antes de rendirse, y el mensaje final dice la verdad («no se ha podido poner
  esta canción») en lugar de «no se ha podido conectar con el servidor».
- **92 pruebas** en verde.


## 0.22.15 — controles del iPhone en la pantalla de bloqueo

- **Volvían a faltar «anterior» y «siguiente»** en los controles del iPhone con
  la pantalla bloqueada (los de ±10 s sí salían). La causa: la portada que se
  mandaba a la sesión multimedia era un **SVG** (las carátulas de prueba y las
  canciones sin carátula propia lo son), e iOS no carga SVG en MediaMetadata y
  descarta controles. Ahora se manda siempre una imagen de mapa de bits: la
  portada si ya lo es, y el icono de la app si no.
- Incluida una página de comprobación (`tests/test_mediasession.html`) para
  abrirla en el móvil y ver los controles de verdad. **Falta la validación en
  dispositivo físico**, que no se puede hacer desde aquí.
- **92 pruebas** en verde.

## 0.22.14 — la carátula y la letra ya son de la canción que suena

- **Al reproducir un resultado de búsqueda, la vista de escucha enseñaba otra
  canción**: `abrirEscucha()` leía `biblioteca[estado.indice]`, pero al
  reproducir desde una búsqueda el índice es de *esa* cola. Salía la portada y
  la letra de una canción distinta (a veces una que ya había sonado), y solo se
  corregía al saltar a la siguiente. Ahora se usa la canción que está sonando
  de verdad. Comprobado en el navegador: biblioteca → búsqueda → clic.
- **Batería del buscador ampliada a 55 consultas** (`tests/test_buscador_real.py`):
  signos de puntuación (¿…?, AC/DC, «+»), apóstrofos y comillas, números,
  palabras cortas, títulos genéricos y larguísimos, homónimos, tildes, ñ, ç, ø,
  diéresis, **cirílico, árabe y chino**, versiones live/remix/acoustic,
  colaboraciones (feat., con x), palabras pegadas y separadas, acrónimos y
  siglas, espacios dobles y mayúsculas raras. Todas devuelven canción completa.
- **92 pruebas** + 4 de la batería real, en verde.

## 0.22.13 — el buscador encuentra la canción entera

- **Cuando YouTube no contesta, la canción suena ENTERA**: se coge la mejor
  ficha del catálogo (Deezer/Apple) y se vuelve a preguntar a YouTube con el
  título, con «título artista» y con «artista - título», hasta que una dé
  resultado. El orden importa: con el artista delante hay consultas que se
  quedan a cero, y con el título solo se encuentran.
- Antes esas búsquedas se quedaban en el fragmento de 30 s de Deezer. Ahora
  «figa flawas» y «que no s'acabi de figa flawas» devuelven los videoclips
  oficiales enteros en las primeras posiciones.
- Los fragmentos de 30 s solo aparecen cuando no existe ninguna fuente que dé
  la canción completa.
- **92 pruebas** en verde.

## 0.22.12 — centro de comunicaciones y buscador

- **El botón «Escribir a los usuarios» no hacía nada**: la ventana de correo se
  abría **detrás** del panel de Administración (los dos con el mismo z-index, y
  Admin va después en el HTML). Se ve el clic, no la ventana. Corregido.
- **No se podía enviar a una sola persona**: la lista de usuarios solo aparecía
  en «a varios concretos», así que al elegir «a uno» no había a quien marcar.
  Ahora sale en los dos casos, con la pista adecuada y comportamiento de
  radio (marcar una desmarca las demás).
- **Idioma del correo**: selector de castellano / catalán que carga el asunto y
  el texto en ese idioma. **Las tres plantillas están completas en catalán**,
  no solo traducido el asunto.
- **`[Nombre del usuario]` con el nombre real**: lo pone el servidor al enviar.
  Como cada correo lleva un nombre distinto, esos envíos van **de uno en uno**
  en vez de en CCO; los demás siguen en CCO. Comprobado con envíos reales a
  direcciones de prueba.
- **Buscador**: cuando YouTube no devuelve nada, se usa la mejor ficha del
  catálogo para volver a preguntarle con «artista - título», así la canción
  suena **entera** en vez de quedarse en el fragmento de 30 s de Deezer. Los
  fragmentos solo aparecen si no hay nada que suene entero.
- **92 pruebas** + 3 envíos de correo reales verificados.

## 0.22.11 — privacidad en la búsqueda y motor de búsquedas

- **Privacidad (grabe)**: la búsqueda con dos o más palabras dejaba de filtrar
  por dueño (los `OR` iban fuera de paréntesis), así que se veían canciones de
  otros usuarios. Ahora cada uno ve solo lo suyo. **3 pruebas nuevas**.
- **Fugas de datos entre usuarios cerradas**: `biblioteca-ficha`, `lista-anadir`,
  `letra`, `resolver` y `lista-compartir` comprobaban mal la propiedad; se han
  corregido todas. **Prueba nueva de aislamiento completo** (biblioteca, listas,
  búsqueda, historial, estadísticas, aleatorio, favoritos y borrado).
- **Búsquedas mal ordenadas**: las canciones ya guardadas salían antes que la
  canción que se buscaba porque «lo de casa» iba siempre primero. Ahora todo se
  ordena junto por lo bien que encaja (frase completa, cobertura de palabras,
  suena-entera antes que fragmento). Lo de casa solo desempata. **Prueba de
  regresión incluida.**
- **«Ver más» perdía resultados**: el servidor cortaba en 40 y el resto
  desaparecía. Ahora llegan hasta 120 y pagina el frontal.
- **El minireproductor tapaba el final de la lista** (y con él el botón «Ver
  más»): la app reservaba 88 px pero el reproductor mide 122 px. Corregido.
- **Búsquedas que YouTube no devuelve**: cuando la API de YouTube contesta con
  cero resultados (filtra algunas consultas), ahora se ofrecen las canciones que
  sí están en el catálogo de Deezer o Apple, con su aviso de «solo 30 s», en vez
  de quedarse con una ficha que no suena. Antes «figa flawas» daba 1 resultado
  muerto; ahora da las canciones de verdad.
- **Desplegable de listas**: arreglado el botón de expandir (buscaba el elemento
  con `#` y fallaba, así que nunca se abría), añadidos «Poner la lista» y «Ver
  todas», y ventana propia para elegir el orden (normal / inverso / aleatorio)
  en lugar del `prompt` del navegador.
- **Errores corregidos por el camino**: `/api/entrar` no devolvía el `id` (por
  eso «Mis listas» salía siempre vacía y las listas no se marcaban como tuyas) y
  `lista-compartir` decía que estaba compartida con todo el mundo.
- **92 pruebas** (antes 91), todas en verde.

## 0.22.10 — privacidad, reproductor y despliegue

- **Privacidad entre usuarios**: cada uno ve solo su música, sus listas y lo que
  ha escuchado (biblioteca, búsqueda, historial, estadísticas y aleatorio).
- **Reproductor**: ya no se queda en blanco con la música sonando cuando una
  canción no se puede resolver; se para el sonido y se vuelve a mostrar la
  anterior. «Aleatorio de lo mío» funcionaba con error de fuente desconocida.
- **65 traducciones** que estaban fuera del objeto de idioma (Configuración,
  Música, Correo) ya se muestran traducidas.
- **Rediseño visual**: paleta estilo Spotify descafeinado.
- **Despliegue**: el lanzador remoto ya extrae el paquete cuando la versión
  cambia (antes no entraba nunca en una instalación existente).

## 0.22.2 — dos fallos reales corregidos

- **Enlaces cortos de Deezer**: `link.deezer.com/s/XXXX` ya se pueden importar.
  Antes el importador buscaba `playlist/<id>` en el texto y, como el enlace
  corto no lo lleva, no importaba nada. Ahora se resuelve la redirección y se
  saca el id de la dirección final. Comprobado con una lista real: 100 temas.
- **Añadir el correo a una cuenta ya creada**: desde Administración → usuarios,
  el correo ahora se guarda en cuanto se confirma. Antes había que pasar también
  por el prompt del rol y, si se cancelaba, el correo se perdía sin avisar.
- **4 pruebas nuevas** (77/77), sin depender de la red: enlace corto resuelto,
  enlace largo sin resolver, enlace irresoluble → vacío, y texto sigue igual.

## 0.22.1 — panel de administración: contraseña a mano y textos traducidos

- **Crear usuario con contraseña a mano**: en Administración → usuarios hay un
  campo nuevo, «Contraseña (opcional)». Si se deja vacío, el servidor genera una
  y la muestra una sola vez (como siempre). Si se pone, se usa esa y **no se
  devuelve en la respuesta** ni se manda por correo (ya la sabe quien la puso).
  Mínimo 8 caracteres, validado en el servidor.
- **Textos del panel de administración internacionalizados** (es / ca): roles de
  la tabla (Administrador / familiar), estados (activo / bloqueado), botones
  Bloquear/Activar, avisos de creación de usuario, estado del SMTP, correo de
  prueba, el prompt de edición de rol, el rol del perfil, el aviso de cuenta
  creada y el error de audio. Antes salían en español fijo.
- El placeholder de «Novedades» también se traduce.
- **3 pruebas nuevas** (73/73) para la clave a mano: se puede entrar con ella,
  una clave corta se rechaza con 400 y sin clave se sigue generando.

## 0.22.0 — DESPLEGADO EN PRODUCCIÓN (OuiHeberg, 16/11/2026)

- **SoundDS 0.22.0 en producción**: `https://soundds.duckdns.org` responde
  HTTP 200 y `{"ok":true,"version":"0.22.0","bd":"ok"}`. Proxy Manager y
  certificado de Let's Encrypt ya operativos.
- **Convivencia con SkateDS verificada**: SkateDS sigue en HTTP 200. El comando
  de arranque lo deja **en primer plano, igual que siempre**, y SoundDS corre en
  segundo plano con su propio supervisor, así que un fallo de SoundDS no puede
  tumbar SkateDS.
- **Administrador de producción comprobado**: se entra con `rol: "admin"`, la
  administración sin sesión se rechaza (401/403) y se han creado y borrado
  usuarios desde el panel de administración (permisos reales, no solo la
  pantalla).
- **Trampa del SFTP de OuiHeberg documentada**: lo que se sube a
  `/home/container/X` acaba en `/home/container/home/container/X` dentro del
  contenedor. SkateDS vive en `/home/container/skateds/`.
- **`despliegue/verificar-admin.sh`**: comprueba en producción, sin credenciales,
  servicio sano, acceso rechazando claves inválidas, roles cumpliéndose, datos
  privados no expuestos y certificado válido.
- **Rollback documentado y probado** (`despliegue/rollback/`): restaurar el
  comando de arranque original y reiniciar devuelve SkateDS a su estado exacto.

## 0.22.0 — administrador de producción sin secretos por el chat

- **`SOUNDDS_ADMIN_CLAVE`**: la clave del administrador de primer arranque la
  escribes **tú** en las variables de entorno del contenedor (panel). El
  servidor la usa para crear el administrador y **nunca la imprime ni la
  registra**: en la consola solo sale «administrador creado con la clave de
  SOUNDDS_ADMIN_CLAVE». Así nadie más que tú conoce la clave de administrador
  de producción, y no hace falta pasarla por ningún chat.
- **`SOUNDDS_ADMIN_USUARIO`** (por omisión `admin`): permite que el
  administrador se llame como quieras, no obligatoriamente `admin`.
- Si no se pone ninguna variable, el comportamiento es el de siempre: se
  genera una clave aleatoria y se muestra **una sola vez** por consola.
- **5 pruebas nuevas** (70/70): entrar con la clave puesta y rol `admin`
  comprobado contra una ruta de solo-administración; la clave no aparece en
  `usuarios.json` ni en la consola; con la clave mala no se entra; se puede
  cambiar el nombre del administrador; y sin variable se sigue generando y
  mostrando una vez.
- Documentado el procedimiento de **recuperación** del administrador sin borrar
  la base de datos (biblioteca, listas e historial intactos).
- Añadido `despliegue/verificar-admin.sh`: comprueba en producción, **sin
  necesidad de ninguna credencial**, que el acceso está protegido, que los
  roles se hacen cumplir y que la administración responde.

## 0.21.0 — preparación para OuiHeberg (Etapa 1 de la misión de despliegue)

- **Endpoint `/api/salud`** público (sin sesión) para supervisión y
  comprobaciones externas.
- **Cierre ordenado con SIGTERM** (lo envía Pterodactyl/OuiHeberg al parar).
- **yt-dlp empaquetado** en `motor/yt_dlp` (15 MB, licencia Unlicense): YouTube
  y SoundCloud funcionan en el servidor **sin pip ni descargas al arrancar**.
- **Cero dependencias**: `requirements.txt` documento que todo sale de la
  biblioteca estándar de Python 3.13.
- **Paquete de despliegue** en `despliegue/`: `inicio.sh` (arranca SkateDS
  **igual que ahora** y SoundDS además, con supervisión independiente),
  `comprobar.sh` (procesos, puertos, salud) y `LEEME-DESPLEGUE.md` con el
  procedimiento completo, el rollback y el puerto recomendado (**8210**).
- Medido: **9,1 MB de RAM en reposo**, `datos/` 2,2 MB.
- **Pruebas**: 65/65.
- **No se ha tocado producción de nada.** El despliegue espera autorización.

## 0.21.1 — preparación final para despliegue (Etapa 2 completada)

- **Scripts automatizados** de despliegue (`DEPLOYMENT-SCRIPT.sh`) y rollback
  (`ROLLBACK-SCRIPT.sh`) con soporte para dry-run.
- **Documentación completa** para el despliegue:
  - `despliegue/USER-ACTIONS.md`: Acciones manuales requeridas.
  - `despliegue/VERIFICATION-CHECKLIST.md`: Checklist de verificación.
  - `despliegue/PRODUCTION-DEPLOYMENT-GUIDE.md`: Guía completa del despliegue.
  - `docs/DEPLOYMENT.md`: Documentación oficial del despliegue en producción.
- **Mejoras en el lanzador**:
  - Detecta si SkateDS ya está activo y no lo duplica.
  - Supervisa servicios independientemente (un fallo no afecta al otro).
  - Maneja puertos ocupados sin arrancar a medias.
- **Pruebas de convivencia** locales exitosas:
  - SoundDS se reinicia automáticamente tras caída (< 10 s).
  - SkateDS permanece operativo SoundDS se detiene.
- **Listo para despliegue** en OuiHeberg con todos los recursos documentados.

## 0.20.3 — «Añadir a lista» y arreglos de raíz

## 0.18.0 — Tu música, cola editable y ranking externo (misiones 5, 6 y 7)

- **Vista «Tu música»** con tres paneles: *Últimas reproducciones* (portada,
  título, artista, fecha y hora, segundos escuchados), *Las más escuchadas*
  por cuenta, y *Las 10 de hoy* con el **ranking real de Deezer**, que es la
  única plataforma que lo da por una vía pública y gratuita (verificado).
- **Criterio de "reproducción contada"** (documentado): 60 segundos o el 60%
  de la duración, lo que sea mayor, para que un inicio de segundos no infle
  las estadísticas.
- **Siguiente canción** visible bajo el reproductor, con un toque para abrir
  la cola.
- **Cola editable**: ver, subir/bajar, quitar y abrir; la posición de lo que
  suena se mantiene al reordenar. *(Comprobado en el navegador integrado:
  reordenar y quitar cambian la lista de verdad.)*
- **Aleatorio de lo mío**: cola aleatoria solo con canciones que esta cuenta
  ya ha escuchado; si no hay historial, lo dice.
- **Importación de listas** (`/api/importar` + `motor/fuentes.importar_lista`):
  desde un enlace de lista pública de **Deezer** (verificado), desde **M3U**
  o desde **texto pegado** (una canción por línea). Devuelve SOLO metadatos;
  importar no guarda nada y no copia audio de nadie.
- **Pruebas**: 60/60 (nuevas: estadísticas, azar, top10, importación).

## 0.17.0 — historial, estadísticas, azar y top 10 (servidor)

## 0.15.0 — gestión completa de cuentas, descargas offline y letra a mano

- **Admin → Usuarios**: además de crear y bloquear, ahora se puede **editar**
  correo y rol (con la protecciónde que nadie se quite a sí mismo el rol de
  administrador), **generar una clave nueva** (se muestra una sola vez, y se
  manda por correo si la cuenta lo tiene) y **borrar una cuenta**, que se
  lleva sus favoritos, su historial, sus sesiones y sus listas pero **nunca**
  la biblioteca central.
- **Descargas offline** (`js/offline.js`, IndexedDB propia «soundds-descargas»):
  botón «Usar sin conexión» en el reproductor, descarga con porcentaje real,
  apartado **Descargas** en la biblioteca con el espacio ocupado y borrado por
  canción. Voluntario y independiente: escuchar no descarga, guardar no
  descarga, añadir a una lista no descarga. Borrar una descarga no toca la
  ficha. En un iPhone, si el sistema libera espacio, la canción se vuelve a
  bajar con un toque; la ficha nunca se pierde.
- **Poner la letra a mano**: ventana para pegar o escribir la letra con sus
  tiempos (LRC). Se guarda en el equipo y a partir de ahí ya no se busca en
  internet.
- **Pruebas**: 57/57.

## 0.10.0 — descargas offline (módulo) y listas verificado en navegador

SoundDS es una app independiente: no comparte usuarios, base de datos, sesiones
ni configuración con SkateDS. Este registro es solo de SoundDS.

## 0.9.0 — listas privadas y familiares

- **Listas sobre las fichas de la biblioteca**: las tablas ya existían, ahora
  tienen API e interfaz. `/api/listas`, `/api/lista`, `/api/lista-anadir`,
  `/api/lista-quitar`, `/api/lista-orden`, `/api/lista-renombrar`,
  `/api/lista-borrar`.
- **Privadas y familiares**: las tuyas solo las ves tú; las familiares las ve
  y las completa quien quiera (colaborativas), pero solo el dueño las borra,
  las renombra o las reordena.
- **Añadir a una lista NO descarga el audio ni copia la canción**: guarda una
  referencia. Quitar una canción de una lista NO borra su ficha; borrar una
  lista NO borra las canciones de la biblioteca.
- **Interfaz**: pestaña «Listas», crear con interruptor «Lista familiar»,
  abrir lista, quitar canción con la ✕ de la tarjeta y elegir canciones de la
  biblioteca en una ventana (que también cierra con Escape y clic fuera).
- **Pruebas**: 55/55 (nuevas: privacidad entre cuentas, familiares
  colaborativas, orden, validaciones, y que añadir/quitar no toca el audio).

## 0.8.0 — motor musical: buscar, oír al momento y biblioteca de referencias

**La regla de oro de esta versión: BUSCAR · REPRODUCIR · GUARDAR ·
DESCARGAR son cuatro operaciones independientes.**

- **Motor musical propio** (`motor/fuentes.py`), con proveedores que se
  añaden o se quitan tocando una lista:
  · **YouTube** (también SoundCloud y sitios compatibles) vía yt-dlp, el
    mismo motor que ya usa SkateDS en producción: audio COMPLETO. Uso
    privado y no comercial, por decisión del propietario.
  · **Deezer** e **iTunes**: catálogo real, metadatos y audición de 30 s.
  · **MusicBrainz**: base abierta de metadatos, sin clave.
  · **Internet Archive**: audio completo y legal (libre, CC, dominio público).
  · **local**: la música de la familia subida o copiada en `datos/musica`.
- **Buscar** (`POST /api/buscar`): lo de casa por delante (buscando por
  palabras, no por frase) y detrás las fuentes. Devuelve candidatos con su
  confianza; no reproduce nada y no guarda nada.
- **Reproducir al momento** (`POST /api/resolver`): cada canción se resuelve
  en el instante de reproducirla, porque las direcciones de estas fuentes
  caducan. Se prefiere `m4a/mp4` (Safari no reproduce WebM/Opus fiable),
  lección ya aprendida en SkateDS.
- **Paso de audio** (`/api/audio-remoto`): reenvía los rangos del navegador a
  la fuente, así la reproducción es progresiva de verdad (se puede avanzar y
  retroceder sin descargar el fichero) y la dirección real no sale al cliente.
  Con anti-SSRF: nunca alcanza la red interna.
- **Biblioteca de REFERENCIAS** (`POST /api/guardar`): guarda la ficha
  (título, artista, álbum, duración, carátula, fuentes, identificadores) y la
  referencia para volver a resolverla. **Ni un byte de audio**: comprobado en
  disco (`datos/musica` vacío tras guardar).
- **Sin duplicados**: si dos miembros encuentran la misma canción, se reusa la
  misma ficha (`fuente` + `id_externo`).
- **Interfaz**: el buscador muestra el origen de cada resultado («YouTube»,
  «Deezer», «En tu biblioteca»), con botón **Guardar** en los que no son de
  casa y el corazón de favoritos en los que sí. Reproducir un resultado no lo
  guarda ni lo descarga.
- **Identificación de enlaces**: pegar un enlace de YouTube/Spotify/etc. se
  reconoce y se busca por él.
- **Pruebas**: 51/51. Incluyen un **motor simulado** (sin red) para las rutas
  de buscar/resolver/guardar, y una prueba que analiza los módulos del frontal
  como módulos de verdad (`node --input-type=module --check`): una
  declaración repetida dejaba la app entera sin cargar sin un solo error
  visible.

**Comprobado en el navegador, con la app real y la red real:** buscar
«Viva la Vida Coldplay» devuelve 20 resultados con su origen; el primero se
pone a sonar entero (242 s de 242 s, barra avanzando, 0 errores de consola);
guardarlo crea la ficha con `archivo` vacío y `datos/musica` sigue vacío.

## 0.5.0 — «Seguid escuchando» y historial visible

- El progreso se guarda cada 15 segundos, al pausar (incluida la pantalla de
  bloqueo) y al salir; la vista de inicio muestra las últimas canciones con
  una línea de progreso sobre la carátula y el minuto por el que se sigue.
- Tocar una tarjeta de «seguid escuchando» reanuda justo donde se dejó.

## 0.4.0 — optimización para móvil

Comprobado en un iPhone 14 Pro emulado (390×844, táctil) con 87 elementos
interactivos medidos y cero objetivos táctiles por debajo del mínimo.

- **Objetivos táctiles**: todo lo que se toca mide al menos 44×44 px
  (los botones «mini» de admin y las líneas del karaoke, 40 px). El
  reproductor, la barra de progreso (16 px de alto, ya estaba), los enlaces
  de acceso, el ojito de «ver contraseña», las pestañas de admin y de la
  vista de escucha y el botón de cerrar llegan ahora a ese mínimo.
- **Corregido un fallo real**: los corazones de favorito de las tarjetas y
  de las filas no tenían ni una línea de CSS: salían como botones grises del
  sistema de 24×22 px, imposibles de acertar con el dedo. Ahora miden 44 px y
  se colorean en rojo cuando están activos.
- **Interruptor de «buscar letras en internet»**: era una casilla nativa de
  13 px. Ahora es un interruptor grande (54×34 px) con mando de 24 px; la
  casilla real se mantiene (invisible) para el lector de pantalla.
- **Zonas seguras del iPhone**: cabecera pegada arriba con relleno para el
  notch, pantalla de acceso y de escucha a pantalla completa con relleno para
  la barra de estado y el indicador de inicio, y el reproductor apilado justo
  encima de la barra de navegación (antes tapaba la esquina inferior).
- **Zoom de iOS**: todos los campos de texto ya usan 16 px, el mínimo que
  pide Safari para no dar un salto de pantalla al escribir.
- **Gestos**: `touch-action: manipulation` (adiós al retardo de 300 ms y al
  zoom de doble toque), sin «tirar para refrescar», sin selección de texto al
  mantener pulsado un control, y anillo de foco visible para teclado.
- **Tabla de usuarios de Admin**: se desplaza dentro de su propia caja en
  lugar de romper el panel en pantallas estrechas.
- **Pantalla en horizontal** (móvil apaisado) y **móviles pequeños** (≤360 px):
  la carátula manda la altura, la letra se queda con un tercio de pantalla y
  se reduce el relleno general.
- **Cabecera fija** arriba con fondo difuminado, para que el título y los
  botones no se vayan al hacer scroll.

## 0.3.0 — versión visible y vista de escucha

- Número de versión en un único sitio (`version.txt`): lo leen la API, la
  cabecera HTTP, el panel Admin y el pie de la ayuda.
- Vista de escucha con Carátula / Ecualizador / Karaoke, y además se cambia
  de vista tocando la carátula o el ecualizador (las pestañas se mantienen).
- En el karaoke, tocar una línea lleva la canción justo a ese punto.
- Letra: primero la del equipo (`datos/letras`), y si no está se busca una
  vez en lrclib.net por título, artista y duración, siempre que el interruptor
  de Admin lo permita; el resultado se guarda. Los tres temas de prueba son
  melodías generadas y se avisan como «letra de ejemplo».
- Paneles renombrados: **Configuración** (cuenta propia) y **Admin** (gestión),
  los dos con su botón ✕ Cerrar, Escape y clic fuera.

## 0.1.0 — arranque

Acceso con usuario y contraseña (PBKDF2-HMAC-SHA256, 200 000 iteraciones,
sal por usuario, cookie httpOnly de 30 días), registro, recuperación por
código de un solo uso, cambio de contraseña, Español/Català en toda la
interfaz, reproductor con la máquina de estados validada del laboratorio,
favoritos, historial, portada de reserva y panel de administración.
## 1.6.10 — Buscar fuera: música parecida y el álbum de cada canción

- **«Escoltar música semblant» busca FUERA.** Hasta ahora solo miraba en tu
  biblioteca, así que con un artista poco habitual la cola se quedaba en dos
  canciones. Ahora, si en casa hay pocos, busca artistas parecidos y canciones
  de verdad fuera y las resuelve enteras —como hace «Descobrir»—. Si
  MusicBrainz no tiene relaciones para ese artista, se tira del top del día,
  que siempre responde. Verificado: 30 canciones.
- **«Veure àlbum» ya no está muerto.** De tus 110 canciones ninguna tenía
  álbum guardado, así que el botón siempre decía «no té àlbum». Ahora, si la
  canción no tiene álbum en casa, se pregunta fuera a qué álbum pertenece y se
  muestran sus pistas con su número y su duración; tocando una se busca la
  canción entera y suena. Verificado con «Jenifer» → *Cançons 2011*, 13 pistas.
  Tiene límites, y están anotados abajo.
- **MusicBrainz deja de rendirse a la primera.** Pide una consulta por segundo
  y cuando te pasas contesta 503; con eso, funciones enteras se quedaban sin
  datos y parecían no hacer nada. Ahora se reintenta dos veces con margen
  creciente.
- **Modo Dalí (en pruebas).** Una vista nueva en la pantalla de escucha donde
  la propia carátula se derrite y se va turnando con otras, en el estilo de los
  relojes de Dalí. **Está a medias**: el motor funciona pero la versión que
  llega hoy no lo pinta; lo termino en la siguiente. No rompe nada más.

````novedades-es
Funciones: Nada nuevo
Mejoras: «Música parecida» busca fuera; el álbum se busca desde la canción
Correcciones: «Veure àlbum» no servía de nada
```

````novedades-ca
Funcions: Res de nou
Millores: «Música semblant» busca fora; l'àlbum es busca des de la cançó
Correccions: «Veure àlbum» no servia de res
```


