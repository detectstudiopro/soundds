"""SoundDS — capa de integración con la IA central (FreeLLMAPI / orquestador).

Esta capa es OPCIONAL: si la IA central no está disponible, no responde,
devuelve datos inválidos o agota cuota, el motor convencional toma el control
sin que el usuario lo note. Experience nunca se detiene por culpa de la IA.

No crea un segundo gestor de proveedores ni un catálogo paralelo de modelos.
Solo interpreta peticiones del usuario y devuelve una intención estructurada
que SoundDS puede validar antes de usarla.

La intención devuelta incluye:
  - actividad: actividad Experience detectada (o "ninguna")
  - energia: "mas", "menos", "misma" o None
  - novedad: "mas", "menos", "misma" o None
  - repeticion: "mas", "menos", "misma" o None
  - estilo: "mas_de_mi_estilo", "cambiar_un_poco" o None
  - exclusiones: lista de artistas/géneros a evitar
  - confianza: 0.0 a 1.0
"""

import json
import os
import time
import urllib.error
import urllib.request

# Timeout corto: si la IA tarda, mejor usar el motor convencional.
TIMEOUT_SEGUNDOS = 3

# Endpoint de la IA central (configurable por variable de entorno).
# Si no se configura, la IA se considera no disponible y se usa el motor
# convencional directamente.
IA_ENDPOINT = os.environ.get("SOUNDDS_IA_ENDPOINT") or ""


class RespuestaIA:
    """Resultado de la interpretación de la IA central."""

    def __init__(self, valida, confianza=0.0, intencion=None, error=None,
                 fuente="ia_central"):
        self.valida = valida          # ¿Se pudo interpretar algo útil?
        self.confianza = confianza    # 0.0 a 1.0
        self.intencion = intencion or {}  # dict con la intención estructurada
        self.error = error            # mensaje de error, si lo hubo
        self.fuente = fuente          # "ia_central" o "fallback"


class IACentral:
    """Cliente de la IA central (FreeLLMAPI / orquestador)."""

    def __init__(self):
        self.disponible = bool(IA_ENDPOINT)
        self._ultimo_error = None
        self._ultima_consulta = 0.0

    def interpretar(self, peticion, contexto=None):
        """Interpreta una petición del usuario usando la IA central.

        Devuelve RespuestaIA. Si la IA no está disponible o falla, devuelve
        RespuestaIA con valida=False para que el llamante use el motor
        convencional.
        """
        if not self.disponible:
            return RespuestaIA(False, 0.0, {},
                               "IA central no configurada", "sin_configurar")

        # Evitar saturar la IA: mínimo 1 segundo entre consultas.
        ahora = time.time()
        if ahora - self._ultima_consulta < 1.0:
            return RespuestaIA(False, 0.0, {},
                               "IA central: demasiadas consultas", "rate_limit")

        self._ultima_consulta = ahora

        try:
            payload = {
                "peticion": peticion,
                "contexto": contexto or {},
                "idioma": "es",
            }
            datos = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                IA_ENDPOINT,
                data=datos,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=TIMEOUT_SEGUNDOS) as r:
                cuerpo = r.read().decode("utf-8")
            resultado = json.loads(cuerpo)
            return validar_resultado(resultado)
        except Exception as e:
            self._ultimo_error = str(e)
            return RespuestaIA(False, 0.0, {},
                               f"IA central no disponible: {e}", "error")

    def validar_resultado(self, resultado):
        return validar_resultado(resultado)

    def _validar_resultado(self, resultado):
        """Valida que la respuesta de la IA tenga la estructura esperada.

        Nunca acepta datos inventados: solo claves conocidas y valores
        dentro del conjunto permitido.
        """
        if not isinstance(resultado, dict):
            return RespuestaIA(False, 0.0, {},
                               "Respuesta de IA no es un objeto", "invalido")

        intencion = {}
        valida = False

        # ---- actividad ----
        actividad = resultado.get("actividad") or "ninguna"
        actividades_validas = ("ninguna", "estudio", "deporte", "viaje",
                               "relax", "fiesta", "concentracion")
        if actividad in actividades_validas:
            intencion["actividad"] = actividad
            valida = True

        # ---- energía ----
        energia = resultado.get("energia")
        energias_validas = ("mas", "menos", "misma")
        if energia in energias_validas:
            intencion["energia"] = energia
            valida = True

        # ---- novedad ----
        novedad = resultado.get("novedad")
        novedades_validas = ("mas", "menos", "misma")
        if novedad in novedades_validas:
            intencion["novedad"] = novedad
            valida = True

        # ---- repetición ----
        repeticion = resultado.get("repeticion")
        repeticiones_validas = ("mas", "menos", "misma")
        if repeticion in repeticiones_validas:
            intencion["repeticion"] = repeticion
            valida = True

        # ---- estilo ----
        estilo = resultado.get("estilo")
        estilos_validos = ("mas_de_mi_estilo", "cambiar_un_poco")
        if estilo in estilos_validos:
            intencion["estilo"] = estilo
            valida = True

        # ---- géneros pedidos expreso («música latina para una fiesta») ----
        generos = resultado.get("generos")
        if isinstance(generos, list) and generos:
            intencion["generos"] = [str(g)[:30] for g in generos[:3]]

        # ---- exclusiones ----
        exclusiones = resultado.get("exclusiones")
        if isinstance(exclusiones, list):
            intencion["exclusiones"] = [str(e)[:40] for e in exclusiones[:10]]

        # ---- confianza ----
        confianza = resultado.get("confianza")
        if isinstance(confianza, (int, float)):
            confianza = max(0.0, min(1.0, float(confianza)))
        else:
            confianza = 0.5 if valida else 0.0

        return RespuestaIA(valida, confianza, intencion,
                           None if valida else "IA no interpretó nada útil",
                           "ia_central")


def validar_resultado(resultado):
    """Valida que la respuesta tenga la estructura esperada.

    Nunca acepta datos inventados: solo claves conocidas y valores dentro del
    conjunto permitido. La comparten IA central y el ORQUESTADOR: si un
    modelo devuelve algo fuera de la lista, se descifica entero.
    """
    if not isinstance(resultado, dict):
        return RespuestaIA(False, 0.0, {}, "Respuesta no es un objeto",
                           "invalido")

    intencion = {}
    valida = False

    # La actividad por omisión es «ninguna», pero eso NO cuenta como que la
    # IA haya dicho algo: si viene sin esa clave, se rellena y ya está. Antes
    # cualquier objeto (incluso vacío) salía como intención válida con
    # confianza 0,5, y la app anunciaba «IA usada» cuando la IA no había
    # servido para nada (11/12/2026).
    actividad = resultado.get("actividad")
    if actividad is None:
        actividad = "ninguna"
    if actividad in ("ninguna", "estudio", "deporte", "viaje", "relax",
                     "fiesta", "concentracion"):
        intencion["actividad"] = actividad
        if resultado.get("actividad"):
            valida = True

    for clave, valores in (("energia", ("mas", "menos", "misma")),
                           ("novedad", ("mas", "menos", "misma")),
                           ("repeticion", ("mas", "menos", "misma"))):
        v = resultado.get(clave)
        if v in valores:
            intencion[clave] = v
            valida = True

    estilo = resultado.get("estilo")
    if estilo in ("mas_de_mi_estilo", "cambiar_un_poco"):
        intencion["estilo"] = estilo
        valida = True

    exclusiones = resultado.get("exclusiones")
    if isinstance(exclusiones, list):
        intencion["exclusiones"] = [str(e)[:40] for e in exclusiones[:10]]

    confianza = resultado.get("confianza")
    if isinstance(confianza, (int, float)) and not isinstance(confianza, bool):
        confianza = max(0.0, min(1.0, float(confianza)))
    else:
        confianza = 0.5 if valida else 0.0

    return RespuestaIA(valida, confianza, intencion,
                       None if valida else "no interpretó nada útil",
                       "ia_central")


# Instancia compartida (singleton ligero).
ia_central = IACentral()


def interpretar_peticion(peticion, contexto=None):
    """Punto de entrada único para interpretar una petición del usuario.

    Intenta la IA central primero. Si falla o no está disponible, devuelve
    una intención vacía para que el motor convencional decida por su cuenta.
    """
    return ia_central.interpretar(peticion, contexto)
