# SoundDS TV — traspaso al agente de Ara (presentadores 3D)

## Qué va en este paquete
- `tv.html`, `tv.js`, `tv3d.js` — la página de la tele y los juegos.
- `presentador-1.glb` (azul marino/dorado), `presentador-4.glb` (crema/turquesa).
- Las voces ya están verificadas una a una (ca/es) y NO se tocan.

## Cómo está integrado ahora (tv3d.js)
- Three.js r160 por CDN (importmap) + GLTFLoader. Carga diferida: los dos
  GLB se cargan la primera vez que se abre un juego (8 MB antes; 2,3 MB ahora).
- Lienzo 300x390 abajo a la izquierda en la pantalla de juego, fondo
  transparente con resplandor de plató. Cámara fov 36, posición
  (0, 1.5, 4.6), lookAt (0, 1.28, 0). Zoom CSS x1.07 al celebrar.
- API para tv.js: `p3dCargar()`, `p3dCambiar(1|4)`, `p3dHablar(anim)`,
  `p3dIdle()`. Presentador 1 en cançó/artista/dècada/anunci/llista/original;
  el 4 en bingo/ruleta/siguiente/relámpago.
- Voz: UN solo elemento `<audio id="voz-audio">`. Web Audio
  MediaElementSource → AnalyserNode. Cada frame: RMS suavizado
  (`amp = amp*0.6 + rms*0.4`) y `Jaw.rotation.x = baseX + min(0.35, amp*2.2)`
  DESPUÉS de `mixer.update()` (baseX ≈ -0.59 medido).
- Animaciones: durante la frase `present` (o `celebrate`/`dance`/`wave`
  según la frase); al acabar, `idle`. Nombres en los GLB: idle, present,
  talk, celebrate, clap, dance, wave, point, thumbs_up, bow, laugh, think.

## Lo que pedimos rehacer allí (en los modelos)
1. **Microfono al revés**: en pantalla el micro de la mano derecha apunta
   hacia abajo/atrás y no parece que el presentador hable con él. Arreglar
   la orientación/pivote del nodo `Microfono` en origen. Ideal: al hablar,
   el micro queda cerca de la boca sin tapar la cara.
2. **Sincronía labial visible**: la mandíbula se mueve, pero se nota poco a
   distancia de tele. Sin morphs faciales (los de la primera exportación
   venían rotos y se han quitado); si se puede, devolver morphs de boca
   válidos y probarlos en three.js r160.
3. **Encuadre consistente**: dejar los dos modelos con la misma altura,
   pies en y=0, mirando a +Z, raíz quieta (sin translation de cadera).
   Ahora el encuadre está ajustado a mano y la cabeza casi toca arriba.
4. **Rendimiento**: que la carga de los dos modelos + texturas sea rápida
   en una TV/FireTV (objetivo <1,5 MB por modelo, texturas ≤1024).
5. Validar en three.js r160 (GLTFLoader) sin errores de consola.

## Portadas de los juegos (generar imágenes)
Faltan fotos de verdad para 8 juegos (ahora hay SVG provisionales).
Mismo estilo que las que ya hay (`portada-endevina-canso.jpg`,
`portada-endevina-anunci.jpg`, `portada-karaoke.jpg`): foto colorida de
escenario musical, paisaje 720x480, sin texto, JPG de menos de 120 KB.
Nombres exactos en `tv/img/`:
- `portada-artista.jpg` — cantante con micro en escenario
- `portada-decada.jpg` — vinilos retro con neón
- `portada-bingo.jpg` — cartón de bingo y bolas de colores
- `portada-ruleta.jpg` — ruleta luminosa con giradiscos en el centro
- `portada-siguiente.jpg` — frase de canción brillando, estilo karaoke
- `portada-lista.jpg` — listas de reproducción, una destacada
- `portada-original.jpg` — dos giradiscos enfrentados con intercambio
- `portada-relampago.jpg` — rayo dorado eléctrico sobre fondo oscuro
Al llegar, se cambia la tarjeta de `.svg` a `.jpg` (una línea por juego).

## Al volver
- GLB nuevos con los mismos nombres `presentador-1.glb` / `presentador-4.glb`
  en `tv/3d/`: entran sin tocar código.
- Si cambian nombres de animaciones o de huesos, avisar: se ajusta tv3d.js.

## Juegos de la tele (para contexto)
Endevina la cançó, l'artista, la dècada, l'anunci, la línia següent (letra),
de quina llista és, original o versió, mode llampec, bingo musical,
ruleta de listas y karaoke. Los clips suenan desde el medio de la canción
(30-55%) con voz del presentador antes de la música.
