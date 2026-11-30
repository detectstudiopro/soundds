"""Motor de SoundDS: búsqueda, identificación y resolución de fuentes.

Módulos:
    fuentes — proveedores de búsqueda y resolución (YouTube, Deezer, iTunes,
              MusicBrainz, Internet Archive y la música local de la familia).

No descarga nada por su cuenta y no guarda nada: eso es del servidor y del
cliente. SoundDS mantiene separadas cuatro operaciones: BUSCAR, REPRODUCIR,
GUARDAR (solo metadatos y referencias) y DESCARGAR (voluntaria, en el
dispositivo).
"""