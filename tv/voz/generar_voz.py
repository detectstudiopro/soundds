#!/usr/bin/env python3
"""Genera los packs de voz del presentador de la tele (ElevenLabs, v3).

La clave NO se escribe aquí: se lee de launchctl (memoria) al ejecutar.

- ca: Gabriel (catalán nativo, aprobado por Albert el 15-16/12/2026).
  Frases en fonética catalana para que la r final no suene
  (presentadó, jugà...) y etiquetas [cheerful]/[excited] para que suene animado.
- es: Daniel (castellano peninsular). Una voz catalana leyendo español
  sonaba con acento latino/catalán, por eso los packs van separados.

La salida es M4A (AAC) con 0,35 s de silencio delante y 0,6 s detrás:
sin eso el reproductor se come la primera palabra («Hola!» sonaba «ola»)
y la última se corta en seco.

Uso:  python3 tv/voz/generar_voz.py [ca|es|todo] [--forzar]
"""

import json
import os
import subprocess
import sys
import wave

MODELO = "eleven_v3"
AQUI = os.path.dirname(os.path.abspath(__file__))

VOCES = {
    "ca": "gVPrsdPwbJWr1d81hITr",  # Gabriel - Clear Catalan
    "es": "KU1CYCFsZtASTp1xujHS",  # Daniel - Young & Incredibly Natural (peninsular)
}

FRASES = {
    "ca": {
        "hola": "[cheerful] Hola! Soc el teu presentadó. Benvingut a SoundDS!",
        "comencem": "[excited] Comencem!",
        "endevina_canco": "[excited] Endevina la cançó!",
        "endevina_artista": "[excited] Qui canta aquesta cançó? Escolta!",
        "endevina_decada": "[cheerful] De quina dècada és?",
        "endevina_anunci": "[excited] De quin anunci es tracta!",
        "quina_canco": "[cheerful] Quina cançó sona?",
        "quina_marca": "[cheerful] Quina marca anunciava?",
        "molt_be": "[excited] Molt bé, ho has encertat!",
        "correcte": "[excited] Correcte!",
        "casi": "[cheerful] Gairebé! Vinga, una altra vegada!",
        "fallo": "[cheerful] Ups! No era aquesta.",
        "altra_ronda": "[excited] Vinga, una altra vegada!",
        "ultima": "[excited] Ara ve la darrera ronda!",
        "karaoke": "[excited] Ara cantem tots plegats!",
        "posa_canco": "Primer posa una cançó.",
        "record": "[excited] Nou rècord!",
        "gracies": "[cheerful] Moltes gràcies!",
        "ruleta": "[excited] A veure què surt!",
        # Mode grup (24/12/2026, pilot guanyador_final aprovat per Albert)
        "torn_seguent": "[cheerful] Següent torn. A veure qui s'hi posa ara.",
        "torn_ultim": "[excited] Últim torn d'aquest joc. Tot o res.",
        "encert_1": "[excited] Correcte! Això sí que és tenir orella.",
        "encert_2": "[excited] Molt bé! Punt directe al marcadó.",
        "encert_3": "[excited] Exacte! Ni jo ho hauria dit tan ràpid.",
        "ratxa_grup": "[excited] Quina ratxa! Els altres comencen a tremolar.",
        "error_1": "[cheerful] Ui, no. Aquesta resta punts.",
        "error_2": "[cheerful] Fallada! El marcadó no perdona.",
        "error_3": "[cheerful] Gairebé, però no. Punts fora.",
        "empat": "[excited] Empat al capdamunt. Això s'escalfa.",
        "lider": "[excited] Nou líder! Canvi de rei a la pista.",
        "guanyador_joc": "[excited] Tenim guanyadó d'aquest joc. Enhorabona!",
        "seguent_joc": "[cheerful] Següent joc. Tothom a zero, a tornar-hi.",
        "guanyador_final": "[excited] I el guanyadó final és... Enhorabona, campió!",
        "revanja": "[cheerful] Revanja? Els perdedós segur que sí.",
    },
    "es": {
        "hola": "[cheerful] ¡Hola! Soy tu presentador. ¡Bienvenido a SoundDS!",
        "comencem": "[excited] ¡Empezamos!",
        "endevina_canco": "[excited] ¡Adivina la canción!",
        "endevina_artista": "[excited] ¿Quién canta esta canción? ¡Escucha!",
        "endevina_decada": "[cheerful] ¿De qué década es?",
        "endevina_anunci": "[excited] ¿De qué anuncio se trata?",
        "quina_canco": "[cheerful] ¿Qué canción suena?",
        "quina_marca": "[cheerful] ¿Qué marca anunciaba?",
        "molt_be": "[excited] ¡Muy bien, lo has acertado!",
        "correcte": "[excited] ¡Correcto!",
        "casi": "[cheerful] ¡Casi! Venga, ¡otra vez!",
        "fallo": "[cheerful] ¡Ups! No era esa.",
        "altra_ronda": "[excited] ¡Venga, otra vez!",
        "ultima": "[excited] ¡Ahora viene la última ronda!",
        "karaoke": "[excited] ¡Ahora cantamos todos juntos!",
        "posa_canco": "Primero pon una canción.",
        "record": "[excited] ¡Nuevo récord!",
        "gracies": "[cheerful] ¡Muchas gracias!",
        "ruleta": "[excited] ¡A ver qué sale!",
        # Modo grupo (24/12/2026, piloto guanyador_final aprobado por Albert)
        "torn_seguent": "[cheerful] Siguiente turno. A ver quién se pone ahora.",
        "torn_ultim": "[excited] Último turno de este juego. Todo o nada.",
        "encert_1": "[excited] ¡Correcto! Eso sí que es tener oído.",
        "encert_2": "[excited] ¡Muy bien! Punto directo al marcador.",
        "encert_3": "[excited] ¡Exacto! Ni yo lo habría dicho tan rápido.",
        "ratxa_grup": "[excited] ¡Qué racha! Los demás empiezan a temblar.",
        "error_1": "[cheerful] Uy, no. Esta resta puntos.",
        "error_2": "[cheerful] ¡Fallada! El marcador no perdona.",
        "error_3": "[cheerful] Casi, pero no. Puntos fuera.",
        "empat": "[excited] Empate en lo alto. Esto se calienta.",
        "lider": "[excited] ¡Nuevo líder! Cambio de rey en la pista.",
        "guanyador_joc": "[excited] Tenemos ganador de este juego. ¡Enhorabuena!",
        "seguent_joc": "[cheerful] Siguiente juego. Todos a cero, otra vez.",
        "guanyador_final": "[excited] Y el ganador final es... ¡Enhorabuena, campeón!",
        "revanja": "[cheerful] ¿Revancha? Los perdedores seguro que sí.",
    },
}


def clave():
    r = subprocess.run(
        ["launchctl", "getenv", "ELEVENLABS_API_KEY"], capture_output=True, text=True
    )
    k = (r.stdout or "").strip()
    if not k:
        sys.exit("Falta ELEVENLABS_API_KEY en launchctl")
    return k


def relleno(mp3):
    """Pasa el MP3 a M4A con silencio delante (0,35 s) y detrás (0,6 s)."""
    tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), "opencode", "pad")
    os.makedirs(tmp, exist_ok=True)
    wav = os.path.join(tmp, "in.wav")
    wav2 = os.path.join(tmp, "out.wav")
    subprocess.run(
        ["afconvert", "-f", "WAVE", "-d", "LEI16", mp3, wav],
        check=True,
        capture_output=True,
    )
    w = wave.open(wav)
    n, sr, an, sw = w.getnframes(), w.getframerate(), w.getnchannels(), w.getsampwidth()
    datos = w.readframes(n)
    w.close()
    o = wave.open(wav2, "wb")
    o.setnchannels(an)
    o.setsampwidth(sw)
    o.setframerate(sr)
    o.writeframes(
        b"\x00" * int(sr * 0.35) * an * sw + datos + b"\x00" * int(sr * 0.6) * an * sw
    )
    o.close()
    destino = mp3[:-4] + ".m4a"
    subprocess.run(
        ["afconvert", "-f", "m4af", "-d", "aac", "-b", "128000", wav2, destino],
        check=True,
        capture_output=True,
    )
    os.remove(mp3)
    return destino


def generar(idioma, k, forzar):
    destino = os.path.join(AQUI, idioma)
    os.makedirs(destino, exist_ok=True)
    nuevas = 0
    for nombre, texto in FRASES[idioma].items():
        m4a = os.path.join(destino, nombre + ".m4a")
        if not forzar and os.path.exists(m4a) and os.path.getsize(m4a) > 5000:
            continue  # ya está: no gastamos cuota dos veces
        ruta = os.path.join(destino, nombre + ".mp3")
        cuerpo = json.dumps(
            {"text": texto, "model_id": MODELO, "language_code": idioma}
        )
        subprocess.run(
            [
                "curl",
                "-s",
                "-X",
                "POST",
                f"https://api.elevenlabs.io/v1/text-to-speech/{VOCES[idioma]}"
                "?output_format=mp3_44100_128",
                "-H",
                f"xi-api-key: {k}",
                "-H",
                "Content-Type: application/json",
                "-d",
                cuerpo,
                "-o",
                ruta,
            ],
            capture_output=True,
            text=True,
        )
        if os.path.getsize(ruta) < 5000:
            print(f"  ✗ {idioma}/{nombre}: {open(ruta).read()[:160]}")
            os.remove(ruta)
            continue
        relleno(ruta)
        nuevas += 1
        print(f"  ✓ {idioma}/{nombre}.m4a ({os.path.getsize(m4a) // 1024} KB)")
    return nuevas


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    cual = args[0] if args else "todo"
    idiomas = ["ca", "es"] if cual == "todo" else [cual]
    k = clave()
    total = 0
    for i in idiomas:
        print(f"[{i}]")
        total += generar(i, k, "--forzar" in sys.argv)
    print(f"nuevas: {total}")
