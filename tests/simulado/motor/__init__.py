"""Motor SIMULADO para las pruebas automáticas de SoundDS.

SoundDS lo usa cuando se arranca con SOUNDDS_MOTOR_SIMULADO apuntando a esta
carpeta. Sirve respuestas fijas, sin tocar la red: así la suite de pruebas no
depende de que internet funcione ni de lo que devuelva hoy YouTube o Deezer.

No se usa en producción. Es la misma técnica que un doble de pruebas.
"""

# ---- MOTOR SUPERPUESTO (arreglo 21/11/2026) ----
# Este paquete cubre `fuentes` y `recomendador` con respuestas fijas, pero el
# servidor también importa `motor.auth_externo`, `motor.auth_google` y
# `motor.auth_microsoft` (OAuth, versión 0.24.3), que aquí no están: con
# SOUNDDS_MOTOR_SIMULADO puesto, `import motor` caía en ESTA carpeta y el
# servidor no arrancaba (ModuleNotFoundError). Añadiendo el motor real al
# __path__, los módulos que aquí no existen los sirve el motor de verdad:
# las pruebas siguen usando el doble y el arranque vuelve a funcionar.
import os as _os
_AQUI = _os.path.dirname(_os.path.abspath(__file__))       # tests/simulado/motor
_RAIZ = _os.path.abspath(_os.path.join(_AQUI, "..", "..", ".."))   # soundds/
__path__.append(_os.path.join(_RAIZ, "motor"))
