# Pendientes — 27/12/2026

**Auditoria 27/12:** backups a Google Drive reconnectats i
verificats el 27/12 (còpies 26+27/12 pujades; app OAuth publicada
perquè no caduqui als 7 dies). Pendent només confirmar la primera
pujada automàtica del cron (28/12). `soundds-sync.sh` guardat
al repo a `despliegue/` per si es perd el de la VPS. Detall a
`docs/2026-12-27-AUDITORIA-ARREGLOS.md`.

Producción: **5.0.30** (pont APK Android/Android Auto; APK 1.0.0 lliurada, veredicte Estela/cotxe pendent: pantalla completa, tots els botons, línia/temps, bloqueig, trucada, rotació, xarxa lenta — detall docs/ANDROID-AUTO-APK.md). Anterior **5.0.29** (autoavance silencioso corregido: fundido como factor restaurado al cambiar de canción + vigía de silencio medido para todo origen; veredicte CarPlay pendiente: segunda canción suena sola al cambio automático). Anterior **5.0.28** («Anterior» siempre a la canción anterior, nunca reinicia la actual; botones iPhone/CarPlay perfectos según Albert 02/01/2027). **Android Auto: sigue +10/-10 con 5.0.27; NO tocar hasta que Albert elija tiempo+línea con ±10 o anterior/siguiente sin tiempo. Ruta PWA/WebAPK agotada: Estela ya tiene SoundDS instalada como PWA en Android y sigue ±10 (manifest standalone + service worker verificados en producción 5.0.29). Albert va aprovar l'APK nativa el 02/01/2027 (5.0.30); la PWA segueix ±10, l'APK és la via pantalla completa pendent de veredicte al cotxe.** Anterior **5.0.27** (Android Auto: foto Albert 5.0.26 seguía ±10 sin tiempo; seekto también a null en Android, solo prev/next, posición publicada; iOS/CarPlay intacto; veredicto coche pendiente: anterior/siguiente y tiempo corriendo). Anterior **5.0.26** (combinación comunidad posición+seekto+prev/next, no funcionó en su coche). Anterior **5.0.25** (sin posición Android, retirado por Albert: quiere tiempo y botones). Anterior **5.0.24** (finales enteros con duración real del elemento, crossfade apagado por defecto —venía activo a 3 s y su puente reponía el ±10 en Android Auto—; veredicto coche Albert/Estela pendiente). Anterior **5.0.23** (Android Auto: anterior/siguiente en vez de ±10 —seek± borrados siempre, seekto fuera en Android, sin setQueue vacío— y metadata republicada al sonar para que la tarjeta no se quede con la canción anterior al cambiar desde la búsqueda; pantalla completa = límite de plataforma web/PWA, tarjeta de Chrome junto a Maps, app nativa solo con OK de Albert; veredicto coche Albert/Estela pendiente). Anterior **5.0.22** (cançó de memòria muda corrent 0:22/3:35 «Cadillac solitario»: detecció de fragmentat per marques compatibles i caixes moof/mfra, no guardar mai còpies fragmentades, vigia de silenci digital mesurat que borra la còpia i re-resol de xarxa en el mateix punt, i graf WebAudio suspès despertat mentre sona —mai damunt una trucada—; veredicte iPhone d'Albert pendent: repetir «Cadillac solitario» i que soni). Anterior 5.0.21 (trucada al cotxe: pausa automàtica en entrar la trucada i reanudació sola en penjar, sense que la vigía de cobertura resuciti la música damunt la trucada; veredicte iPhone/CarPlay d'Albert pendent). Anterior 5.0.20 (CarPlay/pantalla de bloqueo: misma duración que la app —ficha si Safari infla la estimación, audio si acaba antes— y posición republicada al sonar; veredicto iPhone/CarPlay «Viva la Vida» 4:03 en app y coche pendiente). Carrusel 5.0.17 en inicio/biblioteca/favoritos/lista abierta/búsqueda/Tu música con selector Iconos/Lista/Carrusel; REGLA: més d'una cançó = selector Icones/Llista/Carrusel. Excepcions sense risc («no trenquis res»): cua (reordenar/treure), Descàrregues (gestió) i vista general de llistes queden com estan fins a fer-les sense amagar controls. Veredicto iPhone de Albert pendent. La **5.0.5** «Pagar»
(`docs/PAGAMENTS.md`): falta producte/link del coordinador, webhook
d'activació i decidir el text «0 €» de la presentació vs Pro 15 €. Lo ya hecho y verificado se ha retirado de esta lista
(add-on resolvedor de la Pi, cookies de YouTube en la VPS, despliegues hasta
la 5.0.4 y el arreglo de los 400 de `casaEstado()`). Queda, sobre todo,
veredicto en aparatos reales: nada de lo siguiente se da por bueno hasta que
Albert (o Estela, donde se indica) lo pruebe.

## Veredictos pendientes en aparato real

-3. **Carrusel coverflow de vidrio (5.0.11 en producción, veredicto iPhone pendiente)** —
   vista nueva en la pantalla de escucha, verificada localmente
   (tests/test_carrusel.js 24/24, suite sin red en verde). Falta el OK
   de Albert para desplegar y su veredicto en iPhone: pestaña visible,
   tarjetas giradas/vidrio legibles, deslizar y tocar lateral/central,
   central siempre la que suena, lock screen/CarPlay como antes.
   Detalle `docs/2026-12-29-CARRUSEL-VIDRIO.md`. 5.0.17: carrusel vacío en iPhone y canción del hero muerta en 0:00, corregidos (escena que cabe, sin preserve-3d/backdrop-filter, cola sincronizada en sonarFicha, reintento sin caché); veredicto iPhone pendiente. Producción: 5.0.17.

-2. **Duración/progreso/CarPlay (5.0.10)** — falta veredicto Albert iPhone/CarPlay: barra avanza, final no cero.

-1. **Memoria automática 500 MB (5.0.9)** — local medido: primera
   301,75 ms vs base 301,71 ms (resolver simulado), repetición 1,08 ms;
   LRU/toggle/ISRC/cuota en `tests/test_memoria_automatica.js`. Falta
   veredicto iPhone de Albert: primera igual que antes y repetición
   mañana casi al instante; ajuste ca/es activado por defecto.

0. **Metadatos en cadena (5.0.8)** — verificado en VPS: Deezer responde
   (200, 20/20 estilos), «Viva la Vida Coldplay» enriquecida y audio ok;
   fallback iTunes verificado forzado en VPS, MusicBrainz lento/inestable
   desde esa IP (último recurso con circuito). Falta solo el veredicto de
   Albert en su iPhone buscando «Viva la Vida Coldplay». Desactivación:
   `SOUNDDS_METADATOS_CADENA=0`. Detalle/estrés:
   `docs/2026-12-28-DEEZER-METADATOS-ESTRES.md`.

1. **Micrófono «Què sona» en iPhone (5.0.3)** — flujo de permiso arreglado
   en código; falta que Albert lo pruebe en su iPhone y dé el veredicto.
2. **Primera canción bajo estrangulamiento (5.0.4)** — reservas `visionos`
   y `web_embedded` antes de la Pi (tras `ios_producer`); falta medir el
   tiempo hasta que suena la primera canción cuando YouTube estrangula la
   IP de la VPS. Ganancia esperada pequeña (1–3 s en algunos casos).
3. **Layout TV webOS** — presentador y ranking ya no deben tapar las
   opciones ni cortar nombres; falta el veredicto en la tele real.
4. **Modo grupo TV (5.0.0)** — 2–6 jugadores con nombre, turnos, ranking,
   primero a 5.000 puntos, torneo de 9 juegos y ganador con confeti y
   *We Are The Champions*; sin veredicto real todavía.
5. **Flechas del mando en webOS** — navegación con flechas por toda la TV;
   falta el veredicto real.
6. **Android Auto (Estela/Albert, 5.0.24)** — el ±10 volvía por el puente del automix (segundo <audio> sonando); crossfade apagado por defecto y seek borrados al sonar el puente. Antes 5.0.23 — resuelto en código el
   ±10 en vez de anterior/siguiente y la tarjeta congelada al cambiar
   desde la búsqueda (ver CHANGELOG 5.0.23); falta su prueba en el coche.
   Pantalla completa: límite de plataforma para una web/PWA (tarjeta de
   Chrome junto a Maps); app nativa solo si Albert lo aprueba. En Android
   ya no se puede arrastrar la barra desde bloqueo/coche (seekto fuera);
   dentro de la app, barra y ±10 como siempre.
7. **Finales enteros (Estela, 5.0.1)** — quitado el corte por silencio del
   analizador que recortaba canciones unos 13 s; falta confirmar que los
   finales suenan enteros. No reintroducir corte por silencio en vivo en
   iOS (WebKit devuelve muestras a cero).
8. **Botón «+ Llista» (5.0.2)** — píldora visible en cada resultado de
   búsqueda; falta el toque real en el móvil.
9. **Cobertura sin señal** — copia temporal en el aparato para zonas sin
   cobertura; falta probarla en una zona muerta real, sin que ralentice
   buscar→sonar.
10. **Repeat con el móvil bloqueado / CarPlay** — repetición de canción con
    la pantalla bloqueada sin veredicto; en CarPlay la repetición no es
    posible para una webapp (limitación conocida, coste 0 €).
11. **APK FireTV** — envoltorio entregado que carga la TV más reciente;
    falta instalarlo y el veredicto en el FireTV real.

## En cola

- **Traducción de letras** — en cola, sin empezar.
- **Last.fm** — en cola; integración trivial cuando se decida hacerla.

## Reglas que no se rompen

- Solo PadelDS es **GRATIS 100 %**; SoundDS (como SkateDS y LibraryDS) es
  **prueba gratuita por tiempo limitado**. No anunciarla como gratuita.
- La vista previa de 30 s es último recurso y siempre con aviso claro en el
  idioma de la app.
- Nada nuevo puede romper ni ralentizar buscar→sonar, sobre todo bajo
  estrangulamiento; paridad catalán/castellano en cada función nueva.
- La Pi y la domótica de casa nunca en riesgo.
