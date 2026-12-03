"""Roles (Admin / Pro), privacidad de cuentas y listas privadas, públicas e
invitaciones internas. Encargo del 26/11/2026: «Familiar» deja de existir como
rol (pasa a Pro), Free sigue siendo MODALIDAD con prueba de 30 días, ningún
usuario Pro puede descubrir qué cuentas existen, y las listas se comparten por
correo con invitación interna (aceptar/rechazar), nunca por un listado.

Uso: python3 -m unittest tests.test_roles_listas -v
"""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
sys.path.insert(0, os.path.join(BASE, "tests", "simulado"))

from tests.test_servidor import Cliente, ServidorDePrueba  # noqa: E402
import servidor  # noqa: E402


class ClienteCrudo(Cliente):
    """Como el navegador, pero dejando ver las cabeceras y pudiendo mandar
    cuerpos JSON a mano."""

    def pedir_crudo(self, metodo, ruta, cuerpo=None, cookie=None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=15)
        cab = {}
        if cookie is not None:
            cab["Cookie"] = "soundds_sesion=" + cookie
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo)
            cab["Content-Type"] = "application/json"
        conn.request(metodo, ruta, body=datos, headers=cab)
        r = conn.getresponse()
        crudo = r.read().decode("utf-8", "replace")
        estado = r.status
        conn.close()
        try:
            js = json.loads(crudo)
        except Exception:
            js = {"_crudo": crudo[:200]}
        return estado, js, r.getheader("Set-Cookie")

    def entrar_crudo(self, usuario, clave):
        estado, js, cabecera = self.pedir_crudo(
            "POST", "/api/entrar", {"usuario": usuario, "clave": clave})
        token = None
        if cabecera and cabecera.lower().startswith("soundds_sesion="):
            token = cabecera.split(";")[0].split("=", 1)[1]
            self.galleta = "soundds_sesion=" + token
        return estado, js, token


def _usuarios(datos, *fichas):
    with open(os.path.join(datos, "usuarios.json"), "w", encoding="utf-8") as f:
        json.dump({"usuarios": list(fichas)}, f, ensure_ascii=False, indent=1)


def _ficha(nombre, rol, correo=None, clave="Clave-De-Prueba-2026", **extra):
    sal = servidor._salt()
    f = {
        "id": "u_" + nombre,
        "usuario": nombre,
        "email": correo or (nombre + "@ejemplo.test"),
        "sal": sal,
        "hash": servidor.hash_clave(clave, sal),
        "rol": rol,
        "estado": "activo",
        "creado": "2026-11-01 10:00:00",
        "pref": {"idioma": "es", "vista": "iconos", "tema": "oscuro"},
    }
    f.update(extra)
    return f


class PruebasRoles(unittest.TestCase):
    """Prueba A del encargo: solo Admin y Pro, y Free como modalidad."""

    @classmethod
    def setUpClass(cls):
        cls.datos = tempfile.mkdtemp(prefix="soundds-roles-")
        # tres cuentas como las de producción: admin, familiar y free
        _usuarios(cls.datos,
                  _ficha("albert", "admin", **{"clave": "Clave-De-Prueba-2026"}),
                  _ficha("didac", "pro", **{"clave": "Clave-De-Prueba-2026"}),
                  _ficha("nadine", "free", correo="nadine@ejemplo.test",
                         **{"pro": False,
                            "prueba_inicio": "2026-10-01 10:00:00",
                            "prueba_vence": "2026-10-31 10:00:00",
                            "prueba_ampliaciones": []}))
        cls.srv = ServidorDePrueba(datos=cls.datos)
        cls.puerto = cls.srv.puerto

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()
        shutil.rmtree(cls.datos, ignore_errors=True)

    def test_01_migracion_familiar_a_pro(self):
        with open(os.path.join(self.datos, "usuarios.json"), encoding="utf-8") as f:
            datos = json.load(f)
        roles = {x["usuario"]: x.get("rol") for x in datos["usuarios"]}
        mods = {x["usuario"]: x.get("modalidad") for x in datos["usuarios"]}
        self.assertEqual(roles["didac"], "pro", "Familiar debe migrar a Pro")
        self.assertEqual(roles["nadine"], "pro", "Free deja de ser rol")
        self.assertEqual(roles["albert"], "admin", "Admin se conserva")
        self.assertEqual(mods["didac"], "pro")
        self.assertEqual(mods["nadine"], "free", "Free se conserva como modalidad")

    def test_02_datos_de_las_cuentas_intactos(self):
        with open(os.path.join(self.datos, "usuarios.json"), encoding="utf-8") as f:
            datos = json.load(f)
        didac = next(x for x in datos["usuarios"] if x["usuario"] == "didac")
        self.assertTrue(didac.get("sal") and len(didac["sal"]) > 10)
        self.assertTrue(didac.get("hash") and len(didac["hash"]) == 64)
        self.assertEqual(didac["pref"]["idioma"], "es", "las preferencias no cambian")
        nadine = next(x for x in datos["usuarios"] if x["usuario"] == "nadine")
        self.assertEqual(nadine["prueba_vence"], "2026-10-31 10:00:00",
                         "las fechas de prueba se conservan")

    def test_03_free_vencida_no_entra_pero_no_borra_nada(self):
        c = ClienteCrudo(self.puerto)
        estado, js, _ = c.entrar_crudo("nadine", "Clave-De-Prueba-2026")
        self.assertEqual(estado, 403, "una Free vencida no entra (pero no se borra)")
        self.assertFalse(js.get("ok"))
        self.assertEqual(js.get("clave"), "acceso.pruebaVencida")

    def test_04_pro_entra_y_entra_en_la_aplicacion(self):
        c = ClienteCrudo(self.puerto)
        estado, js, token = c.entrar_crudo("didac", "Clave-De-Prueba-2026")
        self.assertEqual(estado, 200)
        self.assertEqual(js["rol"], "pro")
        self.assertEqual(js["modalidad"], "pro")
        e, est = c.get("/api/estado")
        self.assertTrue(est["conectado"])
        self.assertEqual(est["modalidad"], "pro")
        self.assertTrue(est["pro"])


class PruebasPrivacidad(unittest.TestCase):
    """Prueba B del encargo: ningún Pro descubre qué cuentas existen."""

    @classmethod
    def setUpClass(cls):
        cls.datos = tempfile.mkdtemp(prefix="soundds-priv-")
        _usuarios(cls.datos,
                  _ficha("admin", "admin", correo="admin@ejemplo.test"),
                  _ficha("didac", "familiar", correo="didac@ejemplo.test"),
                  _ficha("nadine", "familiar", correo="nadine@ejemplo.test"),
                  _ficha("gorka", "familiar", correo="gorka@ejemplo.test"),
                  _ficha("estela", "familiar", correo="estela@ejemplo.test"),
                  _ficha("alba", "familiar", correo="alba@ejemplo.test"),
                  _ficha("cristal", "familiar", correo="cristal@ejemplo.test"))
        cls.srv = ServidorDePrueba(datos=cls.datos)
        cls.puerto = cls.srv.puerto
        _, _, cls.tok_pro = ClienteCrudo(cls.puerto).entrar_crudo("didac", "Clave-De-Prueba-2026")
        _, _, cls.tok_admin = ClienteCrudo(cls.puerto).entrar_crudo("admin", "Clave-De-Prueba-2026")

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()
        shutil.rmtree(cls.datos, ignore_errors=True)

    def test_01_pro_no_puede_listar_usuarios(self):
        c = ClienteCrudo(self.puerto)
        estado, js, _h = c.pedir_crudo("GET", "/api/usuarios", cookie=self.tok_pro)
        self.assertEqual(estado, 403, "un usuario Pro no lista cuentas")
        self.assertFalse(js.get("ok"))

    def test_02_admin_si_puede_listar_usuarios(self):
        c = ClienteCrudo(self.puerto)
        estado, js, _h = c.pedir_crudo("GET", "/api/usuarios", cookie=self.tok_admin)
        self.assertEqual(estado, 200)
        self.assertTrue(len(js["usuarios"]) >= 6)

    def test_03_pro_no_puede_ver_la_ficha_de_otra_cuenta(self):
        c = ClienteCrudo(self.puerto)
        estado, js, _h = c.pedir_crudo("POST", "/api/admin/ficha-usuario",
                                   {"usuario": "nadine"}, cookie=self.tok_pro)
        self.assertEqual(estado, 403)

    def test_04_pro_no_ve_listas_privadas_de_otro_por_url_directa(self):
        # didac crea una lista privada
        c = ClienteCrudo(self.puerto)
        c.pedir_crudo("POST", "/api/listas", {"nombre": "mia"}, cookie=self.tok_pro)
        _, js, _h = c.pedir_crudo("GET", "/api/listas", cookie=self.tok_pro)
        lid = js["listas"][0]["id"]
        # nadine intenta abrirla conociendo el id
        nadine = ClienteCrudo(self.puerto)
        _, _, tok_nad = nadine.entrar_crudo("nadine", "Clave-De-Prueba-2026")
        estado, js3, _h = nadine.pedir_crudo("GET", "/api/lista-anadir",
                                         {"cancion": "x", "lista": lid}, cookie=tok_nad)
        self.assertEqual(estado, 404, "la lista privada de otro ni se ve")
        # y tampoco aparece en su listado
        _, js4, _h = nadine.pedir_crudo("GET", "/api/listas", cookie=tok_nad)
        self.assertEqual([l["id"] for l in js4["listas"] if l["id"] == lid], [])


class PruebasListasEInv(unittest.TestCase):
    """Pruebas C, D, E, F y G del encargo."""

    @classmethod
    def setUpClass(cls):
        cls.datos = tempfile.mkdtemp(prefix="soundds-listas-")
        _usuarios(cls.datos,
                  _ficha("didac", "familiar", correo="didac@ejemplo.test"),
                  _ficha("nadine", "familiar", correo="nadine@ejemplo.test"),
                  _ficha("gorka", "familiar", correo="gorka@ejemplo.test"),
                  _ficha("estela", "familiar", correo="estela@ejemplo.test"),
                  _ficha("alba", "familiar", correo="alba@ejemplo.test"),
                  _ficha("cristal", "familiar", correo="cristal@ejemplo.test"),
                  _ficha("admin", "admin", correo="admin@ejemplo.test"),
                  _ficha("sinmusica", "familiar", correo="sin@ejemplo.test"))
        cls.srv = ServidorDePrueba(datos=cls.datos)
        cls.puerto = cls.srv.puerto
        _, _, cls.tok_didac = ClienteCrudo(cls.puerto).entrar_crudo("didac", "Clave-De-Prueba-2026")
        _, _, cls.tok_nadine = ClienteCrudo(cls.puerto).entrar_crudo("nadine", "Clave-De-Prueba-2026")
        _, _, cls.tok_gorka = ClienteCrudo(cls.puerto).entrar_crudo("gorka", "Clave-De-Prueba-2026")

    @classmethod
    def tearDownClass(cls):
        cls.srv.parar()
        shutil.rmtree(cls.datos, ignore_errors=True)

    def _lista_privada(self, nombre):
        c = ClienteCrudo(self.puerto)
        c.pedir_crudo("POST", "/api/listas", {"nombre": nombre},
                      cookie=self.tok_didac)
        _, js, _h = c.pedir_crudo("GET", "/api/listas", cookie=self.tok_didac)
        lid = [l["id"] for l in js["listas"] if l["nombre"] == nombre][-1]
        with sqlite3.connect(os.path.join(self.datos, "soundds.db")) as con:
            con.execute("UPDATE listas SET publica=0 WHERE id=?", (lid,))
            con.commit()
        return lid

    # ---------------- C: privada por defecto ----------------
    def test_01_lista_nace_privada(self):
        c = ClienteCrudo(self.puerto)
        c.pedir_crudo("POST", "/api/listas", {"nombre": "privada"},
                      cookie=self.tok_didac)
        _, js, _h = c.pedir_crudo("GET", "/api/listas", cookie=self.tok_didac)
        lista = [l for l in js["listas"] if l["nombre"] == "privada"][0]
        self.assertEqual(lista["publica"], 0, "nace privada")

    # ---- nombre largo de otra plataforma: se recorta, NO se rechaza ----
    def test_00_nombre_largo_se_recorta_y_se_crea(self):
        """El nombre de una lista importada de Spotify pasa de 65 letras:
        hay que crear la lista (recortada), no decir «ponle un nombre»
        (Albert, 03/12/2026: «no me deja crear listas»)."""
        largo = ("Gira 25 P*t*s Años - Dani Martin. "
                 "Repertorio Oficial Concierto")
        self.assertGreater(len(largo), 60)
        c = ClienteCrudo(self.puerto)
        estado, js, _h = c.pedir_crudo("POST", "/api/listas",
                                       {"nombre": largo},
                                       cookie=self.tok_didac)
        self.assertEqual(estado, 200, js)
        self.assertEqual(js["lista"]["nombre"], largo[:60])
        self.assertLessEqual(len(js["lista"]["nombre"]), 60)

    def test_00b_nombre_vacio_sigue_siendo_error_claro(self):
        c = ClienteCrudo(self.puerto)
        estado, js, _h = c.pedir_crudo("POST", "/api/listas",
                                       {"nombre": "   "},
                                       cookie=self.tok_didac)
        self.assertEqual(estado, 400, js)
        self.assertEqual(js.get("error"), "ponle un nombre")

    # ---------------- E: correo que no existe ----------------
    def test_02_correo_inexistente_no_genera_invitacion(self):
        lid = self._lista_privada("caso-" + self._testMethodName)
        c = ClienteCrudo(self.puerto)
        estado, js, _h = c.pedir_crudo("POST", "/api/lista-invitar",
                                   {"lista": lid,
                                    "correos": ["nadie@ejemplo.test"]},
                                   cookie=self.tok_didac)
        self.assertEqual(estado, 400)
        self.assertIn("nadie@ejemplo.test", js.get("noExisten", []))
        with sqlite3.connect(os.path.join(self.datos, "soundds.db")) as con:
            n = con.execute("SELECT COUNT(*) FROM lista_invitaciones").fetchone()[0]
        self.assertEqual(n, 0, "sin invitación para una dirección sin cuenta")

    # ---------------- D: compartir con personas concretas ----------------
    def test_03_invitar_por_correo_crea_invitacion(self):
        lid = self._lista_privada("caso-" + self._testMethodName)
        c = ClienteCrudo(self.puerto)
        estado, js, _h = c.pedir_crudo("POST", "/api/lista-invitar",
                                   {"lista": lid,
                                    "correos": ["nadine@ejemplo.test",
                                                "gorka@ejemplo.test"]},
                                   cookie=self.tok_didac)
        self.assertEqual(estado, 200)
        self.assertEqual(js["invitados"], 2)
        # la destinataria VE su invitación (y solo la suya)
        nadine = ClienteCrudo(self.puerto)
        _, js2, _h = nadine.pedir_crudo("GET", "/api/invitaciones",
                                       cookie=self.tok_nadine)
        self.assertEqual(len(js2["invitaciones"]), 1)
        self.assertEqual(js2["invitaciones"][0]["de"], "didac")
        self.assertEqual(js2["invitaciones"][0]["nombre"],
                         "caso-" + self._testMethodName)
        # gorka tiene la suya
        gorka = ClienteCrudo(self.puerto)
        _, js3, _h = gorka.pedir_crudo("GET", "/api/invitaciones",
                                      cookie=self.tok_gorka)
        self.assertEqual(len(js3["invitaciones"]), 1)

    def test_04_solo_el_dueno_puede_invitar(self):
        lid = self._lista_privada("caso-" + self._testMethodName)
        c = ClienteCrudo(self.puerto)
        estado, _, _h = c.pedir_crudo("POST", "/api/lista-invitar",
                                  {"lista": lid,
                                   "correos": ["gorka@ejemplo.test"]},
                                  cookie=self.tok_nadine)
        self.assertEqual(estado, 403, "no es cosa de otro compartir tu lista")

    # ---------------- F: aceptar y rechazar ----------------
    def test_05_aceptar_una_invitacion_abre_la_lista(self):
        lid = self._lista_privada("caso-" + self._testMethodName)
        ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/lista-invitar",
            {"lista": lid, "correos": ["nadine@ejemplo.test"]},
            cookie=self.tok_didac)
        nadine = ClienteCrudo(self.puerto)
        _, invs, _h = nadine.pedir_crudo("GET", "/api/invitaciones",
                                        cookie=self.tok_nadine)
        iid = [i for i in invs["invitaciones"] if i["lista"] == lid][0]["id"]
        estado, js, _h = nadine.pedir_crudo("POST", "/api/invitacion-responder",
                                        {"id": iid, "aceptar": True},
                                        cookie=self.tok_nadine)
        self.assertEqual(estado, 200)
        self.assertEqual(js["estado"], "aceptada")
        # ahora la ve en su listado, y es de didac (no es suya)
        _, js2, _h = nadine.pedir_crudo("GET", "/api/listas",
                                       cookie=self.tok_nadine)
        abiertas = [l for l in js2["listas"] if l["id"] == lid]
        self.assertEqual(len(abiertas), 1)
        # no tiene acceso a las demás listas de didac
        ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/listas", {"nombre": "la otra"},
            cookie=self.tok_didac)
        _, js3, _h = nadine.pedir_crudo("GET", "/api/listas", cookie=self.tok_nadine)
        self.assertEqual([l for l in js3["listas"] if l["nombre"] == "la otra"], [])

    def test_06_rechazar_una_invitacion_no_abre_nada(self):
        lid = self._lista_privada("caso-" + self._testMethodName)
        ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/lista-invitar",
            {"lista": lid, "correos": ["gorka@ejemplo.test"]},
            cookie=self.tok_didac)
        gorka = ClienteCrudo(self.puerto)
        _, invs, _h = gorka.pedir_crudo("GET", "/api/invitaciones",
                                       cookie=self.tok_gorka)
        iid = [i for i in invs["invitaciones"] if i["lista"] == lid][0]["id"]
        estado, js, _h = gorka.pedir_crudo("POST", "/api/invitacion-responder",
                                       {"id": iid, "aceptar": False},
                                       cookie=self.tok_gorka)
        self.assertEqual(js["estado"], "rechazada")
        _, js2, _h = gorka.pedir_crudo("GET", "/api/listas", cookie=self.tok_gorka)
        self.assertEqual([l for l in js2["listas"] if l["id"] == lid], [],
                         "rechazar no abre la lista")
        # y la invitación ya no está pendiente
        _, js3, _h = gorka.pedir_crudo("GET", "/api/invitaciones",
                                      cookie=self.tok_gorka)
        self.assertEqual([i for i in js3["invitaciones"] if i["id"] == iid], [])

    def test_07_nadie_acepta_la_invitacion_de_otro_persona(self):
        lid = self._lista_privada("caso-" + self._testMethodName)
        ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/lista-invitar",
            {"lista": lid, "correos": ["nadine@ejemplo.test"]},
            cookie=self.tok_didac)
        nadine = ClienteCrudo(self.puerto)
        _, invs, _h = nadine.pedir_crudo("GET", "/api/invitaciones",
                                        cookie=self.tok_nadine)
        iid = [i for i in invs["invitaciones"] if i["lista"] == lid][0]["id"]
        # gorka intenta aceptar la invitación de nadine
        estado, _j, _h = ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/invitacion-responder",
            {"id": iid, "aceptar": True}, cookie=self.tok_gorka)
        self.assertEqual(estado, 404, "la invitación es personal")

    def test_08_invitacion_repetida_no_se_duplica(self):
        lid = self._lista_privada("caso-" + self._testMethodName)
        ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/lista-invitar",
            {"lista": lid, "correos": ["nadine@ejemplo.test"]},
            cookie=self.tok_didac)
        estado, js, _h = ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/lista-invitar",
            {"lista": lid, "correos": ["nadine@ejemplo.test"]},
            cookie=self.tok_didac)
        self.assertEqual(js["invitados"], 0, "no se repite la misma invitación")

    # ---------------- G: pública / privada ----------------
    def test_09_hacer_publica_y_volver_a_privada(self):
        c = ClienteCrudo(self.puerto)
        c.pedir_crudo("POST", "/api/listas", {"nombre": "pública y privada"},
                      cookie=self.tok_didac)
        _, js, _h = c.pedir_crudo("GET", "/api/listas", cookie=self.tok_didac)
        lid = [l for l in js["listas"]
               if l["nombre"] == "pública y privada"][0]["id"]
        # no es cosa de otro cambiarla
        estado, _j, _h = ClienteCrudo(self.puerto).pedir_crudo(
            "POST", "/api/lista-visibilidad", {"lista": lid, "publica": True},
            cookie=self.tok_nadine)
        self.assertEqual(estado, 403)
        # el dueño la hace pública
        estado, js, _h = c.pedir_crudo("POST", "/api/lista-visibilidad",
                                   {"lista": lid, "publica": True},
                                   cookie=self.tok_didac)
        self.assertTrue(js["ok"])
        # otro usuario la VE (como pública) pero no la edita
        nadine = ClienteCrudo(self.puerto)
        _, js2, _h = nadine.pedir_crudo("GET", "/api/listas",
                                       cookie=self.tok_nadine)
        abiertas = [l for l in js2["listas"] if l["id"] == lid]
        self.assertEqual(len(abiertas), 1)
        estado, _, _h = nadine.pedir_crudo("POST", "/api/lista-anadir",
                                       {"cancion": "x", "lista": lid},
                                       cookie=self.tok_nadine)
        self.assertEqual(estado, 403, "una pública ajena no se edita")
        # volver a privada: deja de estar disponible
        c.pedir_crudo("POST", "/api/lista-visibilidad",
                      {"lista": lid, "publica": False}, cookie=self.tok_didac)
        _, js3, _h = nadine.pedir_crudo("GET", "/api/listas",
                                       cookie=self.tok_nadine)
        self.assertEqual([l for l in js3["listas"] if l["id"] == lid], [])

    def test_10_visibilidad_no_toca_las_canciones(self):
        c = ClienteCrudo(self.puerto)
        c.pedir_crudo("POST", "/api/listas", {"nombre": "con canciones"},
                      cookie=self.tok_didac)
        _, js, _h = c.pedir_crudo("GET", "/api/listas", cookie=self.tok_didac)
        lid = [l for l in js["listas"] if l["nombre"] == "con canciones"][0]["id"]
        c.pedir_crudo("POST", "/api/lista-anadir",
                      {"cancion": "c1", "lista": lid}, cookie=self.tok_didac)
        c.pedir_crudo("POST", "/api/lista-anadir",
                      {"cancion": "c2", "lista": lid}, cookie=self.tok_didac)
        antes = _canciones_de(self.datos, lid)
        c.pedir_crudo("POST", "/api/lista-visibilidad",
                      {"lista": lid, "publica": True}, cookie=self.tok_didac)
        c.pedir_crudo("POST", "/api/lista-visibilidad",
                      {"lista": lid, "publica": False}, cookie=self.tok_didac)
        self.assertEqual(antes, _canciones_de(self.datos, lid),
                         "cambiar la visibilidad no mueve las canciones")


def _canciones_de(datos, lid):
    with sqlite3.connect(os.path.join(datos, "soundds.db")) as con:
        return [r[0] for r in con.execute(
            "SELECT cancion_id FROM lista_canciones WHERE lista_id=? ORDER BY orden",
            (lid,))]


if __name__ == "__main__":
    unittest.main(verbosity=2)