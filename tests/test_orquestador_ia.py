"""Pruebas del ORQUESTADOR DE IA (3.0.0).

La idea: varios proveedores, uno detrás de otro, para no quedarse sin IA; y si
fallan todos, el motor convencional sigue eligiendo música sin que se note.

Estas pruebas montan proveedores DE MENTIRA que hablan HTTP de verdad
(`http.server` en un puerto libre), así se comprueba la cadena entera: la
llamada, el JSON que se manda, el parseo de la respuesta (con y sin valla
```json), la validación contra la lista cerrada de valores, el reparto entre
proveedores cuando uno se queda sin cuota y el descanso del que falla.

Uso: python3 tests/test_orquestador_ia.py   (también lo corre la suite)
"""

import json
import os
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor import orquestador_ia as O  # noqa: E402
from motor.ia_central import validar_resultado  # noqa: E402


def _servidor(respuesta=None, estado=200, dormir=0, contenido=None,
             grabar_cabeceras=None):
    """Un proveedor falso de verdad: HTTP en un puerto libre.

    `estado` permite fingir un fallo (429 = sin cuota, 500 = caído), que es
    justo lo que hace que el orquestador tenga que pasar al siguiente.
    Devuelve (servidor, url_base, vistos): `vistos` guarda lo que ha llegado,
    para comprobar el encargo que se le manda a la IA.
    """
    respuesta = respuesta or {
        "actividad": "estudio",
        "energia": "menos",
        "confianza": 0.9,
    }
    vistos = []

    class Sirviente(BaseHTTPRequestHandler):
        def do_POST(self):
            cuerpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                vistos.append(json.loads(cuerpo))
            except Exception:
                vistos.append({})
            if grabar_cabeceras is not None:
                grabar_cabeceras.append(self.headers.get("authorization"))
            if dormir:
                time.sleep(dormir)
            if estado != 200:
                self.send_response(estado)
                self.end_headers()
                self.wfile.write(b'{"error": "sin cuota"}')
                return
            texto = contenido if contenido is not None else json.dumps(
                respuesta, ensure_ascii=False)
            salida = {"choices": [{"message": {"content": texto}}]}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(salida).encode("utf-8"))

        def log_message(self, *a):  # silencioso
            pass

    srv = HTTPServer(("127.0.0.1", 0), Sirviente)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d/v1" % srv.server_address[1], vistos


class PruebasOrquestador(unittest.TestCase):
    def setUp(self):
        self.srv, self.url, self.vistos = _servidor()
        self.srvs = [self.srv]

    def tearDown(self):
        for s in self.srvs:
            s.shutdown()
            s.server_close()

    def proveedor(self, nombre="local", url=None):
        return O.Proveedor(nombre, url or self.url, "clave-falsa", "modelo-falso")

    def otro_servidor(self, respuesta=None, estado=200):
        srv, url, vistos = _servidor(respuesta, estado)
        self.srvs.append(srv)
        return url, vistos

    # -------------------------------------------------------------- básico
    def test_llama_y_devuelve_intencion_valida(self):
        o = O.Orquestador([self.proveedor()])
        r = o.interpretar("algo tranquilo para estudiar", {"actividad": "ninguna"})
        self.assertTrue(r.valida)
        self.assertEqual(r.intencion["actividad"], "estudio")
        self.assertEqual(r.fuente, "local")

    def test_manda_la_peticion_y_solo_la_actividad(self):
        """A la IA no se le manda nada personal: ni el nombre de la cuenta."""
        o = O.Orquestador([self.proveedor()])
        o.interpretar("rock de los 80", {"actividad": "deporte"})
        self.assertTrue(self.vistos)
        msgs = self.vistos[-1]["messages"]
        texto = " ".join(m["content"] for m in msgs)
        self.assertIn("rock de los 80", texto)
        self.assertIn("deporte", texto)
        self.assertNotIn("albert", texto)

    def test_respuesta_con_json_valido(self):
        o = O.Orquestador([self.proveedor()])
        r = o.interpretar("algo", {"actividad": "ninguna"})
        self.assertEqual(r.intencion["energia"], "menos")

    def test_texto_alrededor_del_json(self):
        """Si el modelo rodea el JSON de texto, se saca igual."""
        self.assertEqual(
            O.Orquestador._json_del_texto('Claro: {"energia":"menos"} listo'),
            {"energia": "menos"},
        )
        self.assertEqual(O.Orquestador._json_del_texto("nada que sacar"), None)
        self.assertEqual(O.Orquestador._json_del_texto("{roto"), None)
        self.assertEqual(O.Orquestador._json_del_texto(""), None)

    def test_json_roto_se_recupera_a_pelillo(self):
        """Modelo que contesta con el JSON mal cerrado: la intención se
        recupera clave a clave en vez de tirar la respuesta."""
        extraido = O.Orquestador._intencion_del_texto(
            '{"actividad": "fiesta", "energia": "mas",, "confianza": 0.8')
        self.assertEqual(extraido["actividad"], "fiesta")
        self.assertEqual(extraido["energia"], "mas")
        r = validar_resultado(extraido)
        self.assertTrue(r.valida)
        self.assertEqual(r.intencion["energia"], "mas")

    def test_texto_plano_sin_json_no_se_inventa(self):
        """Si el modelo contesta en texto libre (sin claves), nada: no se
        inventa una intención a partir de frases."""
        self.assertIsNone(O.Orquestador._intencion_del_texto(
            "El usuario quiere energía menos"))

    def test_valla_json_se_quita(self):
        t = '```json\n{"energia": "mas"}\n```'
        self.assertEqual(O.Orquestador._json_del_texto(t), {"energia": "mas"})

    # ------------------------------------------------------------ reparto
    def test_si_uno_falla_sigue_al_siguiente(self):
        url_malo, _ = self.otro_servidor(estado=429)  # sin cuota
        a = self.proveedor("caido", url_malo)
        b = self.proveedor("vivo", self.url)
        o = O.Orquestador([a, b])
        r = o.interpretar("algo", {"actividad": "ninguna"})
        self.assertTrue(r.valida)
        self.assertEqual(r.fuente, "vivo")
        self.assertGreater(a.fallos, 0)

    def test_el_que_funcionó_va_el_primero_la_proxima_vez(self):
        url_malo, _ = self.otro_servidor(estado=429)
        a = self.proveedor("caido", url_malo)
        b = self.proveedor("vivo", self.url)
        o = O.Orquestador([a, b])
        o.interpretar("algo", {"actividad": "ninguna"})
        orden = [p.nombre for p in o._orden_pegado if p in o.proveedores] + [
            p.nombre for p in o.proveedores if p not in o._orden_pegado
        ]
        self.assertEqual(orden[0], "vivo")

    def test_un_proveedor_caido_descansa(self):
        url_malo, _ = self.otro_servidor(estado=500)
        a = self.proveedor("caido", url_malo)
        o = O.Orquestador([a])
        o.interpretar("algo", {"actividad": "ninguna"})
        self.assertFalse(a.listo())  # descansando tras el fallo
        self.assertGreater(a.descansando_hasta, 0)
        # y no se le vuelve a llamar mientras descansa
        r = o.interpretar("otra vez", {"actividad": "ninguna"})
        self.assertFalse(r.valida)

    def test_si_todos_fallan_no_hay_intencion(self):
        url_malo, _ = self.otro_servidor(estado=429)
        o = O.Orquestador(
            [self.proveedor("x", url_malo), self.proveedor("y", url_malo)]
        )
        r = o.interpretar("algo", {"actividad": "ninguna"})
        self.assertFalse(r.valida)
        self.assertIn("todos fallaron", r.error)

    def test_sin_proveedores_no_revienta(self):
        r = O.Orquestador([]).interpretar("algo", {"actividad": "ninguna"})
        self.assertFalse(r.valida)
        self.assertEqual(r.fuente, "orquestador")

    def test_frase_vacía_no_llama_a_nadie(self):
        o = O.Orquestador([self.proveedor()])
        self.assertFalse(o.interpretar("   ", {}).valida)
        self.assertEqual(self.vistos, [])

    # --------------------------------------------------------- validación
    def test_valores_fuera_de_la_lista_se_descartan(self):
        r = validar_resultado(
            {"actividad": "fiesta", "energia": "muchisimo", "color": "rojo"}
        )
        self.assertTrue(r.valida)
        self.assertNotIn("color", r.intencion)
        self.assertNotIn("energia", r.intencion)  # valor no permitido

    def test_respuesta_vacia_no_cuenta_como_intencion(self):
        """Un objeto vacío NO es «la IA dijo nada útil»: antes contaba como
        válida con confianza 0,5 y la app anunciaba IA usada."""
        r = validar_resultado({})
        self.assertFalse(r.valida)
        self.assertEqual(r.confianza, 0.0)
        self.assertFalse(validar_resultado({"color": "rojo"}).valida)

    def test_no_objeto_no_es_respuesta(self):
        self.assertFalse(validar_resultado([1, 2, 3]).valida)
        self.assertFalse(validar_resultado("hola").valida)
        self.assertFalse(validar_resultado(None).valida)

    def test_exclusiones_se_recortan(self):
        r = validar_resultado({"exclusiones": ["a" * 60, "b"], "energia": "mas"})
        self.assertEqual(len(r.intencion["exclusiones"]), 2)
        self.assertLessEqual(len(r.intencion["exclusiones"][0]), 40)

    def test_confianza_fuera_de_rango_se_acota(self):
        r = validar_resultado({"energia": "mas", "confianza": 9})
        self.assertLessEqual(r.confianza, 1.0)

    # ----------------------------------------------- FreeLLMAPI (producción)
    def test_freellmapi_esta_configurado_como_debe(self):
        """La URL y el modelo salen de la instalación REAL de SkateDS
        (/skateds/datos/config.json: ia.freellmapi_url), no de una suposición."""
        p = O.CONOCIDOS["freellmapi"]
        self.assertEqual(p["url"], "http://127.0.0.1:31415/v1")
        self.assertEqual(p["modelo"], "auto")

    def test_la_clave_va_como_bearer(self):
        """FreeLLMAPI acepta Authorization: Bearer (también x-api-key)."""
        cabeceras = []
        srv, url, _ = _servidor({"energia": "menos"},
                                grabar_cabeceras=cabeceras)
        self.srvs.append(srv)
        o = O.Orquestador([O.Proveedor("freellmapi", url, "clave-secreta", "auto")])
        r = o.interpretar("algo tranquilo", {"actividad": "ninguna"})
        self.assertTrue(r.valida)
        self.assertEqual(cabeceras, ["Bearer clave-secreta"])

    def test_timeout_no_revienta(self):
        """Si FreeLLMAPI tarda, no hay intención y la app sigue."""
        viejo = O.TIMEOUT
        O.TIMEOUT = 0.4
        try:
            srv, url, _ = _servidor({"energia": "menos"}, dormir=2)
            self.srvs.append(srv)
            o = O.Orquestador([O.Proveedor("freellmapi", url, "k", "auto")])
            r = o.interpretar("algo", {"actividad": "ninguna"})
        finally:
            O.TIMEOUT = viejo
        self.assertFalse(r.valida)
        self.assertIn("todos fallaron", r.error)

    def test_respuesta_vacia_no_es_intencion(self):
        """Un 200 con content vacío: no hay intención, y no pasa nada."""
        srv, url, _ = _servidor(contenido="")
        self.srvs.append(srv)
        o = O.Orquestador([O.Proveedor("freellmapi", url, "k", "auto")])
        self.assertFalse(o.interpretar("algo", {"actividad": "ninguna"}).valida)

    def test_sin_clave_valida_401(self):
        srv, url, _ = _servidor(estado=401)
        self.srvs.append(srv)
        p = O.Proveedor("freellmapi", url, "clave-mal", "auto")
        o = O.Orquestador([p])
        self.assertFalse(o.interpretar("algo", {"actividad": "ninguna"}).valida)
        self.assertFalse(p.listo())          # descansa: no insiste

    def test_si_freellmapi_cae_el_motor_convencional_manda(self):
        """Y si FreeLLMAPI no está, la cola se elige como siempre: la app
        nunca se queda sin música."""
        srv, url, _ = _servidor(estado=500)
        self.srvs.append(srv)
        o = O.Orquestador([O.Proveedor("freellmapi", url, "k", "auto")])
        r = o.interpretar("algo cañero", {"actividad": "ninguna"})
        self.assertFalse(r.valida)
        self.assertEqual(r.fuente, "orquestador")

    # ------------------------------------------------------ configuración
    def test_del_entorno_solo_con_url_y_clave(self):
        viejo = dict(os.environ)
        try:
            os.environ.clear()
            os.environ.update(
                SOUNDDS_IA_PROVEEDORES="groq,raro", SOUNDDS_IA_CLAVE_groq="gsk_x"
            )
            prov = O.Orquestador._del_entorno()
            self.assertEqual([p.nombre for p in prov], ["groq"])
            self.assertEqual(prov[0].modelo, "llama-3.3-70b-versatile")
            # «raro» no tiene URL ni clave: se ignora en silencio
            os.environ.update(
                SOUNDDS_IA_URL_raro="https://x/v1", SOUNDDS_IA_CLAVE_raro="k"
            )
            self.assertEqual(
                [p.nombre for p in O.Orquestador._del_entorno()], ["groq", "raro"]
            )
        finally:
            os.environ.clear()
            os.environ.update(viejo)

    def test_el_estado_no_enseña_claves(self):
        o = O.Orquestador([self.proveedor("secreto")])
        estado = json.dumps(o.estado())
        self.assertIn("secreto", estado)  # el nombre, sí
        self.assertNotIn("clave-falsa", estado)  # la clave, NO


if __name__ == "__main__":
    unittest.main(verbosity=2)
