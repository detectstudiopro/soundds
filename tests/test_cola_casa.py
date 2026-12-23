"""Cola hacia la Pi (23/12/2026): máximo 3 resoluciones simultáneas.

50 usuarios picando a la vez no deben tumbar la Pi ni la domótica:
quien no entra en la cola sigue por el respaldo.
Uso: python3 -m pytest tests/test_cola_casa.py -q
"""
import os, sys, threading, time
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.environ.setdefault("SOUNDDS_DATOS", os.path.join(BASE, "tests", "tmp-cola-datos"))
import servidor  # noqa: E402

def test_maximo_tres_simultaneas_hacia_la_pi():
    dentro = {"ahora": 0, "max": 0}
    cerrojo = threading.Lock()
    def lenta(ficha):
        with cerrojo:
            dentro["ahora"] += 1
            dentro["max"] = max(dentro["max"], dentro["ahora"])
        time.sleep(0.25)
        with cerrojo:
            dentro["ahora"] -= 1
        return {"ok": True, "url": "https://ejemplo.test/a.mp3"}
    viejo = servidor._preguntar_a_casa_sin_cola
    servidor._preguntar_a_casa_sin_cola = lenta
    try:
        hilos = [threading.Thread(target=servidor._preguntar_a_casa,
                                  args=({"id": str(i)},)) for i in range(12)]
        [h.start() for h in hilos]; [h.join() for h in hilos]
    finally:
        servidor._preguntar_a_casa_sin_cola = viejo
    assert dentro["max"] <= servidor.CASA_MAX_SIMULTANEAS == 3
