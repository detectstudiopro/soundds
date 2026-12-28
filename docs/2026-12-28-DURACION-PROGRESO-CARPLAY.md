# Duración/progreso/CarPlay — 5.0.10 (28/12/2026)
Albert: canción suena, barra fija 5:20/7:42 un rato; CarPlay al acabar a cero.
Causa: primera estimación de duración quedaba fijada para siempre y
timeupdate/currentTime puede congelarse en iOS aunque suena; MediaSession
prefería duración de ficha aunque el audio real difiriera mucho.
Arreglo: corrección grande de duración se acepta y republica; si ficha y
audio difieren >10%/10s manda audio real; watchdog 500ms repinta con
posición visible extrapolada si currentTime se congela; progreso/tiempo
capados a duración; ended publica posición=duración en pausa, nunca cero.
Pruebas: tests/test_duracion_progreso.js + test_media_session.js.
Pendiente veredicto real Albert iPhone/CarPlay.
