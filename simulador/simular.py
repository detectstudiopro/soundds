#!/usr/bin/env python3
"""Simulador real de actividad SoundDS.

NO inventa datos. Levanta un servidor SoundDS de verdad, aislado (su propio
directorio de datos, marcado como simulado) y genera actividad LLAMANDO A LOS
MISMOS endpoints que usa la app. Lo que acabe en la base de datos será
consecuencia de esas llamadas reales, y eso es lo que después se ve en las
gráficas y fichas de Administración.

Uso:
    python3 simulador/simular.py                 # 30 días, 8 usuarios
    python3 simulador/simular.py --dias 60 --usuarios 12
    python3 simulador/simular.py --mantener      # no borrar al terminar

Los datos generados quedan bajo simulador/datos-sim/. Borrar esa carpata
devuelve el sistema a estar vacío: no toca datos/ (los de casa) en ningún
momento.
"""

import json
import os
import random
import shutil
import sys
import time
from datetime import datetime, timedelta

AQUI = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(AQUI)
sys.path.insert(0, BASE)

from simulador.servidor_sim import ServidorSim  # noqa: E402

DATOS_SIM = os.path.join(AQUI, "datos-sim")

# Semilla fija: dos ejecuciones iguales deben dibujar la misma curva. El
# resultado sigue siendo REAL (viene del servidor), pero no conviene que el
# simulador sea él mismo una fuente de ruido al comparar pruebas.
random.seed(20261121)

ACTIVIDADES = ("estudio", "deporte", "viaje", "relax", "fiesta",
               "concentracion")

# Perfiles de usuario: cada uno escucha de forma distinta y en actividades
# distintas. Dan forma a las gráficas sin que nadie escriba un número a mano.
PERFILES = (
    ("ana",   {"actividades": {"estudio": 5, "concentracion": 4, "relax": 2},
              "escuchas_dia": 9}),
    ("bruno", {"actividades": {"deporte": 6, "viaje": 3, "fiesta": 2},
              "escuchas_dia": 7}),
    ("carla", {"actividades": {"relax": 5, "viaje": 3, "concentracion": 2},
              "escuchas_dia": 6}),
    ("dario", {"actividades": {"fiesta": 4, "deporte": 3, "viaje": 2},
              "escuchas_dia": 5}),
    ("elena", {"actividades": {"concentracion": 6, "estudio": 5},
              "escuchas_dia": 8}),
    ("fran",  {"actividades": {"relax": 4, "estudio": 3, "concentracion": 3},
              "escuchas_dia": 4}),
    ("gala",  {"actividades": {"viaje": 5, "deporte": 4, "fiesta": 3},
              "escuchas_dia": 6}),
    ("hugo",  {"actividades": {"estudio": 4, "fiesta": 3, "relax": 3},
              "escuchas_dia": 5}),
)

CONSULTAS = ("coldplay", "viva la vida", "música tranquila para estudiar",
             "rock de los 90", "jazz para relajarse", "electrónica para el gym",
             "indie español", "banda sonora", "lo-fi", "pop argentino")


def _fecha(dt):
    """La forma que el servidor espera: YYYY-MM-DD HH:MM:SS."""
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _elegir(pesos):
    total = sum(pesos.values())
    if total <= 0:
        return None
    r = random.uniform(0, total)
    acumulado = 0.0
    for k, v in pesos.items():
        acumulado += v
        if r <= acumulado:
            return k
    return list(pesos)[0]


class Simulador:
    """Actividad real generada por HTTP contra un SoundDS aislado."""

    def __init__(self, dias=30, usuarios=8, mantener=False):
        self.dias = max(7, min(dias, 365))
        self.mantener = mantener
        self.perfiles = PERFILES[:max(1, min(usuarios, len(PERFILES)))]
        hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        self.primer_dia = hoy - timedelta(days=self.dias - 1)

    # ------------------------------------------------------------- arranque
    def abrir(self):
        if os.path.isdir(DATOS_SIM):
            shutil.rmtree(DATOS_SIM)
        os.makedirs(DATOS_SIM, exist_ok=True)
        print("[sim] arrancando servidor aislado en %s" % DATOS_SIM)
        self.srv = ServidorSim(DATOS_SIM)
        self.galleta_admin = self.srv.galleta_admin
        return self

    def cerrar(self):
        try:
            self.srv.parar()
        except Exception:
            pass

    # ----------------------------------------------------------- biblioteca
    def _canciones_de_la_casa(self):
        """Las canciones sobre las que se simula.

        Se parte de lo que ya ve el administrador (las tres sembradas) y se
        AÑADE un catálogo de referencias por el mismo endpoint que usa la app
        al guardar en la biblioteca. Sin audio, sin red: solo metadatos, igual
        que una canción encontrada en internet y guardada para escucharla.

        Antes se devolvía lo sembrado sin añadir nada, así que la simulación
        giraba sobre tres temas y las gráficas salían planas.
        """
        st, js, _ = self.srv.get("/api/biblioteca",
                                 galleta=self.galleta_admin)
        canciones = list(js.get("canciones", [])) if st == 200 else []
        ya_estan = {c.get("id_externo") for c in canciones
                    if c.get("id_externo")}
        catalogo = [
            ("Yellow", "Coldplay", "Parachutes", 269.0),
            ("Viva la Vida", "Coldplay", "Viva la Vida", 243.0),
            ("Clocks", "Coldplay", "A Rush of Blood to the Head", 307.0),
            ("Bohemian Rhapsody", "Queen", "A Night at the Opera", 354.0),
            ("Don't Stop Me Now", "Queen", "Jazz", 209.0),
            ("Blinding Lights", "The Weeknd", "After Hours", 200.0),
            ("Levitating", "Dua Lipa", "Future Nostalgia", 203.0),
            ("Shape of You", "Ed Sheeran", "÷", 233.0),
            ("Perfect", "Ed Sheeran", "÷", 263.0),
            ("Somebody That I Used to Know", "Gotye", "Making Mirrors", 244.0),
            ("Take On Me", "a-ha", "Hunting High and Low", 225.0),
            ("Billie Jean", "Michael Jackson", "Thriller", 294.0),
            ("Smells Like Teen Spirit", "Nirvana", "Nevermind", 301.0),
            ("Wonderwall", "Oasis", "(What's the Story) Morning Glory?", 258.0),
            ("Mr. Brightside", "The Killers", "Hot Fuss", 222.0),
            ("Some Dance to Remember", "The Cure", "Japanese Whispers", 214.0),
            ("Redemption Song", "Bob Marley", "Uprising", 237.0),
            ("Three Little Birds", "Bob Marley", "Exodus", 180.0),
            ("So What", "Miles Davis", "Kind of Blue", 562.0),
            ("Take Five", "Dave Brubeck", "Time Out", 324.0),
            ("Weightless", "Marconi Union", "Ambient", 486.0),
            ("Nuvole Bianche", "Ludovico Einaudi", "Una Mattina", 362.0),
            ("Clair de Lune", "Debussy", "Suite bergamasque", 303.0),
            ("Gymnopédie No.1", "Erik Satie", "Trois Gymnopédies", 208.0),
            ("Around the World", "Daft Punk", "Homework", 429.0),
            ("Strobe", "Deadmau5", "For Lack of a Better Name", 601.0),
            ("Titanium", "David Guetta", "Nothing but the Beat", 245.0),
            ("Nadie como tú", "Los Planetas", "Una semana en el motor", 263.0),
            ("Chachachá", "Jorge Drexler", "Vaivén", 217.0),
            ("De música ligera", "Soda Stereo", "Canción animal", 235.0),
        ]
        for titulo, artista, album, dur in catalogo:
            id_ext = "sim-%s" % titulo.lower().replace(" ", "-")
            if id_ext in ya_estan:
                continue
            self.srv.post("/api/guardar", {
                "ficha": {"fuente": "simulada", "titulo": titulo,
                          "artista": artista, "album": album,
                          "duracion": dur, "anio": "1998",
                          "id_externo": id_ext,
                          "referencia": "simulada://%s" % id_ext},
            }, galleta=self.galleta_admin)
        st, js, _ = self.srv.get("/api/biblioteca",
                                 galleta=self.galleta_admin)
        canciones = js.get("canciones", []) if st == 200 else canciones
        return canciones

    # -------------------------------------------------------------- usuarios
    def _crear_usuarios(self):
        """Cuentas reales creadas por el panel de administración."""
        self.usuarios = {}
        for nombre, perfil in self.perfiles:
            st, js, _ = self.srv.post(
                "/api/admin/crear-usuario",
                {"usuario": nombre, "clave": "Clave#%s2026" % nombre.capitalize(),
                 "rol": "familiar"}, galleta=self.galleta_admin)
            assert st == 200, "no se pudo crear %s: %s" % (nombre, js)
            galleta = self.srv.entrar(nombre,
                                      "Clave#%s2026" % nombre.capitalize())
            # Consentimiento explícito: sin esto el servidor no registra nada,
            # igual que con una persona de verdad.
            self.srv.post("/api/preferencias",
                          {"pref": {"captura_musica": True,
                                    "experience_registro": True}},
                          galleta=galleta)
            self.usuarios[nombre] = {"galleta": galleta, "perfil": perfil}
        return self

    # ------------------------------------------------------------ actividad
    def _dias_activos(self, perfil):
        """No todo el mundo escucha todos los días: así la curva tiene forma."""
        n = int(self.dias * 0.75)
        return sorted(random.sample(range(self.dias), n))

    def _escuchar(self, nombre, cancion, actividad, momento, origen):
        """Un ciclo de reproducción completo por los endpoints de verdad."""
        u = self.usuarios[nombre]
        dur = float(cancion.get("duracion") or 200)
        cid = cancion["id"]
        self.srv.post("/api/experience/actividad",
                      {"actividad": actividad, "cuando": _fecha(momento)},
                      galleta=u["galleta"])
        escuchado = max(30.0, dur * random.uniform(0.25, 1.0))
        self.srv.post("/api/experience/evento",
                      {"cancion": cid, "tipo": "inicio",
                       "segundos": 0, "cuando": _fecha(momento)},
                      galleta=u["galleta"])
        self.srv.post("/api/musica/evento",
                      {"cancion": cid, "tipo": "inicio", "segundos": 0,
                       "duracion": dur, "porcentaje": 0, "origen": origen,
                       "actividad": actividad,
                       "cuando": _fecha(momento)}, galleta=u["galleta"])
        if random.random() < 0.18:
            pos = escuchado * random.uniform(0.4, 0.8)
            self.srv.post("/api/experience/evento",
                          {"cancion": cid, "tipo": "salto",
                           "segundos": pos, "cuando": _fecha(momento)},
                          galleta=u["galleta"])
            self.srv.post("/api/musica/evento",
                          {"cancion": cid, "tipo": "salto", "segundos": pos,
                           "duracion": dur,
                           "porcentaje": round(pos / dur * 100, 1),
                           "origen": origen, "actividad": actividad,
                           "cuando": _fecha(momento)}, galleta=u["galleta"])
        self.srv.post("/api/experience/evento",
                      {"cancion": cid, "tipo": "fin", "segundos": escuchado,
                       "cuando": _fecha(momento)},
                      galleta=u["galleta"])
        completa = escuchado >= dur * 0.99
        self.srv.post("/api/musica/evento",
                      {"cancion": cid, "tipo": "fin", "segundos": escuchado,
                       "duracion": dur,
                       "porcentaje": round(escuchado / dur * 100, 1),
                       "origen": origen, "actividad": actividad,
                       "cuando": _fecha(momento)}, galleta=u["galleta"])
        self.srv.post("/api/musica/captura",
                      {"cancion": cid, "tipo": "inicio", "segundos": 0,
                       "origen": origen, "cuando": _fecha(momento)},
                      galleta=u["galleta"])
        self.srv.post("/api/musica/captura",
                      {"cancion": cid, "tipo": "fin", "segundos": escuchado,
                       "origen": origen, "cuando": _fecha(momento)},
                      galleta=u["galleta"])
        return completa

    def _buscando(self, nombre, canciones, momento):
        u = self.usuarios[nombre]
        consulta = random.choice(CONSULTAS)
        ids = [c["id"] for c in canciones
               if consulta.split()[0].lower() in
               (c.get("titulo") or "").lower()] or \
              [c["id"] for c in canciones[:6]]
        self.srv.post("/api/musica/busqueda",
                      {"consulta": consulta, "resultados_ids": ids,
                       "seleccionada": random.choice(ids),
                       "cuando": _fecha(momento)}, galleta=u["galleta"])

    def _listas(self, nombre, canciones):
        u = self.usuarios[nombre]
        nombre_lista = random.choice(
            ["Para el gym", "Estudio", "Relax", "Viaje", "Fiesta"])
        st, js, _ = self.srv.post("/api/listas", {"nombre": nombre_lista},
                                  galleta=u["galleta"])
        if st != 200:
            return
        lid = js.get("lista", {}).get("id")
        if not lid:
            return
        for c in random.sample(canciones, min(5, len(canciones))):
            # Solo se puede añadir lo propio o lo de la casa.
            if c.get("usuario_id") and c.get("usuario_id") != u["id"]:
                continue
            self.srv.post("/api/lista-anadir", {"lista": lid, "cancion": c["id"]},
                          galleta=u["galleta"])

    # ------------------------------------------------------------- generación
    def generar(self):
        canciones = self._canciones_de_la_casa()
        if not canciones:
            raise RuntimeError("no hay canciones para simular")
        self._crear_usuarios()
        total_escuchas = 0
        print("[sim] generando %d días para %d usuarios sobre %d canciones"
              % (self.dias, len(self.usuarios), len(canciones)))
        for nombre, info in self.usuarios.items():
            perfil = info["perfil"]
            for dia in self._dias_activos(perfil):
                dia_dt = (self.primer_dia + timedelta(days=dia)).replace(
                    hour=random.randint(8, 22))
                actividad = _elegir(perfil["actividades"])
                escuchas = perfil["escuchas_dia"] + random.randint(-2, 3)
                por_dia = 0
                for _ in range(max(1, escuchas)):
                    momento = dia_dt.replace(
                        minute=random.randint(0, 59),
                        second=random.randint(0, 59))
                    cancion = random.choice(canciones)
                    origen = random.choice(["busqueda", "lista", "aleatoria",
                                            "experiencia", "recomendacion",
                                            "directo"])
                    completa = self._escuchar(nombre, cancion, actividad,
                                             momento, origen)
                    por_dia += 1
                    total_escuchas += 1
                    # De vez en cuando, una búsqueda real.
                    if random.random() < 0.25:
                        self._buscando(nombre, canciones, momento)
                    if completa and random.random() < 0.4:
                        self.srv.post("/api/favorito", {"cancion": cancion["id"]},
                                      galleta=info["galleta"])
                self.srv.post("/api/experience/fin",
                              {"cuando": _fecha(dia_dt.replace(hour=23))},
                              galleta=info["galleta"])
            if random.random() < 0.7:
                self._listas(nombre, canciones)
        print("[sim] actividad generada: %d reproducciones" % total_escuchas)
        return total_escuchas


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="Simulador real de SoundDS")
    p.add_argument("--dias", type=int, default=30)
    p.add_argument("--usuarios", type=int, default=8)
    p.add_argument("--mantener", action="store_true",
                   help="no se usa ya (los datos quedan igual): marcado para "
                        "no borrar el directorio al inspeccionarlo")
    args = p.parse_args()
    s = Simulador(args.dias, args.usuarios, args.mantener).abrir()
    try:
        s.generar()
    finally:
        s.cerrar()
    print("[sim] listo. Los datos están en %s" % DATOS_SIM)