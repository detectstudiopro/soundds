"""SoundDS — ORQUESTADOR de IA (3.0.0).

Varios proveedores, uno detrás de otro, para que la app no se quede nunca sin
IA: si uno se pasa de cuota, se cae o tarda, se prueba el siguiente. Si
fallan TODOS, el motor convencional (tempo, genero, historial) sigue
eligiendo la música y quien escucha no se entera de nada.

Dos reglas de oro, que son las que hacen que esto no sea un adorno:

  1. LA IA NUNCA DA CANCIONES NI DATOS. Solo devuelve una INTENCIÓN
     (energía, novedad, repetición, estilo, qué evitar) que se valida contra
     una lista cerrada. Lo que suena después sale de lo que SoundDS ha MEDIDO.
  2. LAS CLAVES NO ESTÁN AQUÍ. Se leen del entorno (variables del panel) y
     nunca se escriben en ficheros, paquetes ni registros.

Los proveedores se configuran por variables de entorno, TODOS con el mismo
formato (compatible con OpenAI /chat/completions), así que añadir uno es
añadir una línea en el panel:

    SOUNDDS_IA_PROVEEDORES=freellmapi,groq,nvidia,freeinference,runcomputer,vireonix

    SOUNDDS_IA_URL_groq=https://api.groq.com/openai/v1
    SOUNDDS_IA_CLAVE_groq=gsk_...
    SOUNDDS_IA_MODELO_groq=llama-3.3-70b-versatile      (opcional)

Los tres primeros (groq, nvidia, freeinference) y freellmapi traen URL por
omisión: de esos solo hace falta la CLAVE. De los demás, la URL.
"""

import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from motor.ia_central import RespuestaIA, validar_resultado

# Tiempo de espera por proveedor. Era 8 s y era POCO: FreeLLMAPI hace
# «fallback» entre modelos de Google y una respuesta buena tardó 26 s —
# SoundDS la cancelaba a mitad y el aviso decía «IA no disponible»
# (log del router: «client disconnected mid-attempt», 11/12/2026).
# Ahora 30 s, configurable por variable de entorno.
TIMEOUT = int(os.environ.get("SOUNDDS_IA_TIMEOUT") or 30)
# Como mínimo este intervalo entre llamadas, se ponga como se ponga.
MINIMO_ENTRE_LLAMADAS = 0.8
# Un proveedor que ha fallado se deja descansando este rato antes de volver
# a probarlo (así no se gasta el tiempo esperando a uno que está caído).
DESCANSO_FALLO = 45

# Proveedores conocidos: URL y modelo por omisión. Quitar a ALBERT de tener
# que escribir nada más que la clave. Cualquier otro proveedor funciona
# igual: se le pone su URL (y su modelo, si no es el que se usa por defecto).
CONOCIDOS = {
    # FreeLLMAPI: el proxy que ya corre en el contenedor (lo arranca SkateDS),
    # en 127.0.0.1:31415 y con la API compatible con OpenAI. Es el ÚNICO sitio
    # con claves de proveedores: SoundDS solo le habla a él.
    "freellmapi": {"url": "http://127.0.0.1:31415/v1", "modelo": "auto", "timeout": 75},
    "groq": {
        "url": "https://api.groq.com/openai/v1",
        "modelo": "llama-3.3-70b-versatile",
    },
    "nvidia": {
        "url": "https://integrate.api.nvidia.com/v1",
        "modelo": "meta/llama-3.1-8b-instruct",
    },
    "freeinference": {"url": "https://freeinference.org/v1", "modelo": "glm-5.3"},
}

# El encargo que se le hace a la IA. Va en español, pide JSON CERrado y con
# los valores permitidos: cuanto más estricto, menos se inventa.
_PLANTILLA = """Eres el asistente de SoundDS, una app de música. Traduces lo que \
pide una persona a un plan de reparto de música. NO recomiendas canciones ni \
artistas: solo describes la INTENCIÓN.

Responde SOLO con un objeto JSON, sin texto alrededor, con estas claves \
(sáltate las que no apliquen):
  actividad: una de ninguna, estudio, deporte, viaje, relax, fiesta, concentracion
  energia: mas | menos | misma
  novedad: mas | menos | misma
  repeticion: mas | menos | misma
  estilo: mas_de_mi_estilo | cambiar_un_poco
  generos: lista de géneros que PIDE expreso (máximo 3; vacía si no pide ninguno)
  exclusiones: lista de artistas o géneros que NO quiere (máximo 5)
  confianza: número de 0.0 a 1.0

Contexto: actividad elegida {actividad}. Petición: {peticion}"""


class Proveedor:
    """Un proveedor de IA, con su URL, su clave y su modelo."""

    def __init__(self, nombre, url, clave, modelo, timeout=None):
        self.nombre = nombre
        self.url = url
        self.clave = clave
        self.modelo = modelo
        self.timeout = timeout  # segundos; None = el global (TIMEOUT)
        self.fallo_en = 0.0  # cuándo falló por última vez
        self.fallos = 0  # caídas seguidas
        self.aciertos = 0
        self.descansando_hasta = 0.0

    def listo(self):
        """¿Se le puede probar ahora?"""
        return bool(self.url and self.clave) and time.time() >= self.descansando_hasta

    def marcar_fallo(self):
        self.fallos += 1
        self.fallo_en = time.time()
        # Descanso creciente: 45 s, 90 s, 180 s… hasta 10 minutos.
        self.descansando_hasta = time.time() + min(
            600, DESCANSO_FALLO * (2 ** min(self.fallos - 1, 4))
        )

    def marcar_acierto(self):
        self.aciertos += 1
        self.fallos = 0
        self.fallo_en = 0.0
        self.descansando_hasta = 0.0

    def __repr__(self):  # para depurar sin enseñar la clave
        return "<IA %s %s>" % (self.nombre, "con clave" if self.clave else "SIN clave")


class Orquestador:
    """Reparte la consulta entre los proveedores configurados."""

    def __init__(self, proveedores=None):
        self.proveedores = proveedores if proveedores is not None else self._de_todo()
        self._ultima_llamada = 0.0
        self._cerrojo = threading.Lock()
        self._orden_pegado = []  # el último que funcionó, el primero

    # ---------- configuración ----------
    def recargar(self):
        """Vuelve a leer los proveedores SIN reiniciar el contenedor.

        Las claves se guardan desde el panel de administración de la propia
        app (como las del correo), en `datos/ia.json`, fuera del repositorio
        y fuera del paquete de despliegue. Así se pueden cambiar, probar y
        desactivar en caliente, sin tocar el panel del hosting ni exponer
        ninguna clave."""
        self.proveedores = self._de_todo()
        self._orden_pegado = []
        return self.proveedores

    @staticmethod
    def _del_fichero():
        """Los proveedores guardados en datos/ia.json (si está).

        Formato:
            {"orden": ["groq", "nvidia", ...],
             "proveedores": {"groq": {"url": "...", "modelo": "...",
                                      "clave": "..."}}}
        El fichero no existe de fábrica: si no está, no hay nada que leer.
        """
        ruta = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "datos",
            "ia.json",
        )
        try:
            with open(ruta, encoding="utf-8") as f:
                datos = json.load(f)
        except Exception:
            return []
        provs = datos.get("proveedores") or {}
        orden = datos.get("orden") or list(provs.keys())
        fuera = []
        for nombre in orden:
            p = provs.get(nombre)
            if not isinstance(p, dict):
                continue
            n = str(nombre).lower()
            conocido = CONOCIDOS.get(n, {})
            url = (p.get("url") or conocido.get("url") or "").strip()
            clave = (p.get("clave") or "").strip()
            modelo = (p.get("modelo") or conocido.get("modelo") or "auto").strip()
            if url and clave:
                tpo = p.get("timeout") or conocido.get("timeout")
                fuera.append(
                    Proveedor(
                        n,
                        url,
                        clave,
                        modelo,
                        int(tpo) if tpo and str(tpo).isdigit() else None,
                    )
                )
        return fuera

    @classmethod
    def _de_todo(cls):
        """Fichero primero, entorno después: las claves se gestionan en la
        app; las variables del panel siguen valiendo para quien las tenga."""
        try:
            fichero = cls._del_fichero()
        except Exception:
            fichero = []
        if fichero:
            return fichero
        return cls._del_entorno()

    @staticmethod
    def _del_entorno():
        """Lee los proveedores del entorno. Los que falten, se ignoran."""
        nombres = [
            x.strip()
            for x in (os.environ.get("SOUNDDS_IA_PROVEEDORES") or "").split(",")
            if x.strip()
        ]
        if not nombres:
            # Sin configurar: se miran los conocidos por si hay clave suelta.
            nombres = list(CONOCIDOS)
        fuera = []
        for nombre in nombres:
            n = nombre.lower()
            conocido = CONOCIDOS.get(n, {})
            url = (
                os.environ.get("SOUNDDS_IA_URL_" + n)
                or os.environ.get("SOUNDDS_IA_URL_" + nombre)
                or conocido.get("url")
                or ""
            )
            clave = (
                os.environ.get("SOUNDDS_IA_CLAVE_" + n)
                or os.environ.get("SOUNDDS_IA_CLAVE_" + nombre)
                or ""
            )
            modelo = (
                os.environ.get("SOUNDDS_IA_MODELO_" + n)
                or os.environ.get("SOUNDDS_IA_MODELO_" + nombre)
                or conocido.get("modelo")
                or "auto"
            )
            if url and clave:
                fuera.append(Proveedor(n, url, clave, modelo))
        return fuera

    @property
    def disponible(self):
        return bool(self.proveedores)

    def estado(self):
        """Cómo están, para el panel de administración. Sin claves, claro."""
        return {
            "disponible": self.disponible,
            "proveedores": [
                {
                    "nombre": p.nombre,
                    "listo": p.listo(),
                    "aciertos": p.aciertos,
                    "fallos": p.fallos,
                    "modelo": p.modelo,
                    "descansa": max(0, round(p.descansando_hasta - time.time())),
                }
                for p in self.proveedores
            ],
        }

    # ---------- la consulta ----------
    def interpretar(self, peticion, contexto=None):
        if not self.disponible or not str(peticion or "").strip():
            return RespuestaIA(
                False, 0.0, {}, "orquestador sin proveedores", "orquestador"
            )

        with self._cerrojo:
            espera = MINIMO_ENTRE_LLAMADAS - (time.time() - self._ultima_llamada)
            if espera > 0:
                time.sleep(espera)
            self._ultima_llamada = time.time()

        # El último que funcionó se prueba el primero: no se gasta tiempo
        # repasando la lista entera cada vez.
        orden = [p for p in self._orden_pegado if p in self.proveedores] + [
            p for p in self.proveedores if p not in self._orden_pegado
        ]

        motivos = []
        for p in orden:
            if not p.listo():
                motivos.append("%s: descansando" % p.nombre)
                continue
            try:
                texto = self._llamar(p, peticion, contexto)
                if not texto:
                    motivos.append("%s: respuesta vacía" % p.nombre)
                    p.marcar_fallo()
                    continue
                datos = self._json_del_texto(texto)
                if datos is None:
                    datos = self._intencion_del_texto(texto)
                    if datos is not None:
                        print(
                            "[IA] %s: JSON roto, intención recuperada a "
                            "pelillo" % p.nombre
                        )
                if datos is None:
                    motivos.append("%s: no venía JSON" % p.nombre)
                    print(
                        "[IA] %s respondió algo que no se entiende: %s"
                        % (p.nombre, (texto or "")[:200])
                    )
                    p.marcar_fallo()
                    continue
                r = validar_resultado(datos)
                if not r.valida:
                    motivos.append("%s: intención no válida" % p.nombre)
                    p.marcar_fallo()
                    continue
                p.marcar_acierto()
                if p in self._orden_pegado:
                    self._orden_pegado.remove(p)
                self._orden_pegado.insert(0, p)
                r.fuente = p.nombre
                return r
            except Exception as e:
                motivos.append("%s: %s" % (p.nombre, str(e)[:60]))
                p.marcar_fallo()
        return RespuestaIA(
            False, 0.0, {}, "todos fallaron → " + "; ".join(motivos[:4]), "orquestador"
        )

    # ---------- llamada a un proveedor ----------
    def _llamar(self, p, peticion, contexto):
        url = p.url.rstrip("/")
        if not url.endswith("/chat/completions"):
            url += "/chat/completions"
        prompt = _PLANTILLA.format(
            actividad=(contexto or {}).get("actividad") or "ninguna",
            peticion=str(peticion)[:400],
        )
        cuerpo = {
            "model": p.modelo,
            "messages": [
                {
                    "role": "system",
                    "content": "Eres un extractor de intenciones. Respondes solo JSON.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 300,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(cuerpo).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + p.clave,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=p.timeout or TIMEOUT) as r:
            datos = json.loads(r.read().decode("utf-8"))
        # Formato OpenAI: choices[0].message.content
        opciones = datos.get("choices") or []
        if not opciones:
            return ""
        mensaje = opciones[0].get("message") or {}
        return mensaje.get("content") or ""

    def completar(self, sistema, usuario, max_tokens=800):
        """Charla libre con la misma cadena de proveedores (traducir la
        letra, etc.): devuelve el texto del modelo que responda, o '' si
        nadie responde. Nunca lanza."""
        if not self.disponible or not str(usuario or "").strip():
            return ""
        with self._cerrojo:
            espera = MINIMO_ENTRE_LLAMADAS - (time.time() - self._ultima_llamada)
            if espera > 0:
                time.sleep(espera)
            self._ultima_llamada = time.time()
        orden = [p for p in self._orden_pegado if p in self.proveedores] + [
            p for p in self.proveedores if p not in self._orden_pegado
        ]
        for p in orden:
            if not p.listo():
                continue
            try:
                texto = self._llamar_libre(p, sistema, usuario, max_tokens)
                if texto:
                    p.marcar_acierto()
                    if p in self._orden_pegado:
                        self._orden_pegado.remove(p)
                    self._orden_pegado.insert(0, p)
                    return texto
                p.marcar_fallo()
            except Exception:
                p.marcar_fallo()
        return ""

    def _llamar_libre(self, p, sistema, usuario, max_tokens):
        url = p.url.rstrip("/")
        if not url.endswith("/chat/completions"):
            url += "/chat/completions"
        cuerpo = {
            "model": p.modelo,
            "messages": [
                {"role": "system", "content": sistema},
                {"role": "user", "content": str(usuario)[:6000]},
            ],
            "temperature": 0.2,
            "max_tokens": int(max_tokens or 800),
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(cuerpo).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + p.clave,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=p.timeout or TIMEOUT) as r:
            datos = json.loads(r.read().decode("utf-8"))
        opciones = datos.get("choices") or []
        if not opciones:
            return ""
        mensaje = opciones[0].get("message") or {}
        return mensaje.get("content") or ""

    @staticmethod
    def _intencion_del_texto(texto):
        """Plan B: sacar la intención a pelillo, sin JSON limpio.

        Los modelos pequeños rodean el JSON de explicaciones, se olvidan de
        una comilla o meten una coma de más. En vez de rendirse («no venía
        JSON»), se buscan las claves UNA POR UNA con su valor. Si hay al
        menos una válida, se valida el conjunto con la norma de siempre.
        """
        t = texto or ""
        fuera = {}
        for clave, patron in (
            ("actividad", r'"actividad"\s*:\s*"([a-z_]+)"'),
            ("energia", r'"energia"\s*:\s*"([a-z]+)"'),
            ("novedad", r'"novedad"\s*:\s*"([a-z]+)"'),
            ("repeticion", r'"repeticion"\s*:\s*"([a-z]+)"'),
            ("estilo", r'"estilo"\s*:\s*"([a-z_]+)"'),
            ("confianza", r'"confianza"\s*:\s*([0-9.]+)'),
        ):
            m = re.search(patron, t, re.I)
            if m:
                fuera[clave] = m.group(1)
        m = re.search(r'"exclusiones"\s*:\s*\[([^\]]*)\]', t)
        if m:
            fuera["exclusiones"] = re.findall(r'"([^"]+)"', m.group(1))
        m = re.search(r'"generos"\s*:\s*\[([^\]]*)\]', t)
        if m:
            fuera["generos"] = re.findall(r'"([^"]+)"', m.group(1))
        return fuera or None

    @staticmethod
    def _json_del_texto(texto):
        """Saca el JSON de la respuesta, incluso si viene con texto alrededor
        o dentro de una valla ```json."""
        t = (texto or "").strip()
        if t.startswith("```"):
            t = t.split("\n", 1)[1] if "\n" in t else t[3:]
            if t.endswith("```"):
                t = t[:-3]
            t = t.strip()
            if t.lower().startswith("json"):
                t = t[4:].strip()
        if not t.startswith("{"):
            i = t.find("{")
            j = t.rfind("}")
            if i < 0 or j <= i:
                return None
            t = t[i : j + 1]
        try:
            return json.loads(t)
        except Exception:
            return None


# Instancia compartida: se lee el entorno UNA vez (cambiar las variables
# pide reiniciar el contenedor, como el resto de la configuración).
orquestador = Orquestador()


def completar_ia(sistema, usuario, max_tokens=800):
    """Charla libre (traducir, resumir…): texto o '' si nadie responde."""
    try:
        return orquestador.completar(sistema, usuario, max_tokens)
    except Exception:
        return ""


def interpretar(peticion, contexto=None):
    """Punto de entrada único. NUNCA lanza: si algo va mal, intención vacía
    y que el motor convencional decida."""
    try:
        return orquestador.interpretar(peticion, contexto)
    except Exception as e:
        return RespuestaIA(False, 0.0, {}, "orquestador: " + str(e)[:80], "orquestador")
