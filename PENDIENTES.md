# Pendientes — 27/12/2026

**Auditoria 27/12:** backups a Google Drive reconnectats i
verificats el 27/12 (còpies 26+27/12 pujades; app OAuth publicada
perquè no caduqui als 7 dies). Pendent només confirmar la primera
pujada automàtica del cron (28/12). `soundds-sync.sh` guardat
al repo a `despliegue/` per si es perd el de la VPS. Detall a
`docs/2026-12-27-AUDITORIA-ARREGLOS.md`.

Producción: **5.0.6**. La **5.0.5** «Pagar»
(`docs/PAGAMENTS.md`): falta producte/link del coordinador, webhook
d'activació i decidir el text «0 €» de la presentació vs Pro 15 €. Lo ya hecho y verificado se ha retirado de esta lista
(add-on resolvedor de la Pi, cookies de YouTube en la VPS, despliegues hasta
la 5.0.4 y el arreglo de los 400 de `casaEstado()`). Queda, sobre todo,
veredicto en aparatos reales: nada de lo siguiente se da por bueno hasta que
Albert (o Estela, donde se indica) lo pruebe.

## Veredictos pendientes en aparato real

0. **Metadatos Spotify (5.0.6)** — crear app gratuita en
   developer.spotify.com y poner `SPOTIFY_CLIENT_ID`/`SPOTIFY_CLIENT_SECRET`
   solo en el entorno del servidor (nunca repo/chat); después Albert debe
   probar «Viva la Vida Coldplay»: título/álbum/portada limpios y que suena
   como antes. Sin claves, comportamiento actual exacto. Desactivación:
   `SOUNDDS_SPOTIFY_METADATOS=0`. Detalle/estrés local:
   `docs/2026-12-28-SPOTIFY-METADATOS-ESTRES.md`.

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
6. **Android Auto (Estela)** — los botones +/− hacen de siguiente/anterior
   en vez de volumen; pendiente de resolver y de su prueba.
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
