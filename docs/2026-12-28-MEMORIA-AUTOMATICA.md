# Memòria de cançons automàtica — 5.0.9 (28/12/2026)

Decisión de Albert: activada por defecto para todo el mundo; desactivarla
solo expresamente en Configuración. Texto ca: «Memòria de cançons
automàtica. Pot ocupar fins a 500 MB d’espai en el dispositiu. Si la
desactives, les cançons poden trigar més a reproduir-se.» Equivalente es.

## Diseño seguro

- Canción ENTERA (no primeros segundos: un blob parcial no se puede
  reproducir de forma continua sin MSE y arriesgaría cortes).
- Guardado en segundo plano 15 s DESPUÉS de arrancar; si la precarga ya
  bajó el audio entero, se persiste sin red extra. Se aborta al cambiar
  de canción; respeta sin conexión y ahorro de datos; máximo 30 MB/canción.
- IndexedDB v2, almacén `memoria` SEPARADO de `canciones` (manuales):
  la evicción LRU de 500 MB nunca borra descargas manuales.
- Clave canónica ISRC si existe; si no, id o fuente:id_externo.
- Cuota iOS/Safari: si `put` falla por cuota, evicta la mitad más vieja
  y reintenta una sola vez; si persiste, se rinde en silencio.
- Desactivar borra la memoria automática; las manuales quedan.

## Tiempos medidos en local (sin hipótesis)

Resolver simulado de 300 ms, mediana:

- Base antes del cambio (miss manual + resolver, n=30): 301,71 ms.
- Primera con memoria (miss memoria + resolver, n=15): 301,75 ms.
- Repetición desde memoria (hit, sin resolver, n=30): 1,08 ms.

Prueba: `node tests/test_memoria_automatica.js` (default ON, LRU,
separación manual, ISRC, toggle, cuota, textos ca/es, tiempos).

## Pendiente

Veredicto real de Albert en iPhone y repetición al día siguiente.
Safari puede liberar almacenamiento web si falta espacio: la memoria es
una aceleración, no una garantía; las descargas manuales siguen ahí.
