#!/usr/bin/env python3
"""SoundDS — servidor propio, independiente de SkateDS.

Comparte el DISEÑO de acceso de SkateDS (PBKDF2-HMAC-SHA256 con sal por
usuario, cookie de sesión httpOnly, códigos de un solo uso guardados como
hash) porque es un patrón probado y correcto. NO comparte ni un fichero con
SkateDS: sus usuarios, su base y sus sesiones viven en esta carpeta.

Arranque:  python3 servidor.py 8901
"""

import hashlib
import hmac
import http.cookies
import http.server
import json
import os
import re
import secrets
import shutil
import smtplib
import socketserver
import sqlite3
import string
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from email import policy as _policy_email
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

# Política de los correos. `max_line_length=None` es la clave: sin él, una
# dirección larga (el enlace de baja, de unos 90 caracteres) se parte en dos
# líneas y el cliente la muestra partida; con None llega entera y sin codificar,
# que es lo que hace falta para que la baja en un clic funcione. El cuerpo se
# sigue enviando en quoted-printable (`cte_type="7bit"`), como siempre.
# max_line_length=None rompia set_content en Python 3.11 (comparacion
# int <= NoneType al codificar el texto, 18/12/2026: los correos no
# salian). 78 es el estandar RFC 5322; con cte_type 7bit sale bien.
_POLITICA_CORREO = _policy_email.EmailPolicy(max_line_length=78, cte_type="7bit")
from functools import partial
from html import escape
from urllib.parse import unquote, urlparse, parse_qs, quote

# # # En pruebas automáticas se puede sustituir el motor por uno simulado, para
# que la suite no dependa de internet: SOUNDDS_MOTOR_SIMULADO apunta a una
# carpeta con un módulo `motor` de mentira (ver tests/simulado).
_SIM = os.environ.get("SOUNDDS_MOTOR_SIMULADO")
if _SIM:
    sys.path.insert(0, _SIM)
from motor import fuentes  # motor musical de SoundDS (independiente)
from motor import tv_codigos  # códigos de instalación de la APK en la tele
from motor import enlaces  # leer enlaces y buscar alternativas
from motor import plataformas  # importador universal de listas (adaptadores)
from motor import sponsorblock  # segmentos intro/sponsor a saltar
from motor import audio_specs  # bits y frecuencia reales de un fichero
from motor.auth_externo import NucleoAuthExterno, ResultadoAuth
from motor.auth_google import AdaptadorGoogle
from motor.auth_microsoft import AdaptadorMicrosoft

# ============================================================
# MEMORIA CORTA DE RESOLUCIONES
# ============================================================
# Albert (06/12/2026): «al pulsar play tarda 5-6 segundos». La dirección de
# una fuente remota caduca, pero no en 10 minutos: con esta memoria, volver a
# poner la MISMA canción es instantáneo. Si una dirección guardada ya no
# vale, el frontal lo arregla solo (falloDeAudio reintenta con reintento), así
# que nadie se queda sin música por una dirección vieja.
_RESUELTOS = {}
_RESUELTOS_MAX = 200
_RESUELTOS_TTL = 600  # segundos (10 min)

# Dirección de audio -> ficha que la trajo, con vida más larga que la memoria
# de arriba. Sin esto el proxy de audio no tenía por dónde re-resolver cuando
# YouTube caducaba una dirección: la caché ya no apuntaba a ella (se había
# invalidado en el primer 403 o había pasado el TTL de 10 minutos) y el
# navegador seguía pidiendo LA VIEJA en cada tramo → 502 → «no suena nada»
# (medido en producción 17/12/2026: 194 peticiones con 403 y solo 16 con
# re-resolución; el resto acababa mudo en Android/PWA).
_URLS_FICHAS = {}
_URLS_FICHAS_MAX = 500
_URLS_FICHAS_TTL = 3600  # segundos (1 h)


def _clave_resolucion(ficha):
    return (
        str(ficha.get("fuente") or ""),
        str(ficha.get("id_externo") or ""),
        str(ficha.get("id") or ""),
        str(ficha.get("preferir_album") or ""),
        str(ficha.get("titulo") or "")[:80],
        str(ficha.get("artista") or "")[:60],
    )


def _resolver_con_memoria(ficha):
    """Resuelve la dirección del audio, con memoria corta de 10 minutos.

    Con ficha.forzar (reintento del cliente tras un fallo de audio) NO se
    lee ninguna caché: la dirección cacheada es justo la que acaba de
    fallar, y devolverla otra vez condenaba el reintento (29/12/2026)."""
    forzar = bool((ficha or {}).get("forzar"))
    clave = _clave_resolucion(ficha)
    ahora = time.time()
    fila = None if forzar else _RESUELTOS.get(clave)
    if fila and ahora - fila[0] < _RESUELTOS_TTL:
        guardado = dict(fila[1])
        # Una dirección caducada NO sirve aunque esté recién guardada: el
        # navegador recibiría 403 y la canción saldría muda (12/12/2026).
        if not fuentes.url_vencida(guardado.get("url")):
            return guardado
        _RESUELTOS.pop(clave, None)
    res = fuentes.resolver(ficha, forzar=forzar)
    if res.get("ok"):
        if len(_RESUELTOS) >= _RESUELTOS_MAX:
            # se tiran las más viejas antes de añadir
            for k in sorted(_RESUELTOS, key=lambda k: _RESUELTOS[k][0])[
                : max(1, _RESUELTOS_MAX // 4)
            ]:
                _RESUELTOS.pop(k, None)
        _RESUELTOS[clave] = (ahora, res, ficha)
        _apuntar_url_ficha(res.get("url"), ficha)
    return res


def _invalidar_url_audio(url):
    """De la memoria del servidor, tira toda resolución que apunte a ESTA
    dirección y devuelve su ficha (para volver a resolverla). Lo complementa
    a `fuentes.invalidar_por_url`: aquí vive la caché de 10 minutos."""
    fuera = None
    mala = str(url or "")
    for k in list(_RESUELTOS):
        try:
            if _RESUELTOS[k][1].get("url") == mala:
                if fuera is None and len(_RESUELTOS[k]) > 2:
                    fuera = _RESUELTOS[k][2]
                del _RESUELTOS[k]
        except Exception:
            pass
    return fuera


def _apuntar_url_ficha(url, ficha):
    """Recuerda qué ficha trajo ESTA dirección (para poder re-resolverla)."""
    try:
        if not url or not ficha:
            return
        ahora = time.time()
        for k in list(_URLS_FICHAS):
            try:
                if ahora - _URLS_FICHAS[k][0] > _URLS_FICHAS_TTL:
                    del _URLS_FICHAS[k]
            except Exception:
                pass
        if len(_URLS_FICHAS) >= _URLS_FICHAS_MAX:
            for k in sorted(_URLS_FICHAS, key=lambda k: _URLS_FICHAS[k][0])[
                : max(1, _URLS_FICHAS_MAX // 4)
            ]:
                _URLS_FICHAS.pop(k, None)
        _URLS_FICHAS[str(url)] = (ahora, ficha)
    except Exception:
        pass


def _ficha_de_url(url):
    """La ficha que trajo esta dirección, o None si no se recuerda."""
    try:
        clave = str(url or "")
        fila = _URLS_FICHAS.get(clave)
        if not fila:
            return None
        if time.time() - fila[0] > _URLS_FICHAS_TTL:
            _URLS_FICHAS.pop(clave, None)
            return None
        return fila[1]
    except Exception:
        return None


def _re_resolver_tras_403(ficha, url_vieja):
    """Re-resolución tras un 403 del proxy: CASA (Pi) primero, nunca solo
    local (22/12/2026, lista «comare», BODYPAINTING).

    Antes el proxy re-resolvía con sin_casa=True y, si salía una dirección
    distinta, la daba por buena sin probarla: con la IP del VPS rechazada
    era otra dirección muerta 403, el bucle repetía 6 veces y la Pi no
    recibía ni una llamada (resoluciones=3, última antigua). Ahora: primero
    la casa —que sirve ella el audio por /audio desde la IP residencial— y,
    si no contesta, la cadena completa de fuentes.resolver() (sin sin_casa:
    incluye respaldo). Devuelve la resolución o None."""
    if fuentes.CASA_DISPONIBLE:
        try:
            r = fuentes.CASA_DISPONIBLE(ficha)
        except Exception:
            r = None
        if r and r.get("ok") and r.get("url") and r["url"] != url_vieja:
            return r
    nueva = fuentes.resolver(ficha)
    if nueva.get("ok") and nueva.get("url") and nueva["url"] != url_vieja:
        return nueva
    return None


def _completar_fichas(lista):
    """Rellena las fichas que llegan a medias desde el recomendador.

    Las selecciones (ánimo, pedido, recomendador) se piden a la base con
    pocas columnas: id, título, portada… pero SIN `referencia` ni `archivo`.
    El cliente manda esos campos tal cual a /api/resolver y el resolvedor
    contesta «falta la referencia» → la canción no arranca (cazado el
    12/12/2026: Albert pedía «estoy cansado, ponme algo tranquilo», el
    mensaje de ánimo salía bonito y NO sonaba NADA)."""
    try:
        ids = [
            str(c.get("id") or "")
            for c in lista
            if isinstance(c, dict)
            and c.get("id")
            and not (c.get("referencia") or c.get("archivo"))
        ]
        if not ids:
            return lista
        filas = _db(
            "SELECT id, fuente, archivo, referencia, id_externo, previa, "
            "portada, duracion, genero, anio, album FROM canciones "
            "WHERE id IN (%s)" % ",".join("?" * len(ids)),
            ids,
        )
        por_id = {f.get("id"): f for f in filas}
        for c in lista:
            if not isinstance(c, dict):
                continue
            f = por_id.get(str(c.get("id") or ""))
            if not f:
                continue
            for k, v in f.items():
                if c.get(k) in (None, "") and v not in (None, ""):
                    c[k] = v
        return lista
    except Exception:
        return lista


# Traducir letra (4.2.0): caché en memoria por (texto, destino). La IA solo
# se llama una vez por letra; repetir es instantáneo.
_TRADUCCIONES = {}


def _traducir_lineas(lineas, destino, completar):
    """Traduce línea a línea vía IA. Devuelve la lista traducida o None.

    `completar(systema, usuario, max_tokens)` es la llamada a la IA (se
    puede pasar otra en pruebas). Se exige el MISMO número de líneas: si el
    modelo se inventa otra cosa, se devuelve None y la app lo dice."""
    import hashlib as _hl

    destino = "ca" if str(destino or "")[:2].lower() == "ca" else "es"
    clave_cache = (
        _hl.sha256("\n".join(lineas).encode("utf-8")).hexdigest()[:16],
        destino,
    )
    if clave_cache in _TRADUCCIONES:
        return list(_TRADUCCIONES[clave_cache])
    idioma = "catalán" if destino == "ca" else "español"
    sistema = (
        "Eres un traductor de letras de canciones. Respondes SOLO con un "
        "array JSON de strings: la traducción de cada línea al idioma "
        "pedido, en el mismo orden y EXACTAMENTE el mismo número de "
        "líneas. Sin comentarios ni explicaciones."
    )
    usuario = "Traduce estas líneas al %s. Devuelve solo el array JSON:\n%s" % (
        idioma,
        json.dumps(lineas, ensure_ascii=False),
    )
    texto = completar(sistema, usuario, 1500) or ""
    m = re.search(r"\[.*\]", texto, re.S)
    if not m:
        return None
    try:
        arr = json.loads(m.group(0))
    except Exception:
        return None
    if (
        not isinstance(arr, list)
        or len(arr) != len(lineas)
        or not all(isinstance(x, str) for x in arr)
    ):
        return None
    if len(_TRADUCCIONES) >= 60:
        _TRADUCCIONES.pop(next(iter(_TRADUCCIONES)))
    _TRADUCCIONES[clave_cache] = list(arr)
    return arr


BASE = os.path.dirname(os.path.abspath(__file__))
# SOUNDDS_DATOS permite apuntar a otro directorio de datos: lo usa la suite de
# pruebas para no tocar los datos reales de casa. Si no se pone, es el de
# siempre (soundds/datos).
DATOS = os.environ.get("SOUNDDS_DATOS") or os.path.join(BASE, "datos")

# Modo demostración: cuando esta variable está puesta, TODO lo que se guarda
# queda marcado como «simulado» (columna «simulada»=1). Lo usan el simulador
# y la galería de demostración: generan actividad con las funciones reales de
# la app, pero la marca permite distinguirla de los datos verdaderos y
# borrarla sola, sin arrasar con nada real. En el servidor de casa NUNCA está
# puesta, así que sus datos nunca se marcan.
MODO_SIMULADO = bool(os.environ.get("SOUNDDS_MODO_SIMULADO"))
RUTA_USUARIOS = os.path.join(DATOS, "usuarios.json")
RUTA_RECUP = os.path.join(DATOS, "recuperaciones.json")
RUTA_SMTP = os.path.join(DATOS, "smtp.json")
RUTA_OAUTH = os.path.join(DATOS, "oauth.json")  # credenciales Google/Microsoft
RUTA_ENVIOS = os.path.join(DATOS, "envios.json")  # historial de envíos
RUTA_CONSENT = os.path.join(DATOS, "consentimientos.json")
RUTA_CONFIG = os.path.join(DATOS, "config.json")
RUTA_LETRAS = os.path.join(DATOS, "letras")
RUTA_MUSICA = os.path.join(DATOS, "musica")
RUTA_CARATULAS = os.path.join(DATOS, "musica", "caratulas")
RUTA_VERSION = os.path.join(BASE, "version.txt")

# Extensiones de música que se aceptan al subir, con su tipo MIME.
TIPOS_AUDIO = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".webm": "audio/webm",
}
MAX_AUDIO = 400 * 1024 * 1024  # 400 MB por canción, de sobra para un FLAC
MAX_IMAGEN = 12 * 1024 * 1024  # las carátulas no pasan de 12 MB


def ruta_protegida(ruta):
    """¿Esta ruta toca datos que nunca se sirven por HTTP?

    Se comprueba TAL CUAL y también DESCODIFICADA: `/datos%2Fusuarios.json`
    no empieza por /datos/ pero, una vez decodificada, sí lo es, y el
    servidor de ficheros estático acabaría sirviendo las credenciales."""
    for forma in (ruta, unquote(ruta)):
        if forma.startswith("/datos/") or forma == "/datos":
            return True
        if os.path.basename(forma) in NUNCA_SERVIR:
            return True
    return False


# ================= ESCUCHAR JUNTOS («Amb els teus») =================
# Salas de escucha compartida. VIVEN EN MEMORIA: son de usar y tirar, no se
# guardan en la base de datos. Si el servidor se reinicia, las salas se
# pierden y quien estaba dentro vuelve a crear o a unirse: nada que arreglar
# y ningún dato en peligro.
SALAS = {}
SALA_MAX_SEGUNDOS = 2 * 3600  # una sala sin latido se borra a las 2 h
# Letras que se confunden al dictarlas por teléfono: fuera.
_SALA_ABECEDARIO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _codigo_sala(donde=None):
    """Un código de 5 letras que no esté ya ocupado en ESTA lista de salas."""
    if donde is None:
        donde = SALAS
    import random

    while True:
        codigo = "".join(random.choice(_SALA_ABECEDARIO) for _ in range(5))
        if codigo not in donde:
            return codigo


def _sala_limpiar():
    ahora = time.time()
    for codigo in [
        c for c, s in SALAS.items() if ahora - s.get("latido", 0) > SALA_MAX_SEGUNDOS
    ]:
        del SALAS[codigo]


# --------------------------- DÚO DE KARAOKE (dos móviles cantando a la vez)
# Dos personas, la MISMA canción, cada una con SU MITAD de frases y la nota
# juntada al final. Vive en memoria, igual que las salas de «Amb els teus»:
# si el servidor se reinicia, se vuelve a crear. Ningún dato en peligro.
DUOS = {}
DUO_MAX_SEGUNDOS = 2 * 3600


def _duo_limpiar():
    ahora = time.time()
    for codigo in [
        c for c, d in DUOS.items() if ahora - d.get("latido", 0) > DUO_MAX_SEGUNDOS
    ]:
        del DUOS[codigo]


def _duo_entero(v):
    """Un entero de los que manda el cliente, achatado a algo razonable."""
    try:
        return max(0, min(10**6, int(v)))
    except (TypeError, ValueError):
        return 0


def _duo_juntar(duo):
    """Las DOS notas convertidas en UNA: puntos y frases sumados, nota media.

    Es el resultado que ven los dos móviles al final: lo calcula el servidor
    para que sea el MISMO en los dos (si cada uno lo calculara solo, podrían
    discrepar). None mientras falte una de las dos mitades."""
    gente = list((duo.get("notas") or {}).values())
    if len(gente) < 2:
        return None
    n = len(gente)

    def media(campo):
        return round(sum(g.get(campo, 0) for g in gente) / n)

    return {
        "puntos": sum(g.get("puntos", 0) for g in gente),
        "frases": sum(g.get("frases", 0) for g in gente),
        "nota": media("nota"),
        "afinacion": media("afinacion"),
        "precision": media("precision"),
        "gente": gente,
    }


# ================= MODO FIESTA (cola colaborativa) =================
# Una persona abre la fiesta y los demás añaden canciones a la MISMA cola
# desde su móvil, sin entrar en la app de nadie. Vive en memoria, como las
# salas de «Amb els teus»: si el servidor se reinicia, se pierde y se vuele a
# abrir. Ningún dato en peligro.
FIESTAS = {}
FIESTA_MAX_SEGUNDOS = 6 * 3600


def _fiesta_limpiar():
    ahora = time.time()
    for c in [
        c
        for c, f in FIESTAS.items()
        if ahora - f.get("latido", 0) > FIESTA_MAX_SEGUNDOS
    ]:
        del FIESTAS[c]


def version():
    """Número de versión de la app. Vive en version.txt para que lo lean
    tanto el servidor como la interfaz, y no haya dos sitios que discrepen."""
    try:
        with open(RUTA_VERSION, encoding="utf-8") as f:
            return f.read().strip() or "0.0.0"
    except Exception:
        return "0.0.0"


VERSION_ACTUAL = version()  # la versión que está corriendo ahora mismo

SAL_ITER = 200_000  # mismas iteraciones que SkateDS
TTL_SESION = 30 * 24 * 3600  # 30 días
TTL_CODIGO = 15 * 60  # 15 minutos
MIN_CLAVE = 8
MAX_CUERPO = 2 * 1024 * 1024

# Nunca se sirven por HTTP: credenciales, códigos y la base de datos.
NUNCA_SERVIR = {
    "servidor.py",
    "usuarios.json",
    "recuperaciones.json",
    "smtp.json",
    "ia.json",  # claves de la IA: fuera del repo y del paquete
    "soundds.db",
    "soundds.db-wal",
    "soundds.db-shm",
    "datos",
}

os.makedirs(DATOS, exist_ok=True)


# ================================================================
# AUTENTICACIÓN EXTERNA (Google y Microsoft)
# ================================================================
# Núcleo compartido y adaptadores de proveedor. Se inicializan en main()
# una vez que el servidor conoce la URL base de callbacks.
# Si no hay credenciales OAuth, el servidor arranca normalmente y el acceso
# tradicional (usuario/contraseña) sigue funcionando sin cambios.
NUCLEO_AUTH_EXTERNO = None  # type: NucleoAuthExterno | None
ADAPTADOR_GOOGLE = None  # type: AdaptadorGoogle | None
ADAPTADOR_MICROSOFT = None  # type: AdaptadorMicrosoft | None
_URL_BASE_PUBLICA = ""  # URL usada al inicializar: sirve para reiniciar adaptadores

RUTA_AUTH_DB = os.path.join(DATOS, "soundds.db")  # misma BD que el resto


def _auditoria_auth(accion, usuario_id, proveedor, detalle):
    """Registro de auditoría de autenticación externa."""
    print(
        "[SoundDS auth externa] %s | usuario=%s | proveedor=%s | %s"
        % (time.strftime("%Y-%m-%d %H:%M:%S"), usuario_id, proveedor, detalle)
    )


def inicializar_auth_externo(base_url):
    """Crea el núcleo de auth externa y los adaptadores de Google y Microsoft.

    Las credenciales las pone el ADMINISTRADOR desde el panel y viven en
    datos/oauth.json. Si no hay guardadas, cada adaptador cae a su variable
    de entorno (GOOGLE_CLIENT_ID, MICROSOFT_CLIENT_ID...), que es como se
    configura en producción. Sin credenciales de ningún tipo el adaptador
    queda «sin configurar» y el acceso de siempre sigue funcionando.
    """
    global NUCLEO_AUTH_EXTERNO, ADAPTADOR_GOOGLE, ADAPTADOR_MICROSOFT
    global _URL_BASE_PUBLICA

    nucleo = NucleoAuthExterno(
        db_path=RUTA_AUTH_DB,
        usuarios_ruta=RUTA_USUARIOS,
        crear_sesion_fn=crear_sesion,
        usuarios_fn=usuarios,
        usuario_por_id_fn=usuario_por_id,
        usuario_por_email_fn=usuario_por_email,
        crear_usuario_fn=crear_usuario,
        auditoria_fn=_auditoria_auth,
    )
    NUCLEO_AUTH_EXTERNO = nucleo
    _URL_BASE_PUBLICA = base_url or ""

    cred = oauth_cfg()
    g = cred.get("google", {})
    ms = cred.get("microsoft", {})

    cb_google = (base_url or "").rstrip("/") + "/api/auth/google/callback"
    cb_microsoft = (base_url or "").rstrip("/") + "/api/auth/microsoft/callback"

    ADAPTADOR_GOOGLE = AdaptadorGoogle(
        nucleo,
        cb_google,
        client_id=g.get("client_id"),
        client_secret=g.get("client_secret"),
    )
    ADAPTADOR_MICROSOFT = AdaptadorMicrosoft(
        nucleo,
        cb_microsoft,
        client_id=ms.get("client_id"),
        client_secret=ms.get("client_secret"),
        tenant_id=ms.get("tenant_id"),
    )

    print("[SoundDS auth externa] inicializada")
    print(
        "  Google:    %s"
        % ("configurada" if ADAPTADOR_GOOGLE.configurado else "sin credenciales")
    )
    print(
        "  Microsoft: %s"
        % ("configurada" if ADAPTADOR_MICROSOFT.configurado else "sin credenciales")
    )


# ---------------------------------------------------------------- OAuth (admin)
# Credenciales de los proveedores externos, guardadas por el administrador
# desde el panel. Viven en el disco del servidor (datos/oauth.json) y NUNCA
# viajan al navegador: de aquí solo sale si están guardadas y una pista.

PROVEEDORES_OAUTH = ("google", "microsoft")


# ------------------------------------------------------- consentimientos
# Finalidades para las que se puede dar (o quitar) el consentimiento. La de
# «servicio» no se guarda: sin ella la app no puede funcionar. Los TEXTOS
# legales definitivos debe revisarlos un profesional: aquí solo queda
# registrada la version que la persona aceptó.
FINALIDADES = ("servicio", "personalizacion", "resumenes", "comunicaciones")
VERSION_TEXTOS = "2026-11-22"


def consent_leer():
    try:
        with open(RUTA_CONSENT, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def consent_de(uid):
    return consent_leer().get(uid) or {}


def consent_actualizar(uid, finalidad, accion):
    """Guarda el consentimiento (o su revocacion) con version y fecha."""
    if finalidad not in FINALIDADES or finalidad == "servicio":
        return None
    d = consent_leer()
    usu = d.setdefault(uid, {})
    usu[finalidad] = {
        "accion": "aceptar" if accion != "revocar" else "revocar",
        "version": VERSION_TEXTOS,
        "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _escribir_json(RUTA_CONSENT, d)
    return usu[finalidad]


RUTA_TOKENS_USADOS = os.path.join(DATOS, "tokens_usados.json")


def _secreto_tokens():
    """Secreto para firmar los tokens de los enlaces de los correos. Se
    genera una vez y vive en la configuracion del servidor."""
    cfg = config_leer()
    sec = (cfg.get("token_secreto") or "").strip()
    if not sec:
        sec = secrets.token_urlsafe(32)
        cfg["token_secreto"] = sec
        _escribir_json(RUTA_CONFIG, cfg)
    return sec


def _token_lista(lid, uid, dias=7):
    """Token que autoriza a ESA persona a aceptar ESA lista desde su correo.

    Lleva dentro la lista, la persona y la caducidad, firmados con el secreto
    del servidor: nadie puede fabricar uno ni cambiarlo sin el secreto."""
    exp = int(time.time() + dias * 86400)
    carga = "%s.%s.%d" % (lid, uid, exp)
    mac = hmac.new(
        _secreto_tokens().encode("utf-8"), carga.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return "%s.%s" % (carga, mac)


def _token_lista_valido(token):
    """Comprueba firma y caducidad. Devuelve (lid, uid) o None."""
    try:
        partes = (token or "").split(".")
        if len(partes) != 4:
            return None
        lid, uid, exp = partes[0], partes[1], int(partes[2])
        if exp < int(time.time()):
            return None
        mac = hmac.new(
            _secreto_tokens().encode("utf-8"),
            ("%s.%s.%d" % (lid, uid, exp)).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if mac != partes[3]:
            return None
        return lid, uid
    except Exception:
        return None


def _token_lista_usar(token):
    """Marca el token como usado (un solo uso). Devuelve False si ya se usó."""
    ruta = RUTA_TOKENS_USADOS
    try:
        with open(ruta, encoding="utf-8") as f:
            usados = set(json.load(f))
    except Exception:
        usados = set()
    huella = hashlib.sha256(token.encode("utf-8")).hexdigest()
    if huella in usados:
        return False
    usados.add(huella)
    _escribir_json(ruta, sorted(usados)[-500:])  # no se guardan miles
    return True


def consent_activo(uid, finalidad):
    """¿Está activo el consentimiento de esta finalidad?

    Por decisión del propietario (24/11/2026), una cuenta nace con TODO
    activado: personalización, resúmenes y comunicaciones. Quien no quiera que
    se recojan sus datos tiene que quitarlo a mano en «Privacidad y mis datos».

    Antes ocurría al revés: sin un registro guardado el consentimiento se
    consideraba sin confirmar y la casilla salía desmarcada, así que el usuario
    tenía que dar seis clics para algo que la mayoría deja puesto.

    «servicio» no es una elección: sin eso la aplicación no funciona.
    """
    if finalidad == "servicio":
        return True
    c = consent_de(uid).get(finalidad)
    if c and c.get("accion") == "revocar":
        return False  # lo quitó a mano: se respeta
    return True  # por omisión, activado


# ---------------------------------------------------------------- envíos
# Historial de los envíos de correo (reales y simulados). Sirve para saber
# qué se mandó, a cuánta gente y con qué resultado, sin guardar el contenido.


def envios_leer(limite=50):
    try:
        with open(RUTA_ENVIOS, encoding="utf-8") as f:
            filas = json.load(f)
    except Exception:
        return []
    if not isinstance(filas, list):
        return []
    return filas[-limite:]


def envios_anadir(reg):
    try:
        with open(RUTA_ENVIOS, encoding="utf-8") as f:
            filas = json.load(f)
        if not isinstance(filas, list):
            filas = []
    except Exception:
        filas = []
    filas.append(reg)
    _escribir_json(RUTA_ENVIOS, filas[-200:])  # se guardan los últimos 200
    return reg


def _huella_correo(asunto, cuerpo, tipo="campaña"):
    """Huella corta de un contenido de correo.

    El mismo asunto con el mismo cuerpo (mayúsculas y espacios de los
    extremos aparte) dan la misma huella: es lo que permite no mandarle a la
    misma persona dos veces seguidas lo que ya ha recibido sin querer."""
    base = (asunto or "").strip().lower() + "\n" + (cuerpo or "").strip().lower()
    return hashlib.sha256((tipo + "\n" + base).encode("utf-8")).hexdigest()[:32]


def _ya_enviada(huella, usuario_id, dias):
    """¿Le llegó a esta cuenta esta misma campaña hace menos de N días?"""
    if not huella or not usuario_id or dias <= 0:
        return False
    limite = time.strftime(
        "%Y-%m-%d %H:%M:%S", time.localtime(time.time() - dias * 86400)
    )
    return bool(
        _db(
            "SELECT 1 FROM correo_huellas WHERE huella=? AND "
            "usuario_id=? AND cuando>=?",
            (huella, usuario_id, limite),
        )
    )


def _marcar_enviada(huella, usuario_id):
    if huella and usuario_id:
        _db(
            "INSERT OR REPLACE INTO correo_huellas VALUES (?,?,?)",
            (huella, usuario_id, time.strftime("%Y-%m-%d %H:%M:%S")),
        )


def _enviados_hoy():
    """Correo mandado hoy (las huellas de hoy): el tope diario se cuenta con
    esto, así que sigue siendo cierto aunque el servidor se reinicie."""
    desde = time.strftime("%Y-%m-%d 00:00:00")
    return _uno("SELECT COUNT(*) FROM correo_huellas WHERE cuando>=?", (desde,))


def _segmentos_validos(crit):
    """Criterios de segmento limpios. Solo pasan los que el sistema entiende:
    rol, idioma y actividad. Cualquier otra cosa se ignora en silencio."""
    crit = crit if isinstance(crit, dict) else {}
    fuera = {}
    rol = str(crit.get("rol") or "")
    if rol in ("admin", "pro"):
        fuera["rol"] = rol
    if str(crit.get("modalidad") or "") in MODALIDADES_VALIDAS:
        fuera["modalidad"] = crit["modalidad"]
    idioma = str(crit.get("idioma") or "")
    if idioma in ("es", "ca"):
        fuera["idioma"] = idioma
    actividad = str(crit.get("actividad") or "")
    if actividad in ("activos_7d", "activos_30d", "inactivos"):
        fuera["actividad"] = actividad
    return fuera


def _ids_actividad(cual):
    """Cuentas con escuchas reales en una ventana de tiempo."""
    dias = {"activos_7d": 7, "activos_30d": 30}.get(cual)
    if cual == "inactivos":
        desde = _hace_dias(90)
        recientes = {
            f["usuario_id"]
            for f in _db(
                "SELECT DISTINCT usuario_id FROM escucha_detalle WHERE cuando>=?",
                (desde,),
            )
        }
        todas = {x["id"] for x in usuarios().get("usuarios", [])}
        return todas - recientes
    if not dias:
        return set()
    desde = _hace_dias(dias)
    return {
        f["usuario_id"]
        for f in _db(
            "SELECT DISTINCT usuario_id FROM escucha_detalle WHERE cuando>=?", (desde,)
        )
    }


def _segmentar(crit):
    """Los ids de las cuentas que cumplen el segmento.

    Sin criterios, todas. Nunca usa datos de otras cuentas: solo compara con
    lo de cada una."""
    crit = _segmentos_validos(crit)
    todas = usuarios().get("usuarios", [])
    if not crit:
        return [x["id"] for x in todas]
    ids = {x["id"] for x in todas}
    if crit.get("rol"):
        ids &= {x["id"] for x in todas if x.get("rol") == crit["rol"]}
    if crit.get("idioma"):
        ids &= {
            x["id"]
            for x in todas
            if ((x.get("pref") or {}).get("idioma") or "es") == crit["idioma"]
        }
    if crit.get("actividad"):
        ids &= _ids_actividad(crit["actividad"])
    return [i for i in ids if i]


def _destinatarios(d, a, usuarios_ids, segmento, excluir=()):
    """Los ids de una campaña según a quién va: uno, seleccionados, segmento
    o todos. Sin salirse de la lista de cuentas que existen de verdad.

    `excluir` son los ids que NUNCA reciben el correo: quien lo manda no se
    manda una copia a sí mismo (era lo que le pasaba a Albert: cada campaña
    «a todos» incluía sus cuentas de administración y le llenaba el correo)."""
    por_id = {x["id"]: x for x in d["usuarios"]}
    por_nombre = {x["usuario"]: x["id"] for x in d["usuarios"]}
    fuera = set(excluir or ())
    if a == "uno":
        # El nombre (o el id) puede venir en «usuarios» (texto suelto o lista
        # con un elemento) o, por compatibilidad, en «segmento».
        cand = []
        if isinstance(usuarios_ids, str):
            cand.append(usuarios_ids)
        elif isinstance(usuarios_ids, list) and usuarios_ids:
            cand.append(str(usuarios_ids[0]))
        if isinstance(segmento, str):
            cand.append(segmento)
        objetivo = (cand[0] if cand else "").strip()
        iid = None
        if objetivo in por_id:
            iid = objetivo
        elif objetivo in por_nombre:
            iid = por_nombre[objetivo]
        if iid and iid not in fuera:
            return [iid]
        return []
    if a == "seleccionados":
        return [i for i in (usuarios_ids or []) if i in por_id and i not in fuera]
    if a == "segmento":
        return [i for i in _segmentar(segmento) if i not in fuera]
    return [i for i in por_id if i not in fuera]


def _quien_envia_no_recibe_copia(d, admin_id):
    """Los ids de cuentas que usan el MISMO correo que el buzón que envía.

    El buzón de salida es uno (el configurado en «Correo»), así que cualquier
    cuenta que tenga ese correo es, en la práctica, quien envía: mandarle el
    mensaje sería mandarse una copia. Se excluyen esas cuentas y, si no se
    sabe cuál es la del administrador que manda, también la suya."""
    cfg = smtp_cfg()
    salida = cfg.get("from") or cfg.get("usuario") or cfg.get("user") or ""
    salida = (salida or "").strip().lower()
    fuera = set()
    for x in d["usuarios"]:
        correo = (x.get("email") or "").strip().lower()
        if correo and correo == salida:
            fuera.add(x["id"])
    if admin_id:
        fuera.add(admin_id)
    return fuera


def _error_transitorio(error):
    """¿Merece la pena reintentar el envío?

    Sí cuando es un fallo de red (el servidor de correo no responde, se corta
    la conexión, caduca el tiempo). NO cuando está mal configurado: reintentar
    no lo arregla y lo único que consigue es dejar la pantalla colgada."""
    if not error:
        return False
    e = str(error).lower()
    for permanente in (
        "smtp sin configurar",
        "smtp sense configurar",
        "sin destinatarios",
        "sense destinataris",
        "no ha ofrecido autenticación",
        "no ha ofrecido autenticació",
        "falta la configuración",
    ):
        if permanente in e:
            return False
    return True


def _mandar_correo_uno(
    x, asunto_tpl, texto_tpl, texto_uso, plantilla, idioma, remitente, base, simular
):
    """Compone y manda UN correo (en modo simulado solo lo compone).

    Devuelve (destinatario, error o None)."""
    destino = (x.get("email") or "").strip()
    if not destino:
        return ("", "sinDestinatarios")
    asunto, texto = _componer_correo(
        x, asunto_tpl, texto_tpl, texto_uso, plantilla, idioma, base
    )
    enlace_baja = "%s/correo-baja.html?token=%s&i=%s" % (
        base,
        quote(_token_correo(x["id"])),
        idioma,
    )
    if simular:
        return (destino, None)
    tema = "vivo" if plantilla == "novedades" else "sereno"
    etiqueta = (_BOTON_CORREO.get(plantilla) or {}).get(idioma, "")
    return (
        destino,
        enviar_correo_bcc(
            [destino],
            asunto,
            texto,
            remitente,
            tema=tema,
            etiqueta=etiqueta,
            baja_url=enlace_baja,
        )[1],
    )


def _ejecutar_campana(cuadro):
    """Manda una campaña COMPLETA: destinatarios, filtros, límites, antiduplicado
    y reintentos. La misma función sirve para el envío inmediato y para las
    campañas programadas: lo que se ve es lo que se manda.

    Devuelve un resumen con las mismas claves que usa la ventana de correo."""
    d = usuarios()
    por_id = {x["id"]: x for x in d["usuarios"]}
    cfg = config_leer()
    max_campana = int(cfg.get("correo_max_por_campana") or 500)
    max_dia = int(cfg.get("correo_max_dia") or 2000)
    anti_dias = int(cfg.get("correo_anti_duplicado_dias") or 7)
    # El antiduplicado es cosa de las CAMPAÑAS: quien manda a mano quiere que
    # salga, y ya se encarga de no repetirse si no hace falta. En las
    # programadas sí se evita mandar dos veces lo mismo sin querer.
    if not cuadro.get("antiduplicado"):
        anti_dias = 0
    idioma = cuadro.get("idioma") if cuadro.get("idioma") in ("es", "ca") else "es"
    # Los mensajes de error salen en el idioma de quien manda, no en el del
    # correo: son para que el administrador entienda qué ha pasado.
    idioma_admin = (
        cuadro.get("idioma_admin")
        if cuadro.get("idioma_admin") in ("es", "ca")
        else "es"
    )
    simular = bool(cuadro.get("simular"))
    forzar = bool(cuadro.get("forzar"))
    a = str(cuadro.get("a") or "todos")
    admin_id = next(
        (
            x["id"]
            for x in d["usuarios"]
            if x.get("usuario") == (cuadro.get("admin") or "")
        ),
        "",
    )
    # Quien envía no recibe copia: ni su cuenta ni ninguna que use el mismo
    # buzón de salida. Si eso deja la campaña sin nadie, se dice claro.
    sin_copia = _quien_envia_no_recibe_copia(d, admin_id)
    ids = _destinatarios(
        d, a, cuadro.get("usuarios"), cuadro.get("segmento"), excluir=sin_copia
    )
    # A quién se habría mandado SIN quitar al remitente: es lo que distingue
    # «no queda nadie» de «solo quedabas tú, y no te mando una copia».
    ids_antes = _destinatarios(d, a, cuadro.get("usuarios"), cuadro.get("segmento"))
    elegidos = [por_id[i] for i in ids if i in por_id]
    # Para decirlo en el resumen: cuántas cuentas se quedaron fuera por ser
    # las del propio remitente.
    fuera_por_remitente = [
        por_id[i].get("usuario") or ""
        for i in sin_copia
        if i in por_id and i not in set(ids)
    ]

    asunto_tpl = (cuadro.get("asunto") or "").strip() or "SoundDS"
    texto_tpl = cuadro.get("cuerpo") or ""
    plantilla = str(cuadro.get("plantilla") or "")[:20]
    remitente = cuadro.get("remitente") or "SoundDS"
    texto_uso = _quitar_novedades_tecnicas(texto_tpl, idioma)[0]
    base = "https://soundds.duckdns.org"

    # Quién se queda fuera y por qué: no es lo mismo no tener correo, estar
    # de baja o haber recibido ya esta campaña.
    bajas, sin_correo = [], []
    con_correo = []
    for x in elegidos:
        if not (x.get("email") or "").strip():
            sin_correo.append(x.get("usuario") or "")
        elif _correo_pref(x)["baja"]:
            bajas.append(x.get("usuario") or "")
        else:
            con_correo.append(x)
    huella = _huella_correo(asunto_tpl, texto_tpl)
    if not forzar and anti_dias > 0:
        saltados, filtrados = [], []
        for x in con_correo:
            if _ya_enviada(huella, x["id"], anti_dias):
                saltados.append(x.get("usuario") or "")
            else:
                filtrados.append(x)
        con_correo = filtrados
    else:
        saltados = []

    if not con_correo:
        # Si solo quedaba fuera porque era el propio remitente, se dice:
        # no es lo mismo «no hay nadie» que «te ibas a mandar una copia a ti».
        if ids_antes and not ids and not (bajas or sin_correo or saltados):
            return {
                "ok": True,
                "enviados": 0,
                "excluidos": bajas,
                "sinCorreo": sin_correo,
                "individual": True,
                "fallos": [],
                "motivos": [],
                "saltados": saltados,
                "sinCopiaRemitente": fuera_por_remitente,
                "destinatarios": 0,
                "error": _TEXTOS_ENVIO[idioma_admin]["soloRemitente"],
            }
        return {
            "ok": False,
            "enviados": 0,
            "excluidos": bajas,
            "sinCorreo": sin_correo,
            "individual": True,
            "fallos": [],
            "motivos": [],
            "saltados": saltados,
            "sinCopiaRemitente": fuera_por_remitente,
            "error": _TEXTOS_ENVIO[idioma_admin]["sinDestinos"],
        }
    if len(con_correo) > max_campana:
        con_correo = con_correo[:max_campana]

    enviados, fallos, motivos = 0, [], []
    for x in con_correo:
        if enviados + len(fallos) >= max_dia:
            break
        _, error = _mandar_correo_uno(
            x,
            asunto_tpl,
            texto_tpl,
            texto_uso,
            plantilla,
            idioma,
            remitente,
            base,
            simular,
        )
        if error is None:
            enviados += 1
            _marcar_enviada(huella, x["id"])
            continue
        # Reintento corto, pero SOLO si el fallo es de red: reintentar un
        # «SMTP sin configurar» o un «sin destinatarios» no arregla nada y
        # dejaba la ventana de correo colgada segundos por cada persona.
        if _error_transitorio(error):
            for espera in (1.5, 3.0):
                _, error = _mandar_correo_uno(
                    x,
                    asunto_tpl,
                    texto_tpl,
                    texto_uso,
                    plantilla,
                    idioma,
                    remitente,
                    base,
                    simular,
                )
                if error is None:
                    break
                time.sleep(espera)
        if error is None:
            enviados += 1
            _marcar_enviada(huella, x["id"])
        else:
            fallos.append(x.get("usuario") or "")
            motivos.append(
                "%s: %s"
                % (
                    x.get("usuario") or "",
                    _TEXTOS_ENVIO[idioma_admin].get(error, error),
                )
            )
    envios_anadir(
        {
            "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
            "admin": cuadro.get("admin") or "",
            "plantilla": plantilla,
            "asunto": asunto_tpl[:120],
            "a": a,
            "segmento": _segmentos_validos(cuadro.get("segmento")),
            "destinatarios": len(con_correo),
            "enviados": enviados,
            "fallos": len(fallos),
            "modo": "simulado" if simular else "real",
            "excluidos_baja": len(bajas),
            "sin_correo": len(sin_correo),
            "saltados_duplicado": len(saltados),
        }
    )
    return {
        "ok": not fallos,
        "enviados": enviados,
        "excluidos": bajas,
        "sinCorreo": sin_correo,
        "individual": True,
        "fallos": fallos,
        "motivos": motivos,
        "saltados": saltados,
        "sinCopiaRemitente": fuera_por_remitente,
        "destinatarios": len(con_correo),
        "error": motivos and "; ".join(motivos[:4]) or None,
    }


def _fecha_programada_valida(texto):
    """«AAAA-MM-DD HH:MM», futura y como máximo dentro de un año.

    Devuelve la fecha normalizada («AAAA-MM-DD HH:MM:SS») o None si no vale.
    No se acepta una fecha pasada: programar algo para ayer no tiene sentido
    y sería una trampa silenciosa."""
    texto = (texto or "").strip()[:16]
    if (
        len(texto) != 16
        or texto[10] != " "
        or texto[4] != "-"
        or texto[7] != "-"
        or texto[13] != ":"
    ):
        return None
    cuando = texto + ":00"
    if not _fecha_valida(cuando):
        return None
    if cuando <= time.strftime("%Y-%m-%d %H:%M:%S"):
        return None
    if cuando > time.strftime(
        "%Y-%m-%d %H:%M:%S", time.localtime(time.time() + 366 * 86400)
    ):
        return None
    return cuando


def _campaña_publica(c):
    """La campaña tal y como se la puede enseñar al administrador.

    Nada interno: identificador corto, cuándo saldrá, para quién, con qué
    asunto y cómo va."""
    if not c:
        return None
    try:
        usuarios_ids = json.loads(c["usuarios"] or "[]")
    except Exception:
        usuarios_ids = []
    try:
        segmento = json.loads(c["segmento"] or "{}")
    except Exception:
        segmento = {}
    return {
        "id": c["id"],
        "estado": c["estado"],
        "programada": (c["programada"] or "")[:16],
        "creada": c["creada"],
        "creada_por": c["creada_por"],
        "enviada": c["enviada"],
        "a": c["a"],
        "usuarios": usuarios_ids if isinstance(usuarios_ids, list) else [],
        "segmento": segmento,
        "asunto": c["asunto"],
        "plantilla": c["plantilla"],
        "idioma": c["idioma"],
        "simulada": bool(c["simular"]),
        "destinatarios": c["destinatarios"] or 0,
        "enviados": c["enviados"] or 0,
        "fallos": c["fallos"] or 0,
        "intentos": c["intentos"] or 0,
        "ultimo_error": c["ultimo_error"] or "",
    }


def _gestionar_campanas(parar=None, cada=20):
    """El hilo que manda las campañas cuando toca.

    Mira si hay alguna «programada» cuya hora ya ha llegado, la marca como
    «enviando» (para que no la coja otra vuelta) y la manda. Si algo falla se
    reintenta en la siguiente vuelta, hasta tres veces; después queda como
    «error» con el motivo escrito, para que el administrador lo vea."""
    while parar is None or not parar.is_set():
        try:
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            pendientes = _db(
                "SELECT * FROM correo_campanas WHERE "
                "estado='programada' AND programada<=? "
                "ORDER BY programada LIMIT 5",
                (ahora,),
            )
            for c in pendientes:
                # Se marca «enviando» ANTES de mandar nada: así dos vueltas
                # seguidas no mandan el mismo correo dos veces.
                _db(
                    "UPDATE correo_campanas SET estado='enviando', "
                    "intentos=intentos+1 WHERE id=? AND estado='programada'",
                    (c["id"],),
                )
                filas = _db("SELECT * FROM correo_campanas WHERE id=?", (c["id"],))
                if not filas or filas[0]["estado"] != "enviando":
                    continue
                c = filas[0]
                res = _ejecutar_campana(
                    {
                        "a": c["a"],
                        "usuarios": json.loads(c["usuarios"] or "[]"),
                        "segmento": json.loads(c["segmento"] or "{}"),
                        "asunto": c["asunto"],
                        "cuerpo": c["cuerpo"],
                        "plantilla": c["plantilla"],
                        "idioma": c["idioma"],
                        "remitente": c["remitente"],
                        "simular": bool(c["simular"]),
                        "antiduplicado": True,
                        "forzar": bool(c["forzar"]),
                        "admin": c["creada_por"],
                    }
                )
                if res.get("ok"):
                    _db(
                        "UPDATE correo_campanas SET estado='enviada', "
                        "enviada=?, enviados=?, fallos=?, destinatarios=?, "
                        "ultimo_error='' WHERE id=?",
                        (
                            time.strftime("%Y-%m-%d %H:%M:%S"),
                            res.get("enviados", 0),
                            len(res.get("fallos") or []),
                            res.get("destinatarios", 0),
                            c["id"],
                        ),
                    )
                else:
                    # Sin destinatarios ya no hay nada que reintentar: no se
                    # vuelve a probar dentro de una hora.
                    definitivo = res.get("destinatarios", 0) == 0 and c["intentos"] >= 1
                    _db(
                        "UPDATE correo_campanas SET estado=?, enviados=?, "
                        "fallos=?, ultimo_error=? WHERE id=?",
                        (
                            "enviada" if definitivo else "programada",
                            res.get("enviados", 0),
                            len(res.get("fallos") or []),
                            (res.get("error") or "")[:200],
                            c["id"],
                        ),
                    )
        except Exception as e:
            try:
                _db(
                    "UPDATE correo_campanas SET ultimo_error=? WHERE estado='enviando'",
                    (str(e)[:200],),
                )
                _db(
                    "UPDATE correo_campanas SET estado='programada' WHERE "
                    "estado='enviando'"
                )
            except Exception:
                pass
        if parar is None:
            time.sleep(cada)
        else:
            parar.wait(cada)


def _siguiente_numero_lista(usuario_id):
    """El número CORRELATIVO que le toca a la próxima lista de esta cuenta.

    Las listas de cada usuario se numeran 1, 2, 3… por separado. El cálculo se
    hace con un candado para que dos peticiones simultáneas no se lleven las
    dos el mismo número (que es justo lo que pasa cuando se pulsa dos veces
    muy rápido o cuando Admin y el propio usuario crean a la vez)."""
    with _LOCK_LISTAS:
        filas = _db(
            "SELECT nombre FROM listas WHERE usuario_id=? ORDER BY nombre",
            (usuario_id,),
        )
        usado = 0
        for f in filas:
            n = _numero_de_lista(f["nombre"])
            if n:
                usado = max(usado, n)
        return usado + 1


_NUM_LISTA = None


def _numero_de_lista(nombre):
    """El número que lleva delante un nombre de lista, o None si no lleva."""
    import re as _re

    m = _re.match(r"^\s*(\d{1,3})[.\-\s]", nombre or "")
    return int(m.group(1)) if m else None


def _nombre_lista_numerado(usuario_id, base):
    """El nombre que se guarda: «N. Lo que haya escrito», con N correlativa.

    Si el nombre ya trae número propio (alguien restaurando una lista vieja),
    se respeta y no se renumerra."""
    base = (base or "").strip()
    if _numero_de_lista(base):
        return base[:60]
    if not base:
        base = "Lista"
    n = _siguiente_numero_lista(usuario_id)
    nombre = "%d. %s" % (n, base)
    return nombre[:60]


_LOCK_LISTAS = threading.Lock()


RUTA_IA = os.path.join(DATOS, "ia.json")


# Los nombres que ya traen URL y modelo por omisión (el resto se ponen a
# mano). Sirve para que el panel avise de cuáles solo necesitan la clave.
CONOCIDOS_IA = ("freellmapi", "groq", "nvidia", "freeinference")


def ia_leer():
    """La configuración de la IA, si está guardada.

    Vive en `datos/ia.json`, fuera del repositorio y fuera del paquete de
    despliegue: las claves NUNCA se suben por SFTP ni entran en git."""
    return _leer_json(RUTA_IA, {}) or {}


def ia_publico():
    """Lo que se le puede enseñar al navegador: nunca una clave.

    De cada proveedor se dice si la clave está puesta (y si tiene URL), que
    es lo único que hace falta para saber si va a funcionar."""
    d = ia_leer()
    provs = {}
    for nombre, p in (d.get("proveedores") or {}).items():
        if not isinstance(p, dict):
            continue
        provs[nombre] = {
            "url": (p.get("url") or "")[:120],
            "modelo": (p.get("modelo") or "")[:60],
            "clave_puesta": bool((p.get("clave") or "").strip()),
            "conocido": nombre.lower() in CONOCIDOS_IA,
        }
    return {"orden": d.get("orden") or [], "proveedores": provs}


def ia_guardar(proveedores, orden=None):
    """Guarda los proveedores sin borrar lo que no venga.

    Con la clave vacía se conserva la que había: se puede cambiar la URL o
    el modelo sin tener que volver a escribirla."""
    actual = ia_leer()
    provs_actuales = actual.get("proveedores") or {}
    nuevos = {}
    if isinstance(orden, list) and orden:
        nuevos_orden = [str(x)[:40] for x in orden[:20] if str(x).strip()]
    else:
        nuevos_orden = list(provs_actuales.keys()) if not proveedores else []
    for nombre, p in proveedores.items():
        nombre = str(nombre)[:40].strip()
        if not nombre or not isinstance(p, dict):
            continue
        clave = str(p.get("clave") or "").strip()[:300]
        viejo = provs_actuales.get(nombre) or {}
        if not clave:
            clave = str(viejo.get("clave") or "").strip()
        nuevos[nombre] = {
            "url": str(p.get("url") or viejo.get("url") or "")[:200],
            "modelo": str(p.get("modelo") or viejo.get("modelo") or "")[:80],
            "clave": clave,
        }
    # los que no venían en el envío se mantienen como estaban
    for nombre, viejo in provs_actuales.items():
        if nombre not in nuevos:
            nuevos[nombre] = viejo
    if not nuevos_orden:
        nuevos_orden = list(nuevos.keys())
    _escribir_json(RUTA_IA, {"orden": nuevos_orden, "proveedores": nuevos})
    return ia_leer()


def smtp_leer():
    """La configuración SMTP guardada, si existe.

    Vive en `datos/smtp.json`, fuera del repositorio y fuera del paquete de
    despliegue. Si no está, se devuelve un diccionario vacío y el correo
    sigue en modo simulado."""
    return _leer_json(RUTA_SMTP, {}) or {}


def smtp_clave(d=None):
    """La contraseña guardada, con cualquiera de los dos nombres que ha
    tenido en el disco (`clave` o `password`).

    Hace falta porque el bloque de administración que quedó inalcanzable
    guardaba solo `password`, mientras que las funciones nuevas leían
    `clave`: con un fichero escrito por una versión antigua, la pantalla
    decía que faltaba la contraseña (o el envío real no la encontraba)
    pese a estar guardada."""
    if d is None:
        d = smtp_leer() or {}
    return d.get("clave") or d.get("password") or ""


def smtp_guardar(cambios):
    """Guarda la configuración SMTP sin borrar lo que no venga.

    La clave nunca se devuelve al navegador (la filtra `smtp_publico`).

    Se guarda con los dos nombres que usa el envío real (`password` y `clave`):
    `enviar_correo_detallado` lee `password`, y si aquí se guardara solo como
    `clave`, el login contra Gmail se haría sin contraseña y fallaría pese a
    que la prueba de conexión hubiera dicho que todo va bien."""
    actual = smtp_leer()
    actual.update(cambios)
    if "clave" in cambios:
        actual["password"] = cambios["clave"]
    if "password" in cambios:
        actual["clave"] = cambios["password"]
    _escribir_json(RUTA_SMTP, actual)
    return actual


def smtp_tls(d=None):
    """¿Se negocia STARTTLS? Por omisión SÍ.

    Un `datos/smtp.json` escrito por una versión antigua no lleva la clave
    «tls». Leerla como «no» era el fallo que vio Albert: la prueba de conexión
    se autenticaba en claro y Gmail respondía «SMTP AUTH extension not
    supported by server». El puerto dice la verdad: 465 ya cifra de entrada
    (SMTP_SSL) y el resto sube con STARTTLS."""
    if d is None:
        d = smtp_leer() or {}
    if "tls" not in d:
        return True
    valor = d.get("tls")
    if isinstance(valor, str):
        return valor.strip().lower() not in ("0", "no", "false", "")
    return bool(valor)


def smtp_publico():
    """Lo que se le puede enseñar al administrador.

    NUNCA incluye la clave: solo si está puesta y cuál es la cuenta."""
    d = smtp_leer()
    return {
        "host": d.get("host") or "",
        "puerto": d.get("puerto") or 0,
        "usuario": d.get("usuario") or "",
        "clave_puesta": bool(smtp_clave(d)),
        "tls": smtp_tls(d),
        "from": d.get("from") or "",
        "desde": d.get("desde") or "",
        "listo": bool(d.get("host") and d.get("usuario") and smtp_clave(d)),
    }


def oauth_cfg():
    return _leer_json(RUTA_OAUTH, {})


def oauth_pista(client_id):
    """Últimos caracteres del client_id: para que el admin sepa QUÉ credencial
    está guardada sin enseñar el secreto ni el identificador completo."""
    c = client_id or ""
    return ("…" + c[-4:]) if len(c) >= 4 else ""


def oauth_estado(proveedor):
    """Estado PÚBLICO de un proveedor. Nunca incluye el client_secret.

    Los cuatro estados que exige el encargo, y que NO son lo mismo:
      1. «no_configurado»: no hay credenciales guardadas.
      2. «guardado»: hay Client ID y secreto, pero no se ha comprobado.
      3. «verificado»: se hizo una comprobación real contra el proveedor.
      4. «verificado_extremo»: se completó un inicio de sesión real de punta
         a punta (no solo que las credenciales son válidas).
    Distinguirlo es la diferencia entre «funciona» y «tengo dos valores
    guardados», que es justo lo que no hay que confundir."""
    d = oauth_cfg().get(proveedor, {})
    cid = (d.get("client_id") or "").strip()
    secreto = (d.get("client_secret") or "").strip()
    if not cid or not secreto:
        estado = "no_configurado"
    elif d.get("verificado_extremo"):
        estado = "verificado_extremo"
    elif d.get("verificado"):
        estado = "verificado"
    else:
        estado = "guardado"
    return {
        "estado": estado,
        "configurado": estado != "no_configurado",
        "pista": oauth_pista(cid),
        "secreto_puesto": bool(secreto),
        "tenant_id": d.get("tenant_id") or "",
        "verificado": bool(d.get("verificado")),
        "verificado_extremo": bool(d.get("verificado_extremo")),
        "verificado_en": d.get("verificado_en") or "",
        "guardado_en": d.get("guardado_en") or "",
    }


def oauth_estado_todos():
    return {p: oauth_estado(p) for p in PROVEEDORES_OAUTH}


def oauth_guardar(proveedor, client_id, client_secret, tenant_id=""):
    """Guarda o SUSTITUYE las credenciales de un proveedor.

    El campo «verificado» se REINICIA: unas credenciales nuevas no están
    verificadas aunque las anteriores lo estuvieran. Marcarlo otra vez solo
    puede hacerlo un acceso real que complete el flujo."""
    if proveedor not in PROVEEDORES_OAUTH:
        raise ValueError("proveedor desconocido")
    cid = (client_id or "").strip()
    sec = (client_secret or "").strip()
    if not cid or not sec:
        raise ValueError("faltan credenciales")
    cfg = oauth_cfg()
    actual = cfg.get(proveedor, {})
    cfg[proveedor] = {
        "client_id": cid,
        "client_secret": sec,
        "tenant_id": (tenant_id or "").strip() if proveedor == "microsoft" else "",
        # credenciales nuevas = sin verificar: no se hereda el verificazo
        # de las anteriores (sería afirmar que funciona sin comprobarlo)
        "verificado": False,
        "guardado_en": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    _escribir_json(RUTA_OAUTH, cfg)
    return oauth_estado(proveedor)


def oauth_borrar(proveedor):
    """Quita las credenciales de un proveedor (vuelve a la variable de entorno
    si existe, o a «sin configurar»)."""
    if proveedor not in PROVEEDORES_OAUTH:
        raise ValueError("proveedor desconocido")
    cfg = oauth_cfg()
    cfg.pop(proveedor, None)
    _escribir_json(RUTA_OAUTH, cfg)


def oauth_marcar_verificado(proveedor):
    """Marca que un acceso REAL completó el flujo con este proveedor.

    Solo lo llama el callback cuando el proveedor ha validado de verdad el
    token: no es un interruptor a mano."""
    if proveedor not in PROVEEDORES_OAUTH:
        return
    cfg = oauth_cfg()
    if proveedor not in cfg:
        return
    cfg[proveedor]["verificado"] = True
    cfg[proveedor]["verificado_en"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _escribir_json(RUTA_OAUTH, cfg)


def oauth_reiniciar_adaptadores():
    """Vuelve a crear los adaptadores con lo que hay guardado, para que un
    cambio desde Administración surta efecto SIN reiniciar el servidor."""
    if NUCLEO_AUTH_EXTERNO is None:
        return
    inicializar_auth_externo(_URL_BASE_PUBLICA)


# ---------------------------------------------------------------- utilidades
def _leer_json(ruta, por_defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return por_defecto


def _escribir_json(ruta, datos):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)


def _ahora():
    return time.time()


def _salt():
    return secrets.token_hex(16)


def hash_clave(clave, sal_hex):
    return hashlib.pbkdf2_hmac(
        "sha256", clave.encode("utf-8"), bytes.fromhex(sal_hex), SAL_ITER
    ).hex()


def verificar_clave(clave, sal_hex, hash_hex):
    return hmac.compare_digest(hash_clave(clave, sal_hex), hash_hex)


# -------------------------------------------------------------------- correo
def smtp_cfg():
    return _leer_json(RUTA_SMTP, {})


def enviar_correo_detallado(destino, asunto, texto):
    """Igual que `enviar_correo` pero devuelve (ok, motivo).

    El motivo es necesario para el botón «Enviar correo de prueba»: sin él,
    si el envío falla, la pantalla solo decía «no» y no había manera de
    saber si era la contraseña, la red o el servidor de correo."""
    cfg = smtp_cfg()
    if not cfg.get("host"):
        # Sin SMTP configurado no se finge un envío que no ocurre: se avisa.
        print("[SoundDS] SMTP sin configurar; correo a %s NO enviado" % destino)
        return False, "smtp sin configurar"
    try:
        m = EmailMessage(policy=_POLITICA_CORREO)
        cuenta = cfg.get("usuario") or cfg.get("user") or ""
        m["From"] = cfg.get("from") or cuenta
        m["To"] = destino
        m["Subject"] = asunto
        m.set_content(texto)
        puerto = int(cfg.get("puerto", 587))
        # 465 cifra desde el principio (TLS directo); 587 empieza en claro y
        # sube con STARTTLS. Antes solo se sabía lo segundo y el 465 fallaba.
        if puerto == 465:
            s = smtplib.SMTP_SSL(cfg["host"], puerto, timeout=30)
        else:
            s = smtplib.SMTP(cfg["host"], puerto, timeout=30)
            # El orden, explícito: EHLO, STARTTLS, EHLO otra vez.
            s.ehlo()
            if smtp_tls(cfg):
                s.starttls()
                s.ehlo()
        try:
            if cuenta and smtp_clave(cfg):
                s.login(cuenta, smtp_clave(cfg))
            s.send_message(m)
        finally:
            s.quit()
        return True, ""
    except Exception as e:
        print("[SoundDS] error enviando correo: %s" % e)
        # El texto del fallo de smtplib es suficientemente claro para el
        # panel («Authentication failed», «Connection refused»…). Si acaso,
        # se queda con la primera línea para no llenar la ventana.
        motivo = (
            str(e).strip().splitlines()[0] if str(e).strip() else e.__class__.__name__
        )
        return False, motivo[:300]


def enviar_correo(destino, asunto, texto):
    return enviar_correo_detallado(destino, asunto, texto)[0]


# ------------------------------------------------- correos no entregados
# Regla de la casa: UN aviso por dirección que falla, no uno por intento.
# Antes, cada tanda volvía a mandar el mismo aviso y el administrador se
# encontraba con decenas de correos que decían lo mismo.


def correo_fallido_anotar(direccion, motivo):
    """Anota un correo no entregado.

    Devuelve True si HAY QUE AVISAR al administrador (primera vez que falla
    esta dirección, o primera después de haber funcionado), y False si ya se
    avisó en su momento: así un envío que reintenta cada semana no llena el
    correo de nadie."""
    if not direccion:
        return False
    try:
        motivo = (motivo or "")[:200]
        ahora = time.strftime("%Y-%m-%d %H:%M:%S")
        filas = _db(
            "SELECT veces, avisado FROM correo_fallidos WHERE direccion=?", (direccion,)
        )
        if filas:
            veces = filas[0].get("veces") or 0
            avisado = filas[0].get("avisado") or 0
            _db(
                "UPDATE correo_fallidos SET motivo=?, veces=?, ultimo=?, "
                "avisado=1 WHERE direccion=?",
                (motivo, veces + 1, ahora, direccion),
            )
            # Si ya estaba anotada y ya se avisó, se calla: salvo que hubiera
            # funcionado entre medias (avisado=0 lo marca el envío bueno).
            return not avisado
        _db(
            "INSERT INTO correo_fallidos (direccion, motivo, veces, primero,"
            " ultimo, avisado) VALUES (?,?,?,?,?,1)",
            (direccion, motivo, 1, ahora, ahora),
        )
        return True
    except Exception as e:
        # Sin base de datos no se puede recordar: se avisa por si acaso, que
        # es mejor que quedarse callado para siempre.
        print("[SoundDS] no se pudo anotar el correo fallido: %s" % e)
        return True


def correo_fallido_olvidar(direccion):
    """Un correo entregado BORRA la marca de avisado: si más adelante vuelve a
    fallar, se avisa otra vez (es un problema nuevo, no el mismo)."""
    if not direccion:
        return
    _db("UPDATE correo_fallidos SET avisado=0 WHERE direccion=?", (direccion,))


def correos_fallidos_lista():
    return [
        dict(r)
        for r in _db(
            "SELECT direccion, motivo, veces, primero, ultimo FROM correo_fallidos "
            "ORDER BY ultimo DESC LIMIT 200"
        )
    ]


def _avisar_correos_no_entregados(fallos, cfg=None):
    """Manda UN correo al administrador con los correos que no se han podido
    entregar. Uno solo, aunque la tanda tenga veinte: es su correo, no una
    pila de avisos."""
    if not fallos:
        return
    cfg = cfg or smtp_cfg()
    destino = cfg.get("aviso_fallos_a") or cfg.get("from") or cfg.get("usuario") or ""
    if not destino:
        print(
            "[SoundDS] %d correo(s) sin entregar y nadie a quien avisar" % len(fallos)
        )
        return
    lineas = [t_admin_fallos_titulo(), ""]
    for direccion, motivo in fallos:
        lineas.append("• %s — %s" % (direccion, motivo or "sin motivo"))
    lineas.append("")
    lineas.append(t_admin_fallos_pie())
    try:
        enviar_correo_detallado(destino, t_admin_fallos_asunto(), "\n".join(lineas))
    except Exception as e:
        print("[SoundDS] no se pudo avisar de los correos fallidos: %s" % e)


def t_admin_fallos_titulo():
    return "Correos que no se han podido entregar"


def t_admin_fallos_asunto():
    return "SoundDS: correos sin entregar"


def t_admin_fallos_pie():
    return (
        "No se volverá a avisar de estos correos mientras sigan fallando: "
        "si uno se entrega y vuelve a fallar, te aviso otra vez."
    )


# ------------------------------------------------------------------ usuarios
def usuarios():
    d = _leer_json(RUTA_USUARIOS, {"usuarios": []})
    # Migración de roles: se hace AQUÍ, así cualquier código que lea las
    # cuentas (API, administración, correo) ve ya «admin»/«pro» y nadie tiene
    # que acordarse de migrar. Solo reescribe el fichero si algo cambió.
    if _migrar_roles(d):
        try:
            _escribir_json(RUTA_USUARIOS, d)
        except Exception:
            pass
    return d


def _pausa_entre_correos():
    """Segundos entre un correo y el siguiente de una misma campaña.

    Configurable en «Recopilación de datos» (`correo_pausa_segundos`). Por
    omisión 2 segundos: suficiente para que el servidor de correo no lea la
    tanda como un envío masivo automático, y sin hacer esperar a nadie."""
    try:
        pausa = float(config_leer().get("correo_pausa_segundos") or 2)
    except (TypeError, ValueError):
        pausa = 2.0
    return max(0.0, min(pausa, 60.0))


def enviar_correo_bcc(
    destinos,
    asunto,
    texto,
    nombre_remitente="SoundDS",
    html=None,
    tema="sereno",
    etiqueta="",
    baja_url="",
):
    """Envía UN correo a muchos destinatarios en CCO (copia oculta): ninguno ve
    los correos de los demás. El «Para» es la propia cuenta configurada, que
    es la que envía.

    «html» es el mensaje que se ve en los programas de correo, si ya viene
    hecho; si no, se pinta con `_html_aviso` a partir del texto (eso garantiza
    que el HTML diga lo mismo que el texto). «tema» elige el estilo (vivo para
    las buenas noticias, sereno para los avisos) y «etiqueta» es el texto del
    botón grande, si el correo lleva uno.

    El texto plano se envía SIEMPRE: es lo que se lee cuando el programa no
    muestra HTML.

    Devuelve (enviados, error)."""
    cfg = smtp_cfg()
    if not cfg.get("host"):
        return 0, "smtp sin configurar"
    destinos = [d for d in destinos if d]
    if not destinos:
        return 0, "sin destinatarios"
    try:
        import smtplib

        m = EmailMessage(policy=_POLITICA_CORREO)
        # Remitente con nombre: «SoundDS <correo>» en vez de la dirección sola.
        cuenta = cfg.get("usuario") or cfg.get("user") or ""
        de = cfg.get("from") or cuenta
        m["From"] = "%s <%s>" % (nombre_remitente, de) if de else nombre_remitente
        m["To"] = de  # se sustituye por el destinatario abajo
        m["Subject"] = asunto
        # Responder va a la propia cuenta: si alguien contesta, contesta a
        # SoundDS, no a un remitente anónimo.
        m["Reply-To"] = de
        # Cabeceras de CORREO MASIVO, solo cuando el envío es grande.
        #
        # `List-Unsubscribe` y `List-Id` son la señal que usa Gmail para decir
        # «esto es publicitario»: con ellas puestas, el correo de la app entraba
        # en «Todos los correos» pero NUNCA en «Recibidos» (Albert, 02/12/2026:
        # «lo que me mandas tú lo recibo en recibidos; lo de la app, en todos los
        # correos pero no en recibidos»). Con 9 cuentas no compensan: apartan el
        # correo del buzón de verdad.
        #
        # A partir de 25 destinatarios SÍ interesan: Gmail y Yahoo las piden a
        # los remitentes de volumen y sin ellas se acaba en spam. El enlace de
        # baja sigue yendo en el texto, que es donde lo lee la gente.
        if len(destinos) >= 25:
            if baja_url:
                m["List-Unsubscribe"] = "<%s>" % baja_url
                m["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
            m["List-Id"] = "SoundDS <soundds.duckdns.org>"
        # Fecha y Message-ID propios: sin ellos algunos filtros de spam tratan
        # el correo como generado a wholeja y lo aparcan. El Message-ID lleva
        # el dominio de la app para que cada mensaje sea identificable.
        m["Date"] = formatdate(localtime=True)
        m["Message-ID"] = make_msgid(domain="soundds.duckdns.org")
        # No es una respuesta automática de robot: lo manda una persona desde
        # la administración. Se dice para que nadie lo descarte por parecer
        # generado en masa.
        m["Auto-Submitted"] = "no"
        # Estos correos NO son automáticos del tipo «respuesta de robot»: los
        # manda una persona desde la administración. Se dice para que nadie los
        # descarte por parecer generados.
        m["X-Mailer"] = "SoundDS"
        m.set_content(texto or "")
        # La marca en la cabecera de todos los mensajes.
        try:
            m.add_alternative(
                html or _html_aviso(texto, tema, nombre_remitente, "", etiqueta),
                subtype="html",
            )
        except Exception:
            pass  # sin HTML: se envía el texto tal cual
        puerto = int(cfg.get("puerto", 587))
        if puerto == 465:
            s = smtplib.SMTP_SSL(cfg["host"], puerto, timeout=30)
        else:
            s = smtplib.SMTP(cfg["host"], puerto, timeout=30)
            # El orden, explícito: EHLO, STARTTLS, EHLO otra vez. smtplib ya
            # lo hace por dentro, pero hacerlo a la vista deja claro dónde
            # estaba el fallo y permite comprobarlo con una prueba.
            s.ehlo()
            if smtp_tls(cfg):
                s.starttls()
                s.ehlo()
        try:
            if cuenta and smtp_clave(cfg):
                if not s.has_extn("auth"):
                    raise smtplib.SMTPNotSupportedError(
                        "el servidor no ha ofrecido autenticación (¿STARTTLS activado?)"
                    )
                s.login(cuenta, smtp_clave(cfg))
            # en tandas de 30: algunos servidores cortan con muchos CCO
            enviados = 0
            fallos = []  # (direccion, motivo) para UN solo aviso
            for i in range(0, len(destinos), 30):
                tanda = destinos[i : i + 30]
                # La cabecera se PONE, no se sustituye: el mensaje sale sin
                # ella y replace_header revienta con KeyError. Ese era el
                # error: con la copia oculta puesta, NINGÚN correo salía.
                # El «Para» que se VE es el propio destinatario: cada correo
                # sale de uno en uno, así que no hay nada que ocultar y quien
                # lo recibe ve su dirección en lugar de la cuenta que envía.
                if "To" in m:
                    del m["To"]
                m["To"] = tanda[0]
                if len(tanda) > 1:
                    if "Bcc" in m:
                        del m["Bcc"]
                    m["Bcc"] = ", ".join(tanda[1:])
                # El SOBRE lleva SOLO a la gente de la copia oculta. La
                # cabecera «Para» sigue siendo la propia cuenta (para que el
                # mensaje se reconozca), pero si no se le pasa `to_addrs`,
                # el servidor de correo entrega también una copia a quien
                # envía: el administrador recibía un correo por cada
                # destinatario. SkateDS envía igual y así no pasa.
                try:
                    s.send_message(m, to_addrs=tanda)
                except Exception as eFallo:
                    # Un correo con el buzón lleno o una dirección que ya no
                    # existe tira TODA la tanda: se separa y se sigue con los
                    # demás. El motivo se anota por dirección.
                    motivo = str(eFallo).strip().splitlines()[0][:150]
                    for direccion in tanda:
                        try:
                            _db(
                                "INSERT OR IGNORE INTO correo_fallidos "
                                "(direccion, motivo, veces, primero, ultimo) "
                                "VALUES (?,?,?,?,?)",
                                (
                                    direccion,
                                    motivo,
                                    0,
                                    time.strftime("%Y-%m-%d %H:%M:%S"),
                                    time.strftime("%Y-%m-%d %H:%M:%S"),
                                ),
                            )
                        except Exception:
                            pass
                    print(
                        "[SoundDS] correo no entregado a %d dirección(es): %s"
                        % (len(tanda), motivo)
                    )
                    # Y se reintenta uno a uno, por si solo era uno de ellos.
                    for direccion in tanda:
                        try:
                            s.send_message(m, to_addrs=[direccion])
                            correo_fallido_olvidar(direccion)
                        except Exception as eUno:
                            m2 = str(eUno).strip().splitlines()[0][:150]
                            if correo_fallido_anotar(direccion, m2):
                                fallos.append((direccion, m2))
                    continue
                # Entregados: se quita la marca de aviso pendiente.
                for direccion in tanda:
                    correo_fallido_olvidar(direccion)
                enviados += len(tanda)
                # Una pausa corta entre correos: los envíos seguidos a muchas
                # personas desde una cuenta gratuita hacen que Gmail los trate
                # como sospechosos (y algunas veces ni los entrega).
                if enviados < len(destinos):
                    time.sleep(_pausa_entre_correos())
        finally:
            s.quit()
        # UN SOLO correo de aviso con todos los que no se han podido
        # entregar. No uno por dirección ni uno por tanda.
        if fallos:
            _avisar_correos_no_entregados(fallos)
            print("[SoundDS] aviso único de %d correo(s) no entregado(s)" % len(fallos))
        return enviados, None
    except Exception as e:
        print("[SoundDS] error en el envío masivo: %s" % e)
        return 0, str(e)[:150]


# ------------------------------------------------------- correos con la marca
# Dos temas, porque no es lo mismo dar una buena noticia que avisar de un
# problema: «vivo» es fondo oscuro, botón grande de color y el GIF de la onda
# de sonido; «sereno» es fondo claro, colores tranquilos y ninguna animación.
# Los dos comparten la misma estructura (logo arriba, texto aireado, pie de
# baja) para que todos los correos se reconozcan como de SoundDS.
_TEMAS_CORREO = {
    "vivo": {
        "fondo": "#0b0b14",
        "tarjeta": "#17172a",
        "texto": "#ececf6",
        "suave": "#a6a6c0",
        "marca_color": "#ffffff",
        "air": "20px",
        "dato_fondo": "rgba(255,255,255,.06)",
        "dato_borde": "#ff2e88",
        "gif": True,
        "fuente": "'Poppins','Montserrat','Inter','Helvetica Neue',Arial,sans-serif",
        "boton_fondo": "linear-gradient(90deg,#ff2e88 0%,#ff8a3d 100%)",
        "boton_texto": "#14060f",
    },
    "sereno": {
        "fondo": "#f3f5f9",
        "tarjeta": "#ffffff",
        "texto": "#2b3040",
        "suave": "#6b7385",
        "marca_color": "#1d2333",
        "air": "18px",
        "dato_fondo": "#eef2f8",
        "dato_borde": "#3b6ea5",
        "gif": False,
        "fuente": "'Inter','Montserrat','Helvetica Neue',Arial,sans-serif",
        "boton_fondo": "linear-gradient(90deg,#3b6ea5 0%,#5f9ea0 100%)",
        "boton_texto": "#ffffff",
    },
}


def _es_enlace_solo(parrafo):
    """La dirección de un párrafo que es SOLO un enlace («👉 https://…»).

    Un enlace escrito en texto plano se pierde en el correo: se convierte en el
    botón grande."""
    m = re.match(r"^[>\s]*[^\w\s]*\s*(https?://[^\s<>]+)\s*$", (parrafo or "").strip())
    return m.group(1) if m else None


def _es_subtitulo(linea):
    """Una línea con emoji delante y corta: «🆕 ¿Qué hay de nuevo?».

    Se pinta como título de apartado, no como párrafo suelto."""
    l = (linea or "").strip()
    if not l or len(l) > 90:
        return False
    if l[0].isalnum() or l[0] in "«\"'([{<-•#":
        return False
    if l.count(" ") > 11:
        return False
    return l.rstrip()[-1:] in "?:!" or "." not in l


def _html_aviso(texto, tema="sereno", marca="SoundDS", base="", etiqueta=""):
    """Convierte el texto del correo en el HTML que se ve en el correo.

    No es un traductor de texto a HTML: pinta el MISMO texto que se envía, con
    las reglas de siempre (una línea que es solo un enlace es el botón, las
    líneas con «•» son una lista, el párrafo del enlace de baja es el pie). Así
    el HTML y el texto nunca se contradicen, aunque el administrador haya
    editado el cuerpo antes de enviarlo."""
    t = _TEMAS_CORREO.get(tema) or _TEMAS_CORREO["sereno"]
    base = base or "https://soundds.duckdns.org"
    parrafos = [p.strip() for p in re.split(r"\n\s*\n", texto or "") if p.strip()]
    fuera = []
    for i, p in enumerate(parrafos):
        enlace = _es_enlace_solo(p)
        if enlace:
            if etiqueta:
                # botón grande: esquinas muy redondeadas, color llamativo y
                # texto en mayúsculas y negrita
                fuera.append(
                    '<a href="%s" style="display:block;margin:22px 0;padding:16px 18px;'
                    "border-radius:999px;background:%s;color:%s;font-size:15px;"
                    "font-weight:800;letter-spacing:.6px;text-transform:uppercase;"
                    'text-align:center;text-decoration:none">%s</a>'
                    % (
                        escape(enlace),
                        t["boton_fondo"],
                        t["boton_texto"],
                        escape(etiqueta),
                    )
                )
            else:
                fuera.append(
                    '<p style="margin:18px 0"><a href="%s" '
                    'style="color:%s;font-weight:600">%s</a></p>'
                    % (escape(enlace), t["dato_borde"], escape(enlace))
                )
            continue
        if "correo-baja.html" in p:
            # el pie de baja: pequeño y discreto, nadie lo lee dos veces
            linea = escape(p.replace("\n", " · "))
            linea = re.sub(
                r"(https?://[^\s<>]+)",
                r'<a href="\1" style="color:%s">\1</a>' % t["suave"],
                linea,
            )
            fuera.append(
                '<p style="margin:26px 0 0;font-size:11px;color:%s;'
                'line-height:1.5">%s</p>' % (t["suave"], linea)
            )
            continue
        if all(l.strip().startswith("•") for l in p.split("\n") if l.strip()):
            items = "".join(
                "<li style='margin:6px 0'>%s</li>"
                % escape(l.strip().lstrip("•").strip())
                for l in p.split("\n")
                if l.strip()
            )
            fuera.append('<ul style="margin:14px 0;padding-left:20px">%s</ul>' % items)
            continue
        lineas = p.split("\n")
        if _es_subtitulo(lineas[0]) and len(lineas) > 1:
            # «🆕 ¿Qué hay de nuevo?» va como título; lo que viene detrás en el
            # mismo párrafo es texto normal, no título también
            fuera.append(
                '<h3 style="margin:22px 0 8px;font-size:16px;color:%s">'
                "%s</h3>" % (t["marca_color"], escape(lineas[0]))
            )
            p = "\n".join(lineas[1:]).strip()
            if not p:
                continue
        if (
            p.split("\n")[0]
            .lstrip()
            .startswith(
                (
                    "Estado actual",
                    "Tus datos",
                    "Dades",
                    "Horario previsto",
                    "Duración estimada",
                    "Durada estimada",
                    "Impacto",
                    "Impacte",
                )
            )
        ):
            fuera.append(
                '<p style="margin:14px 0;padding:12px 14px;background:%s;'
                'border-left:3px solid %s;border-radius:0 10px 10px 0">%s</p>'
                % (
                    t["dato_fondo"],
                    t["dato_borde"],
                    # primero se ESCAPAN los caracteres raros y después
                    # se ponen los saltos: al revés, el `<br>` se
                    # escapaba también y el correo enseñaba «<br>»
                    # escrito en vez de saltar de línea (visto al
                    # preparar el correo de bienvenida, 01/12/2026).
                    escape(p).replace("\n", "<br>"),
                )
            )
            continue
        grande = "font-size:17px;" if i == 0 else ""
        fuera.append(
            '<p style="margin:14px 0;%s">%s</p>'
            % (grande, escape(p).replace("\n", "<br>"))
        )
    # viñetas seguidas: una sola lista, no una por cada punto
    fusion = []
    for b in fuera:
        if fusion and fusion[-1].startswith("<ul") and b.startswith("<ul"):
            fusion[-1] = fusion[-1][: -len("</ul>")] + b[b.index(">") + 1 :]
        else:
            fusion.append(b)
    fuera = fusion
    # El logo ANIMADO de la casa, por su URL pública y completa: los programas
    # de correo no resuelven rutas relativas ni dibujan imágenes incrustadas a
    # ciegas. Lleva ?v= para que se renueve con la versión.
    logo = (
        '<img src="%s/img/onda-logo.gif?v=%s" alt="SoundDS" '
        'width="44" height="44" style="display:block">' % (base, VERSION_ACTUAL)
    )
    # El GIF pequeño de debajo del logo se quita: con la onda animada de la
    # cabecera, el logo se veía DOS veces en el mismo correo.
    gif = ""
    return """<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;800\
&family=Inter:wght@400;600&display=swap" rel="stylesheet"></head>
<body style="margin:0;padding:26px 14px;background:%s;font-family:%s">
<div style="max-width:560px;margin:0 auto">
  <!-- La marca va en una TABLA, no en un flex: Gmail (y casi todos los
       clientes) no entienden flexbox en el correo y dejaba el logo apoyado en
       la línea base del texto, es decir, más bajo que el nombre. Con tabla y
       vertical-align:middle queda centrado en todos. -->
  <table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin-bottom:18px">
    <tr>
      <td style="vertical-align:middle;padding-right:10px">%s</td>
      <td style="vertical-align:middle">%s
        <strong style="color:%s;font-size:18px;letter-spacing:.2px">%s</strong></td>
    </tr>
  </table>
  <div style="background:%s;border-radius:20px;padding:%s;color:%s;font-size:15px;line-height:1.75">%s</div>
  <p style="margin:18px 0 0;font-size:11px;color:%s;text-align:center">%s</p>
</div></body></html>""" % (
        t["fondo"],
        t["fuente"],
        logo,
        gif,
        t["marca_color"],
        escape(marca),
        t["tarjeta"],
        t["air"],
        t["texto"],
        "".join(fuera),
        t["suave"],
        escape(marca + " · " + base),
    )


def _html_con_marca(texto, marca="SoundDS"):
    """Envoltorio HTML con el logo y el nombre, para todos los correos."""
    return _html_aviso(texto, "sereno", marca)


# Límites de la importación de listas: nadie manda un fichero de 100 MB ni
# una lista de medio millón de entradas por una petición web. 3 MB da para
# una lista de radio en directo de ~1.400 emisoras o unas 5.000 canciones,
# que es mas que de sobra para una familia.
# 1,5 MB de texto: suficiente para la lista de radio de 1.400 emisoras
# (1,05 MB) y holgadamente por debajo del techo del cuerpo HTTP
# (MAX_CUERPO, 2 MB): si el texto pudiera pasar de 2 MB, la petición
# ni llegaría y el usuario vería un fallo de red en vez del aviso.
MAX_IMPORTAR_BYTES = 1500000
# Límite de importación aceptado: se han unificado código, textos y pruebas.
# Se envia 400 con clave «importar.demasiadas» si se pasa.
MAX_IMPORTAR_ENTRADAS = 1000
# Dos candidatos por debajo de este margen de confianza se consideran
# «ambiguos»: la persona elige en vez de quedarse con el primero en silencio.
MARGEN_AMBIGUO = 0.10


def _propuesta_numero(uid):
    """Número correlativo POR USUARIO: cada persona empieza en el 1.

    Se calcula con la tabla de propuestas de esa cuenta, protegido con un
    cerrojo para que dos peticiones a la vez no se lleven el mismo número."""
    with _LOCK_PROPS:
        n = (
            _uno(
                "SELECT COALESCE(MAX(numero), 0) FROM propuestas WHERE usuario_id=?",
                (uid,),
            )
            or 0
        )
        return n + 1


def _propuesta_para(uid):
    """Prepara las propuestas de UNA cuenta a partir de sus datos reales.

    Regla del encargo: NO se supone que una actividad es un género. Se usan
    las señales reales —lo que más escucha, sus descubrimientos y, si usa
    Experience, la actividad que más tiempo tiene— y cada propuesta explica
    con datos de dónde sale. Si no hay datos suficientes, no se inventa nada.
    """
    propuestas = []
    # 1) Lo que más escuchó en los últimos 30 días (mínimo 3 canciones).
    top = _canciones_inteligentes(uid, "mas_escuchadas", 20)
    if len(top) >= 3:
        propuestas.append(
            {
                "motivo": "top",
                "contexto": "30 dias",
                "titulo": "Tu mes en música",
                "mensaje": (
                    "Las %d canciones que más has escuchado este mes, "
                    "en el orden en que las has vivido." % len(top)
                ),
                "canciones": list(top),
            }
        )
    # 2) Descubrimientos recientes (cosas que entraron en su mesa este mes).
    desc = _canciones_inteligentes(uid, "descubiertas", 15)
    if len(desc) >= 3:
        propuestas.append(
            {
                "motivo": "descubrimientos",
                "contexto": "30 dias",
                "titulo": "Descubrimientos del mes",
                "mensaje": (
                    "%d canciones que has escuchado por primera vez este "
                    "mes. Ninguna estaba en tu mesa antes." % len(desc)
                ),
                "canciones": list(desc),
            }
        )
    # 3) Actividad de Experience con más tiempo: una lista para ese rato,
    #    elegida con SU música (nunca suponiendo el género de la actividad).
    # La actividad con más TIEMPO acumulado (los intervalos reales cerrados).
    filas = _db(
        "SELECT actividad, COUNT(*) AS tramos, "
        "COALESCE(SUM(MAX(0, CAST(strftime('%s', fin) AS INTEGER) "
        "- CAST(strftime('%s', inicio) AS INTEGER))), 0) AS peso "
        "FROM actividad_intervalos WHERE usuario_id=? "
        "GROUP BY actividad ORDER BY peso DESC LIMIT 1",
        (uid,),
    )
    if filas and filas[0]["actividad"]:
        act = filas[0]["actividad"]
        suyas = _canciones_inteligentes(uid, "mas_escuchadas", 25)
        if len(suyas) >= 3:
            propuestas.append(
                {
                    "motivo": "experience",
                    "contexto": act,
                    "titulo": "Para %s" % act,
                    "mensaje": (
                        "Lo que más escuchas cuando estás en «%s», "
                        "elegido con tu música de siempre." % act
                    ),
                    "canciones": list(suyas[:15]),
                }
            )
    return propuestas


def _aviso_interno(uid, texto, enlace=""):
    """Aviso dentro de la aplicación (no correo)."""
    _db(
        "INSERT INTO avisos_usuario (usuario_id, texto, cuando, leido, enlace) "
        "VALUES (?,?,?,?,?)",
        (uid, texto[:300], time.strftime("%Y-%m-%d %H:%M:%S"), 0, enlace),
    )
    _db(
        "DELETE FROM avisos_usuario WHERE id NOT IN "
        "(SELECT id FROM avisos_usuario WHERE usuario_id=? ORDER BY id DESC LIMIT 50)",
        (uid,),
    )


def _misma_pista(a, b, titulo, artista, duracion=None):
    """¿Son la MISMA canción subida dos veces?

    Se pide lo que se estaba buscando (título y artista) y se mira que los dos
    candidatos lo contengan, con duraciones parecidas. «Dai Dai (Official
    Audio)», «Dai Dai (Lyrics)» y «Dai Dai // Sub Español» cumplen las tres:
    son la misma canción, y quedarse con una no es elegir en silencio entre
    canciones distintas."""
    from motor.identificar import _sin_adornos, _puntos_duracion

    busca = (_sin_adornos(titulo or "") + " " + _sin_adornos(artista or "")).split()
    if not busca:
        return False
    ta = _sin_adornos(a.get("titulo"))
    tb = _sin_adornos(b.get("titulo"))
    aa = _sin_adornos(a.get("artista"))
    ab = _sin_adornos(b.get("artista"))
    set_a = set(ta.split()) | set(aa.split())
    set_b = set(tb.split()) | set(ab.split())
    if not set(busca).issubset(set_a) or not set(busca).issubset(set_b):
        return False
    try:
        da = float(a.get("duracion") or 0)
        db = float(b.get("duracion") or 0)
    except (TypeError, ValueError):
        da = db = 0.0
    if duracion and da and db:
        # los dos tienen que encajar con la duración buscada
        if (
            _puntos_duracion(da, duracion) < -0.2
            or _puntos_duracion(db, duracion) < -0.2
        ):
            return False
    return True


def _candidato_video_oficial(cands):
    """De varias opciones, la que es el «vídeo oficial» (o el audio oficial).

    Regla pedida por Albert: cuando una canción está dudosa, si UNA de las
    opciones lleva en el nombre «vídeo oficial» / «video oficial» /
    «official video», esa es la buena y se carga directamente, sin preguntar.
    Quita la mayor parte de las dudas de una lista (casi todo lo que viene de
    YouTube está nombrado así) y la importación no se para.

    Si hay MÁS de una con esa marca (por ejemplo «audio oficial» y «vídeo
    oficial» de la misma canción) NO se decide en silencio: se sigue
    preguntando, porque ahí ya no está claro cuál quiere la persona."""
    if not cands:
        return None
    oficiales = []
    for c in cands:
        texto = " ".join(
            [c.get("titulo") or "", c.get("album") or "", c.get("fuente") or ""]
        )
        if re.search(
            r"\b(v[ií]deo|audio|lyric)\s+oficial\b"
            r"|\bofficial\s+(video|audio|music\s+video|lyric)\b"
            r"|\b(video|audio)\s+clip\s+oficial\b",
            texto,
            re.I,
        ):
            oficiales.append(c)
    if not oficiales:
        return None
    # Si entre las oficiales está la de álbum (audio oficial / Topic), esa
    # manda sobre el vídeo: es la misma canción sin intro hablada.
    album = [c for c in oficiales if c.get("version_album")]
    if len(album) == 1:
        return album[0]
    return oficiales[0] if len(oficiales) == 1 else None


def _resolver_entrada_tanda(i, c, elegidas, descartadas, user_id, solo_elegidas=False):
    """Resuelve UNA canción de la tanda. NO escribe en la base de datos: solo
    busca (que es lo que tarda). Devuelve lo que hay que hacer y el bucle
    principal lo ejecuta EN ORDEN.

    Con `solo_elegidas` solo se resuelven las que la persona ha elegido a
    mano: es la segunda pasada, la de las dudas. Sin eso, volver a pasar la
    tanda volvería a añadir las que ya estaban claras y la lista se
    llenaría de canciones repetidas.

    Separar la búsqueda de la escritura es lo que permite buscar las 25 de la
    tanda a la vez: la búsqueda va por red (lenta), la escritura es local
    (rápida) y tiene que conservar el orden del fichero.
    """
    if str(i) in descartadas:
        return {"pos": i, "accion": "no"}
    elegidas = elegidas or {}
    eleccion = elegidas.get(str(i)) or elegidas.get(i)
    if solo_elegidas and not eleccion:
        # segunda pasada: solo se guarda lo que se ha elegido a mano, para no
        # duplicar lo que ya estaba claro
        return {"pos": i, "accion": "no"}
    titulo, artista = c.get("titulo") or "", c.get("artista") or ""
    if c.get("pendiente") and (not titulo or not artista):
        base = fuentes._partir_artista_titulo(c.get("original") or "")
        titulo, artista = titulo or base[0], artista or base[1]

    if isinstance(eleccion, dict):
        eleccion = [eleccion]
    elif not isinstance(eleccion, list):
        eleccion = []
    eleccion = [e for e in eleccion if isinstance(e, dict) and e.get("id_externo")]
    # los candidatos reales de esta cancion (la parte lenta: va por red)
    try:
        cands = _candidatos_confiables(
            titulo, artista, duracion=c.get("duracion") or None
        )
    except Exception:
        cands = []
    if eleccion:
        elegs = []
        for ele in eleccion:
            for cand in cands:
                if str(cand.get("id_externo") or "") == str(
                    ele.get("id_externo")
                ) and cand.get("fuente") == ele.get("fuente"):
                    elegs.append(cand)
                    break
        return {"pos": i, "accion": "elegidas", "elegidos": elegs}
    if not cands:
        return {"pos": i, "accion": "no"}
    dur_e = c.get("duracion") or None
    if dur_e:
        from motor.identificar import _puntos_duracion as _pdur

        encajan = [
            x
            for x in cands
            if not x.get("duracion")
            or _pdur(float(x.get("duracion") or 0), float(dur_e)) > -0.2
        ]
        if encajan:
            cands = encajan
    from motor.identificar import misma_cancion as _misma

    if len(cands) > 1 and _misma(cands[0], cands[1]):
        cands = [cands[0]]
    if (
        len(cands) > 1
        and (cands[0].get("confianza", 0) - cands[1].get("confianza", 0))
        < MARGEN_AMBIGUO
    ):
        # Regla de la casa: si entre las opciones hay UNA sola que es el
        # «vídeo oficial», esa es la que se quiere y se carga sin preguntar.
        # Es lo que deja las dudas en nada en las listas de YouTube.
        oficial = _candidato_video_oficial(cands)
        if oficial:
            return {
                "pos": i,
                "accion": "elegidas",
                "elegidos": [oficial],
                "auto": "videoOficial",
            }
        return {
            "pos": i,
            "accion": "ambigua",
            "alternativas": [_candidato_publico(x) for x in cands[:4]],
        }
    return {"pos": i, "accion": "identificar", "titulo": titulo, "artista": artista}


def _media_medidas(cancion_id):
    """La media de lo medido de verdad para esta canción, o None.

    Sin medidas guardadas devuelve None: nunca se rellena con un número
    inventado. El pulso se calcula solo con las medidas que lo traen (el
    navegador a veces está «midiendo» y manda el hueco vacío)."""
    if not cancion_id:
        return None
    filas = _db(
        "SELECT energia, graves, medios, agudos, pulso "
        "FROM medidas_cancion WHERE cancion_id=? "
        "ORDER BY id DESC LIMIT 100",
        (str(cancion_id),),
    )
    if not filas:
        return None
    n = len(filas)

    def media(clave):
        vals = [f[clave] or 0 for f in filas]
        return round(sum(vals) / n, 4)

    pulsos = [f["pulso"] for f in filas if f["pulso"]]
    return {
        "muestras": n,
        "energia": media("energia"),
        "graves": media("graves"),
        "medios": media("medios"),
        "agudos": media("agudos"),
        "pulso": int(round(sum(pulsos) / len(pulsos))) if pulsos else None,
    }


def _artistas_reales(titulo, artista):
    """Quién canta esta canción, sacado SOLO de lo que está guardado.

    El campo «artista» de una importación de YouTube a menudo no es el artista
    («LatinHype», «Kapo», «LyricHype» son canales), o viene como
    «Abraham Mateo and 2 more». En esos casos el título SÍ lo dice:
    «Abraham Mateo, Maria Becerra, Big One - Así (Video Oficial)».

    Se devuelven los nombres en el orden en que aparecen. Si el campo artista
    es un nombre normal, va el primero. Nada de esto se guarda: solo sirve
    para buscar cosas de verdad en la biblioteca y en MusicBrainz.
    """
    nombres = []
    campo = (artista or "").strip()
    # Los nombres que salen del título («Artista1, Artista2 - Título»).
    del_titulo = []
    if " - " in (titulo or ""):
        corte = (titulo or "").split(" - ")[0]
        cortes = r"[,&/]|\s+x\s+|\s+and\s+(?=[A-ZÁÉÍÓÚÜÑ])"
        for trozo in re.split(cortes, corte):
            t = (trozo or "").strip(" \t.-")
            if (
                t
                and len(t) <= 60
                and t.lower()
                not in (
                    "video oficial",
                    "official video",
                    "lyrics",
                    "letra",
                    "audio",
                    "hd",
                    "official audio",
                )
            ):
                del_titulo.append(t)
    # «and» solo separa cuando el campo ya es una lista de nombres: si no,
    # «Simon and Garfunkel» se partiría por la mitad.
    es_lista = any(x in campo for x in (",", "&", " x ", "/"))
    cortes = r"[,&/]|\s+x\s+" + (r"|\s+and\s+" if es_lista else "")
    partes = []
    for trozo in re.split(cortes, campo):
        t = (trozo or "").strip(" \t.-")
        if (
            t
            and len(t) <= 60
            and not re.search(
                r"\b(and \d+ more|various artists|unknown|desconocido)\b", t, re.I
            )
        ):
            partes.append(t)
    # Se pone primero quien de verdad canta:
    #  · si el campo artista está en el título, es el artista de verdad;
    #  · si el título trae una lista de nombres, es más de fiar que un canal
    #    («LatinHype», «Kapo», «LyricHype»);
    #  · si no, se queda con el campo artista.
    if campo and campo.lower() in [d.lower() for d in del_titulo]:
        nombres = list(partes)
        for d in del_titulo:
            if d.lower() not in [n.lower() for n in nombres]:
                nombres.append(d)
    elif len(del_titulo) >= 2:
        nombres = list(del_titulo)
        for p in partes:
            if p.lower() not in [n.lower() for n in nombres]:
                nombres.append(p)
    else:
        # Con artista puesto, el artista se respeta. Sin artista, se mira el
        # título: es lo único que hay.
        nombres = list(partes)
        if not campo:
            nombres.extend(
                d for d in del_titulo if d.lower() not in [n.lower() for n in nombres]
            )
    return nombres[:4]


def _limpiar_texto_cancion(texto):
    """Deja el título listo para buscar, sin cambiar lo que dice la canción.

    Las listas de YouTube vienen con suciedad: «Por Pedir Pedí ft. Mario Domm
    — Antonio Orozco», «DAVID BISBAL DIGALE — dbPepaFernandod Buleria», «DEJA
    VU I PRINCE ROYCE ft. SHAKIRA — Valkiki 09». Buscar tal cual eso hace que
    no se encuentre nada.

    Se quita SOLO lo que sobra de verdad: «ft./feat.》, los paréntesis de
    vídeo, los números sueltos del final, las rayas con más letras y los
    espacios de más. Nada de esto cambia el nombre de la canción; hace que se
    pueda buscar.
    """
    import re as _re

    t = (texto or "").strip()
    if not t:
        return t
    # si viene «Artista — Título (vídeo)», quédate con la última parte
    if " — " in t:
        partes = [p.strip() for p in t.split(" — ") if p.strip()]
        if len(partes) > 1:
            t = partes[-1]
    # paréntesis y corchetes: casi siempre es «(Video Oficial)», «(En Vivo)»…
    t = _re.sub(r"\((?:[^()]{0,40})\)", " ", t)
    t = _re.sub(r"\[(?:[^\]]{0,40})\]", " ", t)
    # «ft.», «feat.», «featuring…» y todo lo que venga detrás
    t = _re.split(r"\b(?:ft\.?|feat\.?|featuring)\b", t, flags=_re.I)[0]
    # rayas, barras y guiones bajos como separadores
    t = _re.split(r"[\u2014\u2013_]{1,}", t)[0]
    # números sueltos al final (los que añade la plataforma)
    t = _re.sub(r"\s+\d{1,3}(\s+\d{1,3})*\s*$", "", t)
    t = _re.sub(r"\.(?:mp3|m4a|flac|wav|ogg)$", "", t, flags=_re.I)
    t = _re.sub(r"\s{2,}", " ", t)
    return t.strip(" \t-—·:|")


def _candidatos_confiables(titulo, artista, limite=5, duracion=None):
    """Candidatos de nuestras fuentes que pasan el umbral de confianza.

    Nunca inventa ninguno: si no hay quien pase el umbral, devuelve vacía.
    Si se sabe la duración de la canción buscada, un candidato que no le
    encaja (un fragmento, un directo, un vídeo de letras de pocos segundos)
    baja de puntuación y deja de hacer dudar."""
    # Se busca con el texto limpio (los títulos de las plataformas vienen con
    # «ft.», «(Video Oficial)» y números del final: con esa sucidad no se
    # encuentra nada). El título original se conserva para la duda.
    busqueda = _limpiar_texto_cancion("%s %s" % (titulo, artista))
    if busqueda:
        busqueda = (
            "%s %s" % (_limpiar_texto_cancion(artista), busqueda)
            if artista
            else busqueda
        )
    try:
        cands = fuentes.buscar(
            (busqueda or "%s %s" % (titulo, artista)).strip(), limite=limite + 3
        )
    except Exception:
        cands = []
    if not cands:
        # si lo limpio no encontró nada, se prueba con el texto tal cual
        try:
            cands = fuentes.buscar(
                ("%s %s" % (titulo, artista)).strip(), limite=limite + 3
            )
        except Exception:
            cands = []
    try:
        from motor.identificar import _puntos_duracion
    except Exception:
        _puntos_duracion = lambda dc, db: 0.0
    buenos = []
    for c in cands or []:
        conf = c.get("confianza", 0) or 0
        if duracion:
            try:
                dc = float(c.get("duracion") or 0)
            except (TypeError, ValueError):
                dc = 0.0
            conf = max(0.0, conf + _puntos_duracion(dc, duracion))
        if conf >= fuentes.UMBRAL_CONFIANZA:
            c = dict(c)
            c["confianza"] = conf
            buenos.append(c)
    buenos.sort(key=lambda c: -c.get("confianza", 0))
    if not buenos:
        return []
    # ¿Hay varias que son LA MISMA canción con otro adorno (Vídeo Oficial vs
    # Letra)? No son alternativas: se queda con una y no se pregunta a la
    # persona por algo que da igual.
    from motor.identificar import bonus_adorno

    if len(buenos) > 1:
        top = buenos[0]
        misma = [c for c in buenos if _misma_pista(top, c, titulo, artista, duracion)]
        if len(misma) > 1:
            import math as _math

            def _orden(c):
                # oficial > vídeo de letras, y cuanto mejor encaje la
                # duración, antes
                dur = duracion or 0
                cerca = 0.0
                if dur and c.get("duracion"):
                    try:
                        cerca = -_math.fabs(float(c["duracion"]) - float(dur))
                    except (TypeError, ValueError):
                        cerca = 0.0
                return (-(c.get("confianza", 0) + bonus_adorno(c)), -cerca)

            misma.sort(key=_orden)
            mejor = misma[0]
            # se queda SOLO con la mejor de las que son la misma canción: las
            # demás no son opciones, son la misma puesta otra vez
            buenos = [mejor] + [
                c
                for c in buenos
                if c is not mejor
                and not _misma_pista(mejor, c, titulo, artista, duracion)
            ]
    return buenos[:limite]


def _anadir_ficha_a_lista(lid, ficha):
    """Mete una ficha en la lista si no está ya (y al final, guardando el
    orden). Devuelve True si la añadió, False si ya estaba."""
    if _db(
        "SELECT 1 FROM lista_canciones WHERE lista_id=? AND cancion_id=?",
        (lid, ficha["id"]),
    ):
        return False
    orden = (
        _db("SELECT MAX(orden) AS m FROM lista_canciones WHERE lista_id=?", (lid,))[0][
            "m"
        ]
        or 0
    )
    _db("INSERT INTO lista_canciones VALUES (?,?,?)", (lid, ficha["id"], orden + 1))
    return True


def _candidato_publico(c):
    """Un candidato tal como se muestra al usuario (sin audio ni rutas)."""
    return {
        "titulo": c.get("titulo") or "",
        "artista": c.get("artista") or "",
        "album": c.get("album") or "",
        "duracion": c.get("duracion") or 0,
        "fuente": c.get("fuente") or "",
        "id_externo": str(c.get("id_externo") or ""),
        "confianza": c.get("confianza", 0),
    }


def _identificar_y_guardar(titulo, artista, usuario_id=None):
    """Busca la canción en nuestras fuentes y, si encaja de verdad, deja su
    ficha guardada (referencias, nunca audio). Devuelve la ficha o None.

    Es el mismo criterio que usa «Identificar» en la app: si no hay una
    coincidencia fiable, no se inventa ninguna.
    """
    try:
        candidatos = fuentes.buscar(("%s %s" % (titulo, artista)).strip(), limite=8)
    except Exception:
        return None
    if not candidatos:
        return None
    mejor = candidatos[0]
    if mejor.get("confianza", 0) < fuentes.UMBRAL_CONFIANZA:
        return None
    return _guardar_ficha_candidato(mejor, usuario_id)


def _guardar_ficha_candidato(candidato, usuario_id=None):
    """Guarda la ficha de UN candidato concreto (el que eligió la persona).

    Lo usa la importación cuando hay varias coincidencias posibles: en vez de
    quedarse con la primera en silencio, se guarda exactamente la que se ha
    elegido. Nunca inventa metadatos: solo copia los del candidato."""
    mejor = candidato
    filas = _db(
        "SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
        (mejor.get("fuente"), str(mejor.get("id_externo") or "")),
    )
    if filas:
        return filas[0]  # misma canción, otra vez
    cid = "m_" + secrets.token_hex(6)
    ahora = time.strftime("%Y-%m-%d %H:%M:%S")
    # El título se guarda LIMPIO: sin «(Official Video)», «| Lyrics»,
    # «[HD]»… (Albert, 03/12/2026). Se guarda lo que se verá, y la canción
    # se sigue encontrando y sonando igual: el limpio solo quita adornos de
    # publicación, nunca parte del título.
    titulo_guardado = _titulo_limpio_seguro(
        mejor.get("titulo") or "", mejor.get("artista") or ""
    )[:200]
    _db(
        "INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
        "duracion, archivo, portada, anadido, fuente, id_externo, "
        "referencia, portada_url, anio, previa, usuario_id) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            cid,
            titulo_guardado,
            (mejor.get("artista") or "")[:200],
            (mejor.get("album") or "")[:200],
            float(mejor.get("duracion") or 0),
            "",
            (mejor.get("portada") or "")[:400],
            ahora,
            mejor.get("fuente"),
            str(mejor.get("id_externo") or ""),
            (mejor.get("referencia") or "")[:400],
            (mejor.get("portada") or "")[:400],
            (mejor.get("anio") or "")[:8],
            (mejor.get("previa") or "")[:400],
            usuario_id,
        ),
    )
    filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
    return filas[0] if filas else None


def _cancion_visible(u, cid):
    """¿Esta canción la puede ver esta cuenta?

    La suya y la de la casa (la que sube el administrador o vino sembrada, que
    no tiene dueño). Lo que otro usuario guarda en su biblioteca es privado y
    no debe colarse en la de nadie más: ni al listar, ni al añadir a una
    lista, ni al pedir su letra o su audio."""
    if not cid:
        return False
    filas = _db("SELECT usuario_id FROM canciones WHERE id=?", (cid,))
    if not filas:
        return False
    dueno = filas[0]["usuario_id"]
    if not dueno:
        return True  # es de la casa: la ve todo el mundo
    if not u:
        return False
    if dueno == u["id"] or u.get("rol") == "admin":
        return True
    # Si la canción está en una lista que esta cuenta puede ver (pública,
    # compartida con ella o suya), también puede escucharla: sin esto, una
    # lista pública de otro se veía pero no sonaba («esa canción no está en
    # tu biblioteca», Albert/Estela 21/12/2026).
    return bool(_db(
        "SELECT 1 FROM lista_canciones x JOIN listas l ON l.id=x.lista_id "
        "WHERE x.cancion_id=? AND (l.publica=1 OR l.usuario_id=? OR l.id IN "
        "(SELECT lista_id FROM lista_compartida WHERE usuario_id=?)) LIMIT 1",
        (cid, u["id"], u["id"]),
    ))


# Palabras que delatan el idioma. No pretenden ser exhaustivas: bastan para
# ordenar resultados, que es para lo que se usan.
_PISTAS_CA = (
    "aixi",
    "aixo",
    "ahi",
    "be",
    "ben",
    "catala",
    "catalans",
    "dona",
    "fill",
    "gaudir",
    "escoltar",
    "som",
    "soc",
    "estic",
    "tinc",
    "vull",
    "volem",
    "nit",
    "petit",
    "gran",
    "mar",
    "cel",
    "veu",
    "bressol",
    "estimar",
    "sempre",
    "encara",
    "dire",
    "tho",
    "ja",
    "anirem",
    "farem",
    "direm",
    "nens",
    "nena",
    "avis",
    "amat",
    "estimada",
    "estimo",
    "luna",
    "platja",
    "blau",
)
_PISTAS_ES = (
    "amor",
    "anos",
    "ano",
    "cancion",
    "corazon",
    "cuando",
    "espanol",
    "espanola",
    "estoy",
    "gracias",
    "hermano",
    "mujer",
    "noche",
    "aunque",
    "porque",
    "siempre",
    "todavia",
    "verde",
    "viento",
    "quiero",
    "contigo",
    "solo",
    "beso",
    "labios",
    "ojos",
    "manos",
    "sueno",
    "volver",
    "olvidar",
    "recuerdo",
    "adios",
    "corazon",
    "princesa",
    "bonita",
    "fea",
    "carino",
)


def _idioma_resultado(c):
    """Idioma APARENTE de un resultado, para ordenar por el gusto de cada cuenta.

    Aproximación por escritura y palabras típicas (no es un detector de
    idioma): sirve para poner por delante lo que está en el idioma que la
    persona prefiere. Devuelve 'ca', 'es', 'en' u 'altres'.

    Se clasifica sobre el texto TAL CUAL para los caracteres (normalizar se
    lleva los acentos, que son la pista) y sobre el texto normalizado para las
    palabras."""
    crudo = "%s %s %s" % (
        c.get("titulo") or "",
        c.get("artista") or "",
        c.get("album") or "",
    )
    if not crudo.strip():
        return "altres"
    bajo = crudo.lower()
    plano = " %s " % _normalizar(crudo)
    # 1) escrituras no latinas → otras lenguas
    for inicio, fin_rango in (
        (0x0400, 0x04FF),
        (0x0600, 0x06FF),
        (0x0590, 0x05FF),
        (0x0900, 0x097F),
        (0x0E00, 0x0E7F),
    ):
        if any(inicio <= ord(ch) <= fin_rango for ch in bajo):
            return "altres"
    if any(0x4E00 <= ord(ch) <= 0x9FFF for ch in bajo):
        return "altres"
    if any(0x3040 <= ord(ch) <= 0x30FF for ch in bajo):
        return "altres"
    if any(0xAC00 <= ord(ch) <= 0xD7AF for ch in bajo):
        return "altres"
    # 2) se cuentan las pistas de cada idioma
    if "l·l" in bajo:
        return "ca"
    ca = sum(1 for p in _PISTAS_CA if (" %s " % p) in plano)
    es = sum(1 for p in _PISTAS_ES if (" %s " % p) in plano)
    if any(ch in bajo for ch in "ñ¿¡"):
        es += 2
    if ca and ca >= es:
        return "ca"
    if es:
        return "es"
    # 3) sin pistas: inglés, el idioma por descarte de los catálogos
    return "en"


# --------------------------------------------------- bajas de avisos por correo
# El estado de la baja se guarda en la ficha del usuario (usuarios.json), que
# vive en el directorio de datos y NO se sobrescribe al desplegar: así la baja
# sobrevive a reinicios, actualizaciones y despliegues. El token va en la base
# de datos local, que tampoco se sirve por HTTP; nunca se escribe en los logs.
def _correo_pref(u):
    """Preferencias de correo de una cuenta (con valores por omisión)."""
    c = (u or {}).get("correo") or {}
    return {
        "baja": bool(c.get("baja")),
        "cuando": c.get("cuando") or "",
        "origen": c.get("origen") or "",
        "reactivado": c.get("reactivado") or "",
    }


def _token_correo(usuario_id):
    """El token personal de una cuenta: se crea la primera vez y se reutiliza
    siempre, para que el enlace de un correo antiguo siga funcionando."""
    existente = _db("SELECT token FROM correo_tokens WHERE usuario_id=?", (usuario_id,))
    if existente:
        return existente[0]["token"]
    token = secrets.token_urlsafe(24)
    _db(
        "INSERT OR REPLACE INTO correo_tokens VALUES (?,?,?)",
        (usuario_id, token, time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    return token


def _cuenta_por_token(token):
    """Cuenta a la que pertenece un token, o None si no vale.

    La comparación se hace con compare_digest, que tarda lo mismo acerte o no:
    así no se puede adivinar un token a base de medir cuánto tarda la
    respuesta."""
    if not token or len(token) > 200:
        return None
    filas = _db("SELECT usuario_id, token FROM correo_tokens")
    for f in filas:
        try:
            if hmac.compare_digest(f["token"], token):
                return usuario_por_id(f["usuario_id"])
        except Exception:
            continue
    return None


def _auditar_correo(usuario_id, accion, origen, admin=""):
    """Registro de auditoría de las bajas y reactivaciones."""
    _db(
        "INSERT INTO correo_auditoria (cuando, usuario_id, accion, origen, "
        "admin) VALUES (?,?,?,?,?)",
        (time.strftime("%Y-%m-%d %H:%M:%S"), usuario_id, accion, origen, admin or ""),
    )
    _db(
        "DELETE FROM correo_auditoria WHERE id NOT IN "
        "(SELECT id FROM correo_auditoria ORDER BY id DESC LIMIT 500)"
    )


def _poner_correo_baja(u, baja, origen, admin=""):
    """Cambia el estado de los avisos de una cuenta y lo deja registrado."""
    datos = _leer_json(RUTA_USUARIOS, {"usuarios": []})
    for x in datos["usuarios"]:
        if x["id"] == u["id"]:
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            c = x.get("correo") or {}
            if baja:
                x["correo"] = {
                    "baja": True,
                    "cuando": ahora,
                    "origen": origen,
                    "reactivado": "",
                }
                accion = "baja"
            else:
                x["correo"] = {
                    "baja": False,
                    "cuando": c.get("cuando") or ahora,
                    "origen": c.get("origen") or "",
                    "reactivado": ahora,
                }
                accion = "reactivacion"
            _escribir_json(RUTA_USUARIOS, datos)
            _auditar_correo(u["id"], accion, origen, admin)
            u["correo"] = x["correo"]
            return True
    return False


_TEXTOS_BAJA = {
    "es": {
        "asunto": "Avisos de SoundDS",
        "linea": "Has recibido este correo porque eres parte de SoundDS.",
        "enlace": "Darme de baja de los avisos",
        "pie": "Si no quieres recibir más correos de SoundDS, usa este enlace:",
    },
    "ca": {
        "asunto": "Avisisos de SoundDS",
        "linea": "Has rebut aquest correu perquè formes part de SoundDS.",
        "enlace": "Donar-me de baixa dels avisos",
        "pie": "Si no vols rebre més correus de SoundDS, fes servir aquest enllaç:",
    },
}


# Texto del botón grande, por tipo de correo y por idioma.
# Actividades de Experience. El nombre y la descripción los pone la interfaz
# (js/i18n.js); aquí solo vive la lista para validar lo que manda el cliente.
ACTIVIDADES = ("estudio", "deporte", "viaje", "relax", "fiesta", "concentracion")

_BOTON_CORREO = {
    "novedades": {"es": "🚀 Probar ahora", "ca": "🚀 Provar ara"},
    "lista": {"es": "▶️ Escuchar la lista ahora", "ca": "▶️ Escolta la llista ara"},
}

# Mensajes que el servidor devuelve al enviar correos, en los dos idiomas: se
# escriben en el idioma del administrador que lo está mandando, no siempre en
# castellano (si no, con la app en catalán salía todo en español).
_TEXTOS_ENVIO = {
    "es": {
        "sinDestinos": "ninguno de los elegidos tiene correo o todos se han "
        "dado de baja",
        "soloRemitente": "solo iba a llegar a tu propio correo: no se te manda "
        "una copia a ti mismo",
        "smtp": "smtp sin configurar",
        "sinDestinatarios": "sin destinatarios",
        "fechaInvalida": "la fecha tiene que ser AAAA-MM-DD HH:MM y futura",
        "sinAsunto": "ponle un asunto al correo",
    },
    "ca": {
        "sinDestinos": "ningú dels escollits té correu o tots s'han donat de baixa",
        "soloRemitente": "només havia d'arribar al teu propi correu: no se't "
        "manda una còpia a tu mateix",
        "smtp": "smtp sense configurar",
        "sinDestinatarios": "sense destinataris",
        "fechaInvalida": "la data ha de ser AAAA-MM-DD HH:MM i futura",
        "sinAsunto": "posa-li un assumpte al correu",
    },
}


def _novedades_de(novedades, version, idioma="es"):
    """El contenido de novedades de una versión, EN UN IDIOMA.

    El administrador puede escribirlo por idioma ({"es": {...}, "ca": {...}})
    o todo junto, que es como estaba antes: en ese caso es el de castellero.
    Si el idioma pedido no está escrito, se devuelve el de castellero en lugar
    de nada: mejor un correo en español que un correo vacío."""
    bloque = (novedades or {}).get(version) or {}
    if isinstance(bloque, dict) and ("es" in bloque or "ca" in bloque):
        return bloque.get(idioma) or bloque.get("es") or {}
    return bloque if isinstance(bloque, dict) else {}


def _novedades_del_changelog(version):
    """Lee la entrada del CHANGELOG de una versión y la convierte en el
    formato que usa el panel de novedades:

        {"es": {"mejoras": [...], "funciones": [...], "correcciones": [...]},
         "ca": {...}}

    El castellano sale de la propia entrada (las viñetas de cada bloque). El
    catalán, si está escrito, de un bloque cercado así dentro de la entrada:

        ```novedades-ca
        Millores: lo que sea
        Noves funcions: otra cosa
        ```

    Sin ese bloque se devuelve el castellano en «ca»: quien publica lo ve y
    lo traduce, que es mejor que un panel vacío."""
    ruta = os.path.join(BASE, "CHANGELOG.md")
    try:
        with open(ruta, encoding="utf-8") as f:
            texto = f.read()
    except Exception:
        return {}

    # la entrada de la versión: desde su «## x.y.z» hasta el siguiente «## »
    m = re.search(r"^##\s+%s\s" % re.escape(str(version)), texto, re.MULTILINE)
    if not m:
        return {}
    trozo = texto[m.start() :]
    sig = re.search(r"^##\s+\d", trozo[3:], re.MULTILINE)
    if sig:
        trozo = trozo[: 3 + sig.start()]

    def _bloques(corpus):
        fuera, clave = {}, ""
        for linea in corpus.split("\n"):
            l = linea.strip()
            if not l or l.startswith("#") or l.startswith(">"):
                continue
            if l.startswith("```") or l.startswith("- [") or set(l) == {"-"}:
                continue
            baja = l.lower()
            if baja.startswith(
                (
                    "mejoras:",
                    "funciones:",
                    "correcciones:",
                    "nuevas funciones:",
                    "millores:",
                    "noves funcions:",
                    # «Funcions:» estaba en muchas entradas viejas y NO se
                    # reconocía: esa línea se perdía en silencio al publicar
                    # las novedades en catalán (11/12/2026). Se acepta.
                    "funcions:",
                    "correccions:",
                )
            ):
                clave = {
                    "mejoras:": "mejoras",
                    "funciones:": "funciones",
                    "nuevas funciones:": "funciones",
                    "correcciones:": "correcciones",
                    "millores:": "mejoras",
                    "noves funcions:": "funciones",
                    "funcions:": "funciones",
                    "correccions:": "correcciones",
                }[baja.split(":")[0] + ":"]
                resto = l.split(":", 1)[1].strip() if ":" in l else ""
                if resto:
                    fuera.setdefault(clave, []).append(resto)
                continue
            if l.startswith(("•", "-", "*")) and clave:
                item = l.lstrip("•-* ").strip()
                if item:
                    fuera.setdefault(clave, []).append(item)
        return fuera

    es = _bloques(trozo)

    # El castellano y el catalán salen de sus bloques cercados
    # (```novedades-es``` y ```novedades-ca```): son lo que se publica en el
    # panel, escritos ya en lenguaje de usuario, no la técnica del changelog.
    def _cercado(nombre):
        m = re.search(r"```%s\s*\n(.*?)```" % nombre, trozo, re.S)
        return _bloques(m.group(1)) if m else {}

    es_b = _cercado("novedades-es")
    ca_b = _cercado("novedades-ca")
    if es_b:
        es = es_b
    if not ca_b:
        ca_b = es
    return {"es": es, "ca": ca_b}


def _quitar_novedades_tecnicas(texto, idioma="es"):
    """Quita del cuerpo las viñetas de «correcciones» (arreglos, código
    interno, cambios de programación).

    TODOS los usuarios reciben TODOS los avisos (novedades, errores,
    reinicios o un mensaje a mano): si hay un problema o un reinicio, todos
    tienen que enterarse. Lo único que se aparta aquí es el CONTENIDO
    técnico de las novedades, que a los familiares no les aporta nada: se
    compara cada viñeta con la lista de correcciones de la versión actual en
    la configuración. Devuelve (texto, cuántas se han quitado)."""
    cfg = config_leer()
    nov = _novedades_de(cfg.get("novedades"), VERSION_ACTUAL, idioma)
    tecnicas = [t.strip() for t in (nov.get("correcciones") or []) if t.strip()]
    if not tecnicas:
        return texto, 0
    fuera, quitadas = [], 0
    for linea in (texto or "").split("\n"):
        l = linea.strip()
        base = l.lstrip("•").strip()
        es_vineta = l.startswith("•")
        if (
            es_vineta
            and base
            and any(base == t or (len(t) > 20 and t in base) for t in tecnicas)
        ):
            quitadas += 1
            continue
        fuera.append(linea)
    return "\n".join(fuera), quitadas


def _anadir_pie_baja(texto, token, idioma, base):
    """Añade al final del correo el enlace PERSONAL de baja.

    El enlace es de quien recibe el correo, así que este pie no puede
    compartirse entre destinatarios: de ahí que cada correo se envíe de uno en
    uno. La dirección se escribe también en claro, para que se vea y se pueda
    copiar aunque el programa de correo no muestre el HTML."""
    if not token:
        return texto
    tx = _TEXTOS_BAJA.get(idioma) or _TEXTOS_BAJA["es"]
    enlace = "%s/correo-baja.html?token=%s&i=%s" % (base, quote(token), idioma)
    pie = "\n\n%s\n\n%s:\n%s\n" % (tx["linea"], tx["enlace"], enlace)
    return (texto or "") + pie


def _experience_activa(u):
    """Preferencia de registro de Experience. Si alguien no quiere guardar su
    actividad musical, no se guarda: ni intervalos ni eventos."""
    return bool((u.get("pref") or {}).get("experience_registro", True))


def _intervalo_abierto(usuario_id):
    """El intervalo de actividad que sigue abierto (fin vacío), si hay uno."""
    filas = _db(
        "SELECT * FROM actividad_intervalos WHERE usuario_id=? "
        "AND (fin IS NULL OR fin='') ORDER BY id DESC LIMIT 1",
        (usuario_id,),
    )
    return filas[0] if filas else None


def _cerrar_intervalo(usuario_id, cuando):
    """Cierra el intervalo abierto. Devuelve la actividad que se cerró."""
    abierto = _intervalo_abierto(usuario_id)
    if not abierto:
        return None
    _db("UPDATE actividad_intervalos SET fin=? WHERE id=?", (cuando, abierto["id"]))
    return abierto["actividad"]


def _abrir_intervalo(usuario_id, actividad, cuando):
    filas = _db(
        "INSERT INTO actividad_intervalos "
        "(usuario_id, actividad, inicio, fin, simulada) "
        "VALUES (?,?,?,?,?)",
        (usuario_id, actividad, cuando, "", 1 if MODO_SIMULADO else 0),
    )
    return filas


def _evento_escucha(usuario_id, cancion_id, actividad, tipo, segundos):
    """Un evento de escucha. `segundos` es la posición alcanzada: con los
    eventos de inicio y de cierre, la fase 2 calcula el tiempo real sin que
    nadie tenga que suponerlo."""
    if not cancion_id:
        return
    _db(
        "INSERT INTO escucha_eventos "
        "(usuario_id, cancion_id, actividad, cuando, segundos, tipo, simulada) "
        "VALUES (?,?,?,?,?,?,?)",
        (
            usuario_id,
            cancion_id,
            actividad or "",
            time.strftime("%Y-%m-%d %H:%M:%S"),
            float(segundos or 0),
            tipo[:20],
            1 if MODO_SIMULADO else 0,
        ),
    )


def _resumen_experience(usuario_id):
    """Resumen honesto: minutos escuchados por actividad y canciones, tal cual
    salen de los eventos. Sin estimaciones."""
    filas = _db(
        "SELECT cancion_id, actividad, segundos, tipo "
        "FROM escucha_eventos WHERE usuario_id=? ORDER BY id",
        (usuario_id,),
    )
    minutos, canciones = {}, {}
    anterior = None
    for f in filas:
        if f["tipo"] == "inicio":
            anterior = f
            continue
        if anterior and anterior["cancion_id"] == f["cancion_id"]:
            delta = max(0.0, f["segundos"] - anterior["segundos"])
            act = anterior.get("actividad") or ""
            if act:
                minutos[act] = minutos.get(act, 0) + delta
            canciones[f["cancion_id"]] = canciones.get(f["cancion_id"], 0) + delta
        anterior = None
    return {
        "minutos_por_actividad": {k: round(v / 60, 1) for k, v in minutos.items()},
        "minutos_por_cancion": {k: round(v / 60, 1) for k, v in canciones.items()},
        # El total es TODO lo escuchado, con actividad o sin ella: no se
        # esconde el tiempo porque alguien escuchara sin ambiente elegido.
        "total_minutos": round(sum(canciones.values()) / 60, 1),
    }


def _captura_activa(u):
    """Consentimiento general de captura de actividad musical.

    Es DISTINTO de experience_registro: un usuario puede querer guardar su
    actividad de Experience pero no toda su música, o viceversa. Se lee de
    pref.captura_musica; si no existe, se asume activa. El cliente asume lo
    mismo desde el primer momento (sin la clave «false») y el selector de su
    perfil muestra «Sí»: quien quiera dejar de registrar se lo decide él
    pulsando «No».
    """
    return bool((u.get("pref") or {}).get("captura_musica", True))


def _evento_escucha_general(
    usuario_id, cancion_id, origen, tipo, segundos, cuando=None
):
    """Un evento de escucha de captura general. Siempre se guarda con su origen
    (búsqueda, lista, aleatoria, experiencia, recomendación, directo…), con o
    sin actividad Experience activa. Es la columna vertebral de la memoria
    musical individual.

    `cuando` solo lo usa el simulador, en modo simulado, para repartir la
    actividad por varios días. Con una sesión de verdad la pone el servidor:
    nadie puede falsear una fecha para inventarse actividad pasada."""
    if not cancion_id:
        return
    if not _fecha_valida(cuando):
        cuando = time.strftime("%Y-%m-%d %H:%M:%S")
    _db(
        "INSERT INTO escucha_eventos "
        "(usuario_id, cancion_id, actividad, cuando, segundos, tipo, origen, simulada) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (
            usuario_id,
            cancion_id,
            "",  # actividad vacía: captura general
            cuando,
            float(segundos or 0),
            tipo[:20],
            origen[:20],
            1 if MODO_SIMULADO else 0,
        ),
    )


def _estadisticas_globales():
    """Estadísticas agregadas de la plataforma (solo administración).

    Nunca expone información identificable de un usuario individual. Todo es
    agregación: conteos, rankings y tendencias de la comunidad de SoundDS.
    """
    ahora = time.strftime("%Y-%m-%d")
    mes_actual = ahora[:7]
    anio_actual = ahora[:4]

    # ---- actividad general
    usuarios_registrados = len(usuarios()["usuarios"])
    usuarios_activos_dia = _uno(
        "SELECT COUNT(DISTINCT usuario_id) FROM escucha_detalle WHERE cuando LIKE ?",
        (ahora + "%",),
    )
    usuarios_activos_semana = _uno(
        "SELECT COUNT(DISTINCT usuario_id) FROM escucha_detalle "
        "WHERE date(cuando) >= date(?, '-6 days')",
        (ahora,),
    )
    usuarios_activos_mes = _uno(
        "SELECT COUNT(DISTINCT usuario_id) FROM escucha_detalle WHERE cuando LIKE ?",
        (mes_actual + "%",),
    )
    sesiones_hoy = _uno(
        "SELECT COUNT(DISTINCT session_id) FROM escucha_detalle WHERE cuando LIKE ?",
        (ahora + "%",),
    )

    filas = _db(
        "SELECT segundos FROM escucha_detalle WHERE cuando LIKE ?", (mes_actual + "%",)
    )
    horas_escucha_mes = round(sum(float(f["segundos"] or 0) for f in filas) / 3600, 2)

    filas = _db(
        "SELECT segundos FROM escucha_detalle WHERE cuando LIKE ?", (anio_actual + "%",)
    )
    horas_escucha_anio = round(sum(float(f["segundos"] or 0) for f in filas) / 3600, 2)

    total_reproducciones = _uno("SELECT COUNT(*) FROM escucha_detalle")
    canciones_distintas = _uno(
        "SELECT COUNT(DISTINCT cancion_id) FROM escucha_detalle "
        "WHERE cancion_id IS NOT NULL AND cancion_id<>''"
    )
    total_completas = _uno(
        "SELECT COUNT(*) FROM escucha_detalle "
        "WHERE tipo='fin' OR (porcentaje IS NOT NULL AND porcentaje >= 100)"
    )
    total_parciales = _uno("SELECT COUNT(*) FROM escucha_detalle WHERE tipo='inicio'")
    total_saltos = _uno("SELECT COUNT(*) FROM escucha_detalle WHERE tipo='salto'")
    total_repeticiones = _uno(
        "SELECT COUNT(*) FROM escucha_detalle WHERE tipo='repeticion'"
    )

    # ---- canciones más escuchadas (por reproducciones)
    filas = _db(
        "SELECT cancion_id, COUNT(*) as veces, SUM(segundos) as segundos "
        "FROM escucha_detalle WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 30"
    )
    canciones = {c["id"]: dict(c) for c in _db("SELECT * FROM canciones")}
    top_canciones = []
    for f in filas:
        c = canciones.get(f["cancion_id"], {})
        top_canciones.append(
            {
                "id": f["cancion_id"],
                "titulo": c.get("titulo", ""),
                "artista": c.get("artista", ""),
                "album": c.get("album", ""),
                "veces": f["veces"],
                "segundos": round(float(f["segundos"] or 0), 1),
            }
        )

    # ---- artistas más escuchados
    filas = _db(
        "SELECT cancion_id, COUNT(*) as veces FROM escucha_detalle "
        "WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 200"
    )
    por_artista = {}
    for f in filas:
        c = canciones.get(f["cancion_id"])
        if not c or not c.get("artista"):
            continue
        a = c["artista"]
        if a not in por_artista:
            por_artista[a] = {"veces": 0, "canciones": set()}
        por_artista[a]["veces"] += f["veces"]
        por_artista[a]["canciones"].add(f["cancion_id"])
    top_artistas = sorted(
        [
            {
                "artista": a,
                "veces": d["veces"],
                "canciones_distintas": len(d["canciones"]),
            }
            for a, d in por_artista.items()
        ],
        key=lambda x: x["veces"],
        reverse=True,
    )[:20]

    # ---- géneros más escuchados
    filas = _db(
        "SELECT cancion_id, COUNT(*) as veces FROM escucha_detalle "
        "WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 200"
    )
    por_genero = Counter()
    for f in filas:
        c = canciones.get(f["cancion_id"])
        if c and c.get("genero"):
            por_genero[c["genero"]] += f["veces"]
    top_generos = [{"genero": g, "veces": v} for g, v in por_genero.most_common(20)]

    # ---- búsquedas
    total_busquedas = _uno("SELECT COUNT(*) FROM musica_busquedas")
    busquedas_sin_resultados = _uno(
        "SELECT COUNT(*) FROM musica_busquedas "
        "WHERE (resultados_ids IS NULL OR resultados_ids='[]' OR "
        "resultados_ids='')"
    )
    busquedas_con_seleccion = _uno(
        "SELECT COUNT(*) FROM musica_busquedas "
        "WHERE seleccionada_id IS NOT NULL AND seleccionada_id<>''"
    )

    filas = _db(
        "SELECT consulta, COUNT(*) as veces FROM musica_busquedas "
        "GROUP BY consulta ORDER BY veces DESC LIMIT 20"
    )
    top_busquedas = [{"consulta": f["consulta"], "veces": f["veces"]} for f in filas]

    # ---- actividades de Experience
    filas = _db(
        "SELECT actividad, COUNT(*) as veces, SUM(segundos) as segundos "
        "FROM escucha_detalle WHERE actividad IS NOT NULL AND actividad<>'' "
        "GROUP BY actividad ORDER BY veces DESC LIMIT 20"
    )
    top_actividades = [
        {
            "actividad": f["actividad"],
            "veces": f["veces"],
            "segundos": round(float(f["segundos"] or 0), 1),
        }
        for f in filas
    ]

    # ---- abandonos y completas por canción (muestras)
    filas = _db(
        "SELECT cancion_id, COUNT(*) as total, "
        "SUM(CASE WHEN tipo='fin' OR (porcentaje IS NOT NULL AND porcentaje>=100) "
        "THEN 1 ELSE 0 END) as completas, "
        "SUM(CASE WHEN tipo='salto' THEN 1 ELSE 0 END) as saltos "
        "FROM escucha_detalle WHERE cancion_id IS NOT NULL AND cancion_id<>'' "
        "GROUP BY cancion_id HAVING total >= 3 ORDER BY completas DESC LIMIT 20"
    )
    canciones_completas = []
    for f in filas:
        c = canciones.get(f["cancion_id"], {})
        total = f["total"]
        canciones_completas.append(
            {
                "id": f["cancion_id"],
                "titulo": c.get("titulo", ""),
                "artista": c.get("artista", ""),
                "veces": total,
                "completas": f["completas"],
                "saltos": f["saltos"],
                "pct_completas": round(f["completas"] / total * 100, 1) if total else 0,
            }
        )

    return {
        "usuarios": {
            "registrados": usuarios_registrados,
            "activos_dia": usuarios_activos_dia,
            "activos_semana": usuarios_activos_semana,
            "activos_mes": usuarios_activos_mes,
        },
        "sesiones": {
            "hoy": sesiones_hoy,
        },
        "escucha": {
            "horas_mes": horas_escucha_mes,
            "horas_anio": horas_escucha_anio,
            "total_reproducciones": total_reproducciones,
            "canciones_distintas": canciones_distintas,
            "completas": total_completas,
            "parciales": total_parciales,
            "saltos": total_saltos,
            "repeticiones": total_repeticiones,
        },
        "top_canciones": top_canciones,
        "top_artistas": top_artistas,
        "top_generos": top_generos,
        "busquedas": {
            "total": total_busquedas,
            "sin_resultados": busquedas_sin_resultados,
            "con_seleccion": busquedas_con_seleccion,
            "top_terminos": top_busquedas,
        },
        "actividades": top_actividades,
        "canciones_completas": canciones_completas,
        "cuando": ahora,
    }


def _series_diarias(dias=30, desplazar=0):
    """Series diarias reales para las gráficas de administración.

    `desplazar` corre la ventana hacia atrás ese número de días: con
    `desplazar=dias` se obtiene EXACTAMENTE el periodo anterior, que es lo que
    hace falta para comparar dos periodos sin inventar nada.

    Se calculan día a día a partir de `escucha_detalle`, que es donde el
    reproductor deja constancia de cada reproducción con su duración real.
    No hay ningún número escrito a mano: si un día no tiene eventos, su
    valor es cero y aparece como tal en la gráfica.

    Devuelve listas paralelas (mismo orden) listas para pintar:
      - fechas:      ['2026-10-23', ...]          (los últimos `dias` días)
      - activos:     [3, 5, 0, ...]               (usuarios distintos con escucha)
      - reproducciones: [12, 40, 0, ...]          (eventos de tipo 'inicio')
      - horas:       [0.5, 1.2, 0, ...]           (segundos reales / 3600)
      - completas:   [4, 10, 0, ...]              (tipo 'fin' o 100%)
      - saltos:      [1, 3, 0, ...]               (tipo 'salto')
    """
    hoy = time.localtime()
    fechas = []
    # Los últimos `dias` días, contando hoy, en orden ascendente.
    for i in range(dias - 1, -1, -1):
        t = time.localtime(time.mktime(hoy) - (i + desplazar) * 86400)
        fechas.append(time.strftime("%Y-%m-%d", t))
    ceros = [0] * dias
    activos = list(ceros)
    reproducciones = list(ceros)
    horas = list(ceros)
    completas = list(ceros)
    saltos = list(ceros)
    # SQLite compara texto: '2026-11-21 10:00:00' empieza por la fecha, así que
    # el LIKE por día es suficiente y no hace falta función date().
    for idx, fecha in enumerate(fechas):
        filas = _db(
            "SELECT usuario_id, tipo, segundos, porcentaje "
            "FROM escucha_detalle WHERE cuando LIKE ?",
            (fecha + "%",),
        )
        vistos = set()
        for f in filas:
            vistos.add(f["usuario_id"])
            seg = float(f["segundos"] or 0)
            horas[idx] += seg / 3600.0
            tipo = f["tipo"]
            if tipo == "inicio":
                reproducciones[idx] += 1
            if tipo == "fin" or (
                f["porcentaje"] is not None and float(f["porcentaje"] or 0) >= 100
            ):
                completas[idx] += 1
            if tipo == "salto":
                saltos[idx] += 1
        activos[idx] = len(vistos)
        horas[idx] = round(horas[idx], 2)
    return {
        "fechas": fechas,
        "activos": activos,
        "reproducciones": reproducciones,
        "horas": horas,
        "completas": completas,
        "saltos": saltos,
    }


def _fecha_valida(texto):
    """¿Es una fecha con forma 'YYYY-MM-DD HH:MM:SS' y de verdad existente?

    La usa el servidor para aceptar (o no) una fecha que viene de fuera. No
    se comprueba con strptime solo: también se exige que sea una fecha real
    del calendario, para que nadie cuele un 31 de febrero.
    """
    if not texto or len(texto) != 19:
        return False
    try:
        time.strptime(texto, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return False
    return True


def _uso_por_funcion():
    """Reparto del uso entre las funciones reales de SoundDS.

    Cuenta, sobre los datos que hay, cuántas veces se usó cada origen de
    reproducción (búsqueda, lista, aleatoria, experiencia, recomendación,
    directo). Es el «¿qué se usa más?» de la administración.
    """
    filas = _db(
        "SELECT origen, COUNT(*) as veces FROM escucha_detalle "
        "WHERE origen IS NOT NULL AND origen<>'' "
        "GROUP BY origen ORDER BY veces DESC"
    )
    return [
        {"origen": f["origen"] or "desconocido", "veces": f["veces"]} for f in filas
    ]


def _actividad_experience_admin():
    """Reparto de la actividad entre las actividades de Experience.

    Lee los intervalos reales cerrados (`actividad_intervalos`) y los ordena
    por minutos. Si no hay ninguno, devuelve lista vacía: la gráfica lo muestra.
    """
    filas = _db(
        "SELECT actividad, COUNT(*) as veces FROM actividad_intervalos "
        "GROUP BY actividad ORDER BY veces DESC"
    )
    return [
        {"actividad": f["actividad"] or "ninguna", "veces": f["veces"]} for f in filas
    ]


def _ficha_usuario(nombre_usuario):
    """Ficha completa de UN usuario, para la administración.

    Reúne todo lo que el sistema sabe de esa cuenta a partir de datos reales:
    los de la cuenta, el historial de reproducciones, sus artistas y
    canciones, su memoria musical, las recomendaciones que ha recibido, sus
    listas y su actividad. Solo la usa un administrador y solo de UN usuario
    cada vez: nada de esta función expone datos de otra cuenta.

    Devuelve None si ese nombre de usuario no existe.
    """
    filas = usuarios().get("usuarios", [])
    cuenta = None
    for x in filas:
        if x.get("usuario") == nombre_usuario:
            cuenta = x
            break
    if cuenta is None:
        return None
    uid = cuenta["id"]

    # ---- cuenta (nunca la sal ni el hash) ----
    datos_cuenta = {k: v for k, v in cuenta.items() if k not in ("sal", "hash")}

    # ---- historial de reproducciones (los más recientes primero) ----
    canciones = {c["id"]: dict(c) for c in _db("SELECT * FROM canciones")}
    filas_h = _db(
        "SELECT * FROM escucha_detalle WHERE usuario_id=? ORDER BY id DESC LIMIT 200",
        (uid,),
    )
    historial = []
    for f in filas_h:
        c = canciones.get(f["cancion_id"], {})
        historial.append(
            {
                "cancion": c.get("titulo") or "",
                "artista": c.get("artista") or "",
                "album": c.get("album") or "",
                "cuando": f["cuando"],
                "tipo": f["tipo"],
                "segundos": round(float(f["segundos"] or 0), 1),
                "porcentaje": f["porcentaje"],
                "origen": f["origen"] or "",
                "actividad": f["actividad"] or "",
            }
        )

    # ---- canciones y artistas más escuchados ----
    filas_c = _db(
        "SELECT cancion_id, COUNT(*) as veces, SUM(segundos) as segundos, "
        "MAX(cuando) as ultima FROM escucha_detalle WHERE usuario_id=? "
        "GROUP BY cancion_id ORDER BY veces DESC LIMIT 50",
        (uid,),
    )
    canciones_top = []
    for f in filas_c:
        c = canciones.get(f["cancion_id"], {})
        canciones_top.append(
            {
                "id": f["cancion_id"],
                "titulo": c.get("titulo") or "(desconocida)",
                "artista": c.get("artista") or "",
                "veces": f["veces"],
                "segundos": round(float(f["segundos"] or 0), 1),
                "ultima": f["ultima"],
            }
        )
    por_artista = {}
    for t in canciones_top:
        if not t["artista"]:
            continue
        d = por_artista.setdefault(
            t["artista"], {"veces": 0, "canciones": set(), "segundos": 0.0}
        )
        d["veces"] += t["veces"]
        d["segundos"] += t["segundos"]
        d["canciones"].add(t["titulo"])
    artistas_top = sorted(
        [
            {
                "artista": a,
                "veces": d["veces"],
                "canciones_distintas": len(d["canciones"]),
                "segundos": round(d["segundos"], 1),
            }
            for a, d in por_artista.items()
        ],
        key=lambda x: x["veces"],
        reverse=True,
    )[:20]

    # ---- actividad en Experience (intervalos reales) ----
    intervalos = _db(
        "SELECT * FROM actividad_intervalos WHERE usuario_id=? "
        "ORDER BY id DESC LIMIT 100",
        (uid,),
    )
    por_actividad = {}
    filas_a = _db(
        "SELECT actividad, COUNT(*) as veces FROM escucha_detalle "
        "WHERE usuario_id=? AND actividad IS NOT NULL AND actividad<>'' "
        "GROUP BY actividad ORDER BY veces DESC",
        (uid,),
    )
    for f in filas_a:
        por_actividad[f["actividad"]] = f["veces"]

    # ---- memoria musical (perfil calculado con datos reales) ----
    memoria = None
    memoria_error = None
    try:
        from motor.memoria import MemoriaMusical

        memoria = MemoriaMusical(_db).calcular(uid)
    except Exception as e:
        memoria_error = str(e)[:200]

    # ---- recomendaciones recibidas: se derivan del perfil recomendador ----
    recomendaciones = []
    recomend_error = None
    try:
        from motor.recomendador import RecomendadorMusical

        rec = RecomendadorMusical(_db).recomendar(uid, "ninguna", 10)
        recomendaciones = rec if isinstance(rec, list) else rec.get("canciones", [])
    except Exception as e:
        recomend_error = str(e)[:150]

    # ---- listas propias y compartidas conmigo ----
    listas = _db(
        "SELECT * FROM listas WHERE usuario_id=? OR id IN "
        "(SELECT lista_id FROM lista_compartida WHERE usuario_id=?) "
        "ORDER BY cuando DESC LIMIT 100",
        (uid, uid),
    )
    listas_out = []
    for l in listas:
        n = _uno("SELECT COUNT(*) FROM lista_canciones WHERE lista_id=?", (l["id"],))
        listas_out.append(
            {
                "id": l["id"],
                "nombre": l["nombre"],
                "cuando": l["cuando"],
                "canciones": n,
                "mia": l["usuario_id"] == uid,
            }
        )

    # ---- resumen numérico de la cuenta ----
    total_eventos = _uno(
        "SELECT COUNT(*) FROM escucha_detalle WHERE usuario_id=?", (uid,)
    )
    total_segundos = _uno(
        "SELECT COALESCE(SUM(segundos),0) FROM escucha_detalle WHERE usuario_id=?",
        (uid,),
    )
    canciones_distintas = _uno(
        "SELECT COUNT(DISTINCT cancion_id) FROM escucha_detalle "
        "WHERE usuario_id=? AND cancion_id IS NOT NULL "
        "AND cancion_id<>''",
        (uid,),
    )
    busquedas = _uno("SELECT COUNT(*) FROM musica_busquedas WHERE usuario_id=?", (uid,))
    favoritos = _uno("SELECT COUNT(*) FROM favoritos WHERE usuario_id=?", (uid,))
    descubrimientos = (memoria or {}).get("descubrimientos_recientes", [])

    return {
        "cuenta": datos_cuenta,
        "resumen": {
            "total_eventos": total_eventos,
            "total_minutos": round(float(total_segundos or 0) / 60, 1),
            "canciones_distintas": canciones_distintas,
            "busquedas": busquedas,
            "favoritos": favoritos,
            "listas": len(listas_out),
            "descubrimientos": len(descubrimientos),
        },
        "historial": historial,
        "canciones_top": canciones_top,
        "artistas_top": artistas_top,
        "actividad": por_actividad,
        "intervalos_experience": [dict(i) for i in intervalos],
        "memoria": memoria,
        "memoria_error": memoria_error,
        "recomendaciones": recomendaciones,
        "recomendaciones_error": recomend_error,
        "listas": listas_out,
    }


def _componer_correo(
    x, asunto_tpl, texto_tpl, texto_uso, plantilla, idioma_correo, base, token=None
):
    """El correo TAL CUAL le saldría a una persona concreta.

    Devuelve (asunto, texto) con su nombre puesto, el enlace de baja que es
    el suyo y, si es familiar y la plantilla es «novedades», el texto sin las
    viñetas técnicas.

    Lo usan el envío real Y la vista previa: si la vista previa compusiera el
    mensaje por su cuenta, podría enseñar una cosa y mandar otra."""
    nom = x.get("usuario") or ""
    if token is None:
        token = _token_correo(x["id"])
    asunto = _sustituir_plantilla(asunto_tpl, nom)
    base_txt = (
        texto_uso if plantilla == "novedades" and _modalidad(x) == "free" else texto_tpl
    )
    texto = _sustituir_plantilla(base_txt, nom)
    texto = _anadir_pie_baja(texto, token, idioma_correo, base)
    return asunto, texto


# Textos del correo que avisa de que alguien te ha compartido una lista. Van
# en el servidor, no en la app, porque los escribe quien conoce los datos: el
# nombre de la lista y de quien la comparte salen de la base de datos.
_TEXTOS_COMPARTIR = {
    "es": {
        "asunto": "🎁 %s te ha dejado un regalo musical (ábrelo ya)",
        "texto": (
            "¡Hola, %(quien)s! 👋\n\n"
            "¡Tienes música nueva esperándote! 🎧\n\n"
            "%(comparte)s ha compartido contigo su lista «%(lista)s».\n\n"
            "🔥 ¿Y ahora qué?\n"
            "Aquí empieza lo bueno. Dale al play y descubre los temazos "
            "que te ha preparado. Pero no te quedes solo escuchando... "
            "¡hazla tuya!\n\n"
            "Dale like ❤️ a tus canciones favoritas para que no se "
            "pierdan.\n\n"
            "Añade tus propios hits ➕ y conviértela en la playlist "
            "definitiva.\n\n"
            "Compártela con otro amigo 📲 y montad la fiesta.\n\n"
            "¿A qué esperas para darle al play? 🚀\n\n"
            "Un saludo,\nEl equipo de SoundDS\nTu música, tus reglas. 🎵\n"
        ),
        "enlace": "👉 %(url)s",
    },
    "ca": {
        "asunto": "🎁 %s t'ha deixat un regal musical (obre'l ja)",
        "texto": (
            "Hola, %(quien)s! 👋\n\n"
            "Tens música nova esperant-te! 🎧\n\n"
            "%(comparte)s ha compartit amb tu la seva llista «%(lista)s».\n\n"
            "🔥 I ara què?\n"
            "Aquí comença el bo. Dóna-li al play i descobreix els temazos "
            "que t'ha preparat. Però no et quedis només escoltant... "
            "¡fes-te-la teva!\n\n"
            "Dóna-li like ❤️ a les teves cançons preferides perquè no es "
            "perdin.\n\n"
            "Afegeix els teus propis hits ➕ i converteix-la en la "
            "playlist definitiva.\n\n"
            "Comparteix-la amb un altre amic 📲 i munteu la festa.\n\n"
            "A què esperes per donar-li al play? 🚀\n\n"
            "Una salutació,\nL'equip de SoundDS\nLa teva música, les "
            "teves regles. 🎵\n"
        ),
        "enlace": "👉 %(url)s",
    },
}


def _avisar_lista_compartida(lid, comparte, nuevos):
    """Avisa por correo de que les has compartido una lista.

    Solo a los NUEVOS: a quien ya la tenía no se le vuelve a mandar lo mismo.
    Cada correo es personal (lleva su propio enlace de baja) y se envía de uno
    en uno, así que nadie ve a quién más se la has compartido.

    Devuelve (avisados, sin_correo, de_baja, fallos). No inventa envíos: si el
    SMTP falla, esa persona queda en «fallos», no en «avisados»."""
    if not nuevos:
        return [], [], [], []
    d = usuarios()
    por_id = {x["id"]: x for x in d["usuarios"]}
    filas = _db("SELECT nombre FROM listas WHERE id=?", (lid,))
    if not filas:
        return [], [], [], []
    lista = filas[0]["nombre"]
    avisados, sin_correo, de_baja, fallos = [], [], [], []
    base = "https://soundds.duckdns.org"
    for uid in nuevos:
        x = por_id.get(uid)
        if not x:
            continue
        if not (x.get("email") or "").strip():
            sin_correo.append(x["usuario"])
            continue
        if _correo_pref(x)["baja"]:
            de_baja.append(x["usuario"])  # lo pidió: no se le avisa
            continue
        idioma = (x.get("pref") or {}).get("idioma") or "es"
        tx = _TEXTOS_COMPARTIR.get(idioma) or _TEXTOS_COMPARTIR["es"]
        asunto = tx["asunto"] % comparte["usuario"]
        texto = tx["texto"] % {
            "quien": x["usuario"],
            "comparte": comparte["usuario"],
            "lista": lista,
        }
        # El enlace del correo autoriza a ESA persona a aceptar ESA lista:
        # firmado, con caducidad y de un solo uso.
        enlace_aceptar = "%s/lista-aceptar.html?token=%s&i=%s" % (
            base,
            quote(_token_lista(lid, x["id"])),
            idioma,
        )
        texto += "\n" + (tx["enlace"] % {"url": enlace_aceptar}) + "\n"
        texto = _anadir_pie_baja(texto, _token_correo(x["id"]), idioma, base)
        _auditar_correo(x["id"], "aviso_lista", "usuario", "")
        n, error = enviar_correo_bcc(
            [x["email"].strip()],
            asunto,
            texto,
            "SoundDS",
            tema="vivo",
            etiqueta=_BOTON_CORREO["lista"].get(idioma),
        )
        if error is None:
            avisados.append(x["usuario"])
        else:
            fallos.append("%s: %s" % (x["usuario"], error))
    return avisados, sin_correo, de_baja, fallos


# Tope para no poder usar «¿existe esta cuenta?» como buscador de personas:
# como máximo 40 direcciones comprobadas por minuto y cuenta, y 20 por vez.
_INVITACIONES_RITMO = {}
_INV_MAX_POR_VEZ = 20
_INV_MAX_POR_MINUTO = 40


def _invitacion_ritmo_ok(uid):
    ahora = time.time()
    for k in [k for k, v in _INVITACIONES_RITMO.items() if v[0] < ahora - 60]:
        del _INVITACIONES_RITMO[k]
    marcas = _INVITACIONES_RITMO.setdefault(uid, [0, ahora])
    if marcas[0] >= _INV_MAX_POR_MINUTO:
        return False
    marcas[0] += 1
    return True


def _correo_normalizado(texto):
    return str(texto or "").strip().lower()[:200]


def _cuenta_por_correo(correo):
    """La cuenta con ese correo, o None. Solo se usa para invitar: nunca se
    devuelven más datos que el nombre de usuario del destinatario."""
    correo = _correo_normalizado(correo)
    if not correo:
        return None
    for x in usuarios()["usuarios"]:
        if _correo_normalizado(x.get("email")) == correo:
            return x
    return None



def _casa_etapas():
    try:
        return _db("SELECT * FROM casa_radio_etapas ORDER BY hora, id", ())
    except Exception:
        return []


def _casa_etapa_actual(etapas=None, ahora=None):
    etapas = list(etapas if etapas is not None else _casa_etapas())
    if not etapas:
        return None, None
    ahora = ahora or time.localtime()
    hm = "%02d:%02d" % (ahora.tm_hour, ahora.tm_min)
    actual = None
    siguiente = None
    for e in etapas:
        if str(e.get("hora") or "") <= hm:
            actual = e
        elif siguiente is None:
            siguiente = e
    if actual is None:
        actual = etapas[-1]
    if siguiente is None:
        siguiente = etapas[0]
    return actual, siguiente


def _casa_coincide(cancion, filtro):
    f = str(filtro or "").strip().lower()
    if not f:
        return True
    texto = " ".join(str((cancion or {}).get(k) or "") for k in
                     ("titulo", "artista", "album", "genero", "anio")).lower()
    return all(p in texto for p in f.split())


def _casa_ordenar_siguiente(cola, indice):
    cola = list(cola or [])
    if not cola or not (0 <= indice < len(cola)):
        return cola, False
    etapa, _ = _casa_etapa_actual()
    if not etapa or not str(etapa.get("filtro") or "").strip():
        return cola, False
    ids = cola[indice + 1:]
    if not ids:
        return cola, False
    filas = _db("SELECT * FROM canciones WHERE id IN (%s)" %
                ",".join("?" * len(ids)), tuple(ids))
    por_id = {str(f["id"]): f for f in filas}
    for pos, cid in enumerate(ids):
        if _casa_coincide(por_id.get(str(cid)), etapa.get("filtro")):
            if pos == 0:
                return cola, False
            elegida = cola.pop(indice + 1 + pos)
            cola.insert(indice + 1, elegida)
            return cola, True
    candidatas = _db(
        "SELECT * FROM canciones WHERE usuario_id IS NULL "
        "ORDER BY anadido DESC LIMIT 300", ())
    for c in candidatas:
        if str(c["id"]) not in [str(x) for x in cola] and \
                _casa_coincide(c, etapa.get("filtro")):
            cola.insert(indice + 1, str(c["id"]))
            return cola, True
    return cola, False


def _casa_secreto(crear=False):
    filas = _db("SELECT token FROM casa_radio_secreto WHERE id=1", ())
    if filas:
        return filas[0]["token"]
    if not crear:
        return ""
    token = secrets.token_urlsafe(24)
    _db("INSERT OR REPLACE INTO casa_radio_secreto (id, token, cuando) "
        "VALUES (1,?,?)", (token, time.strftime("%Y-%m-%d %H:%M:%S")))
    return token

def _casa_radio_rellenar(cola, cuantas=30):
    """Si la cola de la radio de la casa se queda corta, se rellena sola.

    La radio de la casa NO puede quedarse en silencio (esa es la gracia). Se
    rellena con canciones de verdad de la biblioteca de casa, las que más
    suenan: nada inventado. Si no hay ninguna, se devuelve la cola como estaba.
    """
    cola = list(cola or [])
    if len(cola) >= cuantas:
        return cola
    try:
        filas = _db(
            "SELECT c.id, COUNT(e.id) AS veces FROM canciones c "
            "LEFT JOIN escucha_eventos e ON e.cancion_id = c.id "
            "WHERE c.usuario_id IS NULL GROUP BY c.id "
            "ORDER BY veces DESC, c.anadido DESC LIMIT ?",
            (cuantas * 2,),
        )
    except Exception:
        return cola
    if not filas:
        return cola
    import random as _azar

    candidatas = [str(f["id"]) for f in filas]
    _azar.shuffle(candidatas)
    for cid in candidatas:
        if len(cola) >= cuantas:
            break
        if cid not in cola:
            cola.append(cid)
    return cola


# Palabras que delatan que NO es una canción: recopilatorios, documentales,
# programas de radio… Se quedan fuera de la banda sonora de un año.
_BS_NO_CANCION = (
    "recopilacion",
    "recopilación",
    "compilation",
    "mix",
    "megamix",
    "medley",
    "top ",
    "top10",
    "top 10",
    "top40",
    "top 40",
    "mejores canciones",
    "grandes exitos",
    "grandes éxitos",
    "las 40",
    "los 40",
    "playlist",
    "lista de",
    "documentary",
    "documental",
    "entrevista",
    "behind the",
    "detras de",
    "detrás de",
    "before they were",
    "concierto",
    "en directo",
    "en vivo",
    "live at",
    "live from",
    "gira",
    "tour",
    "podcast",
    "programa",
    "noticiero",
    "noticias",
    "resumen",
    "especial",
    "karaoke",
    "tutorial",
    "reaction",
    "react",
    "review",
    "análisis",
    "analisis",
    "historia de",
    "1 hora",
    "2 horas",
    "una hora",
    "dos horas",
    "hour",
    "hours",
    "exitos",
    "éxitos",
    "canciones del año",
    "canciones del ano",
    "año completo",
    "ano completo",
    "megahits",
    "hitmix",
    "hit parade",
    "charts",
    "chart",
    "mundiales",
    "parte 1",
    "parte 2",
    "parte 3",
    "part ",
    "vol. 1",
    "vol. 2",
    "vol 1",
    "vol 2",
    "dj set",
    "sesion",
    "sesión",
    "radio en directo",
    "corneta",
    "promocional",
    "año 19",
    "año 20",
    "ano 19",
    "ano 20",
    "recopilatorio",
)


def _bs_parece_cancion(c):
    """¿Es esto una canción y no un programa de radio o un recopilatorio?"""
    titulo = str(c.get("titulo") or "").lower()
    if not titulo:
        return False
    if any(m in titulo for m in _BS_NO_CANCION):
        return False
    # Una canción dura entre minuto y cuarto y siete minutos. Fuera de eso,
    # es un vídeo largo disfrazado de canción.
    dur = float(c.get("duracion") or 0)
    if dur and not (75 <= dur <= 430):
        return False
    return True


def _bs_titulo_limpio(titulo):
    """El título sin ruido, para poder comparar si dos son la misma canción.

    «The Box Tops - The Letter (Upbeat 1967)» y «The Box Tops - The Letter»
    son la misma canción: se les quita lo que va entre paréntesis y el año."""
    s = str(titulo or "").lower()
    s = re.sub(r"\([^)]*\)", " ", s)  # lo de entre paréntesis
    s = re.sub(r"\[[^\]]*\]", " ", s)  # lo de entre corchetes
    s = re.sub(r"\b(19|20)\d{2}\b", " ", s)  # el año
    s = re.sub(r"[\-_\.\,\;:/\\]+", " ", s)
    return " ".join(s.split())


def _bs_artista_titulo(c):
    """Para lo que viene de YouTube: el canal no es el artista.

    En YouTube el «artista» suele ser el canal que subió el vídeo
    («vinylsolut»), y el artista de verdad viene en el título
    («The Box Tops - The Letter»). Si el título trae «artista - canción», se
    separa; si no, se deja como está."""
    fuente = (c.get("fuente") or "").lower()
    titulo = str(c.get("titulo") or "").strip()
    artista = str(c.get("artista") or "").strip()
    if not titulo:
        return artista, titulo
    if " - " in titulo or " — " in titulo:
        izq, der = titulo.replace(" — ", " - ").split(" - ", 1)
        izq, der = izq.strip(), der.strip()
        # solo si la parte de la izquierda es corta: parece un nombre
        if izq and der and len(izq) <= 40 and not izq.isdigit():
            return izq, der
    if fuente == "youtube" and not artista:
        return "", titulo
    return artista, titulo


def _bs_textos_anio(anio):
    """Con qué se busca un año concreto fuera de casa."""
    return [
        "canciones de %s" % anio,
        "música de %s" % anio,
        "éxitos de %s" % anio,
        "canciones famosas de %s" % anio,
    ]


def _bs_textos_decada(anio0):
    """Con qué se busca una década fuera de casa (los 70, los 80…)."""
    etiquetas = {
        1970: "70s",
        1980: "80s",
        1990: "90s",
        2000: "2000s",
        2010: "2010s",
        2020: "2020s",
    }
    etiqueta = etiquetas.get(int(anio0), "%ds" % (int(anio0) % 100))
    return [
        "música de los %s" % etiqueta,
        "canciones de los %s" % etiqueta,
        "éxitos de los %s" % etiqueta,
        "canciones famosas de los %s" % etiqueta,
    ]


def _bs_de_wikipedia(anio, ya_estan, cuantas=12):
    """Los ÉXITOS de un año, de la lista de fin de año que publica Billboard.

    Es la búsqueda fuera de casa que da lo que la gente espera cuando pide
    «música de 1967»: los discos que sonaron, no rarezas. La lista es pública
    y está en Wikipedia, así que no cuesta nada y no la inventamos nosotros
    (Albert, 09/12/2026: «debe buscar fuera de SoundDS, también»).

    Devuelve las canciones resueltas a su versión ENTERA, como todo lo demás."""
    if not str(anio).isdigit():
        return []
    url = (
        "https://en.wikipedia.org/wiki/Billboard_Year-End_Hot_100_singles_of_%s" % anio
    )
    pet = urllib.request.Request(
        url, headers={"User-Agent": "SoundDS/2.2 (radio familiar privada)"}
    )
    try:
        with urllib.request.urlopen(pet, timeout=20) as f:
            html = f.read().decode("utf-8", "replace")
    except Exception:
        return []
    # Los títulos van como enlaces a la ficha de la canción:
    # title="To Sir with Love (song)", title="The Letter (Box Tops song)"…
    titulos = []
    for m in re.finditer(r'title="([^"()]+)\s*\([^()]*song[^()]*\)"', html):
        nombre = m.group(1).strip().strip('"').strip()
        if not nombre or nombre in titulos:
            continue
        titulos.append(nombre)
    if not titulos:
        return []
    try:
        from motor.descubrir import resolver_entera
    except Exception:
        return []
    salida = []
    vistos_titulos = {_bs_titulo_limpio(x.get("titulo")) for x in ya_estan}
    for titulo in titulos:
        if len(salida) >= cuantas:
            break
        limpio = _bs_titulo_limpio(titulo)
        if limpio and limpio in vistos_titulos:
            continue
        ficha = {"titulo": titulo, "artista": "", "duracion": 0}
        entera = None
        try:
            entera = resolver_entera(ficha, fuentes)
        except Exception:
            entera = None
        if not entera or not entera.get("titulo"):
            continue
        # Si lo que ha encontrado es un directo o una entrevista, no vale como
        # la canción del año.
        if not _mb_parece_original(entera):
            continue
        cc = dict(entera)
        cc["titulo"] = titulo  # el título de la lista, bien puesto
        cc["anio"] = str(anio)
        cc["de_fuera"] = True
        cc["origen_bs"] = "exitos"
        cc["de_exitos"] = True
        vistos_titulos.add(limpio)
        salida.append(cc)
    return salida


def _bs_exitos_de_decada(anio0, anio1, ya_estan, cuantas=12):
    """Los éxitos de una década: dos años de ella, con cuatro de cada uno.

    Resolver una canción cuesta (hay que ir a buscarla entera a YouTube), y una
    década no puede tener la paciencia de nadie: con dos años y cuatro
    canciones cada uno la pantalla se llena y la respuesta tarda aceptable."""
    anios = [a for a in (anio0 + 2, anio0 + 6) if a <= anio1]
    salida = []
    for a in anios:
        if len(salida) >= cuantas:
            break
        pedir = min(4, cuantas - len(salida))
        for c in _bs_de_wikipedia(a, ya_estan + salida, pedir):
            c["decada"] = anio0
            salida.append(c)
    return salida


def _bs_de_musicbrainz_rango(desde, hasta, ya_estan, cuantas=10):
    """Canciones PUBLICADAS entre dos fechas, sin buscar por artista.

    Es la búsqueda fuera de casa más honesta que hay: MusicBrainz guarda la
    fecha de publicación, así que lo que sale es de esa época por definición,
    no una lista que «habla» de ella. Se usa cuando los artistas de casa no
    llegan (Albert, 09/12/2026: «debe buscar fuera de SoundDS, también»)."""
    if not str(desde).isdigit() or not str(hasta).isdigit():
        return []
    consulta = "date:[%s-01-01 TO %s-12-31]" % (desde, hasta)
    q = urllib.parse.urlencode(
        {"query": consulta, "fmt": "json", "limit": max(10, min(cuantas * 3, 40))}
    )
    pet = urllib.request.Request(
        "https://musicbrainz.org/ws/2/recording?" + q,
        headers={"User-Agent": "SoundDS/2.2 (radio familiar privada)"},
    )
    # Igual que la de los artistas: si contesta 503, se espera y se reintenta
    # una vez. Si no, una década podía quedarse vacía sin estarlo (09/12/2026).
    d = None
    for intento in range(2):
        try:
            with urllib.request.urlopen(pet, timeout=15) as f:
                d = json.loads(f.read().decode("utf-8", "replace"))
            break
        except Exception:
            if intento == 0:
                time.sleep(3.0)
                continue
            return []
    if not isinstance(d, dict):
        return []
    salida = []
    vistos_titulos = {_bs_titulo_limpio(x.get("titulo")) for x in ya_estan}
    try:
        from motor.descubrir import resolver_entera
    except Exception:
        return []
    for rec in d.get("recordings") or []:
        if len(salida) >= cuantas:
            break
        titulo = (rec.get("title") or "").strip()
        anio_rec = (rec.get("first-release-date") or "")[:4]
        # El rango de fechas de MusicBrainz no siempre es exacto: hay
        # canciones que entran por una reedición y su primer año es otro.
        # Si el año no cae dentro, se descarta: aquí se promete una época.
        if anio_rec.isdigit() and not (int(desde) <= int(anio_rec) <= int(hasta)):
            continue
        if not titulo or not _mb_parece_original({"titulo": titulo}):
            continue
        limpio = _bs_titulo_limpio(titulo)
        if limpio and limpio in vistos_titulos:
            continue
        ficha = {
            "titulo": titulo,
            "artista": (rec.get("artist-credit-phrase") or "").strip(),
            "album": (
                (rec.get("releases") or [{}])[0].get("title")
                if rec.get("releases")
                else ""
            ),
            "duracion": (rec.get("length") or 0) / 1000.0,
            "anio": (rec.get("first-release-date") or str(desde))[:4],
        }
        # Que suene ENTERA: si no, no sale (no se inventa)
        entera = None
        try:
            entera = resolver_entera(ficha, fuentes)
        except Exception:
            entera = None
        if not entera:
            continue
        ficha.update(
            {
                k: entera.get(k)
                for k in (
                    "fuente",
                    "id_externo",
                    "portada",
                    "duracion",
                    "referencia",
                    "album",
                )
                if entera.get(k)
            }
        )
        ficha["de_fuera"] = True
        ficha["origen_bs"] = "fuera"
        ficha["anio"] = (rec.get("first-release-date") or str(desde))[:4]
        vistos_titulos.add(limpio)
        salida.append(ficha)
    return salida


def _bs_de_fuentes(
    textos, ya_estan, cuantas=12, anio_evitar=None, marcas_no=(), rango=None
):
    """Canciones de esa época, buscadas en TODAS las fuentes de SoundDS.

    Es lo que pedía Albert (09/12/2026): «en YouTube y en todas las
    plataformas que buscamos en buscar canciones». Se busca igual que en la
    pantalla de Buscar, y lo que solo se puede oír de 30 segundos (Deezer,
    iTunes) se resuelve a la versión ENTERA por el camino de siempre, el
    mismo que usa Descubrir: así todo lo que sale suena entero.

    `rango` = (desde, hasta): si se pasa, la canción tiene que DECIR su año en
    el título o en el artista, y ese año tiene que caer dentro. Si no lo dice,
    no se puede comprobar y no se promete: buscando los 70 salían éxitos de los
    80 colados por canales que los titulan mal (09/12/2026)."""
    salida = []
    vistos = {str(x.get("id_externo") or "") for x in ya_estan}
    # Se compara por el título LIMPIO: la misma canción puede llegar con
    # «(Upbeat 1967)», con el año suelto o desde otra fuente, y no queremos
    # tenerla cuatro veces en la lista.
    vistos_titulos = {_bs_titulo_limpio(x.get("titulo")) for x in ya_estan}
    if isinstance(textos, str):
        textos = [textos]
    # La trampa del año: buscando «canciones de 1975» sale la banda «The
    # 1975», que no tiene nada que ver con 1975. Si el artista lleva el año
    # en el nombre, se descarta.
    numero_evitar = str(anio_evitar or "")
    marcas_no = [str(m).lower() for m in (marcas_no or ())]
    for texto in textos:
        if len(salida) >= cuantas:
            break
        try:
            cands = (
                fuentes.buscar(
                    texto,
                    limite=8,
                    incluir=(
                        "youtube",
                        "deezer",
                        "itunes",
                        "musicbrainz",
                        "archive.org",
                    ),
                )
                or []
            )
        except Exception:
            cands = []
        for c in cands:
            if len(salida) >= cuantas:
                break
            if not _bs_parece_cancion(c):
                continue
            if numero_evitar and numero_evitar in str(c.get("artista") or ""):
                continue
            # Otras décadas en el título o en el artista: buscando los 70 no
            # valen los vídeos de «música de los 80s» (09/12/2026).
            if marcas_no:
                todo = ("%s %s" % (c.get("titulo"), c.get("artista"))).lower()
                if any(m in todo for m in marcas_no):
                    continue
            # Si se pide una época, el año tiene que estar y caer dentro.
            if rango:
                anos = [
                    int(a)
                    for a in re.findall(
                        r"\b(19|20)\d{2}\b",
                        "%s %s" % (c.get("titulo"), c.get("artista")),
                    )
                ]
                if not any(rango[0] <= a <= rango[1] for a in anos):
                    continue
            clave = _bs_titulo_limpio(c.get("titulo"))
            if clave and clave in vistos_titulos:
                continue
            vistos_titulos.add(clave)
            if str(c.get("id_externo") or "") and str(c["id_externo"]) in vistos:
                continue
            ficha = dict(c)
            if (c.get("fuente") or "") and c.get("fuente") != "youtube":
                # Solo se oye un adelanto: se busca la misma canción entera
                try:
                    from motor.descubrir import resolver_entera

                    entera = resolver_entera(c, fuentes)
                    if entera:
                        ficha = dict(entera)
                except Exception:
                    ficha = dict(c)
            # El artista y el título, bien puestos: en YouTube el «artista»
            # suele ser el canal que subió el vídeo («vinylsolut») y el de
            # verdad viene en el título («The Box Tops - The Letter»).
            artista, titulo = _bs_artista_titulo(ficha)
            if titulo:
                ficha["titulo"] = titulo
            if artista:
                ficha["artista"] = artista
            ficha["de_fuera"] = True
            ficha["origen_bs"] = "fuera"
            ficha["de_anio"] = True
            salida.append(ficha)
    return salida


def _mb_parece_original(ficha):
    """¿Es la canción de verdad y no un remix, un instrumental o un directo?

    MusicBrainz guarda TODAS las versiones: la misma canción sale como
    «Paradise», «Paradise (instrumental)» y «Paradise (Fedde le Grand
    remix)». Para una lista para escuchar, la que se quiere es la primera
    (Albert, 09/12/2026: salían remixes e instrumentales).

    Las marcas se buscan como PALABRAS ENTERAS: si no, «Remixed» (que es un
    título legítimo) se quedaría fuera por llevar «remix» dentro."""
    titulo = str(ficha.get("titulo") or "").lower()
    if not titulo:
        return False
    marcas = (
        "remix",
        "remixes",
        "instrumental",
        "karaoke",
        "acoustic",
        "cover",
        "version",
        "versions",
        "edit",
        "extended",
        "nightcore",
        "demo",
        "snippet",
        "preview",
        "rehearsal",
        "live",
        "directo",
        "vivo",
        "ao",
        "sped",
        "slowed",
        "8d",
        "tour edition",
        "deluxe edition",
        "anniversary edition",
        "live at",
        "live from",
        "live in",
        "en directo",
        "en vivo",
    )
    for marca in marcas:
        if re.search(r"(?<!\w)" + re.escape(marca) + r"(?!\w)", titulo):
            return False
    return True


def _mb_canciones_de_rango(artista, desde, hasta, limite=4):
    """Canciones de un artista PUBLICADAS entre dos fechas.

    Es la misma idea que `_mb_canciones_de_anio`, pero con un rango: así
    sirve para «salto de década» (los 80 enteros) además de para un año.
    MusicBrainz es la única fuente abierta que deja filtrar por fecha, y sin
    ese filtro salen canciones de cualquier época."""
    if not artista or not str(desde).isdigit() or not str(hasta).isdigit():
        return []
    consulta = 'artist:"%s" AND date:[%s-01-01 TO %s-12-31]' % (
        artista.replace('"', ""),
        desde,
        hasta,
    )
    q = urllib.parse.urlencode(
        {"query": consulta, "fmt": "json", "limit": max(5, min(limite, 15))}
    )
    url = "https://musicbrainz.org/ws/2/recording?" + q
    pet = urllib.request.Request(
        url, headers={"User-Agent": "SoundDS/2.2 (radio familiar privada)"}
    )
    d = None
    # MusicBrainz es gratis pero estricto: una petición por segundo. Si en un
    # momento de mucho uso devuelve 503, se espera y se reintenta UNA vez: si
    # no, la banda sonora o el salto de década se quedaban vacíos sin haber
    # nada vacío (09/12/2026, incidencia 49). Un vacío DE VERDAD no se
    # reintenta: no cuesta una petición más.
    for intento in range(2):
        try:
            with urllib.request.urlopen(pet, timeout=15) as f:
                d = json.loads(f.read().decode("utf-8", "replace"))
            break
        except Exception:
            if intento == 0:
                time.sleep(3.0)
                continue
            return []
    if not isinstance(d, dict):
        return []
    salida = []
    for rec in d.get("recordings") or []:
        titulo = (rec.get("title") or "").strip()
        if not titulo:
            continue
        salida.append(
            {
                "titulo": titulo,
                "artista": (rec.get("artist-credit-phrase") or artista).strip(),
                "album": (
                    (rec.get("releases") or [{}])[0].get("title")
                    if rec.get("releases")
                    else ""
                ),
                "duracion": (rec.get("length") or 0) / 1000.0,
                "anio": (rec.get("first-release-date") or str(desde))[:4],
            }
        )
    return salida


def _mb_canciones_de_anio(artista, anio, limite=4):
    """Canciones de un artista PUBLICADAS en un año, según MusicBrainz.

    MusicBrainz es la única fuente abierta que deja filtrar por fecha, así que
    es la única manera de responder «canciones de 1967» sin inventárselas.
    Devuelve fichas {titulo, artista, duracion, anio}; si no hay, devuelve []
    y ya está: mejor nada que canciones de otro año (Albert, 09/12/2026: «las
    primeras, nada que ver con el año, no habían ni nacido los artistas»)."""
    if not artista or not str(anio).isdigit():
        return []
    return _mb_canciones_de_rango(artista, anio, anio, limite)


def _permiso_lista(u, lid):
    """¿Qué puede hacer este usuario con esta lista? Devuelve (ve, edita).

    El dueño ve y edita siempre. Los demás, si están en la tabla de
    compartidas: ven siempre y editan solo quien tenga pueda_editar. Las
    listas antiguas marcadas «familiares» (compartida=1, antes de existir la
    tabla de compartidas) las ve todo el mundo pero no las edita."""
    filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
    if not filas:
        return False, False
    l = filas[0]
    if l["usuario_id"] == u["id"]:
        return True, True
    filas = _db(
        "SELECT puede_editar FROM lista_compartida WHERE lista_id=? AND usuario_id=?",
        (lid, u["id"]),
    )
    if filas:
        return True, bool(filas[0]["puede_editar"])
    # Lista PÚBLICA: la ve cualquiera, pero no la edita (ni cambia su orden).
    if l["publica"] if "publica" in l.keys() else 0:
        return True, False
    return False, False


# Cuántos resultados se devuelven como máximo en una búsqueda. El frontal
# pagina de 20 en 20 con «Ver más», así que este número decide cuántas páginas
# se pueden hojear. Antes era 40 y los demás se perdían.
MAX_BUSQUEDA = 60

# Las dudas de una importación en curso, por lista. La tanda con una duda ya
# NO se para: se sigue adelante con las que están claras y la duda se guarda
# aquí, para devolverlas todas juntas al final (ruta
# /api/importar-lista-dudosas). Antes, una sola duda dejaba la tanda entera
# sin guardar y el resto de la lista se perdía sin más.
_importar_pendiente = {}


def _normalizar(texto):
    """Minúsculas y sin signos, para comparar sin que «S'ACABI» y «s'acabi»
    parezcan cosas distintas. Vive aquí (no en el motor) porque comparar es
    cosa del servidor: el motor ni sabe ni tiene por qué saberlo."""
    import re as _re
    import unicodedata as _ud

    t = _ud.normalize("NFD", texto or "")
    t = "".join(c for c in t if _ud.category(c) != "Mn")
    return _re.sub(r"[^a-z0-9 ]+", " ", t.lower()).strip()


def _relevancia(c, palabras, frase):
    """Puntuación de un resultado para ordenar la búsqueda.

    Lo que importa es cuánto de lo que se ha pedido aparece de verdad y
    DÓNDE: una canción que se llama como la frase entera va por delante de
    otra que solo comparte alguna palabra suelta.

    Antes las canciones de casa se colocaban SIEMPRE las primeras y se
    ordenaban por número de palabras coincidentes, así que cualquier canción
    ya guardada que compartiera una palabra («la», «vida», «es»…) salía antes
    que el acierto bueno de internet. Ahora todo se ordena junto por lo bien
    que encaja, y «lo de casa» solo sirve para desempatar."""
    if not palabras:
        return 0.0
    titulo = _normalizar(c.get("titulo") or "")
    artista = _normalizar(c.get("artista") or "")
    album = _normalizar(c.get("album") or "")
    if not (titulo or artista or album):
        return 0.0
    todo = "%s %s %s" % (titulo, artista, album)
    aciertos = 0
    for p in palabras:
        if p and p in todo:
            aciertos += 1
    if not aciertos:
        return 0.0
    cobertura = aciertos / len(palabras)
    puntos = cobertura * 10.0
    if frase:
        if frase in titulo:
            puntos += 6.0  # la frase tal cual está en el título
        elif frase in todo:
            puntos += 3.0  # o en el artista o el álbum
    if cobertura == 1.0:
        puntos += 2.0  # están todas las palabras
    if c.get("fuente") == "local":
        puntos += 0.4  # empate: gana lo de casa, pero por poco
    if c.get("completa"):
        puntos += 1.0  # suena entera, no un fragmento de 30 s
    if c.get("version_album"):
        puntos += 0.6  # la grabación del álbum, sin escena de vídeo
    return puntos


def _sustituir_plantilla(texto, nombre):
    """Pone el nombre real de la persona en los huecos de la plantilla.

    Los huecos que rellena el administrador a mano (función nueva, horario del
    reinicio…) se quedan como están: para eso se editan antes de enviar. Estos
    dos se rellenan solos porque el servidor sí los sabe."""
    if not texto:
        return texto
    return (
        texto.replace("[Nombre del usuario]", nombre or "")
        .replace("[Nombre del usuario/a]", nombre or "")
        .replace("[Nombre del usuario/a de SoundDS]", nombre or "")
        .replace("[Nombre de la App]", "SoundDS")
    )


def _lista_de(u, lid):
    """La fila de la lista si el usuario puede verla; si no, None."""
    ve, _ = _permiso_lista(u, lid)
    if not ve:
        return None
    filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
    return filas[0] if filas else None
    n = (nombre or "").strip().lower()
    for u in usuarios()["usuarios"]:
        if u["usuario"].lower() == n:
            return u
    return None


def usuario_por_nombre(nombre):
    # El teclat de la tele posa majúscules/espais: l'usuari no distingeix.
    buscado = str(nombre or "").strip().lower()
    for u in usuarios()["usuarios"]:
        if str(u["usuario"]).strip().lower() == buscado:
            return u
    return None


def usuario_por_email(email):
    e = (email or "").strip().lower()
    for u in usuarios()["usuarios"]:
        if (u.get("email") or "").lower() == e:
            return u
    return None


def _invitacion_crear(lid, de_id, destino_id):
    """Crea (o reutiliza) una invitación interna para una lista concreta.

    La invitación es personal. La autorización NO se decide por el token sino
    por el usuario de la sesión que responde: nadie abre la invitación de
    otra persona."""
    filas = _db(
        "SELECT id FROM lista_invitaciones WHERE lista_id=? AND destino_id=?",
        (lid, destino_id),
    )
    if filas and filas[0]["id"]:
        _db(
            "UPDATE lista_invitaciones SET estado='pendiente', de_id=?, cuando=? "
            "WHERE id=?",
            (de_id, time.strftime("%Y-%m-%d %H:%M:%S"), filas[0]["id"]),
        )
        return filas[0]["id"]
    iid = "i_" + secrets.token_hex(6)
    _db(
        "INSERT INTO lista_invitaciones VALUES (?,?,?,?,?,?,?)",
        (
            iid,
            lid,
            destino_id,
            de_id,
            "pendiente",
            time.strftime("%Y-%m-%d %H:%M:%S"),
            secrets.token_urlsafe(16),
        ),
    )
    return iid


def usuario_por_id(uid):
    for u in usuarios()["usuarios"]:
        if u["id"] == uid:
            return u
    return None


# Prueba gratuita de las cuentas Free: 30 dias desde el alta. Ampliable por
# el administrador (queda registrado quién y cuánto). Al vencer se BLOQUEA el
# acceso, pero no se borra nada: la cuenta, sus listas y su música siguen.
# Auditoría de administración: quién hizo qué y cuándo. Se guarda en un
# fichero de una línea por suceso (append), así no se puede reescribir la
# historia entera por accidente. Nunca guarda claves ni tokens.
_LOCK_AUDIT = threading.Lock()


def _auditar(usuario_id, accion, detalle=""):
    try:
        with _LOCK_AUDIT:
            with open(os.path.join(DATOS, "auditoria.log"), "a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "usuario": usuario_id,
                            "accion": accion,
                            "detalle": (detalle or "")[:200],
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
    except Exception:
        pass  # auditar nunca rompe la acción


def _auditar_admin(accion, usuario_objetivo, admin="", detalle=""):
    """Deja constancia de una acción de administración sobre una cuenta.

    Escribe UNA línea JSON en `datos/auditoria.log` con el administrador, la
    cuenta consultada o modificada, la acción, el detalle y la fecha. Es lo
    que se ve en «Proves i auditoria». Si el fichero falla, la acción no se
    interrumpe: auditar nunca debe tumbar una gestión."""
    try:
        ruta = os.path.join(DATOS, "auditoria.log")
        linea = json.dumps(
            {
                "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
                "admin": admin or "",
                "usuario": usuario_objetivo or "",
                "objetivo": usuario_objetivo or "",
                "accion": str(accion)[:40],
                "detalle": str(detalle or "")[:200],
            },
            ensure_ascii=False,
        )
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
        # El registro no crece sin fin: se quedan las últimas 500 líneas.
        try:
            with open(ruta, encoding="utf-8") as f:
                lineas = f.read().splitlines()[-1000:]
            if len(lineas) > 500:
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write("\n".join(lineas[-500:]) + "\n")
        except Exception:
            pass
    except Exception:
        pass


def _auditoria_leer(limite=100):
    ruta = os.path.join(DATOS, "auditoria.log")
    try:
        with io_open_auditoria(ruta) as f:
            lineas = f.read().splitlines()[-limite:]
    except Exception:
        return []
    salida = []
    for l in reversed(lineas):
        try:
            salida.append(json.loads(l))
        except Exception:
            continue
    return salida


def io_open_auditoria(ruta):
    return open(ruta, encoding="utf-8")


# Prueba de las cuentas nuevas: 7 DÍAS, igual que LibraryDS (Albert,
# 02/12/2026: «la cuenta que se crea, por defecto debe ser de prueba,
# de 7 días, como tenemos en libraryds»). Las cuentas Pro internas
# siguen con su propia prueba de 30 días.
PRUEBA_FREE_DIAS = 30
PRUEBA_NUEVAS_DIAS = 7
# Cuenta Pro: se paga y la aprueba un administrador (patrón LibraryDS).
PRO_PRECIO_EUROS = 15
PRO_DIAS = 365
# PAYMENT_LINK pendent d'omplir pel coordinador (27/12/2026): Payment Link
# del compte DETECTSTUDIO per al producte «SoundDS Pro» (15 €/any). Mentre
# sigui buit, el botó «Pagar» NO es mostra i queda el flux de sol·licitud
# amb aprovació manual de sempre. A l'app només diu «Pagar»: la tria
# targeta/PayPal es fa a la pàgina de pagament, mai a l'app.
PAYMENT_LINK_PRO = "https://buy.stripe.com/dRm00ka8W5s8eqN3hda3u0a"
_ROLES_VALIDOS = ("admin", "pro")
_LOCK_USUARIOS = threading.Lock()
_LOCK_PROPS = threading.Lock()  # numeración correlativa de propuestas


# ------------------------------------------------------- roles y modalidad
# Modelo definitivo (acordado el 26/11/2026):
#   * ROL:            admin | pro          (solo estos dos)
#   * MODALIDAD:      pro (prestaciones completas) | free (límites propios)
#   * PRUEBA:         estado temporal con fechas de inicio y vencimiento
#                     («Pro en prueba»: disfruta de lo Pro durante 30 días)
#   * ESTADO/ACCESO:  activo | vencido | bloqueado (bloquear no borra nada)
# Las cuentas antiguas con rol «familiar» pasan a «pro» manteniendo todo.
# Las antiguas «free» pasan a rol «pro» con MODALIDAD free (nunca al revés:
# Free no se convierte en Pro).
MODALIDADES_VALIDAS = ("pro", "free")


def _panel_familiar_visible(u):
    """¿Esta cuenta puede ver el panel familiar? Por omisión SÍ.

    Lo decide quien administra, cuenta por cuenta (Albert, 02/12/2026: «un
    check de activado o no activado para que sea visible por el usuario o
    no»). Si no está puesto, se ve: como era hasta ahora."""
    if not u:
        return False
    return bool((u.get("pref") or {}).get("panel_familiar", True))


def _modalidad(u):
    """Modalidad de la cuenta: pro o free. Se mira el campo «modalidad»; si
    todavía no existe (cuentas antiguas), se deduce: free solo si la cuenta
    era free o sigue teniendo el campo pro=false."""
    m = str((u or {}).get("modalidad") or "").strip().lower()
    if m in MODALIDADES_VALIDAS:
        return m
    if (u or {}).get("rol") == "free":
        return "free"
    return "free" if (u or {}).get("pro") is False else "pro"


def _tiene_pro(u):
    """¿Disfruta AHORA de las prestaciones Pro? El administrador siempre.
    Una cuenta Pro disfruta de lo Pro salvo que su prueba haya vencido
    (entonces se comporta como Free, pero sin perder nada)."""
    if (u or {}).get("rol") == "admin":
        return True
    if _modalidad(u) == "free":
        return False
    est = _prueba_estado(u)
    if est and est.get("vencida"):
        return False
    return True


def _migrar_roles(datos):
    """Pasa «familiar» a «pro» y «free» a modalidad free. Devuelve True si
    cambió algo (para reescribir el fichero solo cuando hace falta). Nunca
    toca contraseñas, sales, listas ni preferencias: solo el rol/modalidad."""
    cambio = False
    for x in (datos or {}).get("usuarios", []):
        rol = str(x.get("rol") or "")
        if rol == "familiar":
            x["rol"] = "pro"
            x.setdefault("modalidad", "pro")
            x["pro"] = True
            cambio = True
        elif rol == "free":
            # free deja de ser rol: la cuenta es Pro (rol) en modalidad free
            x["rol"] = "pro"
            if not str(x.get("modalidad") or ""):
                x["modalidad"] = "free"
            cambio = True
        elif rol == "pro" and not str(x.get("modalidad") or ""):
            x["modalidad"] = "free" if x.get("pro") is False else "pro"
            cambio = True
        elif rol not in _ROLES_VALIDOS:
            x["rol"] = "pro"
            if not str(x.get("modalidad") or ""):
                x["modalidad"] = "pro"
            cambio = True
    return cambio


def _prueba_estado(u):
    """Estado de la prueba de la cuenta (None si no tiene prueba).

    La prueba es un ESTADO con fechas, no un rol: puede tenerla una cuenta
    Pro («Pro en prueba») o una cuenta Free (su acceso temporal). Cuando
    vence, una cuenta Free se bloquea sin perder nada; una cuenta Pro deja
    de disfrutar de las prestaciones Pro pero sigue entrando."""
    if not (u or {}).get("prueba_vence"):
        return None
    vence = (u.get("prueba_vence") or "").strip()
    if not vence:
        return {
            "activa": False,
            "vencida": True,
            "dias": 0,
            "vence": "",
            "inicio": u.get("prueba_inicio") or "",
            "ampliaciones": u.get("prueba_ampliaciones") or [],
        }
    try:
        fvence = time.mktime(time.strptime(vence, "%Y-%m-%d %H:%M:%S"))
    except ValueError:
        return {
            "activa": False,
            "vencida": True,
            "dias": 0,
            "vence": vence,
            "inicio": u.get("prueba_inicio") or "",
            "ampliaciones": u.get("prueba_ampliaciones") or [],
        }
    quedan = int((fvence - time.time()) // 86400) + 1
    return {
        "activa": quedan > 0,
        "vencida": quedan <= 0,
        "dias": max(0, quedan),
        "vence": vence,
        "inicio": u.get("prueba_inicio") or "",
        "ampliaciones": u.get("prueba_ampliaciones") or [],
    }


def _prueba_vencida(u):
    """Free con la prueba vencida = no entra (pero no se borra nada). Una
    cuenta Pro con la prueba vencida SIGUE entrando: solo pierde lo Pro."""
    est = _prueba_estado(u)
    if not est or not est["vencida"]:
        return False
    return _modalidad(u) == "free"


def _id_usuario_unico():
    """Un id de cuenta que NO existe todavía.

    `token_hex(6)` ya es imposible de repetir, pero si el fichero de usuarios
    se restaurase de una copia vieja (o se escribiera desde dos procesos) dos
    cuentas podrían quedarse con el MISMO id: entonces la memoria musical, las
    listas y las sesiones de una se verían desde la otra, que es justo el
    fallo que vio Albert el 02/12/2026 («usuario nuevo y le sale mi memoria
    musical»). Aquí no se sale hasta que el id esté libre."""
    existentes = {u.get("id") for u in usuarios().get("usuarios", [])}
    while True:
        iid = "u_" + secrets.token_hex(6)
        if iid not in existentes:
            return iid


def crear_usuario(nombre, clave, email, rol="pro", modalidad="pro", prueba_dias=None):
    """Crea una cuenta. `prueba_dias` = días de prueba (None: los de la
    modalidad). Las cuentas que nacen de una SOLICITUD aceptada llevan 7
    días, como LibraryDS."""
    if usuario_por_nombre(nombre):
        return None, "ese usuario ya existe"
    if rol not in _ROLES_VALIDOS or modalidad not in MODALIDADES_VALIDAS:
        return None, "rol desconocido"
    if not re.fullmatch(r"[a-zA-Z0-9._-]{3,24}", nombre or ""):
        return None, "el usuario debe tener 3-24 caracteres (letras, números, . _ -)"
    # Clave vacía = usuario solo para autenticación externa (Google/Microsoft).
    # No puede entrar por el formulario tradicional de usuario/contraseña.
    # Por eso NO se le calcula hash: si se calculara el de la cadena vacía,
    # `verificar_clave("", ...)` daría igual y esa cuenta se podría abrir sin
    # contraseña. Un hash vacío no coincide con nada.
    if clave and len(clave) < MIN_CLAVE:
        return None, "la clave necesita %d caracteres o más" % MIN_CLAVE
    sal = _salt()
    u = {
        "id": _id_usuario_unico(),
        "usuario": nombre,
        "email": (email or "").strip().lower(),
        "sal": sal,
        "hash": hash_clave(clave, sal) if clave else "",
        "rol": rol,
        "modalidad": modalidad,
        "estado": "activo",
        "creado": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pro": rol == "admin" or modalidad == "pro",
        "pref": {"idioma": "es", "vista": "iconos", "tema": "oscuro"},
    }
    if modalidad == "free":
        # Modalidad Free: acceso temporal de prueba. Los días los dice quien
        # crea la cuenta: 7 para las que vienen de una solicitud de ingreso
        # (como LibraryDS), PRUEBA_FREE_DIAS para el resto.
        dias = prueba_dias if prueba_dias is not None else PRUEBA_FREE_DIAS
        u["prueba_inicio"] = time.strftime("%Y-%m-%d %H:%M:%S")
        u["prueba_vence"] = time.strftime(
            "%Y-%m-%d %H:%M:%S", time.localtime(time.time() + dias * 86400)
        )
        u["prueba_ampliaciones"] = []
    d = usuarios()
    d["usuarios"].append(u)
    _escribir_json(RUTA_USUARIOS, d)
    # Consentimiento: una cuenta nueva nace con todo aceptado (decisión del
    # propietario, 24/11/2026: "por defecto en privacidad y mis datos esté
    # todo activado; que sea el usuario que si no quiere que se recogan datos
    # lo tenga que desactivar"). Se deja registro con fecha y versión de los
    # textos, que es lo que hace revisable qué se aceptó y cuándo. Lo opcional
    # se puede quitar en «Privacidad y mis datos» cuando quiera.
    for fin in FINALIDADES:
        if fin != "servicio":
            consent_actualizar(u["id"], fin, "aceptar")
    return u, None


# ------------------------------------------------------------- base de datos
_conn = threading.local()


def _ids_salto(valores):
    """La lista de «estos ya están en la cola, no los repitas» que manda la
    app, convertida a un conjunto. Se guardan como TEXTO y como número: los
    identificadores de la base son texto, pero las pruebas (y los datos
    sembrados) los usan como número. Comparando las dos formas no se escapa
    ninguna."""
    salvo = set()
    if isinstance(valores, str):
        valores = [valores]
    for trozo in valores:
        for t in str(trozo or "").split(","):
            t = t.strip()
            if not t:
                continue
            salvo.add(t)
            try:
                salvo.add(int(t))
            except ValueError:
                pass
    return salvo


def _conexion():
    """La conexión propia de SoundDS, abierta si hacía falta.

    Existe para poder PASARLA a un módulo que necesite guardar en la base de
    datos (las fotos de artista, por ejemplo): `_db()` siempre ejecuta una
    sentencia, así que no servía para eso."""
    if not hasattr(_conn, "c"):
        _db("SELECT 1")
    return _conn.c


def _db(sql, params=()):
    """Base SQLite propia de SoundDS. Nada que ver con la de SkateDS."""
    if not hasattr(_conn, "c"):
        _conn.c = sqlite3.connect(os.path.join(DATOS, "soundds.db"))
        _conn.c.row_factory = sqlite3.Row
        _conn.c.execute("PRAGMA journal_mode=WAL")
        _db_init()
    cur = _conn.c.execute(sql, params)
    _conn.c.commit()
    try:
        return [dict(r) for r in cur.fetchall()]
    except Exception:
        return []


def _uno(sql, params=(), defecto=0):
    """Devuelve el primer valor de la primera fila (útil para COUNT/SUM)."""
    filas = _db(sql, params)
    if not filas:
        return defecto
    return list(filas[0].values())[0]


def _hace_dias(dias):
    """La fecha de hace N días, en el mismo formato que se guarda."""
    return time.strftime(
        "%Y-%m-%d %H:%M:%S", time.localtime(time.time() - dias * 86400)
    )


# Criterios de lista inteligente. Se calculan con datos REALES de la cuenta:
# nada de adivinar ni de pedir nada a ningún servicio de fuera.
CRITERIOS_INTELIGENTES = (
    "mas_escuchadas",
    "descubiertas",
    "favoritas",
    "sin_escuchar",
    "artista_top",
)



def _reglas_inteligentes(uid, reglas, limite=50):
    reglas = reglas if isinstance(reglas, dict) else {}
    limite = max(1, min(int(limite or 50), 100))
    texto = lambda k: str(reglas.get(k) or "").strip().lower()[:80]
    genero, artista = texto("genero"), texto("artista")
    desde = int(reglas.get("anio_desde") or 0)
    hasta = int(reglas.get("anio_hasta") or 0)
    min_veces = max(0, min(int(reglas.get("min_veces") or 0), 999))
    sin_dias = max(0, min(int(reglas.get("sin_escuchar_dias") or 0), 3650))
    solo_fav = bool(reglas.get("solo_favoritas"))
    orden = reglas.get("orden") if reglas.get("orden") in (
        "mas_escuchadas", "recientes", "titulo") else "mas_escuchadas"
    filas = _db(
        "SELECT c.*, COUNT(e.id) AS veces, MAX(e.cuando) AS ultima, "
        "EXISTS(SELECT 1 FROM favoritos f WHERE f.usuario_id=? "
        "AND f.cancion_id=c.id) AS favorita "
        "FROM canciones c LEFT JOIN escucha_detalle e "
        "ON e.cancion_id=c.id AND e.usuario_id=? GROUP BY c.id",
        (uid, uid))
    limite_fecha = _hace_dias(sin_dias) if sin_dias else ""
    salida = []
    for c in filas:
        if genero and genero not in str(c.get("genero") or "").lower():
            continue
        if artista and artista not in str(c.get("artista") or "").lower():
            continue
        anio = int(str(c.get("anio") or "0")[:4] or 0)
        if desde and (not anio or anio < desde):
            continue
        if hasta and (not anio or anio > hasta):
            continue
        if int(c.get("veces") or 0) < min_veces:
            continue
        if solo_fav and not c.get("favorita"):
            continue
        if sin_dias and c.get("ultima") and c["ultima"] >= limite_fecha:
            continue
        salida.append(c)
    if orden == "titulo":
        salida.sort(key=lambda c: str(c.get("titulo") or "").lower())
    elif orden == "recientes":
        salida.sort(key=lambda c: str(c.get("anadido") or ""), reverse=True)
    else:
        salida.sort(key=lambda c: (int(c.get("veces") or 0),
                                   str(c.get("ultima") or "")), reverse=True)
    return [c["id"] for c in salida[:limite]]


def _ids_regla_inteligente(uid, regla, limite=50):
    if str(regla or "").startswith("reglas:"):
        try:
            return _reglas_inteligentes(uid, json.loads(regla[7:]), limite)
        except Exception:
            return []
    return _canciones_inteligentes(uid, regla, limite)

def _canciones_inteligentes(uid, criterio, limite=50):
    """Devuelve las fichas de biblioteca que cumplen un criterio.

    Solo canciones que EXISTEN en la biblioteca (si una lista antigua apunta a
    una ficha borrada, no se cuela). Sin repetidos y como mucho `limite`.
    Lanza ValueError si el criterio no es de la lista blanca.
    """
    if criterio not in CRITERIOS_INTELIGENTES:
        raise ValueError("criterio desconocido")
    limite = max(1, min(int(limite or 50), 100))
    ids = []
    if criterio == "favoritas":
        filas = _db(
            "SELECT f.cancion_id AS id FROM favoritos f "
            "JOIN canciones c ON c.id = f.cancion_id "
            "WHERE f.usuario_id=? ORDER BY f.cuando DESC LIMIT ?",
            (uid, limite),
        )
        ids = [f["id"] for f in filas]
    elif criterio == "mas_escuchadas":
        filas = _db(
            "SELECT e.cancion_id AS id, COUNT(*) AS veces, "
            "MAX(e.cuando) AS ultima FROM escucha_detalle e "
            "JOIN canciones c ON c.id = e.cancion_id "
            "WHERE e.usuario_id=? AND e.cancion_id<>'' "
            "GROUP BY e.cancion_id ORDER BY veces DESC, ultima DESC "
            "LIMIT ?",
            (uid, limite),
        )
        ids = [f["id"] for f in filas]
    elif criterio == "descubiertas":
        # La PRIMERA vez que se escuchó cada canción cae en los últimos 30
        # días: son las que aún no estaban en la memoria de hace un mes.
        filas = _db(
            "SELECT e.cancion_id AS id, MIN(e.cuando) AS primera "
            "FROM escucha_detalle e JOIN canciones c ON c.id = e.cancion_id "
            "WHERE e.usuario_id=? AND e.cancion_id<>'' "
            "GROUP BY e.cancion_id HAVING primera >= ? "
            "ORDER BY primera DESC LIMIT ?",
            (uid, _hace_dias(30), limite),
        )
        ids = [f["id"] for f in filas]
    elif criterio == "sin_escuchar":
        # De la biblioteca, las que esta cuenta no ha escuchado nunca.
        filas = _db(
            "SELECT c.id AS id FROM canciones c WHERE c.id NOT IN "
            "(SELECT cancion_id FROM escucha_detalle WHERE usuario_id=? "
            " AND cancion_id IS NOT NULL AND cancion_id<>'') "
            "ORDER BY c.anadido DESC, c.rowid DESC LIMIT ?",
            (uid, limite),
        )
        ids = [f["id"] for f in filas]
    elif criterio == "artista_top":
        # Las canciones del artista que más ha escuchado esa cuenta.
        fila = _db(
            "SELECT c.artista AS artista, COUNT(*) AS veces "
            "FROM escucha_detalle e JOIN canciones c ON c.id = e.cancion_id "
            "WHERE e.usuario_id=? AND c.artista IS NOT NULL "
            "AND c.artista<>'' GROUP BY c.artista "
            "ORDER BY veces DESC LIMIT 1",
            (uid,),
        )
        if fila:
            filas = _db(
                "SELECT c.id AS id FROM canciones c WHERE c.artista=? "
                "ORDER BY c.album, c.titulo LIMIT ?",
                (fila[0]["artista"], limite),
            )
            ids = [f["id"] for f in filas]
    vistos = set()
    limpios = []
    for i in ids:
        if i and i not in vistos:
            vistos.add(i)
            limpios.append(i)
    return limpios


# ------------------------------------------------- listas que se refrescan solas
# Cuánto tiempo tiene que pasar para que una lista inteligente se recalcule
# sola al abrirla. No se refresca en cada apertura: si alguien la está
# escuchando, la lista NO debe cambiarle debajo (Albert, 04/12/2026).
HORAS_REFRESCO_INTELIGENTE = 6


def _lista_inteligente_refrescar(lid, forzar=False):
    """Recalcula una lista inteligente y devuelve cuántas canciones tiene.

    Lalista se llena con lo que cumple su criterio AHORA. Si el criterio ya no
    devuelve nada (se han borrado las canciones, p. ej.), la lista se queda
    como estaba: mejor una lista quieta que una vacía de golpe.
    """
    filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
    if not filas or not filas[0].get("regla"):
        return None
    regla = filas[0]["regla"]
    if regla not in CRITERIOS_INTELIGENTES and not str(regla).startswith("reglas:"):
        return None
    limite = filas[0].get("regla_limite") or 50
    ids = _ids_regla_inteligente(filas[0]["usuario_id"], regla, limite)
    if not ids:
        return None
    _db("DELETE FROM lista_canciones WHERE lista_id=?", (lid,))
    for orden, cid in enumerate(ids):
        _db("INSERT INTO lista_canciones VALUES (?,?,?)", (lid, cid, orden))
    _db(
        "UPDATE listas SET refrescada=? WHERE id=?",
        (time.strftime("%Y-%m-%d %H:%M:%S"), lid),
    )
    return len(ids)


def _lista_inteligente_toca(lid):
    """¿Ha pasado el tiempo suficiente para refrescar esta lista?"""
    filas = _db("SELECT regla, refrescada FROM listas WHERE id=?", (lid,))
    if not filas or not filas[0]["regla"]:
        return False  # no es inteligente: no se refresca
    cuando = filas[0]["refrescada"] or ""
    if not cuando:
        return True  # nunca se ha refrescado: toca
    try:
        antes = time.mktime(time.strptime(cuando, "%Y-%m-%d %H:%M:%S"))
    except Exception:
        return True
    return (time.time() - antes) >= HORAS_REFRESCO_INTELIGENTE * 3600


# ---------------------------------------------------------------- MusicBrainz
# Base de metadatos abierta, sin cuenta y sin clave. Pide dos cosas: una
# consulta por segundo como máximo (si te pasas, deja de contestar un rato) y
# un User-Agent que diga quién eres. Con eso es suficiente.
MB_UA = "SoundDS/0.25 (https://soundds.duckdns.org; uso familiar privado)"
MB_CADA = 1.3  # segundos entre consultas (margen de seguridad)
_mb_estado = {"ultima": 0.0, "cerrojo": threading.Lock()}


def _mb_apagado():
    """Interruptor para dejar MusicBrainz quieto (pruebas, o si un día da
    problemas). Con él puesto, SoundDS funciona igual con lo de casa."""
    return bool(os.environ.get("SOUNDDS_MB_APAGADO"))


def _json_fuera(url, tiempo=12):
    """Un GET de JSON a un servicio de fuera. None si no se puede.

    Sin red o con el servicio caído: nunca una excepción que rompa la página
    que se estaba enseñando."""
    try:
        import urllib.request

        pet = urllib.request.Request(
            url, headers={"User-Agent": MB_UA, "Accept": "application/json"}
        )
        with urllib.request.urlopen(pet, timeout=tiempo) as f:
            return json.loads(f.read().decode("utf-8"))
    except Exception:
        return None


def _mb_json(ruta):
    """Una consulta a MusicBrainz. Devuelve None si no se puede.

    Sin red, con el interruptor puesto o con la base ocupada: en todos esos
    casos la respuesta es «no hay datos de fuera», nunca un error que rompa
    la página que se estaba enseñando."""
    if _mb_apagado():
        return None
    with _mb_estado["cerrojo"]:
        espera = MB_CADA - (time.time() - _mb_estado["ultima"])
        if espera > 0:
            time.sleep(espera)
        _mb_estado["ultima"] = time.time()
    try:
        import urllib.request

        pet = urllib.request.Request(
            "https://musicbrainz.org/ws/2/" + ruta,
            headers={"User-Agent": MB_UA, "Accept": "application/json"},
        )
        with urllib.request.urlopen(pet, timeout=10) as f:
            return json.loads(f.read().decode("utf-8"))
    except Exception:
        # MusicBrainz pide una consulta por segundo: si se pasa de listo
        # contesta 503 y se queda sin datos. Se reintenta DOS veces, cada vez
        # con más margen, antes de rendirse.
        pass
    for espera in (2.5, 5.0):
        try:
            time.sleep(espera)
            with urllib.request.urlopen(pet, timeout=20) as f:
                return json.loads(f.read().decode("utf-8"))
        except Exception:
            continue
    return None


def _parecido(a, b):
    """De 0 a 1: cuánto se parecen dos textos sin que los signos ni las
    mayúsculas cambien el resultado."""
    ta = set(_fuentes_tokens(a))
    tb = set(_fuentes_tokens(b))
    if not ta or not tb:
        return 0.0
    base = len(ta & tb) / max(len(ta), len(tb))
    # Si lo de fuera es «lo de casa + un añadido entre paréntesis o tras un
    # guión» —subtítulo, versión, «Cap.1: Augurio»—, es la misma cosa.
    # MusicBrainz titula así muchas canciones y sin esto «Malamente» se quedaba
    # en 0,33 frente a «MALAMENTE (Cap.1: Augurio)» y se descartaba.
    # OJO: dos palabras sueltas distintas NO cuentan; «Alfa» y «Alfa Beta» no
    # son la misma canción.
    if ta.issubset(tb):
        sin_parentesis = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", b or "")
        sin_parentesis = re.split(r"\s+[-–—]\s+", sin_parentesis)[0]
        if set(_fuentes_tokens(sin_parentesis)) == ta:
            return max(base, 0.85)
    return base


def _fuentes_tokens(texto):
    try:
        from motor.fuentes import _tokens as _tk

        return _tk(texto or "")
    except Exception:
        return [p for p in (texto or "").lower().split() if len(p) > 1]


def _coincidencia_artista(nombre_local, artista_mb):
    """¿Es el artista que estamos buscando? Se pide bastante: solo vale si se
    parecen de verdad (>= 0.9), porque un artista que no es el suyo llena la
    ficha de datos que no son de nadie conocido."""
    if not nombre_local or not artista_mb:
        return 0.0
    if _fuentes_norm(nombre_local) == _fuentes_norm(artista_mb):
        return 1.0
    return _parecido(nombre_local, artista_mb)


def _fuentes_norm(texto):
    try:
        from motor.fuentes import _normalizar

        return _normalizar(texto or "")
    except Exception:
        return (texto or "").strip().lower()


def _mb_artista(nombre):
    """El artista de MusicBrainz que mejor encaja, o None.

    Devuelve un dict con lo que la base sabe de verdad (identificador, país,
    tipo, años). Si hay varios candidatos parecidos, se queda con el de más
    coincidencia y lo dice en «coincidencia», para que quien mire sepa si es
    el artista bueno o uno que se le parece."""
    d = _mb_json(
        "artist/?query=%s&fmt=json&limit=5" % quote('artist:"%s"' % (nombre or ""))
    )
    if not isinstance(d, dict):
        return None
    mejor, mejor_val = None, 0.0
    for a in d.get("artists", []):
        val = _coincidencia_artista(nombre, a.get("name") or "")
        if val > mejor_val:
            mejor, mejor_val = a, val
    if not mejor or mejor_val < 0.9:
        return None
    vida = mejor.get("life-span") or {}
    return {
        "mbid": mejor.get("id"),
        "nombre": mejor.get("name"),
        "pais": mejor.get("country") or "",
        "tipo": mejor.get("type") or "",
        "desde": (vida.get("begin") or "")[:4],
        "hasta": (vida.get("end") or "")[:4],
        "desambiguacion": mejor.get("disambiguation") or "",
        "coincidencia": round(mejor_val, 2),
    }


def _mb_albumes_de(mbid, limite=40):
    """Los álbumes (release-group de tipo «album») de un artista."""
    if not mbid:
        return []
    d = _mb_json(
        "release-group?artist=%s&type=album&limit=%d&fmt=json" % (quote(mbid), limite)
    )
    if not isinstance(d, dict):
        return []
    salida = []
    for g in d.get("release-groups", []):
        salida.append(
            {
                "titulo": g.get("title") or "",
                "mbid": g.get("id"),
                "anio": (g.get("first-release-date") or "")[:4],
                "tipo": g.get("primary-type") or "",
            }
        )
    return salida


def _mb_similares(mbid, limite=15):
    """Los artistas que MusicBrainz relaciona con este: los que han tocado
    con él, su banda, sus colaboraciones. No es un algoritmo mágico: es lo que
    la base tiene apuntado de verdad."""
    if not mbid:
        return []
    d = _mb_json("artist/%s?inc=artist-rels&fmt=json" % quote(mbid))
    if not isinstance(d, dict):
        return []
    salida, vistos = [], set()
    for rel in d.get("relations") or []:
        a = rel.get("artist")
        if not isinstance(a, dict):
            continue
        nombre = (a.get("name") or "").strip()
        clave = _fuentes_norm(nombre)
        if not nombre or not clave or clave in vistos:
            continue
        vistos.add(clave)
        salida.append(
            {
                "nombre": nombre,
                "mbid": a.get("id") or "",
                "relacion": rel.get("type") or "",
            }
        )
        if len(salida) >= limite:
            break
    return salida


def _mb_release_de_album(artista, album):
    """La edición (release) que mejor encaja con ese artista y ese álbum.

    Solo se acepta si artista y álbum se parecen de verdad; si no, None: en
    la ficha del álbum se ve lo de casa y nada de fuera."""
    if not artista or not album:
        return None
    d = _mb_json(
        "release/?query=%s&fmt=json&limit=5"
        % quote('release:"%s" AND artist:"%s"' % (album, artista))
    )
    if not isinstance(d, dict):
        return None
    mejor, mejor_val = None, 0.0
    for r in d.get("releases", []):
        cred = r.get("artist-credit-phrase") or ""
        val = min(
            _coincidencia_artista(artista, cred), _parecido(album, r.get("title") or "")
        )
        if val > mejor_val:
            mejor, mejor_val = r, val
    if not mejor or mejor_val < 0.9:
        return None
    return {
        "mbid": mejor.get("id"),
        "titulo": mejor.get("title"),
        "anio": (mejor.get("date") or "")[:4],
        "pistas": mejor.get("track-count") or 0,
        "artista": mejor.get("artist-credit-phrase") or "",
        "coincidencia": round(mejor_val, 2),
    }


def _mb_portada(mbid_release):
    """La portada de una edición, si el archivo de portadas la tiene.

    Cover Art Archive guarda las portadas que los propios usuarios suben, con
    licencia. No se descarga nada: se guarda la dirección, que es lo que ya
    hace SoundDS con las carátulas de las fuentes. Si no hay portada, se
    devuelve None y la canción se queda con la que tenía."""
    if not mbid_release:
        return None
    try:
        import urllib.request

        pet = urllib.request.Request(
            "https://coverartarchive.org/release/%s/front-250" % quote(mbid_release),
            headers={"User-Agent": MB_UA},
            method="HEAD",
        )
        with urllib.request.urlopen(pet, timeout=10) as f:
            if f.status in (200, 302):
                return f.geturl()
    except Exception:
        return None
    return None


def _duraciones_cercanas(a, b, margen=5.0):
    """¿Duran más o menos lo mismo? Se usa para no confundir una canción con
    otra que se llama parecido pero dura distinto."""
    try:
        a, b = float(a or 0), float(b or 0)
    except Exception:
        return False
    if a <= 0 or b <= 0:
        return True  # si no se sabe la duración, no estorba
    return abs(a - b) <= margen


def _genero_vacio(valor):
    """¿Este género NO vale? Ojo: en producción hay 115 canciones con el
    texto «None» guardado como género (12/12/2026) — eso cuenta como vacío,
    si no el rellenador las daba por buenas y nunca se tocaban."""
    return str(valor or "").strip() in ("", "None", "null")


def _genero_canonico(valor):
    """El mismo género con tres nombres según la fuente (Deezer, iTunes,
    MusicBrainz): «Rock y Alternativo», «Alternative» y «Rock» son UNO solo.
    Sin normalizar, el consenso por género nunca coincidía y no se rellenaba
    nada (0 de 100 en producción, 13/12/2026). Devuelve el nombre canónico
    o el texto recortado si no cae en ningún saco conocido."""
    import unicodedata as _ud

    t = str(valor or "").strip()
    if not t or t in ("None", "null"):
        return ""
    limpio = "".join(
        ch for ch in _ud.normalize("NFD", t.lower()) if not _ud.combining(ch)
    )
    if "latin" in limpio:
        return "Pop Latino" if "pop" in limpio else "Latino"
    if "reggaeton" in limpio or "reggaet" in limpio:
        return "Reggaetón"
    if "rock" in limpio or "alternativ" in limpio:
        return "Rock"
    if "indie" in limpio:
        return "Indie"
    if (
        "electr" in limpio
        or "dance" in limpio
        or "house" in limpio
        or "techno" in limpio
    ):
        return "Electrónica"
    if "hip" in limpio or "rap" in limpio:
        return "Hip Hop"
    if "r&b" in limpio or "soul" in limpio or "funk" in limpio:
        return "R&B y Soul"
    if "jazz" in limpio or "blues" in limpio:
        return "Jazz y Blues"
    if "clasic" in limpio or "classical" in limpio or "orquest" in limpio:
        return "Clásica"
    if "flamenco" in limpio:
        return "Flamenco"
    if (
        "regional" in limpio
        or "ranchera" in limpio
        or "corrido" in limpio
        or "nortena" in limpio
    ):
        return "Regional"
    if "metal" in limpio:
        return "Metal"
    if "country" in limpio or "folk" in limpio:
        return "Country y Folk"
    if "reggae" in limpio:
        return "Reggae"
    if "pop" in limpio:
        return "Pop"
    if (
        "salsa" in limpio
        or "bachata" in limpio
        or "merengue" in limpio
        or "cumbia" in limpio
    ):
        return "Latino"
    return t[:60]


def _enriquecer_biblioteca(
    limite=25, seco=True, solo_estas=None, buscador=None, registradora=None
):
    """Rellena SOLO lo que falta en canciones de la biblioteca.

    `buscador` es la función que busca en las fuentes de metadatos (por
    omisión, la del motor). Se puede pasar otra para probarlo sin red, que es
    como se prueba de verdad esta función.

    Para cada canción a la que le falte el álbum, la portada o la duración, se
    pregunta a las fuentes de metadatos (Deezer, iTunes y MusicBrainz, que no
    hacen falta cuentas). Se exige la misma confianza que para reproducir, y
    si las dos duraciones se saben tienen que cuadrar: si no, se da por
    ambigua y NO se toca nada.

    Nunca pisa un campo que ya tiene dato La portada se guarda como dirección
    (igual que las carátulas que ya vienen de las fuentes), no se descarga.

    Devuelve un resumen honesto: cuántas se completaron, cuántas se quedaron
    ambiguas y cuáles no se encontraron."""
    filas = _db("SELECT * FROM canciones ORDER BY anadido DESC")
    if solo_estas:
        filas = [c for c in filas if c["id"] in set(solo_estas)]
    pendientes = [
        c
        for c in filas
        if not (c.get("album") or "").strip()
        or not (c.get("portada") or "").strip()
        or not (c.get("duracion") or 0)
        or _genero_vacio(c.get("genero"))
    ]
    revisadas = completadas = ambiguas = sin_hallar = 0
    cambios = []
    for c in pendientes[: max(1, min(int(limite or 25), 100))]:
        revisadas += 1
        texto = ("%s %s" % (c.get("titulo") or "", c.get("artista") or "")).strip()
        if not texto or len(texto) < 2:
            sin_hallar += 1
            continue
        cands = (buscador or fuentes.buscar)(
            texto,
            limite=8,
            con_genero=True,
            incluir=("deezer", "itunes", "musicbrainz"),
        ) or []
        buenos = [
            x
            for x in cands
            if x.get("confianza", 0) >= fuentes.UMBRAL_CONFIANZA
            and _duraciones_cercanas(x.get("duracion"), c.get("duracion"))
        ]
        campos = {}
        mejor = None
        if buenos and len(buenos) > 1:
            # Varias candidatas que encajan igual de bien: para la IDENTIDAD
            # no se elige (álbum/portada serían una apuesta), pero el GÉNERO
            # sí puede salir si todas coinciden — es un dato blando, y esta
            # era la pared del completado automático (114 «None» rindieron
            # 1 relleno en la primera pasada, 13/12/2026).
            generos_ok = [
                _genero_canonico(x.get("genero"))
                for x in buenos
                if not _genero_vacio(x.get("genero"))
            ]
            if (
                generos_ok
                and len(set(generos_ok)) == 1
                and _genero_vacio(c.get("genero"))
            ):
                campos["genero"] = generos_ok[0]
            else:
                ambiguas += 1
                continue
        elif buenos:
            mejor = buenos[0]
            if (
                not (c.get("album") or "").strip()
                and (mejor.get("album") or "").strip()
            ):
                campos["album"] = mejor["album"].strip()[:120]
            if (
                not (c.get("portada") or "").strip()
                and (mejor.get("portada") or "").strip()
            ):
                campos["portada"] = mejor["portada"].strip()[:500]
            if not (c.get("duracion") or 0) and (mejor.get("duracion") or 0):
                campos["duracion"] = float(mejor["duracion"])
            if _genero_vacio(c.get("genero")) and not _genero_vacio(
                mejor.get("genero")
            ):
                campos["genero"] = _genero_canonico(mejor.get("genero"))
            if (
                not (c.get("artista") or "").strip()
                and (mejor.get("artista") or "").strip()
            ):
                campos["artista"] = mejor["artista"].strip()[:120]
        # Ni la canción ni la búsqueda: se prueba el GÉNERO DEL ARTISTA, que es
        # UNA consulta por artista y rellena todas sus canciones (Albert,
        # 07/12/2026: «es imposible que haya tantas sin género»).
        if (
            not campos.get("genero")
            and _genero_vacio(c.get("genero"))
            and (c.get("artista") or "").strip()
        ):
            gen = fuentes.genero_de_artista(c["artista"])
            if gen:
                campos["genero"] = _genero_canonico(gen)
        # Género solo, sin identidad: candidatas con confianza aunque la
        # duración no cuadre para fiarse de ellas — si todas dicen el mismo
        # género, ese vale sin tocar nada más.
        if not campos.get("genero") and _genero_vacio(c.get("genero")):
            fuertes = [
                x
                for x in cands
                if (x.get("confianza") or 0) >= fuentes.UMBRAL_CONFIANZA
            ]
            gs = {
                _genero_canonico(x.get("genero"))
                for x in fuertes
                if not _genero_vacio(x.get("genero"))
            }
            if len(gs) == 1:
                campos["genero"] = next(iter(gs))
        if not campos:
            sin_hallar += 1
            continue
        completadas += 1
        if not seco:
            trozos = ", ".join("%s=?" % k for k in campos)
            _db(
                "UPDATE canciones SET %s WHERE id=?" % trozos,
                tuple(list(campos.values()) + [c["id"]]),
            )
        cambios.append(
            {
                "id": c["id"],
                "titulo": c.get("titulo"),
                "artista": c.get("artista"),
                "campos": campos,
                "fuente": (mejor or {}).get("fuente"),
                "confianza": (mejor or {}).get("confianza"),
            }
        )
    return {
        "revisadas": revisadas,
        "completadas": completadas,
        "ambiguas": ambiguas,
        "sinCoincidencia": sin_hallar,
        "cambios": cambios[:50],
        "seco": bool(seco),
        "quedaban": max(0, len(pendientes) - revisadas),
    }


# ------------------------------------------ rellenar metadatos EN SEGUNDO PLANO
# Antes lo hacía el NAVEGADOR en tandas: si cerrabas la pestaña se paraba y
# tardaba un cuarto de hora mirando la pantalla (Albert, 07/12/2026: «lleva
# mucho aquí»). Ahora le da una vez y el SERVIDOR sigue solo, con su propia
# conexión a la base (que es por hilo).
_TRABAJO_METADATOS = {
    "estado": "parado",  # parado | trabajando | acabado | error
    "revisadas": 0,
    "completadas": 0,
    "ambiguas": 0,
    "sinHallar": 0,
    "quedan": 0,
    "error": "",
    "cuando": "",
    "parar": False,
}
_TRABAJO_CANDADO = threading.Lock()


def _bucle_genero_auto():
    """Género automático (4.2.0): cada 6 horas, si quedan canciones sin
    género (o sin álbum/portada/duración), se pasa el completado en segundo
    plano. Antes solo se rellenaba a mano desde Admin → «Completar». El
    propio bucle ya para solo cuando no queda nada o nada se puede cruzar."""
    while True:
        try:
            quedan = _uno(
                "SELECT COUNT(*) FROM canciones WHERE "
                "coalesce(genero,'') IN ('','None','null') "
                "OR coalesce(album,'')='' "
                "OR coalesce(portada,'')='' OR coalesce(duracion,0)=0"
            )
            if quedan:
                with _TRABAJO_CANDADO:
                    _TRABAJO_METADATOS["parar"] = False
                _metadatos_en_segundo_plano()
        except Exception:
            pass
        time.sleep(6 * 3600)


def _metadatos_en_segundo_plano():
    """El bucle: tandas de 100 hasta que no quede ninguna."""
    global _TRABAJO_METADATOS
    seguidas = 0
    with _TRABAJO_CANDADO:
        _TRABAJO_METADATOS.update(
            {
                "estado": "trabajando",
                "error": "",
                "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    try:
        # La foto de pendientes se trocea una vez: sin esto, cada tanda
        # volvía a pillar las mismas 100 más recientes (las duras, que no
        # se llenan) y el resto de la biblioteca nunca se probaba —
        # «quedan» clavado en 352 (13/12/2026).
        ids_pendientes = [
            f["id"]
            for f in _db(
                "SELECT id FROM canciones WHERE "
                "coalesce(genero,'') IN ('','None','null') "
                "OR coalesce(album,'')='' OR coalesce(portada,'')='' "
                "OR coalesce(duracion,0)=0 ORDER BY anadido DESC"
            )
        ]
        por = 0
        while por < len(ids_pendientes):
            tanda = _enriquecer_biblioteca(
                limite=100, seco=False, solo_estas=ids_pendientes[por : por + 100]
            )
            por += tanda.get("revisadas") or 0
            with _TRABAJO_CANDADO:
                _TRABAJO_METADATOS["revisadas"] += tanda.get("revisadas") or 0
                _TRABAJO_METADATOS["completadas"] += tanda.get("completadas") or 0
                _TRABAJO_METADATOS["ambiguas"] += tanda.get("ambiguas") or 0
                _TRABAJO_METADATOS["sinHallar"] += tanda.get("sinCoincidencia") or 0
                _TRABAJO_METADATOS["quedan"] = max(0, len(ids_pendientes) - por)
                _TRABAJO_METADATOS["cuando"] = time.strftime("%Y-%m-%d %H:%M:%S")
            if por >= len(ids_pendientes):
                break
            if _TRABAJO_METADATOS["parar"]:
                break
            # Tres tandas seguidas sin completar nada significa que las que
            # faltan no se pueden completar (ambiguas o sin coincidencia).
            # Con UNA sola tanda era demasiado estricto: las 25 primeras
            # podían ser todas «sin coincidencia» y quedarse el resto sin
            # probar (Albert, 07/12/2026).
            seguidas = 0 if tanda.get("completadas") else seguidas + 1
            if seguidas >= 3:
                break
            time.sleep(2)
    except Exception as e:
        with _TRABAJO_CANDADO:
            _TRABAJO_METADATOS["estado"] = "error"
            _TRABAJO_METADATOS["error"] = str(e)[:200]
    else:
        with _TRABAJO_CANDADO:
            _TRABAJO_METADATOS["estado"] = "acabado"


def _guardar_episodios(podcast_id, episodios):
    """Guarda los episodios de un feed sin pisar lo ya guardado.

    Lo que ya estaba se queda como está (con su «escuchado» y su posición);
    solo se añaden los nuevos. Devuelve cuántos eran nuevos."""
    nuevos = 0
    for ep in episodios or []:
        if not ep.get("guid") or not ep.get("audio"):
            continue
        estaba = _uno(
            "SELECT COUNT(*) FROM podcast_episodios WHERE podcast_id=? AND guid=?",
            (podcast_id, ep["guid"][:300]),
        )
        if estaba:
            continue
        _db(
            "INSERT OR IGNORE INTO podcast_episodios (podcast_id, guid, "
            "titulo, descripcion, duracion, audio, publicado, portada, "
            "escuchado, posicion, cuando) VALUES (?,?,?,?,?,?,?,?,0,0,?)",
            (
                podcast_id,
                ep["guid"][:300],
                ep.get("titulo", "")[:300],
                ep.get("descripcion", "")[:400],
                float(ep.get("duracion") or 0),
                ep.get("audio", "")[:900],
                ep.get("publicado", "")[:40],
                ep.get("portada", "")[:500],
                time.strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        nuevos += 1
    return nuevos


def _db_init():
    _conn.c.executescript("""
    CREATE TABLE IF NOT EXISTS canciones (
      id TEXT PRIMARY KEY, titulo TEXT, artista TEXT, album TEXT,
      duracion REAL, archivo TEXT, portada TEXT, anadido TEXT
    );
    CREATE TABLE IF NOT EXISTS favoritos (
      usuario_id TEXT, cancion_id TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, cancion_id)
    );
    /* Emisoras de radio guardadas por cada persona. Se guarda la ficha
       entera (nombre, logo, etiquetas…) y no solo el uuid: así las favoritas
       se pueden enseñar aunque el directorio de emisoras esté caído. */
    /* Emisoras que cada persona ya ha escuchado. Sirve para que
       «Sorpréndeme con una radio» pueda enseñar una que NO ha oído todavía,
       que es toda la gracia. */
    CREATE TABLE IF NOT EXISTS radio_escuchadas (
      usuario_id TEXT, uuid TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, uuid)
    );
    CREATE TABLE IF NOT EXISTS radio_favoritas (
      usuario_id TEXT, uuid TEXT, nombre TEXT, logo TEXT,
      etiquetas TEXT, codec TEXT, por_servidor INTEGER DEFAULT 0,
      cuando TEXT,
      PRIMARY KEY (usuario_id, uuid)
    );
    CREATE TABLE IF NOT EXISTS listas (
      id TEXT PRIMARY KEY, usuario_id TEXT, nombre TEXT, compartida INTEGER,
      cuando TEXT
    );
    CREATE TABLE IF NOT EXISTS lista_canciones (
      lista_id TEXT, cancion_id TEXT, orden INTEGER
    );
    CREATE TABLE IF NOT EXISTS propuestas (
      id TEXT PRIMARY KEY, usuario_id TEXT, numero INTEGER, motivo TEXT,
      contexto TEXT, canciones TEXT, titulo TEXT, mensaje TEXT,
      estado TEXT DEFAULT 'pendiente', cuando TEXT, admin TEXT,
      decision TEXT, cuando_decision TEXT
    );
    CREATE TABLE IF NOT EXISTS avisos_usuario (
      id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT, texto TEXT,
      cuando TEXT, leido INTEGER DEFAULT 0, enlace TEXT
    );
    CREATE TABLE IF NOT EXISTS lista_invitaciones (
      id TEXT PRIMARY KEY, lista_id TEXT, destino_id TEXT, de_id TEXT,
      estado TEXT DEFAULT 'pendiente', cuando TEXT, token TEXT
    );
    CREATE TABLE IF NOT EXISTS lista_compartida (
      lista_id TEXT, usuario_id TEXT, puede_editar INTEGER DEFAULT 1,
      cuando TEXT,
      PRIMARY KEY (lista_id, usuario_id)
    );
    CREATE TABLE IF NOT EXISTS historial (
      usuario_id TEXT, cancion_id TEXT, cuando TEXT, segundos REAL
    );
    CREATE TABLE IF NOT EXISTS sesiones (
      token_hash TEXT PRIMARY KEY, usuario_id TEXT, expira_en REAL
    );
    /* --- Fotos de artista (retrato, no la portada del disco).
       Se llena una sola vez por artista desde Deezer o Wikipedia; la
       cadena vacía significa «este artista no tiene», para no volver a
       preguntar. La biblioteca la lee sin red al pintar. */
    CREATE TABLE IF NOT EXISTS artista_fotos (
      artista TEXT PRIMARY KEY, url TEXT, fuente TEXT, cuando TEXT
    );
    /* --- Análisis de audio (BPM y tonalidad) para el AutoMix.
       Lo calcula el binario de Rust (motor/soundds-audio) UNA vez por
       canción, y se guarda: la mezcla por tempo se hace con esto. */
    CREATE TABLE IF NOT EXISTS cancion_analisis (
      cancion_id TEXT PRIMARY KEY, bpm REAL, tonalidad TEXT,
      modo TEXT, confianza REAL, cuando TEXT
    );
    /* --- Intros detectadas (Albert, 12/12/2026): los vídeos de YouTube
       suelen arrancar con escena antes de la música. El navegador mide
       (mientras suena) en qué SEGUNDO empieza la música de verdad; si la
       medida es fiable, la próxima vez la canción empieza directamente
       ahí. NUNCA se modifica el fichero: solo el punto de arranque. */
    CREATE TABLE IF NOT EXISTS cancion_intro (
      cancion_id TEXT PRIMARY KEY, inicio REAL, confianza REAL, cuando TEXT
    );
    /* --- Experience (fase 1): intervalos de actividad y eventos de escucha.
       Todo lleva el usuario: un usuario no puede ver lo de otro. El tiempo
       de escucha se guarda como EVENTOS (inicio / fin / salto / repetición),
       no como un total inventado: la fase 2 los suma y ya está. */
    CREATE TABLE IF NOT EXISTS actividad_intervalos (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, actividad TEXT, inicio TEXT, fin TEXT
    );
    CREATE TABLE IF NOT EXISTS escucha_eventos (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, cancion_id TEXT, actividad TEXT, cuando TEXT,
      segundos REAL, tipo TEXT
    );
    CREATE TABLE IF NOT EXISTS invitaciones (
      codigo TEXT PRIMARY KEY,
      creada TEXT, nota TEXT,
      usos_max INTEGER DEFAULT 1, usos INTEGER DEFAULT 0,
      dispositivo TEXT DEFAULT '', activa_en TEXT DEFAULT '',
      revocada INTEGER DEFAULT 0,
      ultimo_usuario TEXT
    );

    /* --- KARAOKE PUNTUADO: la mejor nota de cada cuenta en cada canción.
       Se guarda en el servidor (no en el navegador) por dos motivos: sigue a
       la cuenta a cualquier aparato, y permite el ranking de la família sin
       enseñar nada más que el nombre y la nota. */
    /* --- SOLICITUDES DE INGRESO: nadie entra sin que un admin lo autorice
       (Albert, 02/12/2026). Se guarda TAMBIÉN el hash de la clave que pidió,
       para que al aceptar la cuenta nazca con la contraseña que ella eligió
       y no haya que inventarse otra ni mandarla por un canal de más. */
    CREATE TABLE IF NOT EXISTS solicitudes_ingreso (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario TEXT, email TEXT, sal TEXT, hash TEXT,
      cuando TEXT, estado TEXT DEFAULT 'pendiente',
      admin TEXT, resuelta TEXT, motivo TEXT,
      idioma TEXT DEFAULT 'es'
    );
    CREATE TABLE IF NOT EXISTS karaoke_notas (
      usuario_id TEXT, cancion_id TEXT,
      nota INTEGER, afinacion INTEGER, precision INTEGER, puntos INTEGER,
      cuando TEXT,
      PRIMARY KEY (usuario_id, cancion_id)
    );
    CREATE TABLE IF NOT EXISTS novedades_vistas (
      usuario_id TEXT, version TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, version)
    );
    /* Bajas de avisos por correo. El estado vive en la ficha del usuario
       (usuarios.json, que no se sobrescribe al actualizar); aquí solo quedan
       los tokens y la auditoría, que son datos del servidor. */
    CREATE TABLE IF NOT EXISTS correo_tokens (
      usuario_id TEXT PRIMARY KEY, token TEXT, creado TEXT
    );
    CREATE TABLE IF NOT EXISTS correo_auditoria (
      id INTEGER PRIMARY KEY AUTOINCREMENT, cuando TEXT, usuario_id TEXT,
      accion TEXT, origen TEXT, admin TEXT
    );
    /* Correos que NO se han podido entregar. Sirve para no avisar decenas de
       veces de lo mismo: aquí queda cada dirección con su motivo y cuántas
       veces ha fallado, y el aviso al administrador se manda SOLO cuando una
       dirección falla por primera vez (o cuando vuelve a funcionar y vuelve a
       fallar), nunca en cada reintento. */
    CREATE TABLE IF NOT EXISTS correo_fallidos (
      direccion TEXT PRIMARY KEY, motivo TEXT, veces INTEGER DEFAULT 1,
      primero TEXT, ultimo TEXT, avisado INTEGER DEFAULT 0
    );
    /* Ecualizador por canción: lo que cada cuenta ha ajustado. Se guarda en
       el servidor para que el ajuste siga a la persona (mismo móvil, otro
       aparato), igual que sus listas. Ni Spotify ni Apple Music dejan
       guardar un ecualizador por canción dentro de la app. */
    /* LA RADIO DE LA CASA: una emisora con la música de esta familia.
       No es un stream de audio: es una COLA COMPARTIDA con un «suena ahora»
       y quien está escuchando. Cada persona lo oye en su móvil siguiendo la
       misma cola, y cualquiera puede echarle una canción (08/12/2026). */
    CREATE TABLE IF NOT EXISTS casa_radio (
      id INTEGER PRIMARY KEY CHECK (id = 1),
      cola TEXT DEFAULT '[]',
      indice INTEGER DEFAULT 0,
      puesta_por TEXT,
      desde TEXT
    );
    CREATE TABLE IF NOT EXISTS casa_radio_oyentes (
      usuario_id TEXT PRIMARY KEY,
      ultimo TEXT
    );
    -- Votos para saltar la canción de la radio de la casa (2.2.29): cada
    -- persona vota como máximo una vez por canción; al llegar a la mitad de
    -- los oyentes, salta sola.
    CREATE TABLE IF NOT EXISTS casa_radio_votos (
      usuario_id TEXT PRIMARY KEY,
      cancion TEXT,
      momento TEXT
    );
    CREATE TABLE IF NOT EXISTS casa_radio_etapas (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      hora TEXT NOT NULL,
      nombre TEXT NOT NULL,
      filtro TEXT DEFAULT '',
      creada_por TEXT,
      cuando TEXT
    );
    CREATE TABLE IF NOT EXISTS casa_radio_secreto (
      id INTEGER PRIMARY KEY CHECK (id = 1),
      token TEXT NOT NULL,
      cuando TEXT
    );
    CREATE TABLE IF NOT EXISTS eq_cancion (
      usuario_id TEXT, cancion_id TEXT, bandas TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, cancion_id)
    );
    """)
    # Columnas de la biblioteca de REFERENCIAS: la canción se guarda con sus
    # metadatos y la referencia para volver a resolverla, nunca con el audio.
    # ALTER TABLE sobre una tabla que ya existe no falla si se comprueba antes.
    for col, tipo in (
        ("fuente", "TEXT"),
        ("id_externo", "TEXT"),
        ("referencia", "TEXT"),
        ("portada_url", "TEXT"),
        ("anio", "TEXT"),
        ("previa", "TEXT"),
        ("usuario_id", "TEXT"),
    ):
        try:
            _conn.c.execute("ALTER TABLE canciones ADD COLUMN %s %s" % (col, tipo))
        except Exception:
            pass  # la columna ya está: nada que hacer
    # Migración única: las canciones de casa (subidas o copiadas a mano en
    # datos/musica) se guardaron sin «fuente». Se les pone «local» para que el
    # resolvedor sepa de dónde sale su audio y el cliente pueda distinguirlas
    # de las que son solo referencia. Idempotente: solo toca las que faltan.
    try:
        _conn.c.execute(
            "UPDATE canciones SET fuente='local' "
            "WHERE (fuente IS NULL OR fuente='') "
            "AND archivo IS NOT NULL AND archivo<>''"
        )
    except Exception:
        pass
    # Migración única: las listas que eran «familiares» (compartida=1, un sí/no
    # global) pasan a la tabla de compartidas con TODOS los usuarios, para que
    # nadie pierda el acceso que tenía. La condición (tabla vacía y todavía
    # queda alguna lista «familiar» antigua) hace que se ejecuta una sola vez:
    # en cuanto se comparte algo por el camino nuevo, la tabla deja de estar
    # vacía; y si se quita el último compartido, la lista deja de ser «familiar».
    if (
        _conn.c.execute("SELECT COUNT(*) FROM lista_compartida").fetchone()[0] == 0
        and _conn.c.execute(
            "SELECT COUNT(*) FROM listas WHERE compartida=1"
        ).fetchone()[0]
    ):
        antiguas = _conn.c.execute(
            "SELECT id, usuario_id FROM listas WHERE compartida=1"
        ).fetchall()
        # Los usuarios viven en su JSON, no en una tabla: se leen de ahí.
        todos = [x["id"] for x in usuarios()["usuarios"]]
        for lid, dueno in antiguas:
            for uid in todos:
                if uid == dueno:
                    continue
                _conn.c.execute(
                    "INSERT OR IGNORE INTO lista_compartida "
                    "(lista_id, usuario_id, puede_editar, cuando) "
                    "VALUES (?,?,0,?)",
                    (lid, uid, time.strftime("%Y-%m-%d %H:%M:%S")),
                )
        # La marca vieya ya está copiada a la tabla: se limpia para que no
        # vuelva a significar «visible para todos» nunca más.
        _conn.c.execute("UPDATE listas SET compartida=0 WHERE compartida=1")
        _conn.c.commit()
    # ------------------------------------------------------------- migración
    # musical (fase 2): columnas y tablas aditivas. Todo es idempotente: se
    # ejecuta una y solo toca lo que falta.
    # Género de la canción, proporcionado por las fuentes cuando lo hay.
    for _ddl in (
        "ALTER TABLE canciones ADD COLUMN genero TEXT",
        # Calidad real del fichero de casa: SOLO se rellena cuando la cabecera
        # lo dice (WAV/AIFF/FLAC sin pérdida). Las de internet se quedan a
        # NULL: no se inventa un número para poner una etiqueta.
        "ALTER TABLE canciones ADD COLUMN bits INTEGER",
        "ALTER TABLE canciones ADD COLUMN hertz INTEGER",
        "ALTER TABLE podcasts ADD COLUMN descripcion TEXT",
        "ALTER TABLE podcasts ADD COLUMN refresco TEXT",
        "ALTER TABLE podcast_episodios ADD COLUMN posicion INTEGER DEFAULT 0",
    ):
        try:
            _conn.c.execute(_ddl)
        except Exception:
            pass  # ya estaba: no es un error, se sigue
    # Visibilidad de las listas: 0 privada (por defecto) / 1 pública.
    try:
        _conn.c.execute("ALTER TABLE listas ADD COLUMN publica INTEGER DEFAULT 0")
    except Exception:
        pass
    # Listas INTELIGENTES: una lista normal que guarda con qué criterio se
    # llenó (mas_escuchadas, favoritas…) y cuándo se refrescó por última vez.
    # La lista se refresca sola al abrirla si ha pasado el tiempo: así
    # «lo que más escucho» se mueve con lo que de verdad escuchas sin que
    # nadie tenga que acordarse (Albert, 04/12/2026).
    try:
        _conn.c.execute("ALTER TABLE listas ADD COLUMN regla TEXT")
    except Exception:
        pass
    try:
        _conn.c.execute("ALTER TABLE listas ADD COLUMN regla_limite INTEGER")
    except Exception:
        pass
    try:
        _conn.c.execute("ALTER TABLE listas ADD COLUMN refrescada TEXT")
    except Exception:
        pass
    # Origen de cada reproducción (búsqueda, lista, aleatoria, experiencia,
    # recomendación, directo). Sin este dato no se sabe de dónde viene la música.
    try:
        _conn.c.execute("ALTER TABLE escucha_eventos ADD COLUMN origen TEXT")
    except Exception:
        pass
    # Registro de búsquedas y de qué canción se seleccionó de los resultados.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_busquedas (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, consulta TEXT, cuando TEXT,
      resultados_ids TEXT, seleccionada_id TEXT
    );
    """)
    # Perfil musical individual: afinidades calculadas a partir de los datos
    # reales. Se recalcula a demanda o tras cada escucha relevante.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_perfil (
      usuario_id TEXT PRIMARY KEY,
      total_canciones_distintas INTEGER DEFAULT 0,
      total_segundos_escucha REAL DEFAULT 0,
      afinidades_artista TEXT DEFAULT '{}',
      afinidades_genero TEXT DEFAULT '{}',
      afinidades_album TEXT DEFAULT '{}',
      descubrimientos INTEGER DEFAULT 0,
      ultimo_calculo TEXT
    );
    """)
    # Afinidad por DÉCADA: el perfil de los últimos 30 días también mira en
    # qué años se mueve el oyente. Columna aditiva: si la BD ya la tiene, el
    # ALTER falla y se sigue (nada que hacer).
    try:
        _conn.c.execute(
            "ALTER TABLE musica_perfil ADD COLUMN afinidades_decada TEXT DEFAULT '{}'"
        )
    except Exception:
        pass  # ya estaba

    # ----------------------------------------------------------------- memoria
    # musical (fase 3): evento detallado de reproducción. Cada registro guarda
    # lo que el reproductor reportó de verdad: inicio, fin, porcentaje, tipo,
    # segundos reales, origen. No se inventan tiempos: si no hay señal del
    # reproductor, no hay registro.
    # Las tres tablas de la segunda ronda: comentarios de la familia en las
    # canciones, «sintonizar lo que oye otra persona» y las cápsulas del
    # tiempo. Van con executescript porque son VARIAS sentencias.
    _conn.c.executescript("""
    CREATE TABLE IF NOT EXISTS comentarios (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      cancion_id TEXT, usuario_id TEXT, texto TEXT, cuando TEXT
    );

    CREATE TABLE IF NOT EXISTS mi_escucha (
      usuario_id TEXT PRIMARY KEY, cancion_id TEXT, posicion REAL, cuando TEXT
    );

    CREATE TABLE IF NOT EXISTS capsulas (
      lista_id TEXT PRIMARY KEY, abre TEXT
    );
    """)

    # ---------------------------------------------------------------- pódcasts
    # El pódcast y sus episodios viven en SU servidor: aquí solo se guarda la
    # lista (unos KB), igual que las referencias de las canciones. El audio se
    # resuelve al reproducir, como el de YouTube.
    _conn.c.executescript("""
    CREATE TABLE IF NOT EXISTS podcasts (
      id TEXT PRIMARY KEY, usuario_id TEXT, titulo TEXT, autor TEXT,
      portada TEXT, feed TEXT, descripcion TEXT, cuando TEXT, refresco TEXT
    );
    CREATE TABLE IF NOT EXISTS podcast_episodios (
      podcast_id TEXT, guid TEXT, titulo TEXT, descripcion TEXT,
      duracion REAL, audio TEXT, publicado TEXT, portada TEXT,
      escuchado INTEGER DEFAULT 0, posicion INTEGER DEFAULT 0,
      cuando TEXT,
      PRIMARY KEY (podcast_id, guid)
    );
    CREATE INDEX IF NOT EXISTS idx_pod_epi_pod ON podcast_episodios(podcast_id);
    """)

    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS escucha_detalle (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      usuario_id TEXT, cancion_id TEXT, actividad TEXT, cuando TEXT,
      tipo TEXT, segundos REAL, duracion REAL, porcentaje REAL,
      inicio_en TEXT, fin_en TEXT, origen TEXT, dispositivo TEXT,
      session_id TEXT
    );
    """)
    _conn.c.execute(
        "CREATE INDEX IF NOT EXISTS idx_escucha_detalle_usuario "
        "ON escucha_detalle(usuario_id, cuando)"
    )
    _conn.c.execute(
        "CREATE INDEX IF NOT EXISTS idx_escucha_detalle_cancion "
        "ON escucha_detalle(cancion_id)"
    )

    # ---------------------------------------------------------------- medidas
    # Lo que se puede MEDIR de verdad del sonido mientras suena: energía,
    # reparto en graves/medios/agudos y pulso, en porcentajes y pulsos por
    # minuto. Lo mide el navegador sobre el audio real y lo manda aquí; nada
    # sale de una base de datos de nadie. Se guarda una fila por muestra y se
    # conservan solo las últimas 100 de cada canción, para que la tabla no
    # crezca sin parar.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS medidas_cancion (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      cancion_id TEXT, usuario_id TEXT, cuando TEXT,
      energia REAL, graves REAL, medios REAL, agudos REAL, pulso INTEGER
    );
    """)
    _conn.c.execute(
        "CREATE INDEX IF NOT EXISTS idx_medidas_cancion "
        "ON medidas_cancion(cancion_id, id)"
    )

    # ---- campañas de correo (bloque 9): programadas, con su estado ----
    # El envío inmediato NO usa esta tabla: esto es solo lo que queda
    # pendiente de salir en una fecha concreta, para poder consultarlo y
    # cancelarlo. El estado se guarda aquí: programada, enviando, enviada,
    # cancelada o error.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS correo_campanas (
      id TEXT PRIMARY KEY,
      estado TEXT,
      creada TEXT, creada_por TEXT,
      programada TEXT, enviada TEXT,
      a TEXT, usuarios TEXT, segmento TEXT,
      asunto TEXT, cuerpo TEXT, plantilla TEXT, idioma TEXT, remitente TEXT,
      simular INTEGER, forzar INTEGER DEFAULT 0,
      destinatarios INTEGER, enviados INTEGER, fallos INTEGER,
      intentos INTEGER DEFAULT 0, ultimo_error TEXT
    );
    """)
    # Huella de lo ya mandado a cada cuenta, para no repetir la misma
    # campaña (mismo asunto y cuerpo) a la persona dos veces seguidas sin
    # querer. Se consulta antes de enviar y se puede forzar.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS correo_huellas (
      huella TEXT, usuario_id TEXT, cuando TEXT,
      PRIMARY KEY (huella, usuario_id)
    );
    """)

    # Resumen agregado por usuario, mes y actividad. Se recalcula
    # incrementalmente y sirve para los resúmenes mensuales/anuales sin
    # volver a leer todo el historial.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_resumen_mensual (
      usuario_id TEXT, mes TEXT, actividad TEXT,
      canciones_distintas INTEGER DEFAULT 0,
      segundos_escucha REAL DEFAULT 0,
      reproducciones INTEGER DEFAULT 0,
      completas INTEGER DEFAULT 0,
      parciales INTEGER DEFAULT 0,
      saltos INTEGER DEFAULT 0,
      abandono_25 INTEGER DEFAULT 0,
      abandono_50 INTEGER DEFAULT 0,
      abandono_75 INTEGER DEFAULT 0,
      repeticiones INTEGER DEFAULT 0,
      descubrimientos INTEGER DEFAULT 0,
      PRIMARY KEY (usuario_id, mes, actividad)
    );
    """)

    # Correcciones del usuario: afinidades expresas que el sistema respeta y
    # aprende. Permite al usuario decir «me gusta este artista» o «no quiero
    # escuchar este género».
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS musica_preferencia_expresa (
      usuario_id TEXT, objeto TEXT, tipo TEXT, valor TEXT, cuando TEXT,
      PRIMARY KEY (usuario_id, objeto, tipo)
    );
    """)
    _conn.c.execute(
        "CREATE INDEX IF NOT EXISTS idx_pref_expresa_usuario "
        "ON musica_preferencia_expresa(usuario_id)"
    )

    # Estadísticas globales agregadas por día (analítica de administración).
    # Separado de los datos personales: solo conteos y agregaciones.
    _conn.c.execute("""
    CREATE TABLE IF NOT EXISTS estadisticas_diarias (
      fecha TEXT PRIMARY KEY,
      usuarios_activos INTEGER DEFAULT 0,
      sesiones INTEGER DEFAULT 0,
      horas_escucha REAL DEFAULT 0,
      reproducciones INTEGER DEFAULT 0,
      canciones_distintas INTEGER DEFAULT 0,
      saltos INTEGER DEFAULT 0,
      abandonos INTEGER DEFAULT 0,
      repeticiones INTEGER DEFAULT 0
    );
    """)

    # ----------------------------------------------------------------- DEMO
    # Datos de demostración que se generan con las funciones REALES de la app
    # (usuarios, reproducciones, búsquedas, actividades de Experience) pero
    # que deben poder distinguirse y borrarse sin tocar los datos verdaderos.
    # Cada tabla lleva su marca «simulada» para poder filtrarlos en todas las
    # consultas y para poder borrarlos solos.
    for _tabla in (
        "canciones",
        "escucha_detalle",
        "escucha_eventos",
        "musica_busquedas",
        "actividad_intervalos",
    ):
        try:
            _conn.c.execute(
                "ALTER TABLE %s ADD COLUMN simulada INTEGER DEFAULT 0" % _tabla
            )
        except Exception:
            pass  # la columna ya está: nada que hacer

    _conn.c.commit()


def _titulo_limpio_seguro(titulo, artista=""):
    """`fuentes.titulo_limpio` si está (en las pruebas el motor es de
    mentira y no la tiene); si no, el título tal cual."""
    fn = getattr(fuentes, "titulo_limpio", None)
    if not fn:
        return titulo
    try:
        return fn(titulo, artista)
    except Exception:
        return titulo


def _limpiar_titulos_guardados():
    """Quita de la base los adornos de publicación que se colaron en los
    títulos («(Official Video)», «| Lyrics», «[HD]»…), UNA sola vez por
    arranque y sin tocar nada más.

    Las fichas que se guarden a partir de ahora ya vienen limpias
    (`_guardar_ficha_candidato`); esto es para las que estaban guardadas de
    antes (Albert, 03/12/2026). Solo cambia el TÍTULO: el artista, la
    referencia, el audio y todo lo demás queda igual, así que las canciones
    se siguen viendo, sonando y encontrando como siempre."""
    try:
        filas = _db("SELECT id, titulo, artista FROM canciones")
    except Exception:
        return
    cambiadas = 0
    for f in filas or []:
        titulo = f["titulo"] or ""
        if not titulo:
            continue
        limpio = _titulo_limpio_seguro(titulo, f["artista"] or "")
        if limpio != titulo:
            _db("UPDATE canciones SET titulo=? WHERE id=?", (limpio[:200], f["id"]))
            cambiadas += 1
    if cambiadas:
        print("[titulos] %d título(s) limpios de adornos" % cambiadas)


def ruta_audio_local(archivo):
    """La ruta en el disco del fichero de una canción de casa.

    El mismo reparto que usa `urlAudio()` en el cliente: lo subido por la
    familia vive en datos/musica (se sirve por /musica/) y los temas de prueba
    que vienen con la app están en audio/.
    """
    if not archivo:
        return ""
    archivo = str(archivo).strip()
    if not archivo:
        return ""
    # OJO: el valor YA trae «musica/» delante (lo de casa) o no (los temas de
    # prueba, que están en audio/ junto al servidor). No se recorta nada.
    if archivo.startswith("musica/"):
        return os.path.join(DATOS, archivo)
    return os.path.join(BASE, archivo)


def calidad_de_archivo(archivo):
    """Bits y frecuencia REALES del fichero, o (None, None) si no se saben.

    No se estima ni se completa nunca: si la cabecera no lo dice (mp3, m4a,
    opus, webm… todo con pérdida), se devuelve nada. Así una canción sin datos
    no lleva etiqueta, que es lo honesto.
    """
    try:
        s = audio_specs.specs(ruta_audio_local(archivo))
    except Exception:
        s = None
    if not s:
        return None, None
    return s.get("bits"), s.get("hertz")


def rellenar_calidad():
    """Completar bits/hertz de las canciones que tienen fichero en casa.

    Idempotente y barato: solo mira las que están a NULL y con fichero, y leer
    una cabecera son 4 KB. Las de internet no tienen fichero, así que se
    quedan como están: NULL, sin etiqueta inventada.
    """
    try:
        filas = _db(
            "SELECT id, archivo FROM canciones "
            "WHERE (bits IS NULL OR hertz IS NULL) "
            "AND archivo IS NOT NULL AND archivo<>''"
        )
    except Exception:
        return 0
    cambiadas = 0
    for f in filas:
        bits, hertz = calidad_de_archivo(f["archivo"])
        if bits or hertz:
            _db(
                "UPDATE canciones SET bits=?, hertz=? WHERE id=?",
                (bits, hertz, f["id"]),
            )
            cambiadas += 1
    if cambiadas:
        print("[calidad] %d canción(es) de casa con su calidad real" % cambiadas)
    return cambiadas


def sembrar_biblioteca():
    """Las tres pistas de prueba, UNA sola vez en la vida del instalación.

    Antes se sembraba siempre que la biblioteca estuviera vacía, así que si
    borrabas las tres te volvían a aparecer en el siguiente arranque. Ahora
    queda marcado en la configuración: quien quiera empezar en blanco puede
    hacerlo, y no hay forma de que las vuelvan a meter a escondidas."""
    if config_leer().get("sembrado"):
        return
    _db("SELECT id FROM canciones LIMIT 1")
    if _db("SELECT id FROM canciones LIMIT 1"):
        return
    filas = [
        ("t1", "Tema 1", "SoundDS", "Pruebas", 172.3, "tema1.mp3", "caratula-t1.svg"),
        ("t2", "Tema 2", "SoundDS", "Pruebas", 120.0, "tema2.mp3", "caratula-t2.svg"),
        ("t3", "Tema 3", "SoundDS", "Pruebas", 95.0, "tema3.mp3", "caratula-t3.svg"),
    ]
    ahora = time.strftime("%Y-%m-%d %H:%M:%S")
    for f in filas:
        # Columnas explícitas: la tabla tiene más columnas desde que la
        # biblioteca guarda también las REFERENCIAS de las canciones de
        # internet, y un INSERT a pelo con las ocho de siempre fallaría.
        _db(
            "INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
            "duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?)",
            f + (ahora,),
        )
    # Queda marcado: nunca más se sembrará, ni aunque se borren las tres.
    config_guardar({"sembrado": True})
    return True


# ------------------------------------------------------------ configuración
CONFIG_POR_DEFECTO = {
    # ---- límites del correo (bloque 9) ----
    # Cuántos destinatarios como máximo en una campaña (o en un envío), para
    # que un despiste no mande ochocientas copias. El administrador lo puede
    # subir desde el panel si hace falta.
    "correo_max_por_campana": 500,
    # Tope diario TOTAL de correo, contando todas las campañas.
    "correo_max_dia": 2000,
    # Días durante los que no se repite a la misma persona una campaña con el
    # mismo asunto y cuerpo. Con 0, el antiduplicado se apaga (solo se usa en
    # las campañas programadas).
    "correo_anti_duplicado_dias": 7,
    # Si está activo, cuando una canción no tenga letra se busca en internet
    # por título, artista y duración. Solo viajan esos tres datos.
    "letras_internet": True,
    # Beta privada: con esto puesto, para crear cuenta hace falta un código
    # de invitación. Los códigos se generan desde el panel de administración.
    # Viene APAGADA a propósito: quien quiera la beta la enciende con un clic
    # en Administración → Invitaciones. (Con la beta puesta por defecto, toda
    # la suite de pruebas se rompía: crea cuentas por docenas.)
    "registro_por_invitacion": False,
    # Sistema de novedades (panel flotante al entrar tras una actualización).
    "novedades_activas": True,
    "novedades_segundos": 10,
    # Resolvedor de casa (opcional): dirección y token del programa que corre
    # en el Mac de Albert, para cuando YouTube estrangula la IP del servidor.
    # Si está vacío, no se usa y no pasa nada.
    "resolvedor_casa_url": "",
    "resolvedor_casa_token": "",
    # Clave del autoarranque: con ella el programa del Mac actualiza él solo
    # la dirección del túnel cada vez que arranca (no hace falta entrar al
    # panel a copiar nada).
    "resolvedor_casa_clave": "",
    # Contenido por versión, en lenguaje cotidiano. Lo escribe el administrador
    # desde el panel; aquí queda el de la versión actual como semilla.
    "novedades": {
        VERSION_ACTUAL: {
            "es": {
                "mejoras": [
                    "Escribir a los usuarios ya funciona: la ventana se ve y se puede elegir a una persona",
                    "Las búsquedas ordenan mejor: primero lo que de verdad buscas",
                    "La carátula y la letra son siempre de la canción que está sonando",
                ],
                "funciones": [
                    "Los correos se pueden escribir en castellano o en catalán",
                    "El nombre de cada persona se pone solo en el correo",
                    "Ahora casi todas las búsquedas devuelven la canción COMPLETA, no el fragmento de 30 segundos",
                ],
                "correcciones": [
                    "Más privacidad: cada uno ve solo su música, sus listas y lo que ha escuchado",
                    "Las listas ahora se pueden desplegar para ver sus canciones",
                    "«Mis listas» ya aparece con tus listas de verdad",
                ],
            },
            "ca": {
                "mejoras": [
                    "Escriure als usuaris ja funciona: la finestra es veu i es pot triar una persona",
                    "Les cerques ordenen millor: primer el que de veres busques",
                    "La caràtula i la lletra són sempre de la cançó que està sonant",
                ],
                "funciones": [
                    "Els correus es poden escriure en castellà o en català",
                    "El nom de cada persona es posa sol al correu",
                    "Ara gairebé totes les cerques tornen la cançó COMPLETA, no el fragment de 30 segons",
                ],
                "correcciones": [
                    "Més privacitat: cada un veu només la seva música, les seves llistes i el que ha escoltat",
                    "Les llistes ara es poden desplegar per veure les seves cançons",
                    "«Les meves llistes» ja apareix amb les teves llistes de veritat",
                ],
            },
        }
    },
}


def config_leer():
    cfg = dict(CONFIG_POR_DEFECTO)
    cfg.update(_leer_json(RUTA_CONFIG, {}))
    return cfg


def config_guardar(cambios):
    cfg = config_leer()
    cfg.update(cambios)
    _escribir_json(RUTA_CONFIG, cfg)
    return cfg


# ------------------------------------------------------------------- letras
def sembrar_letras():
    """Letras de ejemplo de los tres temas de prueba (contenido propio)."""
    os.makedirs(RUTA_LETRAS, exist_ok=True)
    ejemplos = {
        "t1": (
            "[00:00.00]Tema 1\n"
            "[00:04.00]La familia se junta a escuchar\n"
            "[00:09.00]y el ritmo empieza a moverse\n"
            "[00:14.00]SoundDS pone la música\n"
            "[00:19.00]para todos los de la casa\n"
            "[00:24.00]Sube el volumen un poquito\n"
            "[00:29.00]que esto todavía va a empezar\n"
        ),
        "t2": (
            "[00:00.00]Tema 2\n"
            "[00:05.00]Otro tema para bailar\n"
            "[00:10.00]sin importar la hora\n"
            "[00:15.00]dale al botón de play\n"
            "[00:20.00]y que nadie se quede sentado\n"
            "[00:25.00]esta es vuestra música\n"
            "[00:30.00]y esto no para\n"
        ),
        "t3": (
            "[00:00.00]Tema 3\n"
            "[00:05.00]El más corto de los tres\n"
            "[00:10.00]para cuando hay prisa\n"
            "[00:15.00]una vuelta y a seguir\n"
            "[00:20.00]la casa entera a cantar\n"
            "[00:25.00]SoundDS está contigo\n"
            "[00:30.00]donde estés\n"
        ),
    }
    for cid, texto in ejemplos.items():
        ruta = os.path.join(RUTA_LETRAS, cid + ".lrc")
        if not os.path.exists(ruta):
            with open(ruta, "w", encoding="utf-8") as f:
                f.write(texto)


def letra_local(cid):
    """Primero la letra que ya está en el equipo: nada de ir a internet."""
    for ruta in (os.path.join(RUTA_LETRAS, cid + ".lrc"),):
        try:
            with open(ruta, encoding="utf-8") as f:
                return f.read()
        except Exception:
            pass
    return None


# Letra de las canciones del karaoke de la tele: NO se guarda en la
# biblioteca (no son canciones de nadie), se cachea en memoria unas horas
# para no martillear lrclib en cada ronda.
_LETRA_KARAOKE_CACHE = {}
_LETRA_KARAOKE_LOCK = threading.Lock()


def letra_karaoke(titulo, artista):
    """Letra de una canción cualquiera, solo en memoria. Devuelve (texto, sincronizada)."""
    if not titulo:
        return (None, False)
    clave = titulo.strip().lower() + "|" + (artista or "").strip().lower()
    ahora = time.time()
    with _LETRA_KARAOKE_LOCK:
        fila = _LETRA_KARAOKE_CACHE.get(clave)
        if fila and ahora - fila[0] < 6 * 3600:
            return fila[1]
    texto = letra_internet(titulo, artista, None)
    if len(_LETRA_KARAOKE_CACHE) > 400:
        _LETRA_KARAOKE_CACHE.clear()
    sincronizada = bool(texto and re.search(r"\[\d{1,2}:\d{2}", texto))
    with _LETRA_KARAOKE_LOCK:
        _LETRA_KARAOKE_CACHE[clave] = (ahora, (texto, sincronizada))
    return (texto, sincronizada)


def letra_guardar(cid, texto):
    try:
        os.makedirs(RUTA_LETRAS, exist_ok=True)
        with open(os.path.join(RUTA_LETRAS, cid + ".lrc"), "w", encoding="utf-8") as f:
            f.write(texto)
        return True
    except Exception as e:
        print("[SoundDS] no se pudo guardar la letra: %s" % e)
        return False


# ------------------------------------------------------------------- música
def _nombre_seguro(nombre):
    """Nombre de fichero sin sorpresas: sin barras, sin espacios raros."""
    n = re.sub(r"[^A-Za-z0-9._-]+", "_", (nombre or "").strip())
    return n.strip("._-")[:120] or "archivo"


def _parece_audio(datos, ext):
    """Comprueba las primeras bytes: nadie sube un .mp3 que en realidad es

    un ejecutable renombrado."""
    firmas = {
        ".mp3": lambda d: (
            d[:3] == b"ID3"
            or d[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"\xff\xfa")
        ),
        ".m4a": lambda d: d[4:8] == b"ftyp",
        ".ogg": lambda d: d[:4] == b"OggS",
        ".wav": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WAVE",
        ".flac": lambda d: d[:4] == b"fLaC",
        ".webm": lambda d: d[:4] == b"\x1aE\xdf\xa3",
    }
    return firmas.get(ext, lambda d: False)(datos)


def _parece_imagen(datos, ext):
    firmas = {
        ".jpg": lambda d: d[:3] == b"\xff\xd8\xff",
        ".jpeg": lambda d: d[:3] == b"\xff\xd8\xff",
        ".png": lambda d: d[:4] == b"\x89PNG",
        ".gif": lambda d: d[:3] == b"GIF8",
        ".webp": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP",
    }
    return firmas.get(ext, lambda d: False)(datos)


def guardar_audio(cid, nombre, datos):
    """Guarda el fichero de música y devuelve el nombre con el que se

    referencia desde la base (musica/<id>.<ext>)."""
    ext = os.path.splitext(nombre or "")[1].lower()
    if ext not in TIPOS_AUDIO:
        return None, "formato no admitido (%s)" % (ext or "sin extensión")
    if not _parece_audio(datos, ext):
        return None, "el contenido no parece un fichero de audio"
    os.makedirs(RUTA_MUSICA, exist_ok=True)
    archivo = "%s%s" % (cid, ext)
    with open(os.path.join(RUTA_MUSICA, archivo), "wb") as f:
        f.write(datos)
    return "musica/" + archivo, None


def guardar_caratura(cid, datos, nombre=""):
    ext = os.path.splitext(nombre or "")[1].lower() or ".jpg"
    if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
        return None, "la carátula debe ser JPG, PNG, GIF o WebP"
    if not _parece_imagen(datos, ext):
        return None, "el contenido no parece una imagen"
    os.makedirs(RUTA_CARATULAS, exist_ok=True)
    archivo = "%s%s" % (cid, ext)
    with open(os.path.join(RUTA_CARATULAS, archivo), "wb") as f:
        f.write(datos)
    return "musica/caratulas/" + archivo, None


def borrar_archivo_musica(rutarelativa):
    """Borra un fichero de musica/ por su ruta relativa (musica/xxx.mp3)."""
    if not rutarelativa or not rutarelativa.startswith("musica/"):
        return
    try:
        os.remove(os.path.join(DATOS, *rutarelativa.split("/")))
    except Exception:
        pass


def registrar_cancion(titulo, artista, album, duracion, archivo, portada=""):
    cid = "m_" + secrets.token_hex(6)
    _db(
        "INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
        "duracion, archivo, portada, anadido) VALUES (?,?,?,?,?,?,?,?)",
        (
            cid,
            titulo,
            artista or "",
            album or "",
            duracion or 0,
            archivo,
            portada or "",
            time.strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    return cid


def detectar_musica_nueva():
    """Registra la música que se haya copiado a datos/musica/ a mano.

    Sirve para cuando se traen los ficheros por FTP o por compartir ficheros
    en vez de subirlos desde el navegador. El nombre sigue el acuerdo

    "Artista - Título.mp3"; si no, se usa el nombre del fichero."""
    os.makedirs(RUTA_MUSICA, exist_ok=True)
    conocidos = {c["archivo"] for c in _db("SELECT archivo FROM canciones")}
    nuevas = []
    for nombre in sorted(os.listdir(RUTA_MUSICA)):
        ruta = os.path.join(RUTA_MUSICA, nombre)
        if not os.path.isfile(ruta):
            continue
        ext = os.path.splitext(nombre)[1].lower()
        if ext not in TIPOS_AUDIO:
            continue
        if "musica/" + nombre in conocidos:
            continue
        base = os.path.splitext(nombre)[0]
        artista, titulo = "", base
        if " - " in base:
            artista, titulo = base.split(" - ", 1)
        elif "—" in base:
            artista, titulo = base.split("—", 1)
        cid = registrar_cancion(
            titulo.strip() or base, artista.strip(), "", 0, "musica/" + nombre
        )
        nuevas.append({"id": cid, "titulo": titulo.strip() or base})
    return nuevas


def _letra_get(url):
    """GET con User-Agent propio (lrclib pide uno identificable)."""
    import urllib.request

    req = urllib.request.Request(
        url, headers={"User-Agent": "SoundDS/0.2 (letras familiares)"}
    )
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read().decode("utf-8"))


def _letra_norm(texto):
    """Normaliza un título o artista para comparar sin que estorben los
    adornos: acentos, "(Remasterizado)", "feat. X", "en vivo", signos…"""
    import unicodedata

    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.replace("\u00e7", "c").replace("\u00c7", "c")  # ç: NFKD no la toca
    t = t.replace("&", " y ")
    t = t.lower()
    import re as _re

    t = _re.sub(r"\(.*?\)|\[.*?\]|\{.*?\}", " ", t)  # (…), […], {…}
    t = _re.sub(r"\b(feat|ft|featuring)\b\.?", " ", t)
    t = _re.sub(r"[^a-z0-9 ]", " ", t)
    t = _re.sub(
        r"\b(remaster(ed|izado)?|version|en vivo|directo|live|radio edit|single version|album version)\b",
        " ",
        t,
    )
    return _re.sub(r"\s+", " ", t).strip()


def _letra_pareja(a, b):
    """Parecido 0..1 entre dos textos ya normalizados."""
    a, b = _letra_norm(a), _letra_norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.85
    pa, pb = set(a.split()), set(b.split())
    if not pa or not pb:
        return 0.0
    return len(pa & pb) / float(max(len(pa), len(pb)))


def letra_internet(titulo, artista, duracion):
    """Busca la letra sincronizada en lrclib.net (libre y sin clave).

    Solo se envían título, artista y duración: ni el usuario ni su correo
    salen de este servidor. Si no hay red o no la encuentra, devuelve None
    y la canción sigue sin letra, que no es un error.

    Devolver una letra de OTRA canción es peor que no devolver nada: la
    segunda búsqueda puntúa cada resultado (título, artista y duración) y
    solo acepta uno que parezca de verdad esta canción."""
    import urllib.parse

    # 1) vía exacta: lrclib compara él mismo título, artista y duración
    try:
        q = urllib.parse.urlencode(
            {
                "track_name": titulo,
                "artist_name": artista or "",
                "duration": int(round(duracion or 0)),
            }
        )
        d = _letra_get("https://lrclib.net/api/get?" + q)
        if isinstance(d, dict) and d.get("syncedLyrics"):
            return d["syncedLyrics"]
    except Exception:
        pass

    # 2) búsqueda variada: se prueban varias formas de escribir la canción
    #    (a veces sobra el "feat.", a veces falta el artista) y cada
    #    resultado se puntúa antes de aceptarlo.
    variantes = []
    for q_txt in (
        "%s %s" % (titulo, artista or ""),
        titulo,
        "%s %s" % (artista or "", titulo),
    ):
        q_txt = (q_txt or "").strip()
        if q_txt and q_txt not in variantes:
            variantes.append(q_txt)

    mejor = None  # (puntos, sincronizada, letra)
    for q_txt in variantes:
        try:
            q = urllib.parse.urlencode({"q": q_txt})
            filas = _letra_get("https://lrclib.net/api/search?" + q)
        except Exception as e:
            print("[SoundDS] busqueda de letra fallida: %s" % e)
            continue
        if not isinstance(filas, list):
            continue
        for f in filas:
            puntos = _letra_puntuar(f, titulo, artista, duracion)
            if puntos is None:
                continue  # no parece esta cancion
            letra = f.get("syncedLyrics") or f.get("plainLyrics")
            if not letra:
                continue
            clave = (puntos, 1 if f.get("syncedLyrics") else 0)
            if mejor is None or clave > mejor[0]:
                mejor = (clave, letra)
        # cortocircuito solo con coincidencia total (título, artista) Y
        # duración confirmada: si no, se siguen probando variantes por si
        # alguna encuentra la de verdad en vez de una versión parecida
        if mejor is not None and mejor[0][0] >= 1.2:
            break
    # 3) Segunda fuente, solo para letra SIN sincronizar: lyrics.ovh. No da
    #    los tiempos, pero encontrar el texto ya es la mitad: con él, el
    #    navegador lo sincroniza con el sonido de la canción (alineación) y
    #    el karaoke funciona igual. No es una fuente peor: es el siguiente
    #    escalón cuando lrclib no tiene esta canción.
    if mejor is None and titulo:
        variantes2 = []
        for q in (
            "%s %s" % (artista or "", titulo),
            titulo,
            "%s %s" % (titulo, artista or ""),
        ):
            q = (q or "").strip()
            if q and q not in variantes2:
                variantes2.append(q)
        for q in variantes2:
            try:
                d = _letra_get(
                    "https://api.lyrics.ovh/v1/%s"
                    % urllib.parse.quote(q.replace("/", " "))
                )
                if isinstance(d, dict) and d.get("lyrics"):
                    mejor = ((0.1, 0), d["lyrics"])
                    break
            except Exception:
                continue
    return mejor[1] if mejor else None


def _letra_puntuar(f, titulo, artista, duracion):
    """Puntos de un resultado de lrclib, o None si no es esta canción.

    Acepta cuando el título y el artista parecen los nuestros (fuerte), o
    cuando la duración cuadra y el título también (por si el artista viene
    con otro nombre). Nunca acepta solo por el título: de ahí salen las
    letras de versiones y de canciones distintas."""
    est_t = _letra_pareja(titulo, f.get("trackName") or "")
    est_a = _letra_pareja(artista, f.get("artistName") or "")
    dur = f.get("duration")
    dur_ok = False
    if dur and duracion:
        try:
            dur_ok = abs(float(dur) - float(duracion)) <= 3
        except (TypeError, ValueError):
            dur_ok = False
    fuerte = est_t >= 0.8 and est_a >= 0.7
    con_duracion = dur_ok and est_t >= 0.6 and est_a >= 0.5
    if not (fuerte or con_duracion):
        return None
    # tope 1.2: el bonus de duración debe poder desempatar por encima
    # de un título y artista perfectos sin duración confirmada
    return round(min(1.2, est_t * 0.6 + est_a * 0.4 + (0.2 if dur_ok else 0)), 3)


# ------------------------------------------------------------------ sesiones
def crear_sesion(usuario_id):
    token = secrets.token_urlsafe(32)
    # Las caducadas no valen para nada y la tabla no debe crecer sin fin.
    _db("DELETE FROM sesiones WHERE expira_en<=?", (_ahora(),))
    _db(
        "INSERT INTO sesiones (token_hash, usuario_id, expira_en) VALUES (?,?,?)",
        (hashlib.sha256(token.encode()).hexdigest(), usuario_id, _ahora() + TTL_SESION),
    )
    return token


def borrar_sesion(token):
    """Cierra la sesión de verdad. Borrar la cookie en el navegador NO basta:
    el token seguiría siendo válido para quien lo hubiera copiado."""
    if not token:
        return
    _db(
        "DELETE FROM sesiones WHERE token_hash=?",
        (hashlib.sha256(token.encode()).hexdigest(),),
    )


def usuario_por_sesion(token):
    if not token:
        return None
    filas = _db(
        "SELECT usuario_id FROM sesiones WHERE token_hash=? AND expira_en>?",
        (hashlib.sha256(token.encode()).hexdigest(), _ahora()),
    )
    if not filas:
        return None
    u = usuario_por_id(filas[0]["usuario_id"])
    if u and _prueba_vencida(u):
        return None  # prueba vencida: la sesión no vale
    return u


# --------------------------------------------------- códigos de recuperación
# --------------------------------------------------- límite de intentos
# Fuerza bruta: sin límite, una clave familiar corta se prueba miles de
# veces por minuto. Con esto: 5 fallos (usuario+IP) y espera creciente
# 1, 5, 15 minutos. Acertar pone el contador a cero (Albert, 21/12/2026).
_INTENTOS_ENTRADA = {}
_ESPERAS_ENTRADA = (60, 300, 900)


def _espera_entrada(clave):
    fila = _INTENTOS_ENTRADA.get(clave)
    if not fila:
        return 0
    return max(0, int(fila[1] - time.time()))


def _fallo_entrada(clave):
    ahora = time.time()
    n, _hasta = _INTENTOS_ENTRADA.get(clave, (0, 0))
    n += 1
    if n >= 5:
        espera = _ESPERAS_ENTRADA[min(n - 5, len(_ESPERAS_ENTRADA) - 1)]
        _INTENTOS_ENTRADA[clave] = (n, ahora + espera)
        return espera
    _INTENTOS_ENTRADA[clave] = (n, 0)
    return 0


def _acierto_entrada(clave):
    _INTENTOS_ENTRADA.pop(clave, None)


# --------------------------------------------------- entrar a la tele amb codi
# Teclejar la contrasenya amb el comandament webOS falla (Albert, 24/12/2026:
# clau bé, 401 igual). Alternativa: la tele mostra un codi de 6 dígits i la
# persona, ja dins des del mòbil, l'aprova a /tv-codi.html. Codi d'un sol ús,
# 10 minuts, en memòria (reiniciar el servei els esborra, i no passa res).
_CODIS_TV = {}
_CODI_TV_TTL = 600


def _codi_tv_crear():
    ara = time.time()
    for c in [c for c, f in _CODIS_TV.items() if f["expira"] <= ara]:
        _CODIS_TV.pop(c, None)
    while True:
        codi = "".join(secrets.choice(string.digits) for _ in range(6))
        if codi not in _CODIS_TV:
            break
    ident = secrets.token_urlsafe(16)
    _CODIS_TV[codi] = {"id": ident, "expira": ara + _CODI_TV_TTL,
                       "usuario_id": None}
    return codi, ident


def _codi_tv_aprova(codi, usuario_id):
    fila = _CODIS_TV.get(str(codi or "").strip())
    if not fila or fila["expira"] <= time.time() or fila["usuario_id"]:
        return False
    fila["usuario_id"] = usuario_id
    return True


def _codi_tv_estat(ident):
    """None si no existeix/caducat; usuario_id (pot ser None=pendent) si viu.
    En consumir-lo s'esborra: un sol ús."""
    for codi, fila in list(_CODIS_TV.items()):
        if fila["id"] == ident:
            if fila["expira"] <= time.time():
                _CODIS_TV.pop(codi, None)
                return None
            if fila["usuario_id"]:
                _CODIS_TV.pop(codi, None)
            return fila["usuario_id"] or ""
    return None


def emitir_codigo(email):
    """Código de un solo uso. Se guarda su HASH, nunca el código en claro."""
    codigo = "".join(secrets.choice(string.digits) for _ in range(6))
    d = _leer_json(RUTA_RECUP, {})
    d[email.lower()] = {
        "hash": hashlib.sha256(codigo.encode()).hexdigest(),
        "expira": _ahora() + TTL_CODIGO,
        "usos": 0,
    }
    _escribir_json(RUTA_RECUP, d)
    return codigo


def validar_codigo(email, codigo):
    d = _leer_json(RUTA_RECUP, {})
    fila = d.get(email.lower())
    if not fila or fila["expira"] < _ahora():
        return False
    if hmac.compare_digest(
        fila["hash"], hashlib.sha256(codigo.encode()).hexdigest()
    ):
        return True
    # 5 intentos y el código muere: 6 dígitos sin límite se aciertan
    # probando (21/12/2026).
    fila["usos"] = int(fila.get("usos") or 0) + 1
    if fila["usos"] >= 5:
        d.pop(email.lower(), None)
    _escribir_json(RUTA_RECUP, d)
    return False


def consumir_codigo(email):
    d = _leer_json(RUTA_RECUP, {})
    d.pop(email.lower(), None)
    _escribir_json(RUTA_RECUP, d)


# ================================================================== SERVIDOR
def _host_privado(url):
    """Anti-SSRF: nadie use este paso para alcanzar la red interna.

    Es la misma idea que usa el importador de SkateDS (`_host_permitido_importador`)."""
    import socket

    try:
        host = urlparse(url).hostname or ""
    except Exception:
        return True
    if not host or host in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return True
    try:
        ip = socket.gethostbyname(host)
    except Exception:
        return True
    return (
        ip.startswith("10.")
        or ip.startswith("192.168.")
        or ip.startswith("169.254.")
        or ip.startswith("127.")
        or (ip.startswith("172.") and 16 <= int(ip.split(".")[1]) <= 31)
    )


def _quitar_timeout_lectura(f):
    """La transmisión de audio NO debe caducar nunca.

    Con `timeout=30` en la conexión, la LECTURA también caducaba: si el
    navegador dejaba de leer un rato —que es exactamente lo que pasa al
    bloquear la pantalla del móvil, porque la página se congela—, nosotros
    parábamos de leer de la fuente, el caudal se cortaba y a los 30 segundos
    la respuesta moría: la canción se PARABA DEL TODO (incidencia del
    29/11/2026, iPhone y Android). Ahora la lectura espera lo que haga
    falta y la transmisión se reanuda sola al desbloquear."""
    obj = f
    for _ in range(6):
        sock = getattr(obj, "_sock", None)
        if sock is not None:
            try:
                sock.settimeout(None)
            except Exception:
                pass
            return
        obj = getattr(obj, "fp", None)
        if obj is None:
            obj = getattr(obj, "raw", None)
        if obj is None:
            return


def _canciones_de(u):
    """La biblioteca que ve esta cuenta: la suya y la de la casa.

    La misma regla que usa /api/biblioteca, para que los descubrimientos no
    puedan enseñar de más (cada uno ve lo suyo)."""
    if not u:
        return [
            dict(f)
            for f in _db(
                "SELECT * FROM canciones WHERE usuario_id IS NULL ORDER BY titulo"
            )
        ]
    return [
        dict(f)
        for f in _db(
            "SELECT * FROM canciones WHERE usuario_id=? OR usuario_id "
            "IS NULL ORDER BY titulo",
            (u["id"],),
        )
    ]


_ASUNTO_BIENVENIDA = {
    "es": "🎧 Bienvenido a SoundDS: pon el icono en tu móvil y empieza a escuchar",
    "ca": "🎧 Benvingut a SoundDS: posa la icona al mòbil i comença a escoltar",
}

# El correo de bienvenida: el que Albert aprobó el 01/12/2026 (docs/
# correo-bienvenida.md). Lleva el icono en Android e iPhone, lo que hace la
# app, y —desde el 02/12/2026— los datos de entrada con la contraseña
# PROVISIONAL que pone quien acepta, avisando de que hay que cambiarla.
_TEXTO_BIENVENIDA = {
    "es": """¡Hola! 👋

Bienvenido a SoundDS: tu música, la de tu casa y la de internet, sin anuncios y sin pagar nada. Funciona en el móvil, en la tableta y en el ordenador, en castellano y en catalán.

Tus datos de entrada
Usuario: {usuario}
Contraseña provisional: {clave}
Cámbiala cuando entres (Ajustes → Contraseña): es tuya y nadie más la debe saber.

📲 EL ICONO EN LA PANTALLA DE INICIO (1 minuto)

SoundDS es una app de verdad, pero no se baja de ninguna tienda: se instala desde el navegador. Abre esta dirección:

   {url}

📱 SI TIENES UN ANDROID (Samsung, Xiaomi, Motorola…)
1. Ábrela con Chrome.
2. Toca los tres puntos ⋮ de arriba a la derecha.
3. Toca «Añadir a pantalla de inicio» (o «Instalar aplicación»).
4. Confirma con «Añadir».

🍎 SI TIENES UN IPHONE O UN IPAD
1. Ábrela con Safari (con Chrome en el iPhone no se puede).
2. Toca el botón de compartir: el cuadrado con la flecha hacia arriba, abajo en el centro.
3. Baja y toca «Añadir a pantalla de inicio».
4. Toca «Añadir», arriba a la derecha.

Instalada se abre a pantalla completa, como cualquier app, y sigue sonando aunque bloquees el móvil.

🎵 LO QUE PUEDES HACER

• 🎧 Escuchar: tu biblioteca, tus listas, tus favoritos y la cola.
• ▶️ Modo Disco: cinco vistas (la carátula derritiéndose, un cubo 3D, lava, la rueda del tiempo y el cassette). Toca dentro para cambiar.
• 🎤 Karaoke con puntuación: cantas y te dice cómo has afinado. Tu mejor nota se guarda y hay ranking de la casa.
• 🎚️ Ecualizador de 10 bandas, con ajustes ya hechos y el tuyo propio.
• 📻 Radio infinita de un artista y canciones parecidas a la que suena.
• 🔎 Buscador: busca, o pega un enlace de Spotify, YouTube o Deezer.
• 🎼 «¿Qué suena?»: la app escucha lo que suena y te dice qué es.
• ⏱️ Seguir escuchando donde lo dejaste y descargas para ir sin conexión.
• 📊 Resumen musical, descubrimientos y listas que se renuevan cada lunes.
• 🌐 Gratis: 0 €, sin tarjeta y sin anuncios. En castellano y en catalán.

Tu cuenta empieza con {dias} días de prueba. Si quieres seguir pasado ese tiempo, escríbenos y te lo contamos.

Un saludo,
El equipo de SoundDS
Tu música, tus reglas. 🎵""",
    "ca": """Hola! 👋

Benvingut a SoundDS: la teva música, la de casa i la d'internet, sense anuncis i sense pagar res. Funciona al mòvil, a la tauleta i a l'ordinador, en castellà i en català.

Les teves dades d'entrada
Usuari: {usuario}
Contrasenya provisional: {clave}
Canvia-la quan entris (Ajustos → Contrasenya): és teva i ningú més l'ha de saber.

📲 LA ICONA A LA PANTALLA D'INICI (1 minut)

SoundDS és una app de debò, però no es baixa de cap botiga: s'instal·la des del navegador. Obre aquesta adreça:

   {url}

📱 SI TENS UN ANDROID (Samsung, Xiaomi, Motorola…)
1. Obre-la amb Chrome.
2. Toca els tres punts ⋮ de dalt a la dreta.
3. Toca «Afegeix a la pantalla d'inici» (o «Instal·la l'aplicació»).
4. Confirma amb «Afegeix».

🍎 SI TENS UN IPHONE O UN IPAD
1. Obre-la amb Safari (amb Chrome a l'iPhone no es pot).
2. Toca el botó de compartir: el quadrat amb la fletxa cap amunt, a baix al centre.
3. Baixa i toca «Afegeix a la pantalla d'inici».
4. Toca «Afegeix», a dalt a la dreta.

🎵 QUÈ POTS FER

• 🎧 Escoltar: la teva biblioteca, les teves llistes, els teus favorits i la cua.
• ▶️ Mode Disc: cinc vistes (la caràtula fent-se fon, un cub 3D, lava, la roda del temps i el cassette). Toca dins per canviar.
• 🎤 Karaoke amb puntuació: cantes i et diu com has afinat. La teva millor nota es guarda i hi ha rànquing de casa.
• 🎚️ Ecualitzador de 10 bandes, amb ajustos ja fets i el teu propi.
• 📻 Ràdio infinita d'un artista i cançons semblants.
• 🔎 Cercador: cerca, o enganxa un enllaç de Spotify, YouTube o Deezer.
• ⏱️ Seguir escoltant on ho havies deixat i baixades per anar sense connexió.
• 🌐 Gratis: 0 €, sense targeta i sense anuncis.

El teu compte comença amb {dias} dies de prova.

Una salutació,
L'equip de SoundDS
La teva música, les teves regles. 🎵""",
}

_CONTACTO_ADMIN = "detect.studio.pro@gmail.com"

# Denegación: formal pero desenfadada, y SIN pie de baja (no es un aviso de la
# app: es la respuesta a una persona que ha pedido entrar). Texto que pidió
# Albert el 02/12/2026.
_ASUNTO_DENEGACION = {
    "es": "SoundDS — tu solicitud de ingreso",
    "ca": "SoundDS — la teva sol·licitud d'ingrés",
}
_TEXTO_DENEGACION = {
    "es": """Hola.

Lo sentimos mucho, pero por políticas de seguridad tu solicitud de ingreso a SoundDS no ha sido aceptada en esta ocasión.

No es nada personal: SoundDS es una app de casa y el acceso se abre cuenta a cuenta. Si crees que es un error, o simplemente quieres saber más, contesta a este correo o escribe a {contacto}: te respondemos y te lo explicamos con calma.

Gracias por tu interés.

Un saludo,
El equipo de SoundDS""",
    "ca": """Hola.

Ho sentim molt, però per polítiques de seguretat la teva sol·licitud d'ingrés a SoundDS no ha estat acceptada en aquesta ocasió.

No res personal: SoundDS és una app de casa i l'accés s'obre compte a compte. Si creus que és un error, o simplemente vols saber-ne més, contesta a aquest correu o escriu a {contacto}: et responem i t'ho expliquem amb calma.

Gràcies pel teu interès.

Una salutació,
L'equip de SoundDS""",
}


def _correo_bienvenida(destino, nombre, dias, idioma="es", clave=""):
    """El correo de bienvenida, en el idioma que eligió quien pidió entrar.

    Lleva el usuario, la CONTRASEÑA PROVISIONAL y el aviso de cambiarla
    (Albert, 02/12/2026: «darles la contraseña provisional que les pongo y
    decirles que la tienen que cambiar»)."""
    if idioma not in ("es", "ca"):
        idioma = "es"
    texto = (
        _TEXTO_BIENVENIDA[idioma]
        .replace("{url}", "https://soundds.duckdns.org")
        .replace("{dias}", str(dias))
        .replace("{usuario}", nombre or "")
        .replace("{clave}", clave or "")
    )
    return _ASUNTO_BIENVENIDA[idioma], texto


def _correo_denegacion(destino, nombre):
    idioma = "es"
    texto = _TEXTO_DENEGACION[idioma].replace("{contacto}", _CONTACTO_ADMIN)
    return _ASUNTO_DENEGACION[idioma], texto


class Manejador(http.server.SimpleHTTPRequestHandler):
    server_version = "SoundDS/" + version()
    protocol_version = "HTTP/1.1"
    # Sin esto, un .m4a se sirve como «audio/mp4a-latm» y algunos
    # reproductores (la tele) lo rechazan. El SVG tampoco venía bien.
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".m4a": "audio/mp4",
        ".mp3": "audio/mpeg",
        ".svg": "image/svg+xml",
    }

    def log_message(self, fmt, *args):
        sys.stderr.write("[SoundDS] %s\n" % (fmt % args))

    def end_headers(self):
        """HTML y JS sin caché del navegador.

        Sin esto, una corrección en la interfaz no se ve hasta que el
        navegador decide revalidar, y parecía que el cambio no se había
        aplicado. Las imágenes y el audio sí se cachean."""
        ruta = urlparse(self.path).path
        # Las hojas de estilos entran aquí también: con .css cacheado «por
        # ahora sí, por ahora no», un cambio de color se ve a veces y a veces
        # no según la caché que tenga cada navegador.
        # /tv es la ruta exacta que abre la APK de la tele (sin extensión):
        # sin este caso, el WebView de la tele se quedaba con la copia
        # guardada y «0 cambios» tras cada despliegue (Albert, 17/12/2026).
        if ruta.endswith((".js", ".html", ".css", ".webmanifest")) or ruta in (
            "/",
            "/sw.js",
            "/tv",
            "/version.txt",
        ):
            # Con ?v=versión la dirección cambia en cada despliegue: se
            # puede cachear para siempre y la siguiente obertura no baja
            # nada. Sin versión (HTML, sw.js) se revalida siempre.
            if "v=" in urlparse(self.path).query and ruta.endswith(
                (".js", ".css", ".webmanifest")
            ):
                self.send_header(
                    "Cache-Control", "public, max-age=31536000, immutable")
            else:
                self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "same-origin")
        super().end_headers()

    # --------------------------------------------- utilidades de respuesta
    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self._cookie_sesion()
        self.end_headers()
        try:
            self.wfile.write(cuerpo)
        except Exception:
            pass

    _cookie = None

    def _cookie_sesion(self):
        if self._cookie:
            self.send_header("Set-Cookie", self._cookie)
            self._cookie = None

    def _token(self):
        c = http.cookies.SimpleCookie()
        try:
            c.load(self.headers.get("Cookie") or "")
        except Exception:
            pass
        if "soundds_sesion" in c:
            return c["soundds_sesion"].value
        # Alternativa: header X-Sesion con el token (OAuth externo cuando el
        # navegador no guarda la cookie del redirect de Google/Microsoft).
        h = (self.headers.get("X-Sesion") or "").strip()
        return h or None

    def _usuario(self):
        return usuario_por_sesion(self._token())

    def _leer_cuerpo(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return {}
        if n <= 0 or n > MAX_CUERPO:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def _caratula(self, con_sesion=True):
        """Pasa la caratula de la fuente al navegador TAL CUAL.

        La portada se manda al reproductor del sistema (pantalla de bloqueo,
        Isla Dinamica, coche). Tiene que ser una direccion DE ESTE SERVIDOR:
        si es una direccion de internet cualquiera, iPhone intenta abrirla y se
        va a otra app en lugar de volver a SoundDS (incidencia del 29/11/2026,
        vista en dos iPhone distintos). Aqui se trae la de la fuente y se sirve
        como nuestra: misma portada, direccion propia.

        con_sesion=False (para el tema Camaleón): sin sesión y con CORS, para
        que el lienzo del navegador pueda leer los píxeles y sacar el color
        dominante. Solo acepta https y descarta hosts privados."""
        if con_sesion:
            u = self._usuario()
            if not u:
                self._json({"ok": False, "error": "sesion no valida"}, 401)
                return
        q = parse_qs(urlparse(self.path).query)
        # "url" lo usa el proxy del reproductor del sistema; "u" el del tema
        # Camaleón (misma puerta, dos llamantes).
        url = (q.get("url") or q.get("u") or [""])[0]
        if not url.startswith("https://") or _host_privado(url):
            self._json({"ok": False, "error": "direccion no permitida"}, 403)
            return
        import urllib.request

        cab = {"User-Agent": "Mozilla/5.0 (SoundDS; uso familiar privado)"}
        try:
            f = urllib.request.urlopen(
                urllib.request.Request(url, headers=cab), timeout=20
            )
        except Exception:
            self._json({"ok": False, "error": "la fuente no ha respondido"}, 502)
            return
        try:
            with f:
                datos = f.read(4 * 1024 * 1024)  # 4 MB: de sobra
                tipo = f.headers.get("Content-Type") or "image/jpeg"
                if not tipo.startswith("image/"):
                    tipo = "image/jpeg"
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                # CORS abierto: el tema Camaleón lee la portada con un lienzo
                # para sacar el color dominante. Sin esta cabecera, el
                # navegador la marca «contaminada» y el color no sale.
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cache-Control", "private, max-age=86400")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                try:
                    self.wfile.write(datos)
                except Exception:
                    pass
        except Exception:
            pass

    def _audio_remoto(self):
        """Pasa el audio de la fuente al navegador TAL CUAL, con rangos.

        El navegador pide bytes concretos (Range) y aquí se le piden los
        mismos a la fuente: la reproducción es progresiva de verdad, se puede
        avanzar y retroceder, y no se descarga el fichero entero. Además la
        dirección real de la fuente no sale nunca al cliente."""
        u = self._usuario()
        if not u:
            self._json({"ok": False, "error": "sesión no válida"}, 401)
            return
        q = parse_qs(urlparse(self.path).query)
        url = (q.get("url") or [""])[0]
        # La dirección de casa (Pi por tailnet, http) es la ÚNICA privada
        # permitida, y solo si es exactamente la configurada + /audio:
        # el token lo pone este proxy, nunca viaja al cliente (22/12/2026).
        _cfg_casa = config_leer()
        _url_casa = (_cfg_casa.get("resolvedor_casa_url") or "").strip().rstrip("/")
        es_de_casa = bool(_url_casa) and url.startswith(_url_casa + "/audio?")
        if not es_de_casa and (
            not url.startswith("https://") or _host_privado(url)
        ):
            self._json({"ok": False, "error": "dirección no permitida"}, 403)
            return
        import urllib.request

        cab = {"User-Agent": "Mozilla/5.0 (SoundDS; uso familiar privado)"}
        if es_de_casa:
            cab["X-Token"] = (
                _cfg_casa.get("resolvedor_casa_token") or ""
            ).strip()
        rango = self.headers.get("Range")
        if rango:
            cab["Range"] = rango
        for clave, param in (("Referer", "referer"), ("Origin", "origen")):
            if (q.get(param) or [""])[0]:
                cab[clave] = q[param][0]
        # El tipo que el cliente espera: si la fuente dice «video/…» (pasa con
        # los MP4 mezclados de YouTube) se usa el que indicó el resolvedor,
        # que es el de la pista de audio. Si no se pasa, el de la fuente.
        mime_querido = (q.get("mime") or [""])[0]
        # Las fuentes (sobre todo YouTube) rechazan peticiones sueltas con un
        # 403 de vez en cuando, y una sola negra dejaba la canción muda sin
        # explicación. Se reintenta un par de veces antes de darse por vencido
        # (incidencia del 29/11/2026: «Error d'audio…» y la canción no sonaba).
        # Si el rechazo es 403, la dirección está CADUCADA (YouTube la firma
        # con caducidad): se tira de la caché la ficha, se vuelve a resolver y
        # se prueba con la dirección fresca (12/12/2026: «no arranca ni
        # reproduce nada» — el navegador recibía 403 y el audio salía mudo).
        ultimo_error = None
        f = None
        re_resoluciones = 0  # máximo 2 por canción: sin bucles (22/12/2026)
        for intento in range(6):
            try:
                req = urllib.request.Request(url, headers=cab)
                f = urllib.request.urlopen(req, timeout=10)  # 30 s por intento = arranque eterno (21/12/2026)
                break
            except Exception as e:
                ultimo_error = e
                f = None
                if "403" in str(e) and re_resoluciones < 2:
                    # Las DOS cachés fuera (la de fuentes y la del servidor):
                    # si solo cae una, la otra sigue sirviendo la dirección
                    # mala en la siguiente petición.
                    ficha_vieja = fuentes.rechazo_de_audio(url)
                    ficha_srv = _invalidar_url_audio(url)
                    ficha_vieja = ficha_vieja or ficha_srv
                    # Y si ninguna de las dos la recuerda (ya se invalidó en
                    # un intento anterior o pasó el TTL de 10 min), la memoria
                    # larga dirección→ficha: sin ella el navegador seguía
                    # recibiendo 502 en cada tramo y la canción salía muda
                    # (17/12/2026: 194 × 403 y solo 16 re-resueltas).
                    ficha_vieja = ficha_vieja or _ficha_de_url(url)
                    if ficha_vieja:
                        # 22/12/2026 (BODYPAINTING): re-resolver SOLO en
                        # local daba otra dirección distinta pero muerta
                        # (403) y la casa nunca entraba. Ahora casa primero
                        # (sirve ella el audio por /audio) y, si no, cadena
                        # completa. Máximo 2 re-resoluciones por canción.
                        re_resoluciones += 1
                        nueva = _re_resolver_tras_403(ficha_vieja, url)
                        if nueva:
                            print(
                                "[audio-remoto] dirección caducada: "
                                "se vuelve a resolver (%s)"
                                % str(ficha_vieja.get("titulo") or "")[:50],
                                flush=True,
                            )
                            _apuntar_url_ficha(nueva["url"], ficha_vieja)
                            url = nueva["url"]
                            if _url_casa and url.startswith(
                                _url_casa + "/audio?"
                            ):
                                cab["X-Token"] = (
                                    _cfg_casa.get("resolvedor_casa_token")
                                    or ""
                                ).strip()
                            continue
                    break
                if intento < 2:
                    time.sleep(0.4 * (intento + 1))
        if f is None:
            print(
                "[audio-remoto] la fuente ha rechazado %s…: %s"
                % (url[:60], str(ultimo_error)[:160]),
                flush=True,
            )
            try:
                self._json(
                    {
                        "ok": False,
                        "error": "la fuente no ha respondido: %s"
                        % str(ultimo_error)[:120],
                    },
                    502,
                )
            except Exception:
                pass
            return
        _quitar_timeout_lectura(f)
        try:
            with f:
                self.send_response(f.status)
                tipo_fuente = f.headers.get("Content-Type") or ""
                if tipo_fuente.startswith("video/") and mime_querido:
                    tipo_fuente = mime_querido
                self.send_header("Content-Type", tipo_fuente or "audio/mp4")
                for h in ("Content-Length", "Content-Range", "Accept-Ranges"):
                    if f.headers.get(h):
                        self.send_header(h, f.headers[h])
                self.end_headers()
                while True:
                    bloque = f.read(65536)
                    if not bloque:
                        break
                    self.wfile.write(bloque)
        except Exception as e:
            # Si el cliente se ha ido (ha dado a «siguiente»), no hay a quién
            # responder y no es un fallo: se calla.
            try:
                self._json(
                    {
                        "ok": False,
                        "error": "la fuente no ha respondido: %s" % str(e)[:120],
                    },
                    502,
                )
            except Exception:
                pass

    def _leer_bytes(self, limite):
        """Cuerpo en crudo (subida de música y carátulas). Devuelve None si

        viene vacío o pasa del límite, para no llenar el disco sin querer.

        Si pasa del límite se cierra la conexión: el cuerpo sin leer dejaría

        la siguiente petición leída de más."""
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if n <= 0 or n > limite:
            self.close_connection = True
            return None
        try:
            return self.rfile.read(n)
        except Exception:
            return None

    # ------------------------------------------------------------- HTTP
    def _servir_con_version(self, nombre, tipo):
        """Sirve un fichero estático sustituyendo __VERSION__ por la versión
        que está corriendo. Se usa para index.html y sw.js: que el contenido
        dependa de la versión es lo que obliga al navegador a bajarlos de
        nuevo cuando hay una versión nueva (si no, serviría su copia vieja)."""
        try:
            with open(os.path.join(BASE, nombre), "rb") as f:
                datos = f.read()
        except Exception:
            self.send_error(404, "no encontrado")
            return
        datos = datos.replace(b"__VERSION__", VERSION_ACTUAL.encode("utf-8"))
        # Sin caché: que el navegador compruebe siempre cuál es la última.
        # El `Cache-Control` lo pone `end_headers` (estos ficheros son .html,
        # .js o .webmanifest, todos en su lista): ponerlo aquí dos veces
        # salía la cabecera duplicada.
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def _texto(self, texto, tipo):
        """Sirve un texto fijo (robots.txt, sitemap.xml) tal cual."""
        datos = texto.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        ruta = urlparse(self.path).path
        self._ruta = ruta
        if ruta.startswith("/api/"):
            if ruta == "/api/audio-remoto":
                self._audio_remoto()
                return
            if ruta == "/api/caratula":
                self._caratula()
                return
            if ruta == "/api/caratula-remota":
                self._caratula(con_sesion=False)
                return
            self._api(ruta, {})
            return

        # El índice y el service worker llevan el número de versión escrito
        # dentro. Gracias a eso cambian en cada versión y el navegador se
        # descarga el JavaScript nuevo en lugar de seguir sirviendo el que
        # tiene guardado en caché.
        if ruta in ("/", "/index.html"):
            self._servir_con_version("index.html", "text/html; charset=utf-8")
            return
        if ruta == "/sw.js":
            self._servir_con_version("sw.js", "text/javascript; charset=utf-8")
            return
        # ---- buscadores: robots.txt y sitemap.xml ----
        if ruta == "/tv":
            # La tele (Fire TV / Android TV / cualquier navegador): sin
            # sesión, solo pide el código de instalación de la APK y
            # arranca la descarga. Fase 2 de «Ver en…» (15/12/2026).
            self._servir_con_version("tv.html", "text/html; charset=utf-8")
            return
        # La app es privada, pero su puerta (info.html) SÍ es pública y debe
        # encontrarse bien. El robots SOLO deja pasar lo que es de todos: la
        # app en sí (/, /js, /css) queda fuera, porque sin cuenta no hay nada
        # que mirar y así los buscadores no pierden tiempo ni ensucian las
        # estadísticas con rastreos de páginas de acceso.
        if ruta == "/robots.txt":
            self._texto(
                "User-agent: *\n"
                "Allow: /info.html$\n"
                "Allow: /img/portada-1200.png$\n"
                "Disallow: /\n"
                "\n"
                "Sitemap: https://soundds.duckdns.org/sitemap.xml\n",
                "text/plain; charset=utf-8",
            )
            return
        if ruta == "/sitemap.xml":
            self._texto(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                "  <url>\n"
                "    <loc>https://soundds.duckdns.org/info.html</loc>\n"
                "    <lastmod>%s</lastmod>\n"
                "    <changefreq>monthly</changefreq>\n"
                "    <priority>1.0</priority>\n"
                "  </url>\n"
                "  <url>\n"
                "    <loc>https://soundds.duckdns.org/img/portada-1200.png</loc>\n"
                "    <lastmod>%s</lastmod>\n"
                "    <changefreq>yearly</changefreq>\n"
                "    <priority>0.3</priority>\n"
                "  </url>\n"
                "</urlset>\n" % (time.strftime("%Y-%m-%d"), time.strftime("%Y-%m-%d")),
                "application/xml; charset=utf-8",
            )
            return
        # Los JS de la app llevan dentro imports escritos con ?v=__VERSION__
        # (app.js con i18n.js y compañía; los módulos que se importan entre
        # sí, igual): sustituirlo aquí hace que en cada versión esos imports
        # pidan los ficheros NUEVOS. Si salieran de la caché con los imports
        # viejos, el navegador seguiría usando ficheros antiguos aunque el
        # servidor ya tenga los nuevos: los textos «sin traducir» que veía la
        # familia venían de ahí. Sirve para CUALQUIER js de la carpeta, no
        # solo app.js (04/12/2026: el visor del «Wrapped» importa su motor).
        if ruta.startswith("/js/") and ruta.endswith(".js"):
            self._servir_con_version(ruta[len("/") :], "text/javascript; charset=utf-8")
            return
        # El manifiesto lleva dentro los iconos con ?v=__VERSION__: sin
        # sustituirlo, el sistema operativo vería siempre la misma URL de
        # icono y no lo renovaría al actualizar la app.
        if ruta == "/manifest.webmanifest":
            self._servir_con_version(
                "manifest.webmanifest", "application/manifest+json; charset=utf-8"
            )
            return
        # La página de baja lleva el logotipo animado con ?v=__VERSION__: se
        # sirve por aquí (y no como fichero suelto) para que la versión se
        # sustituya y el GIF se renueve al actualizar la app.
        if ruta == "/correo-baja.html":
            self._servir_con_version("correo-baja.html", "text/html; charset=utf-8")
            return
        if ruta == "/lista-aceptar.html":
            self._servir_con_version("lista-aceptar.html", "text/html; charset=utf-8")
            return
        if ruta_protegida(ruta):
            self._json({"error": "no disponible"}, 403)
            return
        # La música y las carátulas subidas viven en datos/musica, que NUNCA
        # se sirve como /datos: tienen su propia dirección /musica/ con el
        # nombre del fichero (un identificador aleatorio), así no se puede
        # adivinar dónde están las credenciales.
        if ruta.startswith("/musica/"):
            # Solo con sesión (auditoría 21/12/2026): el enlace suelto ya no
            # descarga la música subida por la familia.
            if not self._usuario():
                self._json({"error": "sesión no válida"}, 401)
                return
            rel = _nombre_seguro(unquote(urlparse(self.path).path)[len("/musica/") :])
            archivo = os.path.join(RUTA_MUSICA, rel)
            if not os.path.isfile(archivo):
                self._json({"error": "no encontrado"}, 404)
                return
            ext = os.path.splitext(archivo)[1].lower()
            tipo = TIPOS_AUDIO.get(ext) or (
                "image/png"
                if ext == ".png"
                else "image/jpeg"
                if ext in (".jpg", ".jpeg")
                else "application/octet-stream"
            )
            try:
                tamaño = os.path.getsize(archivo)
                # Rangos (21/12/2026): sin ellos el navegador bajaba el
                # fichero ENTERO para arrancar o saltar, y una subida grande
                # tardaba decenas de segundos en sonar.
                desde, hasta = 0, tamaño - 1
                rango = (self.headers.get("Range") or "").strip()
                parcial = False
                if rango.startswith("bytes=") and "," not in rango:
                    trozo = rango[6:].split("-", 1)
                    try:
                        if trozo[0]:
                            desde = int(trozo[0])
                        if len(trozo) > 1 and trozo[1]:
                            hasta = min(int(trozo[1]), tamaño - 1)
                        parcial = 0 <= desde <= hasta
                    except ValueError:
                        parcial = False
                if rango and not parcial:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % tamaño)
                    self.end_headers()
                    return
                with open(archivo, "rb") as f:
                    f.seek(desde)
                    quedan = hasta - desde + 1
                    self.send_response(206 if parcial else 200)
                    self.send_header("Content-Type", tipo)
                    self.send_header("Content-Length", str(quedan))
                    self.send_header("Accept-Ranges", "bytes")
                    if parcial:
                        self.send_header(
                            "Content-Range",
                            "bytes %d-%d/%d" % (desde, hasta, tamaño),
                        )
                    # los ficheros no cambian: el nombre lleva el identificador
                    self.send_header(
                        "Cache-Control", "private, max-age=31536000, immutable"
                    )
                    self.end_headers()
                    while quedan > 0:
                        bloque = f.read(min(65536, quedan))
                        if not bloque:
                            break
                        self.wfile.write(bloque)
                        quedan -= len(bloque)
            except Exception:
                pass
            return
        # Las vistas del disco (/vistes/*.mp4): CON rangos. Sin
        # Accept-Ranges/206, iOS Safari no reproduce el mp4 y la vista
        # salía NEGRA en el iPhone de Albert (23/12/2026), aunque el
        # fichero y el códec (H.264, moov delante) eran correctos.
        if ruta.startswith("/vistes/"):
            rel = _nombre_seguro(unquote(urlparse(self.path).path)[len("/vistes/"):])
            archivo = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "vistes", rel)
            if not os.path.isfile(archivo):
                self._json({"error": "no encontrado"}, 404)
                return
            ext = os.path.splitext(archivo)[1].lower()
            tipo = {".mp4": "video/mp4", ".webp": "image/webp"}.get(
                ext, "application/octet-stream")
            try:
                tamaño = os.path.getsize(archivo)
                desde, hasta = 0, tamaño - 1
                rango = (self.headers.get("Range") or "").strip()
                parcial = False
                if rango.startswith("bytes=") and "," not in rango:
                    trozo = rango[6:].split("-", 1)
                    try:
                        if trozo[0]:
                            desde = int(trozo[0])
                        elif len(trozo) > 1 and trozo[1]:
                            desde = max(0, tamaño - int(trozo[1]))
                        if trozo[0] and len(trozo) > 1 and trozo[1]:
                            hasta = min(int(trozo[1]), tamaño - 1)
                        parcial = 0 <= desde <= hasta
                    except ValueError:
                        parcial = False
                if rango and not parcial:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % tamaño)
                    self.end_headers()
                    return
                with open(archivo, "rb") as f:
                    f.seek(desde)
                    quedan = hasta - desde + 1
                    self.send_response(206 if parcial else 200)
                    self.send_header("Content-Type", tipo)
                    self.send_header("Content-Length", str(quedan))
                    self.send_header("Accept-Ranges", "bytes")
                    if parcial:
                        self.send_header(
                            "Content-Range",
                            "bytes %d-%d/%d" % (desde, hasta, tamaño))
                    self.send_header(
                        "Cache-Control", "public, max-age=604800")
                    self.end_headers()
                    while quedan > 0:
                        bloque = f.read(min(65536, quedan))
                        if not bloque:
                            break
                        self.wfile.write(bloque)
                        quedan -= len(bloque)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        return super().do_GET()

    def _ip(self):
        # Detrás de nginx la IP real viene en X-Forwarded-For (la primera).
        xff = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
        return xff or self.client_address[0]

    def do_POST(self):
        ruta = urlparse(self.path).path
        # Anti-CSRF: un navegador siempre manda Origin en POST; si no es el
        # nuestro (ni local), fuera. Sin Origin (app nativa/TV) se deja:
        # eso no es un navegador y no hay cookie que robar por CSRF.
        origen = (self.headers.get("Origin") or "").strip()
        if origen:
            host_o = urlparse(origen).hostname or ""
            host = (self.headers.get("Host") or "").split(":")[0]
            if host_o not in (host, "localhost", "127.0.0.1"):
                self._leer_bytes(2 * 1024 * 1024)
                self._json({"ok": False, "error": "origen no válido"}, 403)
                return
        self._ruta = ruta
        # Las subidas llevan el fichero en crudo en el cuerpo: no se pueden
        # leer como JSON (y si se leyera antes, el fichero ya no estaría).
        if ruta in ("/api/admin/subir-audio", "/api/admin/subir-caratura"):
            # Sin sesión hay que responder 401, pero antes hay que LEER el
            # cuerpo: si no, la conexión queda desincronizada.
            if not self._usuario():
                self._leer_bytes(MAX_AUDIO)
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            self._api(ruta, {})
            return
        self._api(ruta, self._leer_cuerpo())

    def _solo_admin(self, u, ruta):
        # Sin sesión: 401 (no se sabe quién eres). Con sesión pero sin rol de
        # administrador: 403 (sabemos quién eres y no te toca). Antes las dos
        # cosas reventaban con `None.get(...)` y el servidor cerraba la
        # conexión sin responder.
        if not u:
            self._json({"ok": False, "error": "sesión no válida"}, 401)
            return True
        if u.get("rol") != "admin":
            self._json({"ok": False, "error": "solo administración", "ruta": ruta}, 403)
            return True
        return False

    # ---------------------------------------------------------- ruteo API
    def _api(self, ruta, cuerpo):
        u = self._usuario()

        # --- públicas (sin sesión) ---
        if ruta == "/api/tv-canjear":
            # Sin sesión: la tele pregunta si su código sigue vivo antes de
            # bajar la APK. Solo devuelve la nota, nunca datos de la cuenta.
            if self.command != "POST":
                self._json({"ok": False, "error": "método no permitido"}, 405)
                return
            nota = tv_codigos.canjear(cuerpo.get("codigo"))
            if nota is None:
                self._json({"ok": False, "error": "código no válido o caducado"}, 404)
                return
            self._json({"ok": True, "nota": nota})
            return
        if ruta == "/api/tv-entrar/codi":
            codi, ident = _codi_tv_crear()
            self._json({"ok": True, "codi": codi, "id": ident,
                        "segons": _CODI_TV_TTL})
            return
        if ruta == "/api/tv-entrar/estat":
            uid = _codi_tv_estat(str(cuerpo.get("id") or ""))
            if uid is None:
                self._json({"ok": False, "clave": "err.codiTvCaducat"}, 410)
                return
            if not uid:
                self._json({"ok": True, "pendent": True})
                return
            cand = usuario_por_id(uid)
            if not cand or cand.get("estado") != "activo":
                self._json({"ok": False, "clave": "err.usuarioClave"}, 401)
                return
            token = crear_sesion(cand["id"])
            self._cookie = (
                "soundds_sesion=%s; Path=/; HttpOnly; SameSite=None; Secure; "
                "Max-Age=%d" % (token, TTL_SESION)
            )
            self._json({"ok": True, "usuario": cand["usuario"]})
            return
        if ruta == "/api/tv-entrar/aprova":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _codi_tv_aprova(cuerpo.get("codi"), u["id"]):
                self._json({"ok": False, "clave": "err.codiTvCaducat"}, 404)
                return
            self._json({"ok": True, "usuario": u["usuario"]})
            return
        if ruta == "/api/estado":
            self._json(
                {
                    "conectado": bool(u),
                    "usuario": u["usuario"] if u else None,
                    "id": u["id"] if u else None,
                    "rol": u.get("rol") if u else None,
                    "modalidad": _modalidad(u) if u else None,
                    "pro": _tiene_pro(u) if u else False,
                    "prueba": _prueba_estado(u) if u else None,
                    "version": version(),
                    "panel_familiar": _panel_familiar_visible(u) if u else False,
                    "pref": u.get("pref", {}) if u else {},
                }
            )
            return

        if ruta == "/api/salud":
            # Salud del servicio: pública, sin sesión, porque la consultan el
            # supervisor y las comprobaciones externas. No revela datos.
            try:
                _db("SELECT 1")
                bd = "ok"
            except Exception:
                bd = "error"
            self._json({"ok": bd == "ok", "version": VERSION_ACTUAL, "bd": bd})
            return

        if ruta == "/api/biblioteca":
            sembrar_biblioteca()
            # Cada uno ve SU música y la de la casa (lo que sube el
            # administrador y las pistas sembradas, que no tienen dueño). Lo
            # que otro usuario guarda en su biblioteca es privado: antes se
            # mezclaba todo y la gente veía las canciones de los demás.
            if u:
                filas = _db(
                    "SELECT * FROM canciones WHERE usuario_id=? OR "
                    "usuario_id IS NULL ORDER BY titulo",
                    (u["id"],),
                )
            else:
                filas = _db(
                    "SELECT * FROM canciones WHERE usuario_id IS NULL ORDER BY titulo"
                )
            # De cada canción se dice si quien pregunta puede quitarla: la suya
            # sí; la de la casa solo si administra.
            # Y las FOTOS DE ARTISTA que ya estén guardadas (lectura de la
            # base de datos: esto no habla con la red). Así los artistas
            # salen con su retrato en cuanto se tiene; si falta, el navegador
            # lo pide a /api/artista-foto en segundo plano.
            # y el análisis (BPM/tonalidad) de las canciones que lo tengan
            analisis = {}
            try:
                filas_a = _db("SELECT * FROM cancion_analisis")
                analisis = {r["cancion_id"]: r for r in filas_a}
            except Exception:
                analisis = {}
            nombres = sorted({(f.get("artista") or "").strip() for f in filas} - {""})
            fotos = {}
            if nombres:
                try:
                    filas_f = _db("SELECT artista, url FROM artista_fotos")
                    fotos = {
                        r["artista"]: (r["url"] or "")
                        for r in filas_f
                        if r["artista"] in nombres
                    }
                except Exception:
                    fotos = {}
            self._json(
                {
                    "canciones": [
                        dict(
                            f,
                            puedoQuitar=bool(u)
                            and (f["usuario_id"] == u["id"] or u.get("rol") == "admin"),
                            bpm=(analisis.get(f["id"]) or {}).get("bpm"),
                            tonalidad=(analisis.get(f["id"]) or {}).get("tonalidad"),
                        )
                        for f in filas
                    ],
                    "artistas_fotos": fotos,
                }
            )
            return

        if ruta == "/api/artista-foto":
            """La foto del artista (retrato), o cadena vacía si no hay.

            GET ?artista=nombre → {ok, url}

            Es la única ruta que SÍ toca la red, y solo cuando falta la foto:
            la guarda en la base de datos, así que como mucho se consulta una
            vez por artista (y una cada 90 días). Si la red falla se responde
            con vacío y quien pinta usa la portada de la canción, que es lo
            que se hacía antes."""
            nom = (
                cuerpo.get("artista")
                or (parse_qs(urlparse(self.path).query).get("artista") or [""])[0]
            )
            if not nom.strip():
                self._json({"ok": False, "error": "falta el artista"}, 400)
                return
            try:
                from motor.fotos_artista import foto_de_artista

                url = foto_de_artista(nom, db=_conexion())
            except Exception:
                url = ""
            self._json({"ok": True, "url": url})
            return

        if ruta == "/api/cancion-quitar":
            # Quitar UNA canción de la biblioteca. Solo su dueño (o un
            # administrador, para las que no tienen dueño: las sembradas).
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cid = cuerpo.get("id")
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            f = filas[0]
            if f["usuario_id"] != u["id"] and u.get("rol") != "admin":
                self._json(
                    {"ok": False, "error": "esa canción la añadió otra persona"}, 403
                )
                return
            borrar_archivo_musica(f["archivo"])
            borrar_archivo_musica(f["portada"])
            _db("DELETE FROM canciones WHERE id=?", (cid,))
            _db(
                "DELETE FROM favoritos WHERE cancion_id=? AND usuario_id=?",
                (cid, u["id"]),
            )
            _db("DELETE FROM lista_canciones WHERE cancion_id=?", (cid,))
            self._json({"ok": True})
            return

        if ruta == "/api/correo/baja" or ruta == "/api/correo/reactivar":
            """Baja y reactivación de los avisos por correo, desde el enlace
            que lleva cada correo. Son rutas PÚBLICAS: la persona llega desde
            su correo sin haber entrado en SoundDS, y el token es lo único que
            demuestra que la cuenta es suya.

            La baja NO se hace con un GET: los escáneres de los proveedores de
            correo abren los enlaces solos. Hay que confirmar expresamente."""
            token = (
                cuerpo.get("token")
                or (parse_qs(urlparse(self.path).query).get("token") or [""])[0]
            )
            idioma_pedido = (
                cuerpo.get("i")
                or (parse_qs(urlparse(self.path).query).get("i") or [""])[0]
            )
            if idioma_pedido not in ("es", "ca"):
                idioma_pedido = "es"
            cuenta = _cuenta_por_token(token)
            if self.command == "GET":
                if not cuenta:
                    self._json(
                        {"ok": False, "motivo": "token_invalido", "i": idioma_pedido}
                    )
                    return
                self._json(
                    {
                        "ok": True,
                        "usuario": cuenta["usuario"],
                        "baja": _correo_pref(cuenta)["baja"],
                        "i": idioma_pedido,
                    }
                )
                return
            if not cuenta:
                self._json(
                    {"ok": False, "motivo": "token_invalido", "i": idioma_pedido}
                )
                return
            if not cuerpo.get("confirmar"):
                self._json(
                    {"ok": False, "motivo": "falta_confirmar", "i": idioma_pedido}
                )
                return
            if ruta.endswith("/reactivar"):
                _poner_correo_baja(cuenta, False, "usuario")
                self._json(
                    {
                        "ok": True,
                        "reactivado": True,
                        "usuario": cuenta["usuario"],
                        "i": idioma_pedido,
                    }
                )
                return
            _poner_correo_baja(cuenta, True, "usuario")
            self._json(
                {
                    "ok": True,
                    "baja": True,
                    "usuario": cuenta["usuario"],
                    "i": idioma_pedido,
                }
            )
            return

        if ruta == "/api/entrar":
            clave_intentos = "%s|%s" % (
                str(cuerpo.get("usuario") or "").strip().lower(), self._ip())
            espera = _espera_entrada(clave_intentos)
            if espera:
                self._json(
                    {"ok": False, "clave": "err.esperaLogin",
                     "espera": max(1, round(espera / 60)),
                     "error": "demasiados intentos, espera un poco"},
                    429,
                )
                return
            cand = usuario_por_nombre(cuerpo.get("usuario"))
            if (
                not cand
                or cand.get("estado") != "activo"
                or not verificar_clave(
                    cuerpo.get("clave") or "", cand["sal"], cand["hash"]
                )
            ):
                _fallo_entrada(clave_intentos)
                self._json(
                    {
                        "ok": False,
                        "clave": "err.usuarioClave",
                        "error": "usuario o clave incorrectos",
                    },
                    401,
                )
                return
            _acierto_entrada(clave_intentos)
            if _prueba_vencida(cand):
                # La prueba Free se acabó: no se puede entrar, pero no se
                # borra nada. El administrador puede ampliarla.
                self._json(
                    {
                        "ok": False,
                        "clave": "acceso.pruebaVencida",
                        "error": "tu periodo de prueba ha terminado",
                    },
                    403,
                )
                return
            token = crear_sesion(cand["id"])
            # httpOnly: el JavaScript no puede leerla, solo el navegador la envía.
            self._cookie = (
                "soundds_sesion=%s; Path=/; HttpOnly; SameSite=None; Secure; "
                "Max-Age=%d" % (token, TTL_SESION)
            )
            self._json(
                {
                    "ok": True,
                    "usuario": cand["usuario"],
                    "id": cand["id"],
                    "rol": cand.get("rol"),
                    "modalidad": _modalidad(cand),
                    "pro": _tiene_pro(cand),
                    "prueba": _prueba_estado(cand),
                    "pref": cand.get("pref", {}),
                    "version": version(),
                }
            )
            return

        if ruta == "/api/salir":
            # Se revoca el token en el servidor además de borrar la cookie: si
            # solo se borrara la cookie, el token seguiría valiendo.
            borrar_sesion(self._token())
            self._cookie = "soundds_sesion=; Path=/; HttpOnly; SameSite=None; Secure; Max-Age=0"
            self._json({"ok": True})
            return

        if ruta == "/api/invitacion-comprobar":
            """¿Sirve este código? Lo pregunta la pantalla de registro antes de
            dejar terminar. No gasta el código: solo dice si vale."""
            if not config_leer().get("registro_por_invitacion"):
                self._json({"ok": True, "necesario": False})
                return
            cod = re.sub(r"[^A-Za-z0-9]", "", str(cuerpo.get("codigo") or "")).upper()
            if not cod:
                self._json({"ok": False, "error": "falta_codigo"}, 400)
                return
            filas = _db("SELECT * FROM invitaciones WHERE codigo=?", (cod,))
            if not filas:
                self._json({"ok": False, "error": "codigo_inexistente"}, 404)
                return
            inv = dict(filas[0])
            if inv.get("revocada"):
                self._json({"ok": False, "error": "codigo_revocado"}, 403)
                return
            if (inv.get("usos") or 0) >= (inv.get("usos_max") or 1):
                self._json({"ok": False, "error": "codigo_gastado"}, 409)
                return
            self._json(
                {
                    "ok": True,
                    "necesario": True,
                    "usos": inv.get("usos") or 0,
                    "usos_max": inv.get("usos_max") or 1,
                    "nota": inv.get("nota") or "",
                }
            )
            return

        if ruta == "/api/registrar":
            # REGISTRO = SOLICITUD DE INGRESO (Albert, 02/12/2026): «no debe
            # entrar cualquiera, para entrar debe darle permiso un admin».
            # Aquí NO se crea la cuenta: se guarda la petición con la clave
            # que ella eligió (hasheada) y un administrador la acepta o la
            # deniega desde el panel. Al aceptar se crea la cuenta con esa
            # misma clave y se manda el correo de bienvenida.
            nombre = str(cuerpo.get("usuario") or "").strip()
            email = str(cuerpo.get("email") or "").strip().lower()
            clave = str(cuerpo.get("clave") or "")
            # El idioma en el que quieren los correos (y la app). Si no se
            # elige, español.
            idioma = str(cuerpo.get("idioma") or "").lower()[:2]
            if idioma not in ("es", "ca"):
                idioma = "es"
            if not re.fullmatch(r"[a-zA-Z0-9._-]{3,24}", nombre):
                self._json(
                    {
                        "ok": False,
                        "error": "el usuario debe tener 3-24 caracteres "
                        "(letras, números, . _ -)",
                    },
                    400,
                )
                return
            if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                self._json({"ok": False, "error": "err.correo"}, 400)
                return
            if len(clave) < MIN_CLAVE:
                self._json(
                    {
                        "ok": False,
                        "error": "la clave necesita %d caracteres o más" % MIN_CLAVE,
                    },
                    400,
                )
                return
            # La beta privada, si sigue puesta, se respeta TAMBIÉN: hacen falta
            # las dos cosas (código y aprobación), no una u otra.
            if config_leer().get("registro_por_invitacion"):
                cod = re.sub(
                    r"[^A-Za-z0-9]", "", str(cuerpo.get("invitacion") or "")
                ).upper()
                if not cod:
                    self._json({"ok": False, "error": "falta_invitacion"}, 400)
                    return
                filas = _db("SELECT * FROM invitaciones WHERE codigo=?", (cod,))
                if not filas:
                    self._json({"ok": False, "error": "invitacion_inexistente"}, 404)
                    return
                inv = dict(filas[0])
                if inv.get("revocada"):
                    self._json({"ok": False, "error": "invitacion_revocada"}, 403)
                    return
                if (inv.get("usos") or 0) >= (inv.get("usos_max") or 1):
                    self._json({"ok": False, "error": "invitacion_gastada"}, 409)
                    return
            # Interruptor SOLO para la suite de pruebas: con esta variable
            # puesta, registrarse crea la cuenta directamente (el
            # comportamiento de antes) para que las pruebas de otras cosas no
            # tengan que aprobar a mano cada cuenta. Producción NUNCA la pone:
            # ahí nadie entra sin que un administrador lo autorice.
            if os.environ.get("SOUNDDS_PRUEBAS_AUTOAPROBAR"):
                nuevo, err = crear_usuario(
                    nombre, clave, email, "pro", "free", prueba_dias=PRUEBA_NUEVAS_DIAS
                )
                if err:
                    self._json({"ok": False, "error": err}, 400)
                    return
                if config_leer().get("registro_por_invitacion"):
                    _db(
                        "UPDATE invitaciones SET usos=?, ultimo_usuario=? "
                        "WHERE codigo=?",
                        ((inv.get("usos") or 0) + 1, nuevo["usuario"], cod),
                    )
                self._json({"ok": True, "usuario": nuevo["usuario"], "pruebas": True})
                return
            if usuario_por_nombre(nombre):
                # Se contesta IGUAL que una petición aceptada: quién pregunta
                # no debe poder saber si un usuario existe o no.
                self._json({"ok": True, "solicitud": True, "pendiente": True})
                return
            repetida = _db(
                "SELECT 1 FROM solicitudes_ingreso WHERE "
                "estado='pendiente' AND (usuario=? OR LOWER(email)=?)",
                (nombre, email),
            )
            if repetida:
                self._json({"ok": True, "solicitud": True, "pendiente": True})
                return
            sal = _salt()
            _db(
                "INSERT INTO solicitudes_ingreso (usuario, email, sal, hash, "
                "cuando, estado, idioma) VALUES (?,?,?,?,?,?,?)",
                (
                    nombre,
                    email,
                    sal,
                    hash_clave(clave, sal),
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    "pendiente",
                    idioma,
                ),
            )
            _auditar("solicitud-ingreso", nombre, "correo=" + email)
            self._json(
                {
                    "ok": True,
                    "solicitud": True,
                    "pendiente": True,
                    "mensaje": "solicitud.recibida",
                }
            )
            return

        if ruta == "/api/entrar":
            cand = usuario_por_nombre(cuerpo.get("usuario"))
            if (
                not cand
                or cand.get("estado") != "activo"
                or not verificar_clave(
                    cuerpo.get("clave") or "", cand["sal"], cand["hash"]
                )
            ):
                self._json(
                    {
                        "ok": False,
                        "clave": "err.usuarioClave",
                        "error": "usuario o clave incorrectos",
                    },
                    401,
                )
                return
            if _prueba_vencida(cand):
                # La prueba Free se acabó: no se puede entrar, pero no se
                # borra nada. El administrador puede ampliarla.
                self._json(
                    {
                        "ok": False,
                        "clave": "acceso.pruebaVencida",
                        "error": "tu periodo de prueba ha terminado",
                    },
                    403,
                )
                return
            token = crear_sesion(cand["id"])
            # httpOnly: el JavaScript no puede leerla, solo el navegador la envía.
            self._cookie = (
                "soundds_sesion=%s; Path=/; HttpOnly; SameSite=None; Secure; "
                "Max-Age=%d" % (token, TTL_SESION)
            )
            self._json(
                {
                    "ok": True,
                    "usuario": cand["usuario"],
                    "id": cand["id"],
                    "rol": cand.get("rol"),
                    "modalidad": _modalidad(cand),
                    "pro": _tiene_pro(cand),
                    "prueba": _prueba_estado(cand),
                    "pref": cand.get("pref", {}),
                    "version": version(),
                }
            )
            return

        if ruta == "/api/salir":
            # Se revoca el token en el servidor además de borrar la cookie: si
            # solo se borrara la cookie, el token seguiría valiendo.
            borrar_sesion(self._token())
            self._cookie = "soundds_sesion=; Path=/; HttpOnly; SameSite=None; Secure; Max-Age=0"
            self._json({"ok": True})
            return

        if ruta == "/api/invitacion-comprobar":
            """¿Sirve este código? Lo pregunta la pantalla de registro antes de
            dejar terminar. No gasta el código: solo dice si vale."""
            if not config_leer().get("registro_por_invitacion"):
                self._json({"ok": True, "necesario": False})
                return
            cod = re.sub(r"[^A-Za-z0-9]", "", str(cuerpo.get("codigo") or "")).upper()
            if not cod:
                self._json({"ok": False, "error": "falta_codigo"}, 400)
                return
            filas = _db("SELECT * FROM invitaciones WHERE codigo=?", (cod,))
            if not filas:
                self._json({"ok": False, "error": "codigo_inexistente"}, 404)
                return
            inv = dict(filas[0])
            if inv.get("revocada"):
                self._json({"ok": False, "error": "codigo_revocado"}, 403)
                return
            if (inv.get("usos") or 0) >= (inv.get("usos_max") or 1):
                self._json({"ok": False, "error": "codigo_gastado"}, 409)
                return
            self._json(
                {
                    "ok": True,
                    "necesario": True,
                    "usos": inv.get("usos") or 0,
                    "usos_max": inv.get("usos_max") or 1,
                    "nota": inv.get("nota") or "",
                }
            )
            return

        if ruta == "/api/registrar":
            # REGISTRO = SOLICITUD DE INGRESO (Albert, 02/12/2026): «no debe
            # entrar cualquiera, para entrar debe darle permiso un admin».
            # Aquí NO se crea la cuenta: se guarda la petición con la clave
            # que ella eligió (hasheada) y un administrador la acepta o la
            # deniega desde el panel. Al aceptar se crea la cuenta con esa
            # misma clave y se manda el correo de bienvenida.
            nombre = str(cuerpo.get("usuario") or "").strip()
            email = str(cuerpo.get("email") or "").strip().lower()
            clave = str(cuerpo.get("clave") or "")
            if not re.fullmatch(r"[a-zA-Z0-9._-]{3,24}", nombre):
                self._json({"ok": False, "error": "err.usuarioFormato"}, 400)
                return
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                self._json({"ok": False, "error": "err.correo"}, 400)
                return
            if len(clave) < MIN_CLAVE:
                self._json({"ok": False, "error": "err.claveCorta"}, 400)
                return
            if usuario_por_nombre(nombre):
                # Se contesta igual que una petición aceptada: quién pregunta
                # no debe poder saber si un usuario existe o no.
                self._json({"ok": True, "solicitud": True, "pendiente": True})
                return
            # Interruptor SOLO para la suite de pruebas: con esta variable
            # puesta, registrarse crea la cuenta directamente (el
            # comportamiento de antes) para que las pruebas de otras cosas no
            # tengan que aprobar a mano cada cuenta. Producción NUNCA la pone:
            # ahí nadie entra sin que un administrador lo autorice.
            if os.environ.get("SOUNDDS_PRUEBAS_AUTOAPROBAR"):
                nuevo, err = crear_usuario(
                    nombre, clave, email, "pro", "free", prueba_dias=PRUEBA_NUEVAS_DIAS
                )
                if err:
                    self._json({"ok": False, "error": err}, 400)
                    return
                self._json({"ok": True, "usuario": nuevo["usuario"], "pruebas": True})
                return
            repetida = _db(
                "SELECT 1 FROM solicitudes_ingreso WHERE "
                "estado='pendiente' AND (usuario=? OR LOWER(email)=?)",
                (nombre, email),
            )
            if repetida:
                self._json({"ok": True, "solicitud": True, "pendiente": True})
                return
            sal = _salt()
            _db(
                "INSERT INTO solicitudes_ingreso (usuario, email, sal, hash, "
                "cuando, estado) VALUES (?,?,?,?,?,?)",
                (
                    nombre,
                    email,
                    sal,
                    hash_clave(clave, sal),
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    "pendiente",
                ),
            )
            _auditar("solicitud-ingreso", nombre, "correo=" + email)
            self._json(
                {
                    "ok": True,
                    "solicitud": True,
                    "pendiente": True,
                    "mensaje": "solicitud.recibida",
                }
            )
            return

        if ruta == "/api/entrar":
            cand = usuario_por_nombre(cuerpo.get("usuario"))
            if (
                not cand
                or cand.get("estado") != "activo"
                or not verificar_clave(
                    cuerpo.get("clave") or "", cand["sal"], cand["hash"]
                )
            ):
                self._json(
                    {
                        "ok": False,
                        "clave": "err.usuarioClave",
                        "error": "usuario o clave incorrectos",
                    },
                    401,
                )
                return
            if _prueba_vencida(cand):
                # La prueba Free se acabó: no se puede entrar, pero no se
                # borra nada. El administrador puede ampliarla.
                self._json(
                    {
                        "ok": False,
                        "clave": "acceso.pruebaVencida",
                        "error": "tu periodo de prueba ha terminado",
                    },
                    403,
                )
                return
            token = crear_sesion(cand["id"])
            # httpOnly: el JavaScript no puede leerla, solo el navegador la envía.
            self._cookie = (
                "soundds_sesion=%s; Path=/; HttpOnly; SameSite=None; Secure; "
                "Max-Age=%d" % (token, TTL_SESION)
            )
            self._json(
                {
                    "ok": True,
                    "usuario": cand["usuario"],
                    "id": cand["id"],
                    "rol": cand.get("rol"),
                    "modalidad": _modalidad(cand),
                    "pro": _tiene_pro(cand),
                    "prueba": _prueba_estado(cand),
                    "pref": cand.get("pref", {}),
                    "version": version(),
                }
            )
            return

        if ruta == "/api/salir":
            # Se revoca el token en el servidor además de borrar la cookie: si
            # solo se borrara la cookie, el token seguiría valiendo.
            borrar_sesion(self._token())
            self._cookie = "soundds_sesion=; Path=/; HttpOnly; SameSite=None; Secure; Max-Age=0"
            self._json({"ok": True})
            return

        if ruta == "/api/invitacion-comprobar":
            """¿Sirve este código? Lo pregunta la pantalla de registro antes de
            dejar terminar. No gasta el código: solo dice si vale."""
            if not config_leer().get("registro_por_invitacion"):
                self._json({"ok": True, "necesario": False})
                return
            cod = re.sub(r"[^A-Za-z0-9]", "", str(cuerpo.get("codigo") or "")).upper()
            if not cod:
                self._json({"ok": False, "error": "falta_codigo"}, 400)
                return
            filas = _db("SELECT * FROM invitaciones WHERE codigo=?", (cod,))
            if not filas:
                self._json({"ok": False, "error": "codigo_inexistente"}, 404)
                return
            inv = dict(filas[0])
            if inv.get("revocada"):
                self._json({"ok": False, "error": "codigo_revocado"}, 403)
                return
            if (inv.get("usos") or 0) >= (inv.get("usos_max") or 1):
                self._json({"ok": False, "error": "codigo_gastado"}, 409)
                return
            self._json(
                {
                    "ok": True,
                    "necesario": True,
                    "usos": inv.get("usos") or 0,
                    "usos_max": inv.get("usos_max") or 1,
                    "nota": inv.get("nota") or "",
                }
            )
            return

        if ruta == "/api/registrar":
            # El registro es público: el rol llega en el cuerpo de la petición,
            # así que NO se respeta. Si se respetara, cualquiera podría pedir
            # {"rol": "admin"} y crearse una cuenta de administrador. Solo el
            # panel de Admin puede dar ese rol.
            if config_leer().get("registro_por_invitacion"):
                cod = re.sub(
                    r"[^A-Za-z0-9]", "", str(cuerpo.get("invitacion") or "")
                ).upper()
                if not cod:
                    self._json({"ok": False, "error": "falta_invitacion"}, 400)
                    return
                filas = _db("SELECT * FROM invitaciones WHERE codigo=?", (cod,))
                if not filas:
                    self._json({"ok": False, "error": "invitacion_inexistente"}, 404)
                    return
                inv = dict(filas[0])
                if inv.get("revocada"):
                    self._json({"ok": False, "error": "invitacion_revocada"}, 403)
                    return
                if (inv.get("usos") or 0) >= (inv.get("usos_max") or 1):
                    self._json({"ok": False, "error": "invitacion_gastada"}, 409)
                    return
            nuevo, err = crear_usuario(
                cuerpo.get("usuario"),
                cuerpo.get("clave"),
                cuerpo.get("email"),
                "pro",
                cuerpo.get("modalidad") or "pro",
            )
            if not err and config_leer().get("registro_por_invitacion"):
                # Solo se gasta si la cuenta se ha creado de verdad.
                _db(
                    "UPDATE invitaciones SET usos=?, ultimo_usuario=? WHERE codigo=?",
                    ((inv.get("usos") or 0) + 1, nuevo["usuario"], cod),
                )
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            self._json({"ok": True, "usuario": nuevo["usuario"]})
            return

        if ruta == "/api/recordar":
            email = (cuerpo.get("email") or "").strip().lower()
            clave_cod = "codigo|%s|%s" % (email, self._ip())
            if _espera_entrada(clave_cod):
                self._json({"ok": True, "estado": "enviado"})
                return
            for _ in range(2):
                _fallo_entrada(clave_cod)
            _fallo_entrada(clave_cod)
            cand = usuario_por_email(email)
            # Respuesta SIEMPRE genérica: no se revela si el correo existe.
            if not cand:
                self._json({"ok": True, "estado": "enviado"})
                return
            codigo = emitir_codigo(email)
            enviado = enviar_correo(
                email,
                "Tu código de SoundDS",
                "Has pedido cambiar tu contraseña de SoundDS.\n\n"
                "Tu código es:  %s\n\n"
                "Caduca en %d minutos. Si no lo has pedido, ignora este mensaje.\n"
                % (codigo, TTL_CODIGO // 60),
            )
            self._json({"ok": True, "estado": "enviado", "correo": enviado})
            return

        if ruta == "/api/restablecer":
            email = (cuerpo.get("email") or "").strip().lower()
            codigo = re.sub(r"\D", "", str(cuerpo.get("codigo") or ""))
            nueva = cuerpo.get("clave") or ""
            if len(nueva) < MIN_CLAVE:
                self._json(
                    {
                        "ok": False,
                        "error": "la clave necesita %d caracteres" % MIN_CLAVE,
                    },
                    400,
                )
                return
            if not validar_codigo(email, codigo):
                self._json({"ok": False, "error": "código incorrecto o caducado"}, 401)
                return
            cand = usuario_por_email(email)
            if not cand:
                self._json({"ok": False, "error": "código incorrecto o caducado"}, 401)
                return
            sal = _salt()
            d = usuarios()
            for x in d["usuarios"]:
                if x["id"] == cand["id"]:
                    x["sal"] = sal
                    x["hash"] = hash_clave(nueva, sal)
                    x["clave_cambiada"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _escribir_json(RUTA_USUARIOS, d)
            consumir_codigo(email)
            self._json({"ok": True})
            return

        # ====================================================================
        # AUTENTICACIÓN EXTERNA (Google y Microsoft) — públicas (sin sesión)
        # ====================================================================
        if ruta == "/api/auth/google/iniciar":
            # Devuelve la URL de autorización de Google para que el navegador
            # se redirija allí. No requiere sesión.
            if not ADAPTADOR_GOOGLE:
                self._json({"ok": False, "error": "google_no_configurado"}, 503)
                return
            url = ADAPTADOR_GOOGLE.url_autorizacion()
            if not url:
                self._json({"ok": False, "error": "google_no_configurado"}, 503)
                return
            self._json({"ok": True, "url": url})
            return

        if ruta == "/api/auth/google/callback":
            # Google redirige aquí tras el consentimiento del usuario.
            # Procesa el código y crea la sesión SoundDS.
            if not ADAPTADOR_GOOGLE:
                self._json({"ok": False, "error": "google_no_configurado"}, 503)
                return
            q = parse_qs(urlparse(self.path).query)
            query = {k: (v[0] if v else "") for k, v in q.items()}
            resultado, token = ADAPTADOR_GOOGLE.procesar_callback(query)
            if resultado.ok and token:
                oauth_marcar_verificado("microsoft")
                oauth_marcar_verificado("google")
                # Cookie normal (por si el navegador la acepta) y ADEMAS el
                # token en el fragmento de la URL: el front lo guarda en
                # localStorage y construye su propia cookie JS. El fragmento
                # no viaja en red: solo el navegador lo ve (Albert,
                # 19/12/2026: Safari/Chrome tiraban la cookie del redirect).
                self._cookie = (
                    "soundds_sesion=%s; Path=/; HttpOnly; SameSite=None; Secure; "
                    "Max-Age=%d" % (token, TTL_SESION)
                )
                self.send_response(302)
                self.send_header(
                    "Location",
                    "/index.html#auth_ok=google&token=" + __import__("urllib.parse", fromlist=["quote"]).quote(token),
                )
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            # Error: redirige al frontend con el motivo (sin revelar datos sensibles).
            self.send_response(302)
            self.send_header(
                "Location",
                "/index.html#auth_err=" + (resultado.error or "error_desconocido"),
            )
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if ruta == "/api/auth/microsoft/iniciar":
            if not ADAPTADOR_MICROSOFT:
                self._json({"ok": False, "error": "microsoft_no_configurado"}, 503)
                return
            url = ADAPTADOR_MICROSOFT.url_autorizacion()
            if not url:
                self._json({"ok": False, "error": "microsoft_no_configurado"}, 503)
                return
            self._json({"ok": True, "url": url})
            return

        if ruta == "/api/auth/microsoft/callback":
            if not ADAPTADOR_MICROSOFT:
                self._json({"ok": False, "error": "microsoft_no_configurado"}, 503)
                return
            q = parse_qs(urlparse(self.path).query)
            query = {k: (v[0] if v else "") for k, v in q.items()}
            resultado, token = ADAPTADOR_MICROSOFT.procesar_callback(query)
            if resultado.ok and token:
                self._cookie = (
                    "soundds_sesion=%s; Path=/; HttpOnly; SameSite=None; Secure; "
                    "Max-Age=%d" % (token, TTL_SESION)
                )
                self.send_response(302)
                # Igual que Google: el token en el fragmento para que el front
                # lo guarde en localStorage y lo mande como header X-Sesion
                # (la cookie del redirect no siempre se queda, Albert
                # 19/12/2026).
                self.send_header(
                    "Location",
                    "/index.html#auth_ok=microsoft&token="
                    + __import__("urllib.parse", fromlist=["quote"]).quote(token),
                )
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.send_response(302)
            self.send_header(
                "Location",
                "/index.html#auth_err=" + (resultado.error or "error_desconocido"),
            )
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        if ruta == "/api/resolver-casa-auto":
            """Anunciarse: lo llama el programa del Mac al arrancar.

            Lleva la clave de autoarranque (no es la sesión de nadie): con
            ella puede actualizar la dirección del túnel y el token. Sin clave
            válida, no se cambia nada."""
            clave = (cuerpo.get("clave") or "").strip()
            url = (cuerpo.get("url") or "").strip()
            token = (cuerpo.get("token") or "").strip()
            guardada = (config_leer().get("resolvedor_casa_clave") or "").strip()
            if not guardada or not clave or clave != guardada:
                self._json({"ok": False, "error": "clave no válida"}, 403)
                return
            if len(url) < 8 or len(token) < 16:
                self._json(
                    {"ok": False, "error": "faltan la dirección o el token"}, 400
                )
                return
            # Dirección fija por tailnet (Pi, 21/12/2026): si la guardada
            # ya es de la tailnet, el anuncio del túnel temporal NO la
            # pisa; solo se actualiza el token.
            actual = (config_leer().get("resolvedor_casa_url") or "").strip()
            if ".ts.net" in actual or actual.startswith("http://100."):
                config_guardar({"resolvedor_casa_token": token})
            else:
                config_guardar(
                    {"resolvedor_casa_url": url, "resolvedor_casa_token": token}
                )
            # se despierta el gancho: si estaba dormido por fallos, ya no.
            # OJO: `_CASA_NO_RESPONDE` y `_CASA_FALLOS` son de ESTE módulo
            # (servidor), no de `fuentes`: escribirlos prefijados con
            # `fuentes.` reventaba con AttributeError y el servidor se caía
            # (502 en el proxy), así que el resolvedor NUNCA conseguía
            # anunciarse y YouTube estrangulaba la IP (Albert, 08/12/2026).
            global _CASA_FALLOS
            _CASA_NO_RESPONDE[0] = 0.0
            _CASA_FALLOS = 0
            self._json({"ok": True, "guardado": True})
            return

        # --- requieren sesión ---
        if not u:
            self._json({"ok": False, "error": "sesión no válida"}, 401)
            return
        if ruta == "/api/buscar":
            # BUSCAR y REPRODUCIR son cosas independientes: aquí solo se
            # buscan candidatos, no se guarda nada y no suena nada.
            texto = (cuerpo.get("texto") or "").strip()
            # La tele busca por GET (con la dirección): si el cuerpo viene
            # vacío se lee de la consulta. Sin esto el buscador de la tele
            # devolvía siempre lista vacía (16/12/2026).
            if not texto:
                qp = parse_qs(urlparse(self.path).query)
                texto = (qp.get("texto") or qp.get("q") or [""])[0].strip()
            if len(texto) < 2:
                self._json({"resultados": [], "umbral": fuentes.UMBRAL_CONFIANZA})
                return
            resultados = []
            # 1) lo que ya hay en casa, siempre por delante. Se busca POR
            #    PALABRAS: "tema 1 viva la vida" encuentra "Tema 1", que una
            #    búsqueda de frase exacta no encontraría.
            palabras = [p for p in re.split(r"\s+", texto.lower()) if p]
            if palabras:
                # Cualquier palabra vale, pero las que aciertan más palabras
                # suben arriba: "tema 1 viva la vida" encuentra "Tema 1" y lo
                # pone el primero, que es lo que se espera de un buscador.
                # OJO con los paréntesis: el grupo de palabras va ENCERRADO,
                # porque si no la consulta queda (dueño Y palabra1) OR palabra2
                # y el filtro de dueño deja de aplicarle a todo lo demás.
                grupo = (
                    "(lower(titulo) LIKE ? OR lower(artista) LIKE ? "
                    "OR lower(album) LIKE ?)"
                )
                condicion = "(" + " OR ".join([grupo] * len(palabras)) + ")"
                params = []
                for p in palabras:
                    params += ["%" + p + "%"] * 3
                # Solo lo tuyo y la música de la casa: lo que haya guardado
                # otro usuario no aparece en tu buscador.
                if u:
                    donde = "(usuario_id=? OR usuario_id IS NULL) AND "
                    params = [u["id"]] + params
                else:
                    donde = "usuario_id IS NULL AND "
                locales = _db(
                    "SELECT * FROM canciones WHERE "
                    + donde
                    + condicion
                    + " LIMIT %d" % MAX_BUSQUEDA,
                    params,
                )

                def aciertos(c):
                    plano = (
                        (c.get("titulo") or "")
                        + " "
                        + (c.get("artista") or "")
                        + " "
                        + (c.get("album") or "")
                    ).lower()
                    return sum(1 for p in palabras if p in plano)

                for c in sorted(locales, key=aciertos, reverse=True):
                    if aciertos(c) > 0:
                        fila = dict(
                            c,
                            fuente="local",
                            confianza=round(aciertos(c) / len(palabras), 2),
                            completa=True,
                        )
                        resultados.append(fila)
            # 2) un enlace de plataforma: se identifica y se busca por él
            enlace = fuentes.identificar_enlace(texto)
            if enlace:
                texto = enlace["texto"]
            # 3) el resto de fuentes
            try:
                # Se piden muchos a propósito: el frontal pagina de 20 en 20
                # con «Ver más», así que cuantos más vengan, más se puede
                # hojear. Antes se cortaba en 40 y los que quedaban detrás no
                # se perdían: desaparecían.
                resultados.extend(fuentes.buscar(texto, limite=MAX_BUSQUEDA))
            except Exception as e:
                print("[SoundDS] búsqueda en fuentes fallida: %s" % e)
            # TODO junto, ordenado por lo bien que encaja con lo que se ha
            # pedido: lo de casa ya no va automáticamente delante (esa era la
            # razón por la que salían antes canciones ya guardadas que la
            # canción que de verdad se estaba buscando).
            frase = _normalizar(texto)
            pals = [_normalizar(p) for p in palabras if p.strip()]
            resultados.sort(key=lambda c: -_relevancia(c, pals, frase))
            # 5.0.17: sense duplicats ni artistes falsos de canal
            # («7clouds», «Dan Music»…): la mateixa cançó, una vegada, i
            # amb l'artista de debò si alguna font el dona. No alenteix:
            # és un filtre sobre el que ja ha arribat.
            _canals_falsos = {"7clouds", "dan music", "lyrics", "musica",
                              "music", "official audio", "audio oficial"}
            _vistos = {}
            _nets = []
            for _c in resultados:
                _art = (_c.get("artista") or "").strip()
                if _art.lower() in _canals_falsos:
                    _c = dict(_c, artista="")
                    _art = ""
                _clau = (_normalizar(_c.get("titulo") or ""),
                         _normalizar(_art))
                if _clau[0] and _clau in _vistos:
                    continue
                if _clau[0]:
                    _vistos[_clau] = True
                _nets.append(_c)
            resultados = _nets
            # Sin recortar: que pagine el frontal, no el servidor.
            resultados = resultados[:MAX_BUSQUEDA]
            self._json(
                {
                    "resultados": resultados,
                    "total": len(resultados),
                    "umbral": fuentes.UMBRAL_CONFIANZA,
                    "enlace": enlace or None,
                }
            )
            return

        if ruta == "/api/segmentos":
            # Segmentos intro/sponsor/selfpromo de SponsorBlock para este
            # vídeo (gratis, cacheado). El cliente los salta al reproducir
            # si la persona no lo ha apagado. Nunca bloquea la música.
            self._json({"ok": True,
                        "segmentos": sponsorblock.segmentos(
                            cuerpo.get("video") or "")})
            return

        if ruta == "/api/resolver":
            # De dónde sale el audio de esta canción, en el momento de
            # reproducirla. Para las fuentes remotas la dirección caduca, así
            # que se resuelve cada vez y NUNCA se guarda en la biblioteca.
            ficha = cuerpo.get("ficha") or {}
            if not isinstance(ficha, dict):
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            # Algunas selecciones llegan A MEDIAS (sin `referencia` ni
            # `archivo`): sin ellas no hay por dónde sacar el audio y el
            # resolvedor contesta «falta la referencia» → la canción no
            # arranca aunque el mensaje diga que sí (12/12/2026: «no arranca
            # ni reproduce nada»). Si la ficha está en la base, se completa
            # con su fila real: así arrancan igual TODOS los caminos (ánimo,
            # listas, radar, sorpresa…), no solo uno.
            ficha_id_antes = str(ficha.get("id") or "").strip()
            if ficha_id_antes and not (ficha.get("referencia") or ficha.get("archivo")):
                filas_completas = _db(
                    "SELECT * FROM canciones WHERE id=?", (ficha_id_antes,)
                )
                if filas_completas:
                    for k, v in filas_completas[0].items():
                        if ficha.get(k) in (None, "") and v not in (None, ""):
                            ficha[k] = v
            # Una ficha que YA está en la base solo se resuelve si la puede ver
            # esta cuenta: la música y las referencias de otro usuario son
            # privadas. Las que no están en la base (resultados de una
            # búsqueda) se resuelven igual: todavía no son de nadie.
            ficha_id = str(ficha.get("id") or "").strip()
            if ficha_id and _db("SELECT id FROM canciones WHERE id=?", (ficha_id,)):
                if not _cancion_visible(u, ficha_id):
                    self._json(
                        {"ok": False, "error": "esa canción no está en tu biblioteca"},
                        403,
                    )
                    return
            # La cadena de respaldo (SoundCloud → archive.org → 30 s) necesita
            # el TÍTULO para no acabar reproduciendo OTRA cosa. El frontal ya
            # lo manda, pero por si acaso —un cliente guardado en caché, la
            # descarga sin conexión— se rellena desde la base: una canción
            # guardada siempre tiene su título ahí (02/12/2026).
            if not str(ficha.get("titulo") or "").strip() and ficha_id:
                guardadas = _db(
                    "SELECT titulo, artista, duracion FROM canciones WHERE id=?",
                    (ficha_id,),
                )
                if guardadas:
                    g = guardadas[0]
                    ficha = dict(ficha)
                    ficha["titulo"] = g["titulo"] or ""
                    ficha["artista"] = g["artista"] or ""
                    ficha["duracion"] = g["duracion"] or 0
            _t_resolver = time.time()
            try:
                res = _resolver_con_memoria(ficha)
            except Exception as e:
                res = {"ok": False, "error": str(e)[:200]}
            # Tiempo real de resolución en el log (sin URL ni token): sin
            # esto, «la primera tarda 15 s» no se puede repartir entre
            # prueba VPS, Pi y precargas (Albert, 24/12/2026).
            print("[resolver] %.2fs ok=%s via_casa=%s fuente=%s" % (
                time.time() - _t_resolver, bool(res.get("ok")),
                bool(res.get("via_casa")), ficha.get("fuente") or "?"))
            # Si YouTube no ha dado audio, se apunta: la alarma del panel
            # Detecta el estrangulamiento con eso (Albert, 02/12/2026).
            try:
                if not res.get("ok") and str(ficha.get("fuente") or "") == "youtube":
                    from motor import vigia_ytdlp

                    vigia_ytdlp.anotar_fallo()
                    # Y si ya son varios en una hora, que llegue un correo:
                    # la alarma del panel solo la ve quien entra a mirarla.
                    vigia_ytdlp.alarma_si_toca()
            except Exception:
                pass
            self._json(res)
            return

        if ruta == "/api/guardar":
            # GUARDAR EN BIBLIOTECA = guardar la ficha y sus referencias.
            # Ni un byte de audio: el audio se resuelve cuando se reproduce.
            ficha = cuerpo.get("ficha") or {}
            fuente = (ficha.get("fuente") or "").strip()
            titulo = (ficha.get("titulo") or "").strip()
            if not fuente or not titulo:
                self._json({"ok": False, "error": "falta título o fuente"}, 400)
                return
            id_externo = str(ficha.get("id_externo") or "")
            # Una ficha que YA puedo ver (la mía o la de la casa) se reutiliza
            # tal cual. Si la que existe es de OTRO usuario, me guardo mi
            # propia copia: así cada uno ve lo suyo, y el día que la quite no
            # se la lleva de la biblioteca de los demás.
            previa = None
            if id_externo:
                for f in _db(
                    "SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
                    (fuente, id_externo),
                ):
                    if not f["usuario_id"] or f["usuario_id"] == u["id"]:
                        previa = f
                        break
            if previa:
                self._json({"ok": True, "cancion": previa, "reutilizada": True})
                return
            cid = "m_" + secrets.token_hex(6)
            # Columnas EXPLÍCITAS: la tabla ha ido creciendo (fuente,
            # id_externo, referencias, dueño, género, marca de simulación) y un
            # INSERT posicional dejaría de filas si se añade una más. Así el
            # alta funciona aunque cambie el esquema.
            _db(
                "INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
                "duracion, archivo, portada, anadido, fuente, id_externo, "
                "referencia, portada_url, anio, previa, usuario_id, simulada) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    cid,
                    titulo[:200],
                    (ficha.get("artista") or "")[:200],
                    (ficha.get("album") or "")[:200],
                    float(ficha.get("duracion") or 0),
                    # archivo vacío a propósito: en la biblieta va la REFERENCIA,
                    # no el audio. El audio se resuelve al reproducir.
                    "",
                    (ficha.get("portada") or "")[:400],
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    fuente,
                    id_externo,
                    (ficha.get("referencia") or "")[:400],
                    (ficha.get("portada") or "")[:400],
                    (ficha.get("anio") or "")[:8],
                    (ficha.get("previa") or "")[:400],
                    u["id"],
                    1 if MODO_SIMULADO else 0,
                ),
            )
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            self._json({"ok": True, "cancion": filas[0]})
            return

        # ------------------------------------------------------- listas (Fase D)
        if ruta == "/api/usuarios" and self.command == "GET":
            # PRIVACIDAD: ya no existe el listado de cuentas para los usuarios.
            # Compartir una lista se hace escribiendo los correos que ya se
            # conocen (/api/lista-invitar). Solo la administración puede ver
            # el listado, y por su propia ruta (/api/admin/usuarios).
            if self._solo_admin(u, ruta):
                return
            self._json(
                {
                    "usuarios": [
                        {
                            "id": x["id"],
                            "usuario": x["usuario"],
                            "rol": x.get("rol"),
                            "modalidad": _modalidad(x),
                        }
                        for x in usuarios()["usuarios"]
                        if x["id"] != u["id"]
                    ]
                }
            )
            return

        # ================= PÓDCASTS =================
        # El pódcast y sus episodios viven en la red del autor: aquí solo se
        # guarda la lista. El audio se resuelve al reproducir (ver
        # fuentes.resolver, fuente "podcast"), igual que las canciones.
        if ruta == "/api/podcasts":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if self.command == "GET":
                mios = _db(
                    "SELECT * FROM podcasts WHERE usuario_id=? ORDER BY rowid DESC",
                    (u["id"],),
                )
                for pod in mios:
                    fila = _uno(
                        "SELECT COUNT(*) FROM podcast_episodios WHERE podcast_id=?",
                        (pod["id"],),
                    )
                    pod["episodios"] = fila or 0
                    nuevos = _uno(
                        "SELECT COUNT(*) FROM podcast_episodios "
                        "WHERE podcast_id=? AND escuchado=0",
                        (pod["id"],),
                    )
                    pod["nuevos"] = nuevos or 0
                self._json({"ok": True, "podcasts": mios})
                return
            # guardar uno: se lee el feed AHORA y se guardan los episodios
            feed_url = (cuerpo.get("feed") or "").strip()
            ficha = cuerpo.get("ficha") or {}
            if not feed_url and isinstance(ficha, dict):
                feed_url = (ficha.get("feed") or "").strip()
            if not feed_url:
                self._json({"ok": False, "error": "falta la dirección del feed"}, 400)
                return
            from motor import podcasts as _pod

            leido = _pod.feed(feed_url)
            if not leido.get("ok"):
                self._json({"ok": False, "error": leido.get("error")}, 400)
                return
            info = leido["podcast"]
            if isinstance(ficha, dict) and ficha.get("titulo"):
                info["titulo"] = (ficha["titulo"] or info["titulo"])[:200]
                info["autor"] = (ficha.get("autor") or info["autor"])[:200]
                info["portada"] = (ficha.get("portada") or info["portada"])[:500]
            # si ya está suscrito, se devuelve el de antes (no se duplica)
            previo = _db(
                "SELECT * FROM podcasts WHERE usuario_id=? AND feed=?",
                (u["id"], info["feed"]),
            )
            if previo:
                self._json({"ok": True, "podcast": previo[0], "yaEstaba": True})
                return
            pid = "p_" + secrets.token_hex(6)
            _db(
                "INSERT INTO podcasts (id, usuario_id, titulo, autor, portada, "
                "feed, descripcion, cuando) VALUES (?,?,?,?,?,?,?,?)",
                (
                    pid,
                    u["id"],
                    info["titulo"][:200],
                    info["autor"][:200],
                    info["portada"][:500],
                    info["feed"][:400],
                    info["descripcion"][:400],
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            _guardar_episodios(pid, leido["episodios"])
            fila = _db("SELECT * FROM podcasts WHERE id=?", (pid,))
            self._json(
                {"ok": True, "podcast": fila[0], "episodios": len(leido["episodios"])}
            )
            return

        if ruta == "/api/podcasts/buscar":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            texto = (cuerpo.get("texto") or "").strip()
            if len(texto) < 2:
                self._json({"ok": True, "resultados": []})
                return
            from motor import podcasts as _pod

            self._json({"ok": True, "resultados": _pod.buscar(texto)})
            return

        if ruta == "/api/podcasts/episodios":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            pid = str(cuerpo.get("podcast") or "").strip()
            mias = _db(
                "SELECT * FROM podcasts WHERE id=? AND usuario_id=?", (pid, u["id"])
            )
            if not mias:
                self._json({"ok": False, "error": "ese pódcast no es tuyo"}, 403)
                return
            # se refresca el feed (como mucho una vez cada 10 min por pódcast)
            from motor import podcasts as _pod

            hace = 0.0
            if mias[0].get("cuando"):
                try:
                    hace = time.time() - time.mktime(
                        time.strptime(mias[0]["cuando"], "%Y-%m-%d %H:%M:%S")
                    )
                except Exception:
                    hace = 0.0
            if not mias[0].get("refresco") or hace > 600:
                leido = _pod.feed(mias[0]["feed"])
                if leido.get("ok"):
                    _guardar_episodios(pid, leido["episodios"])
                    _db(
                        "UPDATE podcasts SET refresco=? WHERE id=?",
                        (time.strftime("%Y-%m-%d %H:%M:%S"), pid),
                    )
            episodios = _db(
                "SELECT * FROM podcast_episodios WHERE podcast_id=? "
                "ORDER BY publicado DESC, rowid DESC LIMIT 200",
                (pid,),
            )
            self._json({"ok": True, "podcast": mias[0], "episodios": episodios})
            return

        if ruta == "/api/podcasts/quitar":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            pid = str(cuerpo.get("podcast") or "").strip()
            _db("DELETE FROM podcasts WHERE id=? AND usuario_id=?", (pid, u["id"]))
            _db("DELETE FROM podcast_episodios WHERE podcast_id=?", (pid,))
            self._json({"ok": True})
            return

        if ruta == "/api/podcasts/estado":
            """Marcar escuchado / recordar por dónde se va (al darle a play)."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            pid = str(cuerpo.get("podcast") or "").strip()
            guid = str(cuerpo.get("guid") or "").strip()
            if not pid or not guid:
                self._json({"ok": False, "error": "falta el episodio"}, 400)
                return
            campos, valores = [], []
            if "escuchado" in cuerpo:
                campos.append("escuchado=?")
                valores.append(1 if cuerpo.get("escuchado") else 0)
            if cuerpo.get("posicion") is not None:
                campos.append("posicion=?")
                try:
                    valores.append(max(0, int(cuerpo.get("posicion") or 0)))
                except Exception:
                    valores.append(0)
            if campos:
                _db(
                    "UPDATE podcast_episodios SET "
                    + ", ".join(campos)
                    + " WHERE podcast_id=? AND guid=?",
                    valores + [pid, guid],
                )
            self._json({"ok": True})
            return

        # ------------- el resolvedor de casa (el Mac de Albert) -------------
        # Cuando el servidor está estrangulando YouTube, se le puede pedir a
        # un ordenador de casa (IP residencial) que resuelva la dirección del
        # audio. Todo es opcional: sin configurar, no se usa y no pasa nada.

        if ruta == "/api/cancion-intro":
            """El punto donde empieza la música de verdad (la intro).

            GET  ?id=       → {inicio: segundos o null}
            POST {id, inicio, confianza} → guarda si es fiable

            Lo mide el navegador mientras suena (energía vs media de la
            canción). Reglas de seguridad: solo se acepta un salto entre 2 y
            25 segundos; nunca se modifica el fichero, solo el arranque."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cid = str(cuerpo.get("id") if cuerpo else "").strip()
            if not cid and cuerpo == {}:
                # GET: leer el punto guardado
                try:
                    qs = dict(
                        kv.split("=", 1) for kv in self.path.split("?", 1)[1].split("&")
                    )
                    cid = str(qs.get("id") or "").strip()
                except Exception:
                    cid = ""
            if not cid:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            if cuerpo and (cuerpo.get("inicio") is not None):
                # POST: guardar
                try:
                    inicio = float(cuerpo.get("inicio") or 0)
                except (TypeError, ValueError):
                    self._json({"ok": False, "error": "inicio no válido"}, 400)
                    return
                try:
                    conf = float(cuerpo.get("confianza") or 0)
                except (TypeError, ValueError):
                    conf = 0.0
                # FUERA DE RANGO = no es una intro creíble: se ignora. Es la
                # red de seguridad contra falsos positivos (Albert).
                if inicio < 2 or inicio > 25:
                    self._json(
                        {"ok": True, "guardado": False, "motivo": "fuera de rango"}
                    )
                    return
                previa = _db(
                    "SELECT confianza FROM cancion_intro WHERE cancion_id=?", (cid,)
                )
                if previa and (previa[0].get("confianza") or 0) >= conf:
                    self._json(
                        {
                            "ok": True,
                            "guardado": False,
                            "motivo": "había una igual o mejor",
                        }
                    )
                    return
                _db(
                    "INSERT OR REPLACE INTO cancion_intro"
                    " (cancion_id, inicio, confianza, cuando)"
                    " VALUES (?,?,?,?)",
                    (cid, inicio, conf, time.strftime("%Y-%m-%d %H:%M:%S")),
                )
                self._json({"ok": True, "guardado": True})
                return
            # GET: devolver el punto guardado (o null)
            filas = _db("SELECT inicio FROM cancion_intro WHERE cancion_id=?", (cid,))
            self._json(
                {"ok": True, "inicio": (filas[0].get("inicio") if filas else None)}
            )
            return

        if ruta == "/api/cancion-tempo":
            """Guarda el tempo y la tonalidad medidos por el navegador.

            POST {id, bpm, tonalidad, modo, confianza}

            Lo mide el navegador mientras suena la canción (js/medir-tempo.js):
            el audio ya está pasando por el analizador, así que no se descarga
            nada ni se gasta disco. Si la medida no es clara, el navegador ni
            lo manda: aquí no se inventa ningún número."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cid = str(cuerpo.get("id") or "").strip()
            if not cid:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            filas = _db("SELECT id FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción desconocida"}, 404)
                return
            try:
                bpm = float(cuerpo.get("bpm"))
            except (TypeError, ValueError):
                self._json({"ok": False, "error": "tempo no válido"}, 400)
                return
            if bpm < 30 or bpm > 300:
                self._json({"ok": False, "error": "tempo no válido"}, 400)
                return
            tono = str(cuerpo.get("tonalidad") or "")[:4]
            modo = str(cuerpo.get("modo") or "")[:8]
            try:
                conf = float(cuerpo.get("confianza") or 0)
            except (TypeError, ValueError):
                conf = 0.0
            if modo not in ("mayor", "menor", ""):
                modo = ""
            # Si ya había una medida con MÁS confianza, se respeta la vieja:
            # la mejor información manda, no la última.
            previa = _db(
                "SELECT confianza FROM cancion_analisis WHERE cancion_id=?", (cid,)
            )
            if previa and (previa[0].get("confianza") or 0) > conf:
                self._json({"ok": True, "guardado": False, "motivo": "había una mejor"})
                return
            _db(
                "INSERT OR REPLACE INTO cancion_analisis"
                " (cancion_id, bpm, tonalidad, modo, confianza, cuando)"
                " VALUES (?,?,?,?,?,?)",
                (cid, bpm, tono, modo, conf, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            self._json({"ok": True, "guardado": True})
            return

        if ruta == "/api/cancion-analizar":
            """Analiza UNA canción (BPM y tonalidad) con el binario de Rust.

            POST {id}          → analiza esa canción y guarda el resultado
            POST {todas: 1}    → analiza todas las que tengan audio local,
                                 en segundo plano (puede tardar)

            Solo las canciones con audio EN CASA se pueden analizar: las de
            YouTube habría que descargarlas, y eso no se hace a la ligera.
            Sin el binario compilado se responde con honestidad: no se
            inventa ningún número."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.soundds_audio import analizar_wav
            except Exception:
                self._json({"ok": False, "error": "sin analizador"})
                return
            import wave as _wave

            def _analizar_una(cid):
                filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
                if not filas:
                    return None
                c = filas[0]
                archivo = (c.get("archivo") or "").strip()
                if not archivo:
                    return None  # no es de casa: no se puede
                ruta_local = os.path.join(
                    DATOS,
                    "musica",
                    archivo[len("musica/") :]
                    if archivo.startswith("musica/")
                    else archivo,
                )
                if not os.path.isfile(ruta_local):
                    return None
                res = analizar_wav(ruta_local)
                if not res:
                    return None
                _db(
                    "INSERT OR REPLACE INTO cancion_analisis"
                    " (cancion_id, bpm, tonalidad, modo, confianza, cuando)"
                    " VALUES (?,?,?,?,?,?)",
                    (
                        cid,
                        res.get("bpm"),
                        res.get("tonalidad"),
                        res.get("modo"),
                        res.get("confianza_bpm"),
                        time.strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                return res

            if cuerpo.get("todas"):
                ids = [
                    r["id"]
                    for r in _db(
                        "SELECT id FROM canciones WHERE archivo IS NOT NULL"
                        " AND archivo != ''"
                    )
                ]
                hechas = []
                for cid in ids:
                    try:
                        r = _analizar_una(cid)
                        if r:
                            hechas.append((cid, r.get("bpm")))
                    except Exception:
                        continue
                self._json(
                    {"ok": True, "analizadas": len(hechas), "detalle": hechas[:50]}
                )
                return

            cid = str(cuerpo.get("id") or "").strip()
            if not cid:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            try:
                res = _analizar_una(cid)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:160]})
                return
            if not res:
                self._json(
                    {"ok": False, "error": "no se pudo analizar (¿tiene audio local?)"}
                )
                return
            self._json({"ok": True, "analisis": res})
            return

        if ruta == "/api/admin/tv-codigos":
            # Códigos de instalación de la APK en la tele (solo admin).
            if self._solo_admin(u, ruta):
                return
            if self.command == "GET":
                self._json(
                    {
                        "ok": True,
                        "codigos": tv_codigos.listar(),
                        "vigencia_horas": tv_codigos.VIGENCIA_SEGUNDOS // 3600,
                    }
                )
                return
            if self.command == "POST":
                accion = (cuerpo.get("accion") or "crear").strip()
                if accion == "crear":
                    codigo = tv_codigos.crear(cuerpo.get("nota") or "")
                    print(
                        "[tv] código nuevo generado (no se imprime el valor)",
                        flush=True,
                    )
                    self._json({"ok": True, "codigo": codigo})
                    return
                if accion == "borrar":
                    self._json({"ok": tv_codigos.borrar(cuerpo.get("codigo"))})
                    return
                self._json({"ok": False, "error": "acción desconocida"}, 400)
                return
            self._json({"ok": False, "error": "método no permitido"}, 405)
            return
        if ruta == "/api/admin/tv-codigos":
            # Códigos de instalación de la APK en la tele (solo admin).
            if self._solo_admin(u, ruta):
                return
            if self.command == "GET":
                self._json(
                    {
                        "ok": True,
                        "codigos": tv_codigos.listar(),
                        "vigencia_horas": tv_codigos.VIGENCIA_SEGUNDOS // 3600,
                    }
                )
                return
            if self.command == "POST":
                accion = (cuerpo.get("accion") or "crear").strip()
                if accion == "crear":
                    codigo = tv_codigos.crear(cuerpo.get("nota") or "")
                    print(
                        "[tv] código nuevo generado (no se imprime el valor)",
                        flush=True,
                    )
                    self._json({"ok": True, "codigo": codigo})
                    return
                if accion == "borrar":
                    self._json({"ok": tv_codigos.borrar(cuerpo.get("codigo"))})
                    return
                self._json({"ok": False, "error": "acción desconocida"}, 400)
                return
            self._json({"ok": False, "error": "método no permitido"}, 405)
            return
        if ruta == "/api/admin/resolver-casa":
            if self._solo_admin(u, ruta):
                return
            cfg = config_leer()
            url = (cfg.get("resolvedor_casa_url") or "").strip()
            token = (cfg.get("resolvedor_casa_token") or "").strip()
            if self.command == "GET":
                estado = {"configurado": bool(url and token), "url": url}
                if url and token:
                    try:
                        import urllib.request as _ur

                        pet = _ur.Request(
                            url.rstrip("/") + "/salud", headers={"X-Token": token}
                        )
                        with _ur.urlopen(pet, timeout=8) as f:
                            d = json.loads(f.read().decode("utf-8", "replace"))
                        estado["vivo"] = bool(d.get("ok"))
                    except Exception as e:
                        estado["vivo"] = False
                        estado["error"] = str(e)[:80]
                self._json({"ok": True, **estado})
                return
            if self.command == "POST":
                accion = cuerpo.get("accion") or "guardar"
                if accion == "quitar":
                    config_guardar(
                        {"resolvedor_casa_url": "", "resolvedor_casa_token": ""}
                    )
                    self._json({"ok": True})
                    return
                nueva = (cuerpo.get("url") or "").strip()
                clave = (cuerpo.get("token") or "").strip()
                if accion == "probar":
                    if not nueva:
                        nueva, clave = url, token
                    if not nueva or not clave:
                        self._json(
                            {"ok": False, "error": "falta la dirección o el token"}, 400
                        )
                        return
                    import urllib.request as _ur

                    pet = _ur.Request(
                        nueva.rstrip("/") + "/salud", headers={"X-Token": clave}
                    )
                    try:
                        with _ur.urlopen(pet, timeout=8) as f:
                            d = json.loads(f.read().decode("utf-8", "replace"))
                        self._json(
                            {
                                "ok": True,
                                "vivo": bool(d.get("ok")),
                                "servicio": d.get("servicio"),
                            }
                        )
                    except Exception as e:
                        self._json({"ok": False, "vivo": False, "error": str(e)[:120]})
                    return
                if len(nueva) < 8 or len(clave) < 16:
                    self._json(
                        {"ok": False, "error": "la dirección o el token son cortos"},
                        400,
                    )
                    return
                # La clave de autoarranque TAMBIÉN se guarda (se me olvidó y
                # por eso el Mac recibía «clave no válida»). Si el campo viene
                # vacío, se deja la que hubiera.
                poner = {"resolvedor_casa_url": nueva, "resolvedor_casa_token": clave}
                clave_auto = (cuerpo.get("clave") or "").strip()
                if clave_auto:
                    poner["resolvedor_casa_clave"] = clave_auto
                config_guardar(poner)
                self._json({"ok": True})
                return
            self._json({"ok": False, "error": "método no válido"}, 405)
            return

        if ruta == "/api/listas":
            if self.command == "GET":
                # Las mías, las que me han compartido y las PÚBLICAS de
                # otros. Las privadas de otro, ni se ven.
                listas = _db(
                    "SELECT l.*, (SELECT COUNT(*) FROM lista_canciones x "
                    "WHERE x.lista_id = l.id) AS n_canciones "
                    "FROM listas l WHERE l.usuario_id=? OR l.id IN "
                    "(SELECT lista_id FROM lista_compartida WHERE usuario_id=?) "
                    "OR l.publica=1 ORDER BY l.cuando DESC LIMIT 100",
                    (u["id"], u["id"]),
                )
                self._json({"listas": listas})
                return
            nombre = (cuerpo.get("nombre") or "").strip()
            if not nombre:
                self._json({"ok": False, "error": "ponle un nombre"}, 400)
                return
            # Un nombre largo NO es un error: se recorta a 60 letras, que es
            # el tope de la columna. Antes se rechazaba con «ponle un nombre
            # (hasta 60 letras)» y el nombre que venía de una lista de otra
            # plataforma (que suele ser largo) dejaba a la persona sin poder
            # crear la lista (Albert, 03/12/2026).
            nombre = nombre[:60]
            lid = "l_" + secrets.token_hex(6)
            # Una lista nace PRIVADA (publica=0). Hacerla pública es otro
            # paso, y compartirla con alguien concreto, otro: se hace por
            # correo con /api/lista-invitar (nunca con un listado de usuarios).
            _db(
                "INSERT INTO listas (id, usuario_id, nombre, compartida, "
                "publica, cuando) VALUES (?,?,?,?,?,?)",
                (lid, u["id"], nombre[:60], 0, 0, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
            self._json({"ok": True, "lista": filas[0]})
            return

        if ruta == "/api/lista-inteligente":
            # Una lista inteligente es una lista NORMAL: se crea una vez con
            # las canciones que cumplen el criterio HOY. No se recalcula sola
            # (si mañana cambia lo que más suena, la lista no se mueve sola
            # bajo los pies de quien la está escuchando).
            criterio = str(cuerpo.get("criterio") or "")
            reglas = cuerpo.get("reglas") if isinstance(cuerpo.get("reglas"), dict) else None
            if reglas is not None:
                criterio = "reglas:" + json.dumps(reglas, ensure_ascii=False, sort_keys=True)
            elif criterio not in CRITERIOS_INTELIGENTES:
                self._json({"ok": False, "error": "criterio desconocido"}, 400)
                return
            nombre = (cuerpo.get("nombre") or "").strip()
            if len(nombre) > 60:
                nombre = nombre[:60]
            if not nombre:
                # En el idioma de la cuenta: en catalán salía «Descubrimientos
                # recientes» en castellano (auditoría 21/12/2026).
                if ((u.get("pref") or {}).get("idioma") or "es") == "ca":
                    nombre = {
                        "mas_escuchadas": "El que més escolto",
                        "descubiertas": "Descobriments recents",
                        "favoritas": "Les meves favorites",
                        "sin_escuchar": "Per retrobar",
                        "artista_top": "El meu artista de sempre",
                    }.get(criterio, "La meva llista intel·ligent")
                else:
                    nombre = {
                        "mas_escuchadas": "Lo que más escucho",
                        "descubiertas": "Descubrimientos recientes",
                        "favoritas": "Mis favoritas",
                        "sin_escuchar": "Para reencontrar",
                        "artista_top": "Mi artista de siempre",
                    }.get(criterio, "Mi lista inteligente")
            ids = _ids_regla_inteligente(u["id"], criterio, cuerpo.get("limite") or 50)
            if not ids:
                self._json(
                    {"ok": False, "error": "no hay canciones que cumplan ese criterio"},
                    400,
                )
                return
            lid = "l_" + secrets.token_hex(6)
            cuando = time.strftime("%Y-%m-%d %H:%M:%S")
            _db(
                "INSERT INTO listas (id, usuario_id, nombre, compartida, "
                "publica, regla, regla_limite, refrescada, cuando) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    lid,
                    u["id"],
                    nombre,
                    0,
                    0,
                    criterio,
                    int(cuerpo.get("limite") or 50),
                    cuando,
                    cuando,
                ),
            )
            for orden, cid in enumerate(ids):
                _db("INSERT INTO lista_canciones VALUES (?,?,?)", (lid, cid, orden))
            canciones = _db(
                "SELECT c.* FROM canciones c JOIN lista_canciones lc "
                "ON lc.cancion_id = c.id WHERE lc.lista_id=? "
                "ORDER BY lc.orden, lc.rowid",
                (lid,),
            )
            self._json(
                {
                    "ok": True,
                    "lista": {
                        "id": lid,
                        "nombre": nombre,
                        "cuando": cuando,
                        "usuario_id": u["id"],
                        "compartida": 0,
                    },
                    "canciones": canciones,
                    "total": len(canciones),
                }
            )
            return

        if ruta == "/api/lista":
            lid = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
            # Si es una lista inteligente y ha pasado el tiempo, se refresca
            # AQUÍ, en silencio: quien la abre ve ya lo que toca hoy, sin
            # pulsar nada (Albert, 04/12/2026). Si el servidor falla, la
            # lista se sirve como estaba: peor es no servirla.
            refrescada = False
            if filas and filas[0].get("regla") and _lista_inteligente_toca(lid):
                try:
                    _lista_inteligente_refrescar(lid)
                    refrescada = True
                    filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
                except Exception as e:
                    print("[SoundDS] lista inteligente sin refrescar: %s" % e)
            # Se une el análisis (BPM/tonalidad) IGUAL que en la biblioteca:
            # las fichas de una lista también alimentan la cola y el modo mix
            # necesita el tempo de cada canción para elegir la siguiente. Sin
            # esto, al reproducir una lista el mix se quedaba ciego.
            try:
                filas_a = _db("SELECT * FROM cancion_analisis")
            except Exception:
                filas_a = []
            analisis = {r["cancion_id"]: r for r in filas_a}
            filas_c = _db(
                "SELECT c.* FROM canciones c JOIN lista_canciones lc "
                "ON lc.cancion_id = c.id WHERE lc.lista_id=? "
                "ORDER BY lc.orden, lc.rowid",
                (lid,),
            )
            canciones = [
                dict(
                    f,
                    bpm=(analisis.get(f["id"]) or {}).get("bpm"),
                    tonalidad=(analisis.get(f["id"]) or {}).get("tonalidad"),
                    modo=(analisis.get(f["id"]) or {}).get("modo"),
                )
                for f in filas_c
            ]
            self._json(
                {
                    "ok": True,
                    "lista": filas[0],
                    "canciones": canciones,
                    "puedoEditar": edita,
                    "esMia": filas[0]["usuario_id"] == u["id"],
                    "refrescada": refrescada,
                }
            )
            return

        if ruta == "/api/lista-refrescar":
            # El botón «Actualizar» de una lista inteligente: la recalcula
            # YA, sin esperar a que pase el tiempo.
            lid = cuerpo.get("lista") or ""
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
            if not filas or not filas[0].get("regla"):
                self._json(
                    {"ok": False, "error": "esta lista no se actualiza sola"}, 400
                )
                return
            n = _lista_inteligente_refrescar(lid, forzar=True)
            if n is None:
                self._json(
                    {
                        "ok": False,
                        "error": "no hay canciones que cumplan ese "
                        "criterio ahora mismo",
                    },
                    400,
                )
                return
            canciones = _db(
                "SELECT c.* FROM canciones c JOIN lista_canciones lc "
                "ON lc.cancion_id = c.id WHERE lc.lista_id=? "
                "ORDER BY lc.orden, lc.rowid",
                (lid,),
            )
            self._json(
                {
                    "ok": True,
                    "lista": filas[0],
                    "canciones": canciones,
                    "total": n,
                    "refrescada": True,
                }
            )
            return

        if ruta == "/api/lista-busqueda":
            """Crear una lista nueva con las fichas de una búsqueda (tope 50).

            Guarda cada ficha en la biblioteca (referencia, sin audio) y la
            añade a la lista. Los duplicados y las que ya estaban se saltan.
            Petición del Albert: buscar un artista → un toque → lista con
            todas sus canciones (19/12/2026)."""
            nombre = (cuerpo.get("nombre") or "").strip()[:60]
            fichas = cuerpo.get("fichas") or []
            if not nombre or not isinstance(fichas, list) or not fichas:
                self._json({"ok": False, "error": "falta nombre o canciones"}, 400)
                return
            lid = "l_" + secrets.token_hex(6)
            _db(
                "INSERT INTO listas (id, usuario_id, nombre, compartida, "
                "publica, cuando) VALUES (?,?,?,?,?,?)",
                (lid, u["id"], nombre, 0, 0,
                 time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            anadidas = 0
            for ficha in fichas[:50]:
                if not isinstance(ficha, dict):
                    continue
                fuente = (ficha.get("fuente") or "").strip()
                titulo = (ficha.get("titulo") or "").strip()
                if not fuente or not titulo:
                    continue
                # La ficha a la biblioteca (reutiliza si ya existe) — la
                # misma lógica que /api/guardar pero en lote y silenciosa.
                try:
                    guardada = _guardar_ficha_candidato(ficha, u["id"])
                    cid = (guardada or {}).get("id") if isinstance(guardada, dict) else None
                except Exception:
                    continue
                if not cid:
                    continue
                if _db(
                    "SELECT 1 FROM lista_canciones WHERE lista_id=? AND cancion_id=?",
                    (lid, cid),
                ):
                    continue
                orden = (
                    _db(
                        "SELECT MAX(orden) AS m FROM lista_canciones WHERE lista_id=?",
                        (lid,),
                    )[0]["m"]
                    or 0
                )
                _db("INSERT INTO lista_canciones VALUES (?,?,?)",
                    (lid, cid, orden + 1))
                anadidas += 1
            self._json({"ok": True, "lista": lid, "total": anadidas})
            return

        if ruta == "/api/lista-anadir":
            # Añadir a una lista guarda una REFERENCIA a la ficha: no copia la
            # canción en la biblioteca y no descarga nada.
            lid = cuerpo.get("lista")
            cid = cuerpo.get("cancion")
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json(
                    {
                        "ok": False,
                        "error": "solo escuchas esta lista: no puedes cambiarla",
                    },
                    403,
                )
                return
            # La canción tiene que existir Y ser de esta cuenta o de la casa:
            # si no, se podría sacar la ficha privada de otro usuario poco a
            # poco añadiéndola a una lista propia y leyéndola después.
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción desconocida"}, 404)
                return
            if not _cancion_visible(u, cid):
                self._json(
                    {"ok": False, "error": "esa canción no está en tu biblioteca"}, 403
                )
                return
            if _db(
                "SELECT 1 FROM lista_canciones WHERE lista_id=? AND cancion_id=?",
                (lid, cid),
            ):
                self._json({"ok": True, "yaEstaba": True})
                return
            orden = (
                _db(
                    "SELECT MAX(orden) AS m FROM lista_canciones WHERE lista_id=?",
                    (lid,),
                )[0]["m"]
                or 0
            )
            _db("INSERT INTO lista_canciones VALUES (?,?,?)", (lid, cid, orden + 1))
            self._json({"ok": True})
            return

        if ruta == "/api/lista-quitar":
            lid, cid = cuerpo.get("lista"), cuerpo.get("cancion")
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json(
                    {
                        "ok": False,
                        "error": "solo escuchas esta lista: no puedes cambiarla",
                    },
                    403,
                )
                return
            _db(
                "DELETE FROM lista_canciones WHERE lista_id=? AND cancion_id=?",
                (lid, cid),
            )
            self._json({"ok": True})
            return

        if ruta == "/api/lista-renombrar":
            lid = cuerpo.get("lista")
            nombre = (cuerpo.get("nombre") or "").strip()
            if not nombre or len(nombre) > 60:
                self._json({"ok": False, "error": "ponle un nombre"}, 400)
                return
            if not _db(
                "SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])
            ):
                self._json(
                    {"ok": False, "error": "solo el dueño renombra su lista"}, 403
                )
                return
            _db("UPDATE listas SET nombre=? WHERE id=?", (nombre[:60], lid))
            self._json({"ok": True})
            return

        if ruta == "/api/lista-orden":
            lid, canciones = cuerpo.get("lista"), cuerpo.get("canciones") or []
            if not isinstance(canciones, list) or len(canciones) > 500:
                self._json({"ok": False, "error": "orden no válido"}, 400)
                return
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json(
                    {
                        "ok": False,
                        "error": "solo escuchas esta lista: no puedes cambiarla",
                    },
                    403,
                )
                return
            for i, cid in enumerate(canciones):
                _db(
                    "UPDATE lista_canciones SET orden=? WHERE lista_id=? AND cancion_id=?",
                    (i, lid, cid),
                )
            self._json({"ok": True})
            return

        if ruta == "/api/lista-borrar":
            lid = cuerpo.get("lista")
            if not _db(
                "SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])
            ):
                self._json({"ok": False, "error": "solo el dueño borra su lista"}, 403)
                return
            _db("DELETE FROM listas WHERE id=?", (lid,))
            _db("DELETE FROM lista_canciones WHERE lista_id=?", (lid,))
            _db("DELETE FROM lista_compartida WHERE lista_id=?", (lid,))
            self._json({"ok": True})
            return

        # ---- compartir una lista, usuario por usuario ----
        # Lo hace el DUEÑO desde su Configuración (no es cosa de administración):
        # cada usuario decide con quién comparte cada lista suya.
        if ruta == "/api/lista-aceptar":
            """Acepta una lista compartida desde el enlace del correo.

            El token es la autorizacion: lleva la lista, la persona y la
            caducidad, firmados por el servidor. Se usa UNA sola vez y
            aceptar dos veces no rompe nada (idempotente)."""
            tok = (cuerpo.get("token") or "").strip()
            valido = _token_lista_valido(tok)
            if not valido:
                self._json({"ok": False, "error": "enlace no valido"}, 400)
                return
            lid, uid = valido
            filas = _db("SELECT * FROM listas WHERE id=?", (lid,))
            if not filas:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            # UN SOLO USO: se comprueba ANTES de tocar nada. Un enlace
            # reutilizado (reenviado, reabierto) se rechaza.
            if not _token_lista_usar(tok):
                self._json(
                    {"ok": False, "error": "este enlace ya se ha utilizado"}, 400
                )
                return
            # idempotente: si la lista ya estaba compartida con esa persona,
            # no pasa nada (no se duplica ni se rompe)
            ya = _db(
                "SELECT 1 FROM lista_compartida WHERE lista_id=? AND usuario_id=?",
                (lid, uid),
            )
            if not ya:
                _db(
                    "INSERT OR REPLACE INTO lista_compartida "
                    "(lista_id, usuario_id, puede_editar, cuando) "
                    "VALUES (?,?,?,?)",
                    (lid, uid, 0, time.strftime("%Y-%m-%d %H:%M:%S")),
                )
            self._json({"ok": True, "lista": filas[0]["nombre"], "yaEstaba": bool(ya)})
            return

        # ---- hacer una lista pública o volver a ocultarla ----
        # Solo el dueño. No toca canciones ni orden: cambia la visibilidad y
        # nada más (una lista privada puede hacerse pública y volver atrás
        # cuando quiera su creador).
        if ruta == "/api/lista-visibilidad":
            lid = cuerpo.get("lista")
            publica = bool(cuerpo.get("publica"))
            if not _db(
                "SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])
            ):
                self._json(
                    {"ok": False, "error": "solo el dueño cambia la visibilidad"}, 403
                )
                return
            _db("UPDATE listas SET publica=? WHERE id=?", (1 if publica else 0, lid))
            self._json({"ok": True, "publica": publica})
            return

        if ruta == "/api/lista-compartir":
            lid = (
                cuerpo.get("lista")
                if self.command == "POST"
                else (parse_qs(urlparse(self.path).query).get("lista") or [""])[0]
            )
            if self.command == "GET":
                # Con quién está compartida y qué puede hacer cada uno. Solo
                # lo ve el dueño: la lista ajena no dice con quién la comparte.
                ve, _edita = _permiso_lista(u, lid)
                if not ve:
                    self._json({"ok": False, "error": "lista desconocida"}, 404)
                    return
                filas = _db(
                    "SELECT usuario_id, puede_editar FROM lista_compartida "
                    "WHERE lista_id=?",
                    (lid,),
                )
                demas = [x for x in usuarios()["usuarios"] if x["id"] != u["id"]]
                # «compartido» son SOLO los que están en la tabla de
                # compartidas, no todos los demás usuarios: si se listara a
                # todo el mundo, la configuración diría «1 compartida con» y
                # marcaría casillas de quien nunca la ha recibido.
                nombres = {x["id"]: x["usuario"] for x in demas}
                self._json(
                    {
                        "compartido": [
                            {
                                "usuario": nombres.get(f["usuario_id"], ""),
                                "id": f["usuario_id"],
                                "edita": bool(f["puede_editar"]),
                            }
                            for f in filas
                            if f["usuario_id"] in nombres
                        ],
                        "mias": bool(
                            _db(
                                "SELECT 1 FROM listas WHERE id=? AND usuario_id=?",
                                (lid, u["id"]),
                            )
                        ),
                    }
                )
                return
            if not _db(
                "SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])
            ):
                self._json(
                    {"ok": False, "error": "solo el dueño comparte su lista"}, 403
                )
                return
            elegidos = cuerpo.get("usuarios") or []
            edita = bool(cuerpo.get("puedeEditar", True))
            if not isinstance(elegidos, list) or len(elegidos) > 100:
                self._json({"ok": False, "error": "lista de usuarios no válida"}, 400)
                return
            # Solo se permiten usuarios que existen de verdad.
            validos = {x["id"] for x in usuarios()["usuarios"]}
            elegidos = [x for x in elegidos if x in validos and x != u["id"]][:100]
            antes = {
                f["usuario_id"]
                for f in _db(
                    "SELECT usuario_id FROM lista_compartida WHERE lista_id=?", (lid,)
                )
            }
            _db("DELETE FROM lista_compartida WHERE lista_id=?", (lid,))
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            for uid in elegidos:
                _db(
                    "INSERT OR REPLACE INTO lista_compartida "
                    "(lista_id, usuario_id, puede_editar, cuando) VALUES (?,?,?,?)",
                    (lid, uid, 1 if edita else 0, ahora),
                )
            # A los recién llegados se les avisa por correo, en su idioma y con
            # su enlace de baja. A los que ya la tenían no se les repite.
            # A los recién llegados se les crea una INVITACIÓN interna: la
            # verán dentro de SoundDS y decidirán allí. Nada de correos.
            nuevos = [x for x in elegidos if x not in antes]
            for uid in nuevos:
                _invitacion_crear(lid, u["id"], uid)
            self._json(
                {"ok": True, "compartidos": len(elegidos), "invitados": len(nuevos)}
            )
            return

        # ---------- invitaciones internas a listas (sin correo) ----------
        if ruta == "/api/lista-invitar":
            """Compartir una lista con personas concretas por su CORREO.

            Lo escribe a mano el dueño (no hay listado de usuarios: así nadie
            puede descubrir quién tiene cuenta). El servidor comprueba qué
            direcciones existen y dice cuáles no, con tope de ritmo para que
            no se pueda usar como buscador de personas."""
            lid = cuerpo.get("lista")
            correos = cuerpo.get("correos") or []
            if not isinstance(correos, list):
                self._json({"ok": False, "error": "correos no válidos"}, 400)
                return
            if not _db(
                "SELECT 1 FROM listas WHERE id=? AND usuario_id=?", (lid, u["id"])
            ):
                self._json(
                    {"ok": False, "error": "solo el dueño invita a su lista"}, 403
                )
                return
            if len(correos) > _INV_MAX_POR_VEZ:
                self._json(
                    {
                        "ok": False,
                        "error": "máximo %d direcciones por vez" % _INV_MAX_POR_VEZ,
                    },
                    400,
                )
                return
            if not _invitacion_ritmo_ok(u["id"]):
                self._json(
                    {
                        "ok": False,
                        "error": "demasiadas comprobaciones seguidas: espera un minuto",
                    },
                    429,
                )
                return
            destinatarios = []
            no_existen = []
            vistos = set()
            for cr in correos:
                c = _correo_normalizado(cr)
                if not c or c in vistos:
                    continue
                vistos.add(c)
                cuenta = _cuenta_por_correo(c)
                if not cuenta:
                    no_existen.append(c)
                    continue
                if cuenta["id"] == u["id"]:
                    continue
                destinatarios.append(cuenta)
            # Nada se guarda a medias: si alguna no existe, se avisa y NO se
            # crea ninguna invitación.
            if no_existen:
                self._json(
                    {
                        "ok": False,
                        "error": "esas direcciones no tienen cuenta",
                        "noExisten": no_existen,
                    },
                    400,
                )
                return
            ya = {
                f["destino_id"]
                for f in _db(
                    "SELECT destino_id FROM lista_invitaciones "
                    "WHERE lista_id=? AND estado='pendiente'",
                    (lid,),
                )
            }
            nuevas = 0
            for cuenta in destinatarios:
                if cuenta["id"] in ya:
                    continue
                _invitacion_crear(lid, u["id"], cuenta["id"])
                nuevas += 1
            self._json(
                {
                    "ok": True,
                    "invitados": nuevas,
                    "destinatarios": [x["usuario"] for x in destinatarios],
                }
            )
            return

        # ---------- avisos dentro de la aplicación (sin correo) ----------
        if ruta == "/api/avisos" and self.command == "GET":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            filas = _db(
                "SELECT id, texto, cuando, leido, enlace FROM "
                "avisos_usuario WHERE usuario_id=? ORDER BY id DESC LIMIT 30",
                (u["id"],),
            )
            self._json(
                {
                    "ok": True,
                    "avisos": [
                        {
                            "id": f["id"],
                            "texto": f["texto"],
                            "cuando": f["cuando"],
                            "leido": bool(f["leido"]),
                            "enlace": f["enlace"] or "",
                        }
                        for f in filas
                    ],
                }
            )
            return

        if ruta == "/api/avisos" and self.command == "POST":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            _db("UPDATE avisos_usuario SET leido=1 WHERE usuario_id=?", (u["id"],))
            self._json({"ok": True})
            return

        if ruta == "/api/invitaciones" and self.command == "GET":
            """Las invitaciones que ME han llegado (solo las mías)."""
            filas = _db(
                "SELECT * FROM lista_invitaciones WHERE destino_id=? "
                "AND estado='pendiente' ORDER BY cuando DESC LIMIT 50",
                (u["id"],),
            )
            out = []
            for f in filas:
                lista = _db("SELECT nombre FROM listas WHERE id=?", (f["lista_id"],))
                quien = usuario_por_id(f["de_id"])
                out.append(
                    {
                        "id": f["id"],
                        "lista": f["lista_id"],
                        "nombre": lista[0]["nombre"] if lista else "",
                        "de": (quien or {}).get("usuario") or "",
                        "cuando": f["cuando"],
                    }
                )
            self._json({"ok": True, "invitaciones": out})
            return

        if ruta == "/api/invitacion-responder":
            """Aceptar o rechazar una invitación. Lo comprueba el servidor:
               solo el destinatario, y solo si sigue pendiente."""
            iid = cuerpo.get("id")
            aceptar = bool(cuerpo.get("aceptar"))
            filas = _db("SELECT * FROM lista_invitaciones WHERE id=?", (iid,))
            if not filas or filas[0]["destino_id"] != u["id"]:
                self._json({"ok": False, "error": "invitación desconocida"}, 404)
                return
            f = filas[0]
            if f["estado"] != "pendiente":
                self._json(
                    {"ok": False, "error": "esa invitación ya está resuelta"}, 400
                )
                return
            if aceptar:
                _db(
                    "INSERT OR REPLACE INTO lista_compartida "
                    "(lista_id, usuario_id, puede_editar, cuando) VALUES (?,?,?,?)",
                    (f["lista_id"], u["id"], 0, time.strftime("%Y-%m-%d %H:%M:%S")),
                )
                _db(
                    "UPDATE lista_invitaciones SET estado='aceptada' WHERE id=?", (iid,)
                )
                nombre = _db("SELECT nombre FROM listas WHERE id=?", (f["lista_id"],))
                self._json(
                    {
                        "ok": True,
                        "estado": "aceptada",
                        "nombre": nombre[0]["nombre"] if nombre else "",
                    }
                )
                return
            _db("UPDATE lista_invitaciones SET estado='rechazada' WHERE id=?", (iid,))
            self._json({"ok": True, "estado": "rechazada"})
            return

        if ruta == "/api/letra-traducir":
            # Traducir la letra que se está enseñando, línea a línea (4.2.0).
            # La IA es nuestro orquestador de siempre (FreeLLMAPI); sin IA no
            # se inventa nada: se dice que no se ha podido.
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            lineas = cuerpo.get("lineas") or []
            if (
                not isinstance(lineas, list)
                or not lineas
                or len(lineas) > 120
                or not all(isinstance(x, str) and len(x) <= 240 for x in lineas)
            ):
                self._json(
                    {"ok": False, "error": "la letra no vale para traducir"}, 400
                )
                return
            destino = str(cuerpo.get("destino") or "es")[:2]
            try:
                from motor.orquestador_ia import completar_ia
            except Exception:
                self._json({"ok": False, "error": "sin traductor disponible"}, 503)
                return
            traducidas = _traducir_lineas(lineas, destino, completar_ia)
            if traducidas is None:
                self._json({"ok": False, "error": "no se ha podido traducir"}, 502)
                return
            self._json({"ok": True, "lineas": traducidas})
            return

        if ruta == "/api/letra-guardar":
            # Poner la letra a mano: la pega o la sube quien administra y se
            # guarda en el equipo. La siguiente vez ya es local y no se busca
            # en internet.
            if self._solo_admin(u, ruta):
                return
            cid = cuerpo.get("cancion")
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            texto = cuerpo.get("letra")
            if texto is not None:
                if len(texto) > 100000:
                    self._json(
                        {"ok": False, "error": "la letra es demasiado larga"}, 400
                    )
                    return
                if not letra_guardar(cid, texto):
                    self._json({"ok": False, "error": "no se pudo guardar"}, 500)
                    return
            self._json({"ok": True, "letra": letra_local(cid)})
            return

        # ---- historial y estadísticas por usuario (Fase 6) ----
        if ruta == "/api/wrapped":
            """Resumen personal de ESTA cuenta (SoundDS Wrapped).

            Se calcula siempre en el servidor y filtrado por el usuario de la
            sesión: nunca se pide un resumen de otro.

            Sobre los datos: el historial guarda la POSICIÓN de la canción cada
            poco tiempo, no una marca de «canción terminada». Contar cuántas
            veces se ha escuchado es fiel (se cuentan las veces que la posición
            volvió a empezar). Sumar segundos NO lo es, así que aquí no se
            muestra ningún «tiempo de escucha»: se dice que no está disponible
            en vez de inventarlo."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            periodo = (cuerpo.get("periodo") or "todo").strip().lower()
            desde = None
            if periodo == "semana":
                desde = time.strftime("%Y-%m-%d", time.localtime(_ahora() - 7 * 86400))
            elif periodo == "mes":
                desde = time.strftime("%Y-%m-%d", time.localtime(_ahora() - 30 * 86400))
            elif periodo == "anio":
                desde = time.strftime(
                    "%Y-%m-%d", time.localtime(_ahora() - 365 * 86400)
                )
            sql = (
                "SELECT h.cancion_id AS cid, h.segundos AS seg, h.cuando AS cuando "
                "FROM historial h WHERE h.usuario_id=?"
            )
            params = [u["id"]]
            if desde:
                sql += " AND h.cuando >= ?"
                params.append(desde)
            sql += " ORDER BY h.rowid"
            filas = _db(sql, params)
            # Una escucha empieza cuando la posición vuelve a empezar: dentro de
            # una misma escucha la posición solo sube.
            por_cancion = {}
            anterior = {}
            for f in filas:
                cid, seg, cuando = f["cid"], f["seg"] or 0, f["cuando"] or ""
                prev = anterior.get(cid)
                nueva = prev is None or seg < prev - 2
                if cid not in por_cancion:
                    por_cancion[cid] = {
                        "escuchas": 0,
                        "ultima": cuando,
                        "primera": cuando,
                    }
                if nueva:
                    por_cancion[cid]["escuchas"] += 1
                if cuando > por_cancion[cid]["ultima"]:
                    por_cancion[cid]["ultima"] = cuando
                if cuando and (
                    not por_cancion[cid]["primera"]
                    or cuando < por_cancion[cid]["primera"]
                ):
                    por_cancion[cid]["primera"] = cuando
                anterior[cid] = seg
            # Los títulos, de la biblioteca (LEFT JOIN: si la canción ya no
            # está, la escucha sigue contando).
            fichas = {c["id"]: c for c in _db("SELECT * FROM canciones")}
            canciones = []
            for cid, d in por_cancion.items():
                c = fichas.get(cid)
                canciones.append(
                    {
                        "id": cid,
                        "titulo": (c or {}).get("titulo") or "—",
                        "artista": (c or {}).get("artista") or "—",
                        "album": (c or {}).get("album") or "",
                        "escuchas": d["escuchas"],
                        "ultima": d["ultima"],
                        "primera": d["primera"],
                    }
                )
            canciones.sort(key=lambda x: -x["escuchas"])

            # Artistas y álbumes favoritos, agrupados
            def agrupar(clave):
                tot = {}
                for c in canciones:
                    if not c.get(clave):
                        continue
                    k = c[clave]
                    tot[k] = tot.get(k, 0) + c["escuchas"]
                return sorted(
                    ({"nombre": k, "escuchas": v} for k, v in tot.items()),
                    key=lambda x: -x["escuchas"],
                )

            # Días con actividad
            dias = {}
            for f in filas:
                dia = (f["cuando"] or "")[:10]
                if dia:
                    dias[dia] = dias.get(dia, 0) + 1
            self._json(
                {
                    "ok": True,
                    "usuario": u["usuario"],
                    "periodo": periodo,
                    "desde": desde,
                    "canciones": canciones[:10],
                    "artistas": agrupar("artista")[:5],
                    "albumes": agrupar("album")[:5],
                    "dias": sorted(
                        ({"fecha": k, "escuchas": v} for k, v in dias.items()),
                        key=lambda x: -x["escuchas"],
                    )[:5],
                    "descubrimientos": [c for c in canciones if c["primera"]][-3:],
                    "total_escuchas": sum(c["escuchas"] for c in canciones),
                    "no_disponible": ["tiempo de escucha"],
                }
            )
            return

        # ---- Experience (fase 1): actividad y eventos de escucha ----
        # Todo va con el usuario de la sesión: nadie puede tocar el de otro.
        if ruta == "/api/experience/actividad":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            actividad = str(cuerpo.get("actividad") or "")[:20]
            if actividad not in ACTIVIDADES:
                self._json({"ok": False, "error": "actividad desconocida"}, 400)
                return
            if not _experience_activa(u):
                # Quien no quiere guardar su actividad musical, no la guarda.
                self._json(
                    {"ok": False, "error": "registro de Experience desactivado"}, 403
                )
                return
            # La fecha normal la pone el servidor. Solo en modo simulado se
            # acepta una «cuando» externa: el simulador reparte los intervalos
            # de actividad por varios días.
            cuando = str(cuerpo.get("cuando") or "")[:19] if MODO_SIMULADO else ""
            if not _fecha_valida(cuando):
                cuando = time.strftime("%Y-%m-%d %H:%M:%S")
            cerrada = _cerrar_intervalo(u["id"], cuando)
            if actividad != "ninguna":
                _abrir_intervalo(u["id"], actividad, cuando)
            self._json(
                {
                    "ok": True,
                    "actividad": actividad,
                    "cerrada": cerrada,
                    "cuando": cuando,
                }
            )
            return

        if ruta == "/api/experience/fin":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _experience_activa(u):
                self._json({"ok": True, "cerrada": None})
                return
            # Igual: el instante de cierre lo pone el servidor, salvo en modo
            # simulado, donde el simulador decide cuándo acaba la actividad.
            cuando = str(cuerpo.get("cuando") or "")[:19] if MODO_SIMULADO else ""
            if not _fecha_valida(cuando):
                cuando = time.strftime("%Y-%m-%d %H:%M:%S")
            cerrada = _cerrar_intervalo(u["id"], cuando)
            self._json({"ok": True, "cerrada": cerrada})
            return

        if ruta == "/api/experience/estado":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            abierto = _intervalo_abierto(u["id"]) if _experience_activa(u) else None
            resumen = _resumen_experience(u["id"])
            self._json(
                {
                    "ok": True,
                    "registro": _experience_activa(u),
                    "actividad": abierto["actividad"] if abierto else None,
                    "desde": abierto["inicio"] if abierto else None,
                    **resumen,
                }
            )
            return

        if ruta == "/api/experience/evento":
            """Un evento del reproductor: inicio, fin, salto o repetición.

            Lleva la actividad que estuviera activa en ese momento: así la
            fase 2 puede saber qué música se escuchó con cada actividad sin
            tener que suponer nada."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _experience_activa(u):
                self._json({"ok": True, "guardado": False})
                return
            tipo = str(cuerpo.get("tipo") or "")[:20]
            if tipo not in ("inicio", "fin", "salto", "repeticion"):
                self._json({"ok": False, "error": "tipo desconocido"}, 400)
                return
            abierto = _intervalo_abierto(u["id"])
            _evento_escucha(
                u["id"],
                str(cuerpo.get("cancion") or "")[:40],
                abierto["actividad"] if abierto else "",
                tipo,
                cuerpo.get("segundos") or 0,
            )
            self._json(
                {
                    "ok": True,
                    "guardado": True,
                    "actividad": abierto["actividad"] if abierto else None,
                }
            )
            return

        # ---- Captura musical general (fuera de Experience) ----
        # Registra reproducciones, búsquedas y selecciones con el consentimiento
        # del usuario. Independiente de si hay una actividad Experience activa.
        if ruta == "/api/musica/captura":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _captura_activa(u):
                self._json(
                    {"ok": True, "guardado": False, "razon": "captura desactivada"}
                )
                return
            tipo = str(cuerpo.get("tipo") or "")[:20]
            if tipo not in ("inicio", "fin", "salto", "repeticion"):
                self._json({"ok": False, "error": "tipo desconocido"}, 400)
                return
            cancion = str(cuerpo.get("cancion") or "")[:40]
            segundos = float(cuerpo.get("segundos") or 0)
            origen = str(cuerpo.get("origen") or "desconocido")[:20]
            # La fecha normal la pone el servidor. Solo en modo simulado se
            # acepta una «cuando» que venga de fuera: el simulador necesita
            # repartir la actividad por varios días.
            cuando = str(cuerpo.get("cuando") or "")[:19] if MODO_SIMULADO else ""
            _evento_escucha_general(u["id"], cancion, origen, tipo, segundos, cuando)
            self._json({"ok": True, "guardado": True})
            return

        if ruta == "/api/musica/busqueda":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _captura_activa(u):
                self._json(
                    {"ok": True, "guardado": False, "razon": "captura desactivada"}
                )
                return
            consulta = str(cuerpo.get("consulta") or "")[:200]
            resultados_ids = cuerpo.get("resultados_ids") or []
            seleccionada = str(cuerpo.get("seleccionada") or "")[:40]
            # Igual que en el resto: la fecha la pone el servidor, salvo en
            # modo simulado, donde el simulador reparte las búsquedas por días.
            cuando = str(cuerpo.get("cuando") or "")[:19] if MODO_SIMULADO else ""
            if not _fecha_valida(cuando):
                cuando = time.strftime("%Y-%m-%d %H:%M:%S")
            _db(
                "INSERT INTO musica_busquedas "
                "(usuario_id, consulta, cuando, resultados_ids, seleccionada_id, "
                "simulada) "
                "VALUES (?,?,?,?,?,?)",
                (
                    u["id"],
                    consulta,
                    cuando,
                    json.dumps(resultados_ids),
                    seleccionada,
                    1 if MODO_SIMULADO else 0,
                ),
            )
            self._json({"ok": True})
            return

        if ruta == "/api/musica/perfil":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.recomendador import PerfilMusical

                perfil = PerfilMusical(_db).calcular(u["id"])
                self._json({"ok": True, "perfil": perfil})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/musica/recomendar":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            actividad = str(cuerpo.get("actividad") or "ninguna")[:20]
            limite = int(cuerpo.get("limite") or 20)
            excluir_conocidas = bool(cuerpo.get("excluir_conocidas", False))
            # «No me gusta»: se buscan tantas de más como excluidas y se
            # recorta tras filtrar (si no, al excluir las 10 enseñadas la
            # selección salía VACÍA — cazado en producción 12/12/2026).
            _excl0 = cuerpo.get("excluir_ids") or []
            limite_devolver = limite
            if isinstance(_excl0, list) and _excl0:
                limite = min(limite + len(_excl0[:100]), 60)
            # Ajuste rápido enviado desde el frontend (más energía, más tranquila, etc.)
            intencion_ajuste = cuerpo.get("intencion") or None
            # --- IA central: interpretar la petición del usuario ---
            peticion = str(cuerpo.get("peticion") or "")
            intencion_ia = None
            ia_usada = False
            ia_proveedor = ""
            ia_motivo = "" if peticion else "sin petición de texto"
            if peticion:
                try:
                    from motor.orquestador_ia import interpretar

                    # OJO: a la IA solo se le manda la actividad, NUNCA el
                    # nombre de la cuenta ni nada personal.
                    resp_ia = interpretar(peticion, {"actividad": actividad})
                    ia_proveedor = resp_ia.fuente if resp_ia.valida else ""
                    ia_motivo = (
                        ""
                        if resp_ia.valida
                        else (resp_ia.error or "sin intención válida")
                    )
                    if resp_ia.valida:
                        intencion_ia = resp_ia.intencion
                        ia_usada = True
                        # Si la IA sugirió una actividad diferente, usarla.
                        if (
                            intencion_ia.get("actividad")
                            and intencion_ia["actividad"] != "ninguna"
                        ):
                            actividad = intencion_ia["actividad"]
                except Exception as _e_ia:
                    # Si la IA falla en cualquier momento, motor convencional.
                    ia_motivo = "error: " + str(_e_ia)[:80]
            # Si vino un ajuste rápido (sin petición de texto), usarlo.
            if intencion_ajuste and not intencion_ia:
                intencion_ia = intencion_ajuste
            # --- ÁNIMO (Experience 4.0): primero el diccionario local, que
            # entiende «estoy apagado» o «estoy nervioso» al instante y sin
            # depender de ningún modelo. La IA solo entra si la frase no está
            # en el diccionario. ---
            animo = {"animo": "neutro", "palabra": "", "por_ia": False}
            try:
                from motor.animo import reconocer

                animo = reconocer(peticion or "", usar_ia=bool(intencion_ia))
            except Exception:
                pass
            try:
                from motor.recomendador import Recomendador

                rec = Recomendador(_db)
                curva = ""
                razones = {}
                memoria_ok = None
                eventos_memoria = None
                se_de_ti = None
                pedido_cuenta = None
                # Pedido EXPLICITO del usuario («música de The Beatles»,
                # «quiero música de navidad»): MANDA sobre cualquier ánimo.
                pedido = {}
                try:
                    from motor.animo import pedido_directo

                    pedido = pedido_directo(peticion or "")
                except Exception:
                    pedido = {}
                if pedido:
                    from motor.animo import (
                        _de_pedido,
                        memoria_suficiente_local,
                        razon_de_pedido,
                    )

                    # Objetivo: 15-20 canciones SIEMPRE que se pueda (Albert:
                    # «que me haga una selección de al menos 15-20»). Lo que
                    # pidió el usuario manda, y lo del mismo estilo se añade
                    # con su cuenta aparte para ser sincero.
                    sel = _de_pedido(
                        _db,
                        fuentes,
                        u["id"],
                        pedido,
                        limite,
                        objetivo=max(15, min(int(limite or 20), 20)),
                    )
                    lista = sel["canciones"]
                    pedido_cuenta = {
                        "del_pedido": sel.get("del_pedido", 0),
                        "del_estilo": sel.get("del_estilo", 0),
                        "objetivo": sel.get("objetivo", 20),
                    }
                    curva = "plana"
                    animo = {
                        "animo": "pedido",
                        "palabra": pedido.get("artista") or pedido.get("tema") or "",
                        "por_ia": False,
                    }
                    memoria_ok = memoria_suficiente_local(_db, u["id"])
                    razones = {}
                    for c in lista:
                        clave = str(c.get("id"))
                        razones[clave] = (
                            {
                                "tipo": "pedido",
                                "veces": 0,
                                "artista": pedido.get("artista")
                                or pedido.get("tema")
                                or "",
                            }
                            if c.get("origen") == "pedido"
                            else (
                                {
                                    "tipo": "estilo",
                                    "veces": 0,
                                    "artista": pedido.get("artista")
                                    or pedido.get("tema")
                                    or "",
                                    "genero": c.get("genero") or "",
                                }
                                if c.get("origen") == "estilo"
                                else razon_de_pedido(_db, u["id"], c, pedido)
                            )
                        )
                elif animo["animo"] != "neutro":
                    # Con estado reconocido: misa selección (recomendador de
                    # siempre, perfil REAL), pero ordenada por energía.
                    # Si el usuario pidió su género expreso («música latina
                    # para una fiesta») o dijo «sin X», eso MANDA sobre el
                    # género del ánimo: van desde la intención de la IA.
                    from motor.animo import seleccion as seleccion_animo

                    sel = seleccion_animo(
                        _db,
                        u["id"],
                        animo["animo"],
                        limite=limite,
                        generos_pedidos=(intencion_ia or {}).get("generos"),
                        exclusiones=(intencion_ia or {}).get("exclusiones"),
                    )
                    lista = sel["canciones"]
                    curva = sel["curva"]
                    razones = sel["razones"]
                    memoria_ok = sel["memoria"]
                    eventos_memoria = sel["eventos_ventana"]
                    se_de_ti = sel.get("se_de_ti")
                else:
                    lista = rec.recomendar(
                        u["id"],
                        actividad=actividad,
                        limite=limite,
                        excluir_conocidas=excluir_conocidas,
                        intencion_ia=intencion_ia,
                    )
                # Completar las fichas a medias ANTES de juzgar la
                # disponibilidad: sin `referencia` ni `archivo` no hay nada
                # que reproducir (ver `_completar_fichas`).
                lista = _completar_fichas(lista)
                lista = rec.validar_disponible(lista)
                # «No me gusta» del cuadro de selección: fuera las canciones
                # ya enseñadas, para que la búsqueda (con la misma frase)
                # traiga OTRAS (Albert, 12/12/2026).
                excluir_ids = cuerpo.get("excluir_ids") or []
                if isinstance(excluir_ids, list) and excluir_ids:
                    mal = {str(x)[:40] for x in excluir_ids[:100]}
                    lista = [c for c in lista if str(c.get("id")) not in mal]
                    lista = lista[:limite_devolver]
                # ¿Hay datos de los ÚLTIMOS 30 DÍAS? Si no, la app lo dice y
                # no recomienda de memoria (Albert, 08/12/2026). Si el motor no
                # lleva perfil (versiones simuladas), no se bloquea: se muestra
                # lo que haya.
                perfil = getattr(rec, "perfil", None)
                eventos_ventana = None
                ventana_dias = 30
                if eventos_memoria is not None:
                    # Con estado reconocido, la ventana la mide el motor de
                    # ánimo (tabla escucha_detalle): es la que dice si hay
                    # memoria suficiente para explicar la elección.
                    eventos_ventana = eventos_memoria
                if perfil is not None:
                    try:
                        p_v = perfil.obtener(u["id"]) or {}
                        if eventos_ventana is None:
                            eventos_ventana = int(p_v.get("total_eventos") or 0)
                        ventana_dias = p_v.get("ventana_dias") or 30
                    except Exception:
                        eventos_ventana = None
                self._json(
                    {
                        "ok": True,
                        "recomendaciones": lista,
                        "actividad": actividad,
                        "ia_usada": ia_usada,
                        "ia_proveedor": ia_proveedor,
                        "ia_motivo": ia_motivo,
                        "intencion": intencion_ia or {},
                        "animo": animo.get("animo", "neutro"),
                        "animo_palabra": animo.get("palabra", ""),
                        # Lo que escribió la persona, tal cual: el mensaje del
                        # ánimo lo cita entre comillas («para "lo que pedí"»,
                        # Albert, 12/12/2026). Solo vuelve a su propio cliente.
                        "peticion": peticion[:120],
                        "animo_por_ia": bool(animo.get("por_ia")),
                        "curva": curva,
                        "razones": razones,
                        "memoria": memoria_ok,
                        "se_de_ti": se_de_ti,
                        "pedido_cuenta": pedido_cuenta if pedido else None,
                        "ventana_dias": ventana_dias,
                        "eventos_ventana": eventos_ventana,
                        "datos_suficientes": eventos_ventana is None
                        or eventos_ventana > 0,
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Evento detallado de escucha (fase 3: memoria musical) ----
        # Registra lo que el reproductor reportó de verdad: tipo, segundos,
        # duración, porcentaje, origen, dispositivo, sesión.
        if ruta == "/api/musica/descubrir":
            """DESCUBRIR: canciones que NO están en tu biblioteca.

            De dónde salen (y en este orden de idea):
              · comunidad — lo que más escuchan los demás usuarios de esta
                SoundDS, SIN decir de quién;
              · deezer    — el top del día, resuelto a YouTube para que suene
                entero en vez de 30 segundos;
              · artistas  — tus artistas de siempre, con canciones suyas que
                no tienes.

            Si una canción no se puede resolver a algo que suene entero, no
            sale: no se inventa nada."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                limite = max(1, min(int(cuerpo.get("limite") or 20), 50))
            except Exception:
                limite = 20
            incluir = cuerpo.get("fuentes") or ["comunidad", "deezer", "artistas"]
            if isinstance(incluir, str):
                incluir = [incluir]
            try:
                from motor.descubrir import descubrir

                lista = descubrir(
                    _db, fuentes, u["id"], limite=limite, incluir=tuple(incluir)
                )
                self._json({"ok": True, "canciones": lista, "total": len(lista)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/musica/novedades":
            """LA PANTALLA DE FRESCURA: tops del día, álbumes, artistas,
            géneros para explorar y lo que escucha la comunidad (sin decir de
            quién). No hace falta haber escuchado nada: entra cualquiera y ve
            cosas nuevas.

            Las canciones van ya resueltas a versión ENTERA: si algo solo
            suena 30 segundos, no se enseña como canción."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.descubrir import novedades

                datos = novedades(_db, fuentes, u["id"])
                self._json({"ok": True, **datos})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/musica/radar":
            """RADAR SEMANAL: una lista que se renueva cada lunes.

            Las mismas piezas de siempre (comunidad, tops del día, géneros
            que no has tocado nunca), pero con la semana dentro del orden:
            cada lunes la lista cambia sola, sin que nadie tenga que
            acordarse de darle a «actualizar»."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.descubrir import radar

                datos = radar(_db, fuentes, u["id"])
                self._json(
                    {
                        "ok": True,
                        "semana": datos["semana"],
                        "canciones": datos["canciones"],
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/musica/descubrir-nunca":
            """NUNCA HAS OÍDO A…: de cada artista que escuchas, la canción
            suya que menos has oído (o ninguna). Joyas escondidas justo al
            lado de lo que te gusta."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.descubrir import nunca_has_oido

                lista = nunca_has_oido(_db, fuentes, u["id"])
                self._json({"ok": True, "canciones": lista})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/musica/entera":
            """La MISMA canción, pero sonando entera.

            Deezer e iTunes solo dejan oír 30 segundos. Con esto, cuando la
            persona toca una canción de esas, se busca la versión completa en
            YouTube y es la que suena. Si no se encuentra, se dice: nunca se
            hace sonar un adelanto como si fuera la canción."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            artista = str(cuerpo.get("artista") or "").strip()
            titulo = str(cuerpo.get("titulo") or "").strip()
            if not artista and not titulo:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            try:
                duracion = float(cuerpo.get("duracion") or 0)
            except Exception:
                duracion = 0.0
            try:
                from motor.descubrir import resolver_entera

                ficha = resolver_entera(
                    {"artista": artista, "titulo": titulo, "duracion": duracion},
                    fuentes,
                )
                if ficha:
                    self._json({"ok": True, "cancion": ficha})
                else:
                    self._json({"ok": False, "error": "sin_version_entera"})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        if ruta == "/api/reconocer":
            """Reconoce una canción entre las del catálogo de Shazam.

            El navegador manda el audio (WAV de 16 bits, en base64) y aquí se
            identifica. Sirve igual si viene del micrófono (Mac, Android) que
            de una grabación elegida (iPhone): en los dos casos es el SERVIDOR
            el que reconoce, que es justo lo que hace falta para que funcione
            en el iPhone, donde iOS no deja usar el micro.

            Si no se reconoce nada, se dice: nunca se inventa una canción."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            b64 = (cuerpo.get("audio") or "").strip()
            if not b64:
                self._json({"ok": False, "error": "falta el audio"}, 400)
                return
            # Tamaño razonable: 20 segundos a 44100 Hz mono 16 bits son ~1,7 MB,
            # que en base64 son ~2,3 MB. Con margen sobrado.
            if len(b64) > 6 * 1024 * 1024:
                self._json({"ok": False, "error": "audio demasiado largo"}, 413)
                return
            try:
                import base64
                import binascii

                wav = base64.b64decode(b64 + "===", validate=False)
            except (binascii.Error, ValueError, TypeError):
                self._json({"ok": False, "error": "audio ilegible"}, 400)
                return
            try:
                from motor.reconocer import reconocer_desde_wav

                ficha = reconocer_desde_wav(wav)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]}, 500)
                return
            if not ficha:
                self._json({"ok": False, "error": "no_reconocida"}, 404)
                return
            # La canción se busca entera en nuestras fuentes para que suene
            # completa, no el adelanto de ninguna tienda.
            try:
                from motor.fuentes import buscar

                consulta = "%s %s" % (
                    ficha.get("artista") or "",
                    ficha.get("titulo") or "",
                )
                cands = buscar(consulta.strip(), limite=5, incluir=("youtube",)) or []
            except Exception:
                cands = []
            self._json({"ok": True, "cancion": ficha, "para_sonar": cands})
            return

        # ================================================================
        # LO QUE NINGUNA OTRA APP TIENE (ronda de diciembre)
        # ================================================================

        if ruta == "/api/biografia":
            """Biografía del artista, de la Wikipedia en su idioma."""
            q = parse_qs(urlparse(self.path).query)
            artista = (q.get("artista") or [""])[0].strip()
            idioma = (q.get("idioma") or ["es"])[0].strip()
            if not artista:
                self._json({"ok": False, "error": "falta el artista"}, 400)
                return
            try:
                from motor.biografias import biografia

                bio = biografia(artista, idioma)
            except Exception:
                bio = None
            if not bio:
                self._json({"ok": False, "error": "sin_biografia"}, 404)
                return
            self._json({"ok": True, "biografia": bio})
            return

        if ruta == "/api/comentarios":
            """Libro de visitas de una canción: lo que la familia ha puesto."""
            q = parse_qs(urlparse(self.path).query)
            cid = (q.get("cancion") or [""])[0].strip()
            if not cid:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            filas = _db(
                "SELECT usuario_id, texto, cuando FROM comentarios "
                "WHERE cancion_id=? ORDER BY id DESC LIMIT 60",
                (cid,),
            )
            nombres = {
                x["id"]: x["usuario"] for x in (usuarios().get("usuarios") or [])
            }
            self._json(
                {
                    "ok": True,
                    "comentarios": [
                        {
                            "usuario": nombres.get(
                                f["usuario_id"], f["usuario_id"] or "alguien"
                            ),
                            "texto": f["texto"],
                            "cuando": (f["cuando"] or "")[:16],
                        }
                        for f in filas
                    ],
                }
            )
            return

        if ruta == "/api/comentario-nuevo":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cid = str(cuerpo.get("cancion") or "").strip()
            texto = str(cuerpo.get("texto") or "").strip()
            if not cid or not texto:
                self._json({"ok": False, "error": "falta algo"}, 400)
                return
            if len(texto) > 300:
                self._json({"ok": False, "error": "texto demasiado largo"}, 413)
                return
            _db(
                "INSERT INTO comentarios (cancion_id, usuario_id, texto, cuando) "
                "VALUES (?,?,?,?)",
                (cid, u["id"], texto, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            self._json({"ok": True})
            return

        if ruta == "/api/panel-familiar":
            """Quién escucha qué TIEMPO, sin decir qué canciones.

            Es para las familias: dar transparencia sin convertir la app en
            un vigilante. Solo ve los minutos y las canciones distintas."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            filas = _db(
                "SELECT usuario_id, COUNT(*) AS n, "
                "SUM(COALESCE(segundos,0)) AS seg FROM escucha_detalle "
                "GROUP BY usuario_id"
            )
            nombres = {
                x["id"]: x["usuario"] for x in (usuarios().get("usuarios") or [])
            }
            gente = [
                {
                    "usuario": nombres.get(f["usuario_id"], "alguien"),
                    "veces": f["n"],
                    "segundos": int(f["seg"] or 0),
                }
                for f in filas
            ]
            self._json({"ok": True, "gente": gente})
            return

        if ruta == "/api/mi-escucha":
            """Publicar lo que estoy oyendo para que otro lo sintonice."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if cuerpo.get("publicar"):
                _db(
                    "INSERT OR REPLACE INTO mi_escucha "
                    "(usuario_id, cancion_id, posicion, cuando) VALUES (?,?,?,?)",
                    (
                        u["id"],
                        str(cuerpo.get("cancion") or ""),
                        float(cuerpo.get("posicion") or 0),
                        time.strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
                self._json({"ok": True})
                return
            quien = str(cuerpo.get("usuario") or "").strip()
            objetivo = None
            for x in usuarios().get("usuarios") or []:
                if x["usuario"] == quien:
                    objetivo = x["id"]
            filas = (
                _db("SELECT * FROM mi_escucha WHERE usuario_id=?", (objetivo,))
                if objetivo
                else []
            )
            if not filas:
                self._json({"ok": False, "error": "no_esta_escuchando"}, 404)
                return
            f = dict(filas[0])
            cancion = None
            if f["cancion_id"]:
                cs = _db("SELECT * FROM canciones WHERE id=?", (f["cancion_id"],))
                if cs:
                    cancion = dict(cs[0])
            # Si hace más de 5 minutos que no se actualiza, ya no está oyendo.
            try:
                import datetime

                cuando = datetime.datetime.strptime(f["cuando"], "%Y-%m-%d %H:%M:%S")
                if (datetime.datetime.now() - cuando).total_seconds() > 300:
                    self._json({"ok": False, "error": "no_esta_escuchando"}, 404)
                    return
            except Exception:
                pass
            self._json({"ok": True, "cancion": cancion, "posicion": f["posicion"] or 0})
            return

        if ruta == "/api/banda-sonora":
            """La banda sonora de un año: lo que había en casa entonces.

            Sin depender de nadie: se construye con lo que tenemos (canciones
            de la biblioteca añadidas ese año) y con lo que MusicBrainz diga
            si está de buen humor. Si no, se dice y no se inventa nada."""
            q = parse_qs(urlparse(self.path).query)
            anio = (q.get("anio") or [""])[0].strip()
            if not anio.isdigit() or not (1900 < int(anio) < 2100):
                self._json({"ok": False, "error": "año no válido"}, 400)
                return
            # Dos maneras de encajar en el año pedido, y se usan las dos:
            #   · «añadido» — lo que entró en casa ese año (la lectura literal);
            #   · «anio»    — la música DE ese año, aunque se añadiera después.
            # Antes solo se miraba «añadido», así que la banda sonora se
            # quedaba vacía en cuanto la biblioteca tenía canciones de 2009
            # añadidas en 2024 (Albert, 08/12/2026: «solo coge si tienes algo
            # en la biblioteca»).
            filas = _db(
                "SELECT * FROM canciones "
                "WHERE anadido LIKE ? OR anio LIKE ? "
                "ORDER BY RANDOM() LIMIT 20",
                (anio + "%", anio),
            )
            canciones = [dict(f) for f in filas]
            for c in canciones:
                c["de_anio"] = str(c.get("anio") or "")[:4] == anio
                c["de_fuera"] = False
                c["origen_bs"] = "casa"

            # Si en casa no hay bastante, se busca FUERA (Albert, 09/12/2026:
            # «quedamos que buscaba canciones fuera de casa, también»).
            #
            # Y se busca BIEN: MusicBrainz deja filtrar por fecha, así que se
            # piden las canciones de TUS artistas publicadas EN ESE AÑO. Antes
            # se buscaba «artista + año» en YouTube y salía de todo menos
            # canciones de ese año: conciertos benéficos, recopilaciones y
            # artistas que aún no habían nacido (Albert, 09/12/2026: «las
            # primeras, nada que ver con el año»).
            if len(canciones) < 8:
                try:
                    from motor.descubrir import resolver_entera

                    artistas = [
                        f["artista"]
                        for f in _db(
                            "SELECT c.artista AS artista, COUNT(*) AS n "
                            "FROM escucha_eventos e JOIN canciones c "
                            "ON e.cancion_id = c.id "
                            "WHERE e.usuario_id=? AND c.artista IS NOT NULL "
                            "AND c.artista<>'' GROUP BY c.artista "
                            "ORDER BY n DESC LIMIT 5",
                            (u["id"],),
                        )
                    ]
                    for artista in artistas:
                        if len(canciones) >= 20:
                            break
                        for f in _mb_canciones_de_anio(artista, anio, 4):
                            if len(canciones) >= 20:
                                break
                            if not _mb_parece_original(f):
                                continue
                            if any(
                                str(f.get("titulo") or "").lower()
                                == str(x.get("titulo") or "").lower()
                                and str(f.get("artista") or "").lower()
                                == str(x.get("artista") or "").lower()
                                for x in canciones
                            ):
                                continue
                            # Que suene ENTERA: si no, no sale (no se inventa)
                            entera = None
                            try:
                                entera = resolver_entera(f, fuentes)
                            except Exception:
                                entera = None
                            if not entera:
                                continue
                            cc = dict(f)
                            cc.update(
                                {
                                    k: entera.get(k)
                                    for k in (
                                        "fuente",
                                        "id_externo",
                                        "portada",
                                        "duracion",
                                        "referencia",
                                        "album",
                                    )
                                    if entera.get(k)
                                }
                            )
                            cc["de_fuera"] = True
                            cc["origen_bs"] = "fuera"
                            cc["anio"] = anio
                            cc["de_anio"] = True
                            canciones.append(cc)
                        # MusicBrainz pide MÁS de un segundo entre consultas: con
                        # 0,8 s devolvía 503 y la banda sonora se quedaba
                        # vacía sin motivo (08/12/2026).
                        time.sleep(1.1)
                    # Y si con los artistas propios no ha habido suerte, se
                    # busca el año en TODAS las fuentes de SoundDS —las mismas
                    # que usa la pantalla de Buscar— y se resuelve a la versión
                    # ENTERA por el camino de siempre (Albert, 09/12/2026: «en
                    # YouTube y en todas las plataformas que buscamos»).
                    if len(canciones) < 8:
                        # 1) LOS ÉXITOS de ese año (la lista que publica
                        #    Billboard, en Wikipedia): es lo que la gente
                        #    espera cuando pide «música de 1967».
                        for c in _bs_de_wikipedia(anio, canciones, 10):
                            if len(canciones) >= 20:
                                break
                            canciones.append(c)
                        # 2) La web de siempre, pidiendo que la canción diga
                        #    su año y caiga dentro (y fuera la banda «The
                        #    1975», que no es de 1975).
                        if len(canciones) < 8:
                            for c in _bs_de_fuentes(
                                _bs_textos_anio(anio),
                                canciones,
                                12,
                                anio_evitar=anio,
                                rango=(int(anio), int(anio)),
                            ):
                                if len(canciones) >= 20:
                                    break
                                canciones.append(c)
                        # 3) Y si aún falta, lo PUBLICADO ese año según
                        #    MusicBrainz (guarda la fecha: es de ese año por
                        #    definición, aunque no sean las más conocidas).
                        if len(canciones) < 8:
                            for c in _bs_de_musicbrainz_rango(
                                anio, anio, canciones, 10
                            ):
                                if len(canciones) >= 20:
                                    break
                                canciones.append(c)
                except Exception as e:
                    print("[banda-sonora] la búsqueda fuera falló: %s" % str(e)[:120])

            self._json(
                {
                    "ok": True,
                    "anio": anio,
                    "canciones": canciones,
                    "origen": ("casa" if canciones else "nada")
                    if not any(c.get("de_fuera") for c in canciones)
                    else "fuera",
                }
            )
            return

        # ---- RADIOS: emisoras españolas y el paso de su audio ----
        if ruta == "/api/radios/emisoras":
            """Las emisoras (España o el MUNDO), agrupadas por categoría.

            Sin sesión no se deja mirar: el directorio es público, pero la
            radio de casa no es un servicio abierto a internet.

            Las emisoras vienen de Radio Browser (comunitario y gratis). No
            se inventa ninguna: si el directorio no la da, no sale.

            El ámbito se pide con `{"ambito": "mundo"}` (o `?ambito=mundo`):
            sin él, o con "es", son las de España (Albert, 08/12/2026:
            «radios nacionales e internacionales»)."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            ambito = (cuerpo.get("ambito") or "").strip().lower()
            if not ambito:
                ambito = (
                    (parse_qs(urlparse(self.path).query).get("ambito") or [""])[0]
                    .strip()
                    .lower()
                )
            mundo = ambito == "mundo"
            try:
                if mundo:
                    from motor.radio_browser import (
                        emisoras_del_mundo as _lista,
                        _arrancar_refresco,
                    )

                    nombre_ambito = "Mundo"
                else:
                    from motor.radio_browser import (
                        emisoras_espanolas as _lista,
                        _arrancar_refresco,
                    )

                    nombre_ambito = "España"

                grupos = _lista()
                # La lista nueva se pide por detrás: si el directorio va mal,
                # la pantalla responde al instante con lo que haya y se
                # actualiza sola en cuanto se pueda (09/12/2026).
                _arrancar_refresco()
                # El cliente NO debe conocer la dirección del stream: solo el
                # uuid. El audio se pide por /api/radio/audio?u=<uuid>.
                limpios = []
                for g in grupos:
                    limpios.append(
                        {
                            "clave": g["clave"],
                            "nombre": g["nombre"],
                            "emisoras": [
                                {k: v for k, v in e.items() if k != "url"}
                                for e in g["emisoras"]
                            ],
                        }
                    )
                # url_directa se queda a propósito: es la dirección PÚBLICA de
                # una emisora en https, y oírla directa evita que un fallo de
                # nuestro paso deje la emisora muda.
                self._json(
                    {
                        "ok": True,
                        "pais": nombre_ambito,
                        "ambito": "mundo" if mundo else "es",
                        "categorias": limpios,
                        "total": sum(len(g["emisoras"]) for g in limpios),
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/radios/artista":
            """Emisoras de un artista, del directorio comunitario.

            Albert (08/12/2026): «emissores per artista». Hay emisoras de
            verdad dedicadas a un artista —«Exclusively Coldplay», «Radio
            Maximum - Nirvana»— y se llegan a ellas desde la ficha del artista
            o desde la pestaña Artistas de la Biblioteca.

            Como en el resto de la radio: si el directorio no da ninguna, se
            devuelve la lista vacía y la app lo dice; no se inventa nada."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            artista = str(cuerpo.get("artista") or "").strip()
            # También por GET, para poder enlazarlo desde cualquier sitio.
            if not artista:
                artista = (parse_qs(urlparse(self.path).query).get("artista") or [""])[
                    0
                ].strip()
            if not artista or len(artista) > 120:
                self._json({"ok": False, "error": "artista no válido"}, 400)
                return
            try:
                from motor.radio_browser import emisoras_de_artista

                fichas = emisoras_de_artista(artista, limite=30)
                # Igual que con las demás emisoras: el cliente NO conoce la
                # dirección del stream, solo el uuid (el audio se pide por
                # /api/radio/audio). «url_directa» se queda a propósito.
                self._json(
                    {
                        "ok": True,
                        "artista": artista,
                        "emisoras": [
                            {k: v for k, v in e.items() if k != "url"} for e in fichas
                        ],
                        "total": len(fichas),
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta.startswith("/api/radio/audio"):
            """El audio de una emisora, pasado por el servidor.

            ¿Por qué pasar por aquí y no mandar la dirección al móvil?

            1. Las emisoras que emiten en `http` no suenan en una web `https`:
               el navegador las bloquea. Pasándolas por el servidor suenan
               todas.
            2. La dirección real no sale nunca al cliente, y nadie puede usar
               este paso para alcanzar una dirección cualquiera: solo se
               acepta un uuid de emisora que el servidor conoce.

            No se guarda nada en disco: se copia el stream al vuelo."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            q = parse_qs(urlparse(self.path).query)
            uuid = (q.get("u") or [""])[0].strip()
            from motor.radio_browser import url_de

            url = url_de(uuid)
            if not url:
                self._json({"ok": False, "error": "emisora desconocuda"}, 404)
                return
            # Anti-SSRF: mismo vigilante que usa el audio de las canciones.
            if _host_privado(url):
                self._json({"ok": False, "error": "dirección no permitida"}, 403)
                return
            import urllib.request

            # Sin «Icy-MetaData»: todavía no se leen los metadatos de la
            # emisora, y algunas (Shoutcast) se mosquean si se les pide algo
            # que el cliente no va a usar (08/12/2026: 502 en una emisora que
            # sí responde).
            cab = {"User-Agent": "Mozilla/5.0 (SoundDS; radio familiar privada)"}
            ultimo_error = None
            f = None
            # Cuatro intentos: las emisoras en http son las que pasan por aquí
            # y algunas rechazan la primera petición sin más (09/12/2026).
            for intento in range(4):
                try:
                    req = urllib.request.Request(url, headers=cab)
                    f = urllib.request.urlopen(req, timeout=30)
                    break
                except Exception as e:
                    ultimo_error = e
                    f = None
                    if intento < 2:
                        time.sleep(0.4 * (intento + 1))
            if f is None:
                print(
                    "[radio-audio] la emisora no ha respondido (%s): %s"
                    % (uuid[:12], str(ultimo_error)[:160])
                )
                try:
                    self._json(
                        {
                            "ok": False,
                            "error": "la emisora no ha respondido: %s"
                            % str(ultimo_error)[:120],
                        },
                        502,
                    )
                except Exception:
                    pass
                return
            _quitar_timeout_lectura(f)
            try:
                with f:
                    self.send_response(f.status)
                    tipo = f.headers.get("Content-Type") or "audio/mpeg"
                    self.send_header("Content-Type", tipo)
                    if f.headers.get("Content-Length"):
                        self.send_header("Content-Length", f.headers["Content-Length"])
                    self.end_headers()
                    while True:
                        bloque = f.read(65536)
                        if not bloque:
                            break
                        self.wfile.write(bloque)
            except Exception as e:
                # Si la persona ha dado a otra emisora, no hay a quién
                # responder y no es un fallo: se calla.
                try:
                    self._json(
                        {
                            "ok": False,
                            "error": "la emisora se ha cortado: %s" % str(e)[:100],
                        },
                        502,
                    )
                except Exception:
                    pass
            return

        if ruta == "/api/capsula":
            """Cápsula del tiempo: una lista que no se abre hasta su fecha.

            Se guarda la fecha de apertura y la app no deja verla antes. Si
            alguien la pide antes, se dice cuánto falta, que es parte de la
            gracia."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            accion = (cuerpo.get("accion") or "").strip()
            if accion == "fijar":
                lid = str(cuerpo.get("lista") or "").strip()
                abre = str(cuerpo.get("abre") or "").strip()
                if not lid or not _fecha_valida(abre):
                    self._json({"ok": False, "error": "fecha no válida"}, 400)
                    return
                _db(
                    "INSERT OR REPLACE INTO capsulas (lista_id, abre) VALUES (?,?)",
                    (lid, abre),
                )
                self._json({"ok": True, "abre": abre})
                return
            if accion == "quitar":
                lid = str(cuerpo.get("lista") or "").strip()
                if lid:
                    _db("DELETE FROM capsulas WHERE lista_id=?", (lid,))
                self._json({"ok": True})
                return
            # consultar
            lids = [str(x) for x in (cuerpo.get("listas") or [])]
            if not lids:
                self._json({"ok": True, "capsulas": {}})
                return
            filas = _db(
                "SELECT lista_id, abre FROM capsulas WHERE lista_id IN (%s)"
                % ",".join("?" * len(lids)),
                tuple(lids),
            )
            self._json(
                {"ok": True, "capsulas": {f["lista_id"]: f["abre"] for f in filas}}
            )
            return

        if ruta == "/api/reporte-fallo":
            """Lo que le pasa al aparato cuando no suena nada.

            El iPhone no puede abrir una consola: sin esto, «no arranca ni
            reproduce nada» era una suposición. El motivo REAL (resolutor,
            permiso de reproducción, error de audio) se imprime en el log de
            producción y se lee después de la prueba (12/12/2026)."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            motivo = str(cuerpo.get("motivo") or "")[:60]
            detalle = str(cuerpo.get("detalle") or "")[:140]
            cancion = str(cuerpo.get("cancion") or "")[:40]
            agente = str(self.headers.get("User-Agent") or "")[:120]
            # por stderr (como el resto de los registros): sale en el log
            # aunque la salida esté redirigida a fichero, sin esperar a
            # llenarse el búfer.
            sys.stderr.write(
                "[cliente-fallo] %s | cancion=%s | %s | %s\n"
                % (motivo or "?", cancion or "-", detalle or "-", agente)
            )
            sys.stderr.flush()
            self._json({"ok": True})
            return

        if ruta == "/api/musica/evento":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if not _captura_activa(u):
                self._json(
                    {"ok": True, "guardado": False, "razon": "captura desactivada"}
                )
                return
            tipo = str(cuerpo.get("tipo") or "")[:20]
            if tipo not in (
                "inicio",
                "fin",
                "salto",
                "repeticion",
                "pausa",
                "reanudacion",
                "abandono",
                "error",
            ):
                self._json({"ok": False, "error": "tipo desconocido"}, 400)
                return
            cancion = str(cuerpo.get("cancion") or "")[:40]
            segundos = float(cuerpo.get("segundos") or 0)
            duracion = cuerpo.get("duracion")
            duracion = float(duracion) if duracion is not None else None
            porcentaje = cuerpo.get("porcentaje")
            porcentaje = float(porcentaje) if porcentaje is not None else None
            origen = str(cuerpo.get("origen") or "desconocido")[:20]
            actividad = str(cuerpo.get("actividad") or "")[:20]
            dispositivo = str(cuerpo.get("dispositivo") or "")[:20]
            session_id = str(cuerpo.get("session_id") or "")[:40]
            # La fecha normal la pone el servidor (lo que acaba de pasar).
            # El simulador, en cambio, necesita repartir la actividad por
            # varios días: SOLO en modo simulado se acepta una «cuando» que
            # venga de fuera. Con sesión de verdad, nadie puede falsear una
            # fecha para inventarse actividad pasada.
            cuando = str(cuerpo.get("cuando") or "")[:19] if MODO_SIMULADO else ""
            if not _fecha_valida(cuando):
                cuando = time.strftime("%Y-%m-%d %H:%M:%S")
            inicio_en = cuerpo.get("inicio_en") or ""
            fin_en = cuerpo.get("fin_en") or ""
            _db(
                "INSERT INTO escucha_detalle "
                "(usuario_id, cancion_id, actividad, cuando, tipo, segundos, "
                "duracion, porcentaje, inicio_en, fin_en, origen, dispositivo, "
                "session_id, simulada) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    u["id"],
                    cancion,
                    actividad,
                    cuando,
                    tipo,
                    segundos,
                    duracion,
                    porcentaje,
                    inicio_en,
                    fin_en,
                    origen,
                    dispositivo,
                    session_id,
                    1 if MODO_SIMULADO else 0,
                ),
            )
            self._json({"ok": True, "guardado": True})
            return

        # ---- Memoria musical individual (perfil extendido) ----
        if ruta == "/api/musica/memoria":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.memoria import MemoriaMusical

                memoria = MemoriaMusical(_db).calcular(u["id"])
                self._json({"ok": True, "memoria": memoria})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Gráficas del usuario (tarea 5 del encargo) ----
        # Todo viene calculado del servidor: el navegador solo pinta y no se
        # inventa ningún número. Un bloque que no se puede calcular llega con
        # lo que tiene y vacío lo que no, para que se vea el hueco.
        if ruta == "/api/musica/graficas":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor.memoria import MemoriaMusical

                memoria = MemoriaMusical(_db).calcular(u["id"])
                self._json(
                    {
                        "ok": True,
                        "graficas": memoria.get("graficas") or {},
                        "radar": memoria.get("radar") or {},
                        "radar_descubrimientos": memoria.get("radar_descubrimientos")
                        or {},
                        "afinidades": memoria.get("afinidades") or {},
                        "evolucion": memoria.get("evolucion") or [],
                        "cuando": memoria.get("cuando") or "",
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Preferencia expresa del usuario (corrección de afinidades) ----
        if ruta == "/api/musica/preferencia":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            objeto = str(cuerpo.get("objeto") or "")[:40]
            tipo = str(cuerpo.get("tipo") or "")[:20]
            valor = str(cuerpo.get("valor") or "")[:100]
            if not objeto or not tipo or not valor:
                self._json({"ok": False, "error": "campos requeridos"}, 400)
                return
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            _db(
                "INSERT OR REPLACE INTO musica_preferencia_expresa "
                "(usuario_id, objeto, tipo, valor, cuando) "
                "VALUES (?,?,?,?,?)",
                (u["id"], objeto, tipo, valor, ahora),
            )
            self._json({"ok": True})
            return

        # ---- Resumen mensual ----
        if ruta == "/api/musica/resumen-mensual":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            mes = str(cuerpo.get("mes") or "")[:7]  # YYYY-MM
            try:
                from motor.memoria import MemoriaMusical

                memoria = MemoriaMusical(_db).calcular(u["id"])
                resumen = {
                    "mes": mes or memoria["evolucion"][-1]["mes"]
                    if memoria["evolucion"]
                    else "",
                    "resumen": memoria["resumen"],
                    "afinidades": memoria["afinidades"],
                    "canciones": memoria["canciones"][:20],
                    "comportamiento": memoria["comportamiento"],
                    "actividad": memoria["actividad"],
                    "evolucion": memoria["evolucion"],
                    "descubrimientos": memoria["descubrimientos_recientes"],
                }
                self._json({"ok": True, "resumen": resumen})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/salto-decada":
            """«SALTO DE DÉCADA» (idea de la cola de mejoras, 09/12/2026).

            Una lista con la música de una década que NO tienes: primero lo
            de casa (la biblioteca que encaja en esos años) y después lo de
            TUS artistas publicado entonces, resuelto a la versión entera.

            La década se pide como «1980» (el año en que empieza) y cubre diez
            años enteros. Si no hay nada de esa década, se dice: nunca se
            rellena con música de otra."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            q = parse_qs(urlparse(self.path).query)
            desde = (q.get("decada") or [""])[0].strip()
            if not (desde.isdigit() and 1900 <= int(desde) <= 2100):
                self._json({"ok": False, "error": "década no válida"}, 400)
                return
            anio0 = int(desde) - (int(desde) % 10)  # 1987 -> 1980
            anio1 = anio0 + 9
            canciones = []
            try:
                # ---- lo de casa que encaja en esa década ----
                filas = _db(
                    "SELECT * FROM canciones WHERE anio>=? AND anio<=? "
                    "ORDER BY RANDOM() LIMIT 20",
                    (str(anio0), str(anio1)),
                )
                for f in filas:
                    c = dict(f)
                    c["de_decada"] = True
                    c["de_fuera"] = False
                    c["origen_decada"] = "casa"
                    canciones.append(c)

                # ---- y lo de TUS artistas publicado entonces ----
                if len(canciones) < 12:
                    from motor.descubrir import resolver_entera

                    artistas = [
                        f["artista"]
                        for f in _db(
                            "SELECT c.artista AS artista, COUNT(*) AS n "
                            "FROM escucha_eventos e JOIN canciones c "
                            "ON e.cancion_id = c.id "
                            "WHERE e.usuario_id=? AND c.artista IS NOT NULL "
                            "AND c.artista<>'' GROUP BY c.artista "
                            "ORDER BY n DESC LIMIT 5",
                            (u["id"],),
                        )
                    ]
                    for artista in artistas:
                        if len(canciones) >= 20:
                            break
                        for f in _mb_canciones_de_rango(artista, anio0, anio1, 4):
                            if len(canciones) >= 20:
                                break
                            if not _mb_parece_original(f):
                                continue
                            if any(
                                str(f.get("titulo") or "").lower()
                                == str(x.get("titulo") or "").lower()
                                and str(f.get("artista") or "").lower()
                                == str(x.get("artista") or "").lower()
                                for x in canciones
                            ):
                                continue
                            entera = None
                            try:
                                entera = resolver_entera(f, fuentes)
                            except Exception:
                                entera = None
                            if not entera:
                                continue
                            cc = dict(f)
                            cc.update(
                                {
                                    k: entera.get(k)
                                    for k in (
                                        "fuente",
                                        "id_externo",
                                        "portada",
                                        "duracion",
                                        "referencia",
                                        "album",
                                    )
                                    if entera.get(k)
                                }
                            )
                            cc["de_fuera"] = True
                            cc["origen_decada"] = "fuera"
                            cc["de_decada"] = True
                            canciones.append(cc)
                        # MusicBrainz pide un segundo entre consultas
                        time.sleep(1.1)
                    # Y si con los artistas de casa no ha habido suerte, se
                    # busca la década FUERA de SoundDS (Albert, 09/12/2026:
                    # «debe buscar fuera de SoundDS, también»): primero lo
                    # publicado entonces, y después la web de siempre.
                    print("[decada] antes de exitos:", len(canciones), flush=True)
                    if len(canciones) < 8:
                        # 1) LOS ÉXITOS de esa década: tres años de ella de la
                        #    lista que publica Billboard (en Wikipedia).
                        for c in _bs_exitos_de_decada(anio0, anio1, canciones, 12):
                            c["origen_decada"] = "fuera"
                            c["de_decada"] = True
                            if len(canciones) >= 20:
                                break
                            canciones.append(c)
                        # 2) La web de siempre, y después lo publicado entonces
                        #    según MusicBrainz.
                        # Las demás décadas quedan fuera: buscando los 70
                        # salen canales que cuelgan «música de los 80s».
                        # OJO con las etiquetas: la de los 2000 es «2000s»,
                        # no «0s» (con «0s» se colaba media discografía).
                        etiquetas = {
                            1970: "70s",
                            1980: "80s",
                            1990: "90s",
                            2000: "2000s",
                            2010: "2010s",
                            2020: "2020s",
                        }
                        otras = [etiquetas[d] for d in etiquetas if d != anio0]
                        for c in _bs_de_fuentes(
                            _bs_textos_decada(anio0),
                            canciones,
                            12,
                            anio_evitar=None,
                            marcas_no=otras,
                            rango=(anio0, anio1),
                        ):
                            c["origen_decada"] = "fuera"
                            c["de_decada"] = True
                            if len(canciones) >= 20:
                                break
                            canciones.append(c)
                        if len(canciones) < 8:
                            for c in _bs_de_musicbrainz_rango(
                                anio0, anio1, canciones, 10
                            ):
                                c["origen_decada"] = "fuera"
                                c["de_decada"] = True
                                if len(canciones) >= 20:
                                    break
                                canciones.append(c)
                self._json(
                    {
                        "ok": True,
                        "decada": anio0,
                        "desde": anio0,
                        "hasta": anio1,
                        "canciones": canciones,
                        "total": len(canciones),
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta == "/api/mi-any-30s":
            """«EL TEU ANY EN 30 SEGONS» (Albert, 09/12/2026).

            El año de esta cuenta contado EN UNA PANTALLA y en 30 segundos:
            cuántas canciones has estrenado, qué artista manda, qué canción
            has repetido más, cuántas emisoras has oído y cuántos días ha
            sonado música. No es el «año musical» (ese es la historia larga,
            con sus tarjetas y su confeti): este es el resumen rápido, el que
            se puede mirar un martes cualquiera.

            REGLA DE HONESTIDAD, la misma que el Wrapped: el historial guarda
            la POSICIÓN de cada canción, no una marca de «canción terminada».
            Así que los «minutos» solo se cuentan de las canciones que se
            ACABARON (eventos de tipo «fin»); nunca se inventa un tiempo de
            escucha que no se puede saber."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            anio = str(cuerpo.get("anio") or "")[:4]
            if not anio.isdigit():
                anio = time.strftime("%Y")
            desde = "%s-01-01 00:00:00" % anio
            try:
                # ---- lo escuchado este año ----
                filas = _db(
                    "SELECT e.cancion_id AS cid, e.tipo AS tipo, "
                    "e.segundos AS segundos, e.cuando AS cuando, "
                    "e.origen AS origen, "
                    "COALESCE(c.titulo, '') AS titulo, "
                    "COALESCE(c.artista, '') AS artista, "
                    "COALESCE(c.portada, '') AS portada "
                    "FROM escucha_eventos e "
                    "LEFT JOIN canciones c ON c.id = e.cancion_id "
                    "WHERE e.usuario_id=? AND e.cuando>=?",
                    (u["id"], desde),
                )
                canciones = set()
                por_artista = {}
                por_cancion = {}
                por_origen = {}
                minutos = 0.0
                completas = 0
                empezadas = 0
                dias = set()
                for f in filas:
                    canciones.add(f["cid"])
                    dia = (f["cuando"] or "")[:10]
                    if dia:
                        dias.add(dia)
                    if f["tipo"] == "fin":
                        completas += 1
                        try:
                            minutos += float(f["segundos"] or 0)
                        except Exception:
                            pass
                    elif f["tipo"] == "inicio":
                        empezadas += 1
                    artista = (f["artista"] or "").strip()
                    if artista:
                        por_artista[artista] = por_artista.get(artista, 0) + 1
                    titulo = (f["titulo"] or "").strip()
                    if titulo:
                        clave = (f["cid"], titulo, artista, f["portada"] or "")
                        por_cancion[clave] = por_cancion.get(clave, 0) + 1
                    origen = (f["origen"] or "").strip()
                    if origen:
                        por_origen[origen] = por_origen.get(origen, 0) + 1

                def _top(diccionario):
                    if not diccionario:
                        return None
                    # empate: gana el primero en orden alfabético, para que el
                    # resumen no cambie de artista entre dos recargas
                    mejor = sorted(
                        diccionario.items(), key=lambda kv: (-kv[1], str(kv[0]))
                    )
                    return {"clave": mejor[0][0], "n": mejor[0][1]}

                artista_top = _top(por_artista)
                origen_top = _top(por_origen)
                cancion_top = _top(por_cancion)

                # ---- lo estrenado este año (lo que se añadió a la casa) ----
                nuevas = _db(
                    "SELECT COUNT(*) AS n FROM canciones "
                    "WHERE anadido>=? AND (usuario_id IS NULL OR usuario_id=?)",
                    (desde, u["id"]),
                )
                nuevas_fuera = _db(
                    "SELECT COUNT(*) AS n FROM canciones "
                    "WHERE anadido>=? AND (usuario_id IS NULL OR usuario_id=?) "
                    "AND fuente IS NOT NULL AND fuente<>'local'",
                    (desde, u["id"]),
                )

                # ---- emisoras distintas oídas este año ----
                emisoras = _db(
                    "SELECT COUNT(DISTINCT uuid) AS n FROM radio_escuchadas "
                    "WHERE usuario_id=? AND cuando>=?",
                    (u["id"], desde),
                )

                # ---- favoritos y listas de este año ----
                favoritos = _db(
                    "SELECT COUNT(*) AS n FROM favoritos "
                    "WHERE usuario_id=? AND cuando>=?",
                    (u["id"], desde),
                )
                listas = _db(
                    "SELECT COUNT(*) AS n FROM listas WHERE usuario_id=? AND cuando>=?",
                    (u["id"], desde),
                )

                # ---- la racha más larga de días con música ----
                racha = 0
                mejor_racha = 0
                anterior = None
                for d in sorted(dias):
                    if anterior is not None:
                        try:
                            delta = (
                                time.mktime(time.strptime(d, "%Y-%m-%d"))
                                - time.mktime(time.strptime(anterior, "%Y-%m-%d"))
                            ) / 86400.0
                        except Exception:
                            delta = 0
                        racha = racha + 1 if delta == 1 else 1
                    else:
                        racha = 1
                    mejor_racha = max(mejor_racha, racha)
                    anterior = d

                # ---- la mejor nota de karaoke, si has cantado ----
                karaoke = _db(
                    "SELECT MAX(puntos) AS puntos, MAX(nota) AS nota "
                    "FROM karaoke_notas WHERE usuario_id=? AND cuando>=?",
                    (u["id"], desde),
                )

                cancion = None
                if cancion_top:
                    cid, titulo, artista, portada = cancion_top["clave"]
                    cancion = {
                        "id": cid,
                        "titulo": titulo,
                        "artista": artista,
                        "portada": portada,
                        "veces": cancion_top["n"],
                    }
                self._json(
                    {
                        "ok": True,
                        "anio": int(anio),
                        "vacio": not canciones,
                        "datos": {
                            "canciones": len(canciones),
                            "empezadas": empezadas,
                            "completas": completas,
                            # minutos de las que se ACABARON: honesto
                            "minutos": int(round(minutos / 60.0)),
                            "dias": len(dias),
                            "racha": mejor_racha,
                            "artista_top": (
                                {"nombre": artista_top["clave"], "n": artista_top["n"]}
                                if artista_top
                                else None
                            ),
                            "cancion_top": cancion,
                            "origen_top": (
                                {"origen": origen_top["clave"], "n": origen_top["n"]}
                                if origen_top
                                else None
                            ),
                            "nuevas": nuevas[0]["n"] if nuevas else 0,
                            "nuevas_fuera": nuevas_fuera[0]["n"] if nuevas_fuera else 0,
                            "emisoras": emisoras[0]["n"] if emisoras else 0,
                            "favoritos": favoritos[0]["n"] if favoritos else 0,
                            "listas": listas[0]["n"] if listas else 0,
                            "karaoke": (
                                {
                                    "puntos": karaoke[0]["puntos"],
                                    "nota": karaoke[0]["nota"],
                                }
                                if karaoke and karaoke[0]["puntos"]
                                else None
                            ),
                        },
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return
            return

        # ---- Resumen anual ----
        if ruta == "/api/musica/resumen-anual":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            anio = str(cuerpo.get("anio") or "")[:4]
            try:
                from motor.memoria import MemoriaMusical

                memoria = MemoriaMusical(_db).calcular(u["id"])
                # Filtrar evolución del año indicado o del último año disponible
                evolucion = memoria["evolucion"]
                if anio:
                    evolucion = [e for e in evolucion if e["mes"].startswith(anio)]
                resumen = {
                    "anio": anio or (evolucion[-1]["mes"][:4] if evolucion else ""),
                    "resumen": memoria["resumen"],
                    "afinidades": memoria["afinidades"],
                    "canciones": memoria["canciones"][:30],
                    "comportamiento": memoria["comportamiento"],
                    "actividad": memoria["actividad"],
                    "evolucion": evolucion,
                    "descubrimientos": memoria["descubrimientos_recientes"],
                    "records": memoria["records"],
                }
                self._json({"ok": True, "resumen": resumen})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Reiniciar memoria musical (borra eventos y preferencias de esta cuenta) ----
        if ruta == "/api/musica/memoria-reiniciar":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if (
                str(cuerpo.get("confirmar") or "") != "true"
                and cuerpo.get("confirmar") is not True
            ):
                self._json({"ok": False, "error": "confirmación requerida"}, 400)
                return
            try:
                _db("DELETE FROM escucha_detalle WHERE usuario_id=?", (u["id"],))
                _db("DELETE FROM escucha_eventos WHERE usuario_id=?", (u["id"],))
                _db(
                    "DELETE FROM musica_preferencia_expresa WHERE usuario_id=?",
                    (u["id"],),
                )
                _db("DELETE FROM musica_busquedas WHERE usuario_id=?", (u["id"],))
                self._json({"ok": True})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Estadísticas globales (solo administrador) ----
        if ruta == "/api/estadisticas-globales":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if str(u.get("rol") or "") != "admin":
                self._json({"ok": False, "error": "solo administrador"}, 403)
                return
            try:
                stats = _estadisticas_globales()
                self._json({"ok": True, "estadisticas": stats})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Series diarias para las gráficas (solo administrador) ----
        if ruta == "/api/admin/graficas":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if self._solo_admin(u, ruta):
                return
            try:
                dias = int(cuerpo.get("dias") or 30)
                dias = max(7, min(dias, 730))
                # El periodo ANTERIOR, para poder comparar: la misma ventana
                # de días desplazada hacia atrás. Nada de esto se inventa:
                # son los mismos eventos, solo que de antes.
                self._json(
                    {
                        "ok": True,
                        "dias": dias,
                        "series": _series_diarias(dias),
                        "anterior": _series_diarias(dias, desplazar=dias),
                        "uso_funciones": _uso_por_funcion(),
                        "experience": _actividad_experience_admin(),
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Ficha completa de un usuario (solo administrador) ----
        if ruta == "/api/admin/ficha-usuario":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            ficha = _ficha_usuario(objetivo)
            if ficha is None:
                self._json({"ok": False, "error": "usuario desconocido"}, 404)
                return
            # Auditoría: cada ficha que se abre queda registrada (4.5).
            _auditar_admin(
                "ficha-vista",
                objetivo,
                u.get("usuario"),
                "apertura de la ficha desde administración",
            )
            self._json({"ok": True, "ficha": ficha})
            return

        if ruta == "/api/estadisticas":
            # CRITERIO DE "reproducción contada": una canción cuenta como
            # escuchada cuando se han oído 60 segundos O el 60% de su duración
            # (lo que sea mayor). Así, un inicio de 3 segundos que se descarta
            # no infla las estadísticas. Documentado en docs/SOUNDDS-ESTADO.md.
            MINIMO_SEGUNDOS = 60
            filas = _db(
                "SELECT h.cancion_id AS cid, h.segundos AS seg, h.cuando "
                "FROM historial h WHERE h.usuario_id=? "
                "ORDER BY h.rowid DESC LIMIT 400",
                (u["id"],),
            )
            por_cancion = {}
            for f in filas:
                cid = f["cid"]
                d = por_cancion.setdefault(
                    cid, {"veces": 0, "segundos": 0.0, "ultima": f["cuando"]}
                )
                d["veces"] += 1
                d["segundos"] += f["seg"] or 0
            # canciones para el detalle
            canciones = {c["id"]: c for c in _db("SELECT * FROM canciones")}
            recientes, mas_escuchadas = [], []
            vistos = set()
            for f in filas:
                if f["cid"] in vistos:
                    continue
                vistos.add(f["cid"])
                c = canciones.get(f["cid"])
                if not c:
                    continue
                recientes.append(dict(c, cuando=f["cuando"], seg=f["seg"]))
                if len(recientes) >= 30:
                    break
            for cid, d in sorted(
                por_cancion.items(), key=lambda kv: -kv[1]["segundos"]
            ):
                c = canciones.get(cid)
                if not c:
                    continue
                mas_escuchadas.append(
                    dict(
                        c,
                        veces=d["veces"],
                        segundos=round(d["segundos"], 1),
                        ultima=d["ultima"],
                    )
                )
                if len(mas_escuchadas) >= 20:
                    break
            self._json({"recientes": recientes, "mas_escuchadas": mas_escuchadas})
            return

        if ruta == "/api/medir":
            """Las medidas del sonido que está sonando AHORA, tal como las ha
            medido el navegador sobre el audio real (energía, reparto en
            bandas y pulso estimado).

            No hay nada que adivinar: si el navegador no pudo medir, no manda
            nada y aquí no se guarda nada. Se aceptan varias medidas de golpe
            (el cliente junta unas cuantas y las manda en un solo viaje) y se
            conservan solo las últimas 100 por canción."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            lista = cuerpo.get("medidas")
            if not isinstance(lista, list):
                self._json({"ok": False, "error": "faltan las medidas"}, 400)
                return
            # sin canción que identificar, la medida no se puede colgar de nada
            guardadas = 0
            for m in lista[:40]:
                if not isinstance(m, dict):
                    continue
                cid = str(m.get("id") or "")
                if not cid:
                    continue
                try:
                    energia = max(0.0, min(1.0, float(m.get("energia") or 0)))
                    graves = max(0.0, min(1.0, float(m.get("graves") or 0)))
                    medios = max(0.0, min(1.0, float(m.get("medios") or 0)))
                    agudos = max(0.0, min(1.0, float(m.get("agudos") or 0)))
                except (TypeError, ValueError):
                    continue
                pulso = m.get("pulso")
                pulso = (
                    int(pulso) if isinstance(pulso, (int, float)) and pulso else None
                )
                _db(
                    "INSERT INTO medidas_cancion (cancion_id, usuario_id,"
                    " cuando, energia, graves, medios, agudos, pulso) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (
                        cid,
                        u["id"],
                        time.strftime("%Y-%m-%d %H:%M:%S"),
                        energia,
                        graves,
                        medios,
                        agudos,
                        pulso,
                    ),
                )
                guardadas += 1
            if guardadas:
                # Limpieza POR CANCIÓN: de cada una se guardan solo las 100
                # medidas más nuevas. Antes se filtraba por cuenta y se llevaba
                # por delante las medidas de las demás: las medias se quedaban
                # en 1 medida y el DJ se quedaba sin cola.
                tocadas = []
                for m in lista[:40]:
                    if isinstance(m, dict) and m.get("id"):
                        cid = str(m["id"])
                        if cid not in tocadas:
                            tocadas.append(cid)
                for cid in tocadas:
                    _db(
                        "DELETE FROM medidas_cancion WHERE cancion_id=? AND id "
                        "NOT IN (SELECT id FROM (SELECT id FROM medidas_cancion "
                        "WHERE cancion_id=? ORDER BY id DESC LIMIT 100))",
                        (cid, cid),
                    )
            self._json({"ok": True, "guardadas": guardadas})
            return

        if ruta == "/api/dj":
            """El DJ de casa: una cola que sigue el hilo de la canción que
            suena, usando lo que se ha MEDIDO de verdad de cada canción.

            Se elige la siguiente pareciendo a la que suena (energía, reparto
            de bandas y pulso), sin repetir artista dos veces seguidas y sin
            inventar nada: si una canción no tiene medidas, no se valora su
            «parecido» y se dice en la respuesta (estimado) para que la
            interfaz no lo venda como ciencia."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                cuantas = int(cuerpo.get("cuantas") or 10)
            except (TypeError, ValueError):
                cuantas = 10
            cuantas = max(3, min(30, cuantas))
            semilla_id = str(cuerpo.get("cancion") or "")
            # La biblioteca de esta cuenta (la suya y la de la casa).
            filas = _db(
                "SELECT * FROM canciones WHERE usuario_id=? OR "
                "usuario_id IS NULL ORDER BY titulo",
                (u["id"],),
            )
            if len(filas) < 2:
                self._json(
                    {"ok": False, "error": "necesito más canciones en la biblioteca"},
                    400,
                )
                return
            # Medidas reales por canción (las últimas 100 de cada una).
            medidas = {}
            for f in filas:
                m = _media_medidas(f["id"])
                if m:
                    medidas[f["id"]] = m
            con_medidas = len(medidas)
            semilla = medidas.get(semilla_id)
            # Las candidateas: las que tienen medidas y no son la que suena.
            pool = [
                dict(f, m=medidas[f["id"]])
                for f in filas
                if f["id"] in medidas and f["id"] != semilla_id
            ]

            def parecido(m, sem):
                """Cuánto se parecen dos medidas: 0 es nada, 1 es igual."""
                if not sem:
                    return 0.5
                d = (
                    abs(m["energia"] - sem["energia"]) * 1.4
                    + abs(m["graves"] - sem["graves"]) * 0.7
                    + abs(m["medios"] - sem["medios"]) * 0.7
                    + abs(m["agudos"] - sem["agudos"]) * 0.7
                )
                if m.get("pulso") and sem.get("pulso"):
                    d += min(abs(m["pulso"] - sem["pulso"]) / 120.0, 1.0) * 0.8
                return max(0.0, 1.0 - d)

            cola = []
            usados = set()
            # La canción que suena, como ficha (no como sus medidas).
            actual = next((f for f in filas if f["id"] == semilla_id), None)
            if semilla and actual:
                # Con semilla medida: se va eligiendo la más parecida a la
                # última puesta, para que la sesión no dé saltos.
                while len(cola) < cuantas and len(pool) > len(usados):
                    mejor, mejor_p = None, -1.0
                    for c in pool:
                        if c["id"] in usados:
                            continue
                        # No se descarta por artista aquí: si la biblioteca es
                        # toda del mismo grupo, descartarlo dejaría la cola
                        # vacía. La variedad se busca al rellenar.
                        p = parecido(c["m"], medidas.get(actual["id"]) or c["m"])
                        if p > mejor_p:
                            mejor, mejor_p = c, p
                    if not mejor:
                        break
                    cola.append(mejor)
                    usados.add(mejor["id"])
                    actual = mejor
            # Sin semilla medida (o se acabó la cola ordenada) se empieza por
            # las que SÍ tienen medidas, en el orden que sea.
            relleno = [
                dict(f, m=None)
                for f in filas
                if f["id"] not in medidas
                and f["id"] != semilla_id
                and f["id"] not in usados
            ]
            estimado_relleno = 0

            def poner(lista, estricto):
                """Añade a la cola sin repetir. Con estricto, nunca dos seguidas
                del mismo artista; sin ello (bibliotecas pequeñas, o cuando se
                acaban las opciones), se puede repetir artista pero no canción."""
                nonlocal estimado_relleno
                for c in lista:
                    if len(cola) >= cuantas:
                        return
                    if c["id"] in usados or c["id"] == semilla_id:
                        continue
                    if estricto and cola and c["artista"] == cola[-1]["artista"]:
                        continue
                    cola.append(c)
                    usados.add(c["id"])
                    if not c.get("m"):
                        estimado_relleno += 1

            if not (semilla and actual):
                poner(pool, True)  # primero lo medido
            poner(relleno, True)  # luego el relleno sin medidas
            if len(cola) < cuantas:
                # Si la biblioteca es pequeña, con artista repetido se llena
                # mejor que dejando la cola corta.
                poner(pool, False)
                poner(relleno, False)

            if not semilla:
                # Semilla sin medidas: la cola entera es estimada.
                for c in cola:
                    if c.get("m") is None:
                        estimado_relleno = len(cola)
                        break
            self._json(
                {
                    "ok": True,
                    "cola": [
                        {
                            "id": c["id"],
                            "titulo": c["titulo"],
                            "artista": c["artista"],
                            "portada": c.get("portada"),
                            "album": c.get("album"),
                            "fuente": c.get("fuente"),
                            "id_externo": c.get("id_externo"),
                            "duracion": c.get("duracion"),
                            "archivo": c.get("archivo"),
                            "referencia": c.get("referencia"),
                            "medidas": c["m"],
                        }
                        for c in cola[:cuantas]
                    ],
                    "conMedidas": con_medidas,
                    "estimado": bool(semilla is None or estimado_relleno),
                    "estimadas": estimado_relleno,
                    "semilla": semilla_id,
                }
            )
            return

        if ruta == "/api/cancion-contexto":
            """«Conoce esta canción»: TODO lo que SoundDS sabe de verdad de la
            canción que suena, sin inventar nada.

            · sus datos guardados (título, artista, álbum, año, duración…);
            · lo que ESTA cuenta ha escuchado de ella (veces, segundos, cuándo
              la oyó por primera y por última vez);
            · qué más hay en la biblioteca del mismo artista o álbum;
            · lo que MusicBrainz sepa del artista, si lo reconoce con seguridad.

            Si un dato no está, no se rellena con humo: simplemente no viene.
            """
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cid = str(cuerpo.get("id") or "")
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción desconocida"}, 404)
                return
            c = filas[0]
            # --- lo que esta cuenta ha escuchado de ella ---
            mias = _db(
                "SELECT COUNT(*) AS veces, "
                "COALESCE(SUM(segundos),0) AS seg, "
                "MIN(cuando) AS primera, MAX(cuando) AS ultima "
                "FROM historial WHERE usuario_id=? AND cancion_id=?",
                (u["id"], cid),
            )
            m = (
                mias[0]
                if mias
                else {"veces": 0, "seg": 0, "primera": None, "ultima": None}
            )
            # --- qué más hay del mismo artista o álbum ---
            # El artista se busca TAMBIÉN por los nombres que salen del título:
            # si no, «Abraham Mateo and 2 more» se queda sin nada alrededor.
            nombres = _artistas_reales(c.get("titulo"), c.get("artista"))
            if not nombres:
                nombres = [(c.get("artista") or "").strip()]
            marcas = ",".join("?" * len(nombres))
            del_mismo = _db(
                "SELECT id, titulo, artista, album, duracion "
                "FROM canciones WHERE artista IN (%s) AND id<>? "
                "ORDER BY album, titulo LIMIT 20" % marcas,
                tuple(nombres) + (cid,),
            )
            # Sin álbum no hay «del mismo álbum» que dar: buscar por álbum
            # vacío devolvía media biblioteca, que no es información sobre esta
            # canción. Mejor no decir nada.
            del_album = []
            if (c.get("album") or "").strip():
                del_album = _db(
                    "SELECT id, titulo, artista, album, duracion "
                    "FROM canciones WHERE album=? AND id<>? "
                    "ORDER BY titulo LIMIT 20",
                    (c.get("album") or "", cid),
                )
            # --- MusicBrainz, solo si lo reconoce con seguridad ---
            # Consultar tarda (la base va a 1 consulta por segundo): solo se
            # pregunta si el cliente lo pide. El cliente pide los datos de casa
            # primero y esto después, para que la pantalla no se quede
            # cargando.
            fuera = None
            if cuerpo.get("fuera"):
                try:
                    nombre = (nombres or [(c.get("artista") or "").strip()])[0]
                    if nombre:
                        fuera = _mb_artista(nombre)
                except Exception:
                    fuera = None
            self._json(
                {
                    "ok": True,
                    "cancion": c,
                    "escuchas": {
                        "veces": m["veces"],
                        "segundos": round(m["seg"] or 0, 1),
                        "primera": m["primera"],
                        "ultima": m["ultima"],
                    },
                    "delArtista": del_mismo,
                    "artistas": nombres,
                    "medidas": _media_medidas(cid),
                    "delAlbum": del_album,
                    "artistaFuera": fuera,
                }
            )
            return

        if ruta == "/api/azar":
            # Cola aleatoria con canciones que ESTA cuenta ya ha escuchado.
            filas = _db(
                "SELECT cancion_id AS cid, COUNT(*) AS veces, "
                "SUM(segundos) AS seg FROM historial WHERE usuario_id=? "
                "GROUP BY cancion_id ORDER BY veces DESC LIMIT 60",
                (u["id"],),
            )
            ids = [f["cid"] for f in filas]
            if not ids:
                self._json({"ok": False, "error": "todavía no has escuchado nada"})
                return
            import random as _rnd

            _rnd.shuffle(ids)
            canciones = []
            for cid in ids[:30]:
                filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
                if filas:
                    canciones.append(filas[0])
            self._json({"ok": True, "canciones": canciones})
            return

        if ruta == "/api/radio":
            # Radio de una canción: la semilla y lo que se le parece DENTRO de
            # la biblioteca de casa (mismo artista, mismo álbum) y, para no
            # quedarse corta, el resto al azar. No pide nada a internet ni
            # inventa canciones que no estén.
            q = parse_qs(urlparse(self.path).query)
            cid = (q.get("cancion") or [""])[0]
            try:
                limite = int((q.get("limite") or ["30"])[0])
            except ValueError:
                limite = 30
            limite = max(5, min(limite, 60))
            # «salvo»: canciones que ya están en la cola y no queremos otra
            # vez. Las manda la app para que la radio no se repita.
            # Se guardan como TEXTO y como número: los identificadores de la
            # base son números, pero las pruebas (y los datos sembrados) los
            # usan como texto. Comparando las dos formas no se escapa ninguna.
            salvo = _ids_salto((q.get("salto") or q.get("salvo") or [""])[0])
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción desconocida"}, 404)
                return
            semilla = dict(filas[0])
            cola = [semilla]
            vistos = {semilla["id"]}

            def sumar(sql, params):
                if len(cola) >= limite:
                    return
                for f in _db(sql, params):
                    if len(cola) >= limite:
                        return
                    if f["id"] in vistos or f["id"] in salvo or str(f["id"]) in salvo:
                        continue
                    vistos.add(f["id"])
                    cola.append(dict(f))

            if semilla.get("artista"):
                sumar(
                    "SELECT * FROM canciones WHERE artista=? "
                    "ORDER BY album, titulo LIMIT ?",
                    (semilla["artista"], limite),
                )
            if semilla.get("album") and semilla.get("artista"):
                sumar(
                    "SELECT * FROM canciones WHERE album=? AND artista=? "
                    "ORDER BY titulo LIMIT ?",
                    (semilla["album"], semilla["artista"], limite),
                )
            sumar(
                "SELECT * FROM canciones WHERE id<>? ORDER BY RANDOM() LIMIT ?",
                (semilla["id"], limite),
            )
            # El origen viaja con cada ficha para que la captura sepa que
            # esta escucha vino de una radio (y no de una lista o búsqueda).
            for c in cola:
                c["origen"] = "radio"
            self._json({"ok": True, "semilla": semilla["id"], "canciones": cola})
            return

        # ---- sistema de novedades ----
        if ruta == "/api/novedades":
            cfg = config_leer()
            vistas = [
                r["version"]
                for r in _db(
                    "SELECT version FROM novedades_vistas WHERE usuario_id=?",
                    (u["id"],),
                )
            ]
            todas = cfg.get("novedades", {})
            # El contenido se da EN EL IDIOMA QUE SE PIDE (el del correo que
            # se está escribiendo o el de la pantalla). Si ese idioma no está
            # escrito, se cae al castellano: mejor entenderlo que no ver nada.
            idioma = (
                cuerpo.get("idioma")
                or parse_qs(urlparse(self.path).query).get("idioma", ["es"])[0]
                or "es"
            )[:2]
            if idioma not in ("es", "ca"):
                idioma = "es"
            self._json(
                {
                    "activas": bool(cfg.get("novedades_activas", True)),
                    "segundos": int(cfg.get("novedades_segundos", 10)),
                    "version": VERSION_ACTUAL,
                    "actual": _novedades_de(todas, VERSION_ACTUAL, idioma),
                    "historial": [
                        {"version": v, **_novedades_de(todas, v, idioma)}
                        for v, c in sorted(todas.items(), reverse=True)[:12]
                        if _novedades_de(todas, v, idioma)
                    ],
                    "idioma": idioma,
                    "vistas": vistas,
                }
            )
            return

        if ruta == "/api/novedades-vista":
            # Se marca SOLO cuando el panel se ha mostrado de verdad, y se
            # guarda por usuario y versión: así no reaparece al salir y volver
            # a entrar, ni al recargar.
            ver = (cuerpo.get("version") or "")[:20]
            if not ver:
                self._json({"ok": False, "error": "falta la versión"}, 400)
                return
            _db(
                "INSERT OR IGNORE INTO novedades_vistas VALUES (?,?,?)",
                (u["id"], ver, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            self._json({"ok": True})
            return

        if ruta == "/api/novedades-propuesta":
            # Propuesta de novedades SACADA DEL CHANGELOG: en lugar de copiar
            # a mano lo que se ha cambiado, el administrador pulsa un botón y
            # el panel se rellena solo con la entrada de la versión que está
            # funcionando. El catalán se lee del bloque «```novedades-ca```»
            # de esa misma entrada; si no está escrito, se devuelve el de
            # castellano para que lo traduzca antes de publicar.
            if self._solo_admin(u, ruta):
                return
            propuesta = _novedades_del_changelog(VERSION_ACTUAL)
            self._json(
                {
                    "ok": True,
                    "version": VERSION_ACTUAL,
                    "encontrada": bool(propuesta),
                    "es": propuesta.get("es", {}),
                    "ca": propuesta.get("ca", {}),
                }
            )
            return

        if ruta == "/api/admin/novedades":
            if self._solo_admin(u, ruta):
                return
            cambios = {}
            for k in ("novedades_activas", "novedades_segundos", "novedades"):
                if k in cuerpo:
                    cambios[k] = cuerpo[k]
            if "novedades_segundos" in cambios:
                cambios["novedades_segundos"] = max(
                    0, min(300, int(cambios["novedades_segundos"]))
                )
            if "novedades" in cambios and not isinstance(cambios["novedades"], dict):
                self._json({"ok": False, "error": "contenido no válido"}, 400)
                return
            if cambios:
                config_guardar(cambios)
            self._json({"ok": True, "cfg": config_leer()})
            return

        # ---- ranking externo (Fase 7): Deezer, verificado sin clave ----
        if ruta == "/api/top10":
            try:
                self._json({"ok": True, "resultados": fuentes.top10(limite=10)})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        # ---- importar listas (Fase 3): metadatos, nunca audio ----
        if ruta == "/api/importar":
            # Importador universal: un enlace de Spotify, YouTube/YouTube
            # Music o Deezer, un texto pegado con una canción por línea o un
            # M3U. Devuelve las canciones TAL CUAL vienen, con su origen y el
            # nombre original de la lista, para poder crearla igual en
            # SoundDS. La identificación con nuestras fuentes es un paso
            # aparte que hace el cliente.
            origen = (cuerpo.get("origen") or "").strip()
            datos = (cuerpo.get("datos") or "").strip()
            if not origen or not datos:
                self._json({"ok": False, "error": "falta el origen o los datos"}, 400)
                return
            try:
                leido = fuentes.importar_lista_completa(origen, datos)
            except ValueError as e:
                # formato no admitido: se dice claro en vez de tratar de
                # leerlo como si fuera texto
                self._json(
                    {"ok": False, "clave": "importar.formato", "error": str(e)[:150]},
                    400,
                )
                return
            except plataformas.Limitacion as e:
                # plataforma no viable o enlace ilegible: motivo traducible,
                # nunca una lista inventada
                self._json({"ok": False, "clave": e.clave, "error": str(e)[:200]}, 400)
                return
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:150]})
                return
            self._json(
                {
                    "ok": True,
                    "canciones": leido["canciones"],
                    "total": len(leido["canciones"]),
                    "nombre": leido.get("nombre") or "",
                    "plataforma": leido.get("plataforma") or origen,
                    "aviso": leido.get("aviso"),
                }
            )
            return

        if ruta == "/api/identificar":
            # Identificar una canción importada con NUESTRAS fuentes y, si
            # encaja, dejar guardada su ficha (referencias, nunca audio).
            # Devuelve siempre lo que ha pasado: si no hay coincidencia
            # fiable, lo dice en lugar de inventarla.
            titulo = (cuerpo.get("titulo") or "").strip()
            artista = (cuerpo.get("artista") or "").strip()
            if not titulo:
                self._json({"ok": False, "error": "falta el título"}, 400)
                return
            try:
                candidatos = fuentes.buscar(
                    ("%s %s" % (titulo, artista)).strip(), limite=8
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
                return
            if not candidatos:
                self._json({"ok": False, "motivo": "sin_candidatos"})
                return
            mejor = candidatos[0]
            guardar = cuerpo.get("guardar", True)
            if guardar and mejor.get("confianza", 0) >= fuentes.UMBRAL_CONFIANZA:
                # misma canción encontrada dos veces = la misma ficha, pero
                # solo se reutiliza si es de la casa o es mía: la ficha
                # PRIVADA de otro usuario no se puede reciclar aquí, o acabaría
                # en la biblioteca de los demás sin que nadie la haya puesto.
                filas = _db(
                    "SELECT * FROM canciones WHERE fuente=? AND id_externo=?",
                    (mejor.get("fuente"), str(mejor.get("id_externo") or "")),
                )
                ficha = None
                for f in filas:
                    if not f["usuario_id"] or f["usuario_id"] == u["id"]:
                        ficha = f
                        break
                if not ficha:
                    cid = "m_" + secrets.token_hex(6)
                    ahora = time.strftime("%Y-%m-%d %H:%M:%S")
                    _db(
                        "INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
                        "duracion, archivo, portada, anadido, fuente, id_externo, "
                        "referencia, portada_url, anio, previa) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            cid,
                            (mejor.get("titulo") or "")[:200],
                            (mejor.get("artista") or "")[:200],
                            (mejor.get("album") or "")[:200],
                            float(mejor.get("duracion") or 0),
                            "",
                            (mejor.get("portada") or "")[:400],
                            ahora,
                            mejor.get("fuente"),
                            str(mejor.get("id_externo") or ""),
                            (mejor.get("referencia") or "")[:400],
                            (mejor.get("portada") or "")[:400],
                            (mejor.get("anio") or "")[:8],
                            (mejor.get("previa") or "")[:400],
                        ),
                    )
                    ficha = _db("SELECT * FROM canciones WHERE id=?", (cid,))[0]
                self._json(
                    {
                        "ok": True,
                        "cancion": ficha,
                        "confianza": mejor.get("confianza", 0),
                        "fuente": mejor.get("fuente"),
                        "alternativas": candidatos[:5],
                    }
                )
                return
            self._json(
                {
                    "ok": False,
                    "motivo": "sin_confianza",
                    "confianza": mejor.get("confianza", 0),
                    "mejor": mejor,
                    "alternativas": candidatos[:5],
                }
            )
            return

        if ruta == "/api/importar-a-lista":
            """Traer una lista ENTERA de otra plataforma a una lista nuestra.

            Dos pasos, para que nada se guarde sin que la persona lo confirme:
              1) sin «confirmar»: se lee el origen y se dice CUÁNTAS canciones
                 entrarían (y cuáles son). No se guarda nada.
              2) con «confirmar»: se identifican y se añaden por TANDAS, para
                 que una lista de 100 canciones no deje la petición colgada.
            """
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            lid = cuerpo.get("lista")
            ve, edita = _permiso_lista(u, lid)
            if not ve:
                self._json({"ok": False, "error": "lista desconocida"}, 404)
                return
            if not edita:
                self._json({"ok": False, "error": "solo escuchas esta lista"}, 403)
                return
            origen = (cuerpo.get("origen") or "").strip()
            datos = (cuerpo.get("datos") or "").strip()
            if not origen or not datos:
                self._json({"ok": False, "error": "falta el origen o el enlace"}, 400)
                return
            if len(datos) > MAX_IMPORTAR_BYTES:
                self._json(
                    {
                        "ok": False,
                        "clave": "importar.demasiadoGrande",
                        "error": "el fichero pasa de %d KB"
                        % (MAX_IMPORTAR_BYTES // 1000),
                    },
                    400,
                )
                return
            try:
                leido = fuentes.importar_lista_completa(origen, datos)
            except ValueError as e:
                # formato no admitido: se dice claro en vez de tratar de
                # leerlo como si fuera texto
                self._json(
                    {"ok": False, "clave": "importar.formato", "error": str(e)[:150]},
                    400,
                )
                return
            except plataformas.Limitacion as e:
                self._json({"ok": False, "clave": e.clave, "error": str(e)[:200]}, 400)
                return
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:150]})
                return
            canciones = leido["canciones"]
            total = len(canciones)
            if not total and not cuerpo.get("confirmar"):
                # Nada que añadir: se contesta BIEN (200) con el total a cero.
                # Un 400 aquí hacía pensar que el enlace estaba roto, cuando lo
                # que pasa es que es una lista de emisoras de radio (o de otra
                # cosa que no son canciones): se dice claro y sin inventar.
                self._json(
                    {
                        "ok": True,
                        "total": 0,
                        "canciones": [],
                        "nombre": leido.get("nombre") or "",
                        "plataforma": leido.get("plataforma") or origen,
                        "aviso": "importar.sinCanciones",
                    }
                )
                return
            if not canciones:
                self._json(
                    {"ok": False, "error": "no he podido leer ninguna canción de ahí"},
                    400,
                )
                return
            if not cuerpo.get("confirmar"):
                self._json(
                    {
                        "ok": True,
                        "total": total,
                        "canciones": canciones[:200],
                        "nombre": leido.get("nombre") or "",
                        "plataforma": leido.get("plataforma") or origen,
                        "aviso": leido.get("aviso"),
                    }
                )
                return
            if total > MAX_IMPORTAR_ENTRADAS:
                self._json(
                    {
                        "ok": False,
                        "clave": "importar.demasiadas",
                        "error": "la lista tiene más de %d canciones"
                        % MAX_IMPORTAR_ENTRADAS,
                    },
                    400,
                )
                return
            # ---- tanda: identificar y añadir ----
            try:
                desde = max(0, int(cuerpo.get("desde") or 0))
                cuantas = max(1, min(int(cuerpo.get("cuantas") or 5), 25))
            except Exception:
                desde, cuantas = 0, 5
            tanda = canciones[desde : desde + cuantas]
            anadidas, noEncontradas, ambiguas = [], [], []
            soloOficial = 0  # dudas resueltas por «vídeo oficial»
            # lo que la persona ya eligió para las ambiguas de esta tanda:
            # {número de entrada dentro de la tanda: {fuente, id_externo}}
            elegidas = cuerpo.get("elegidas") or {}
            if not isinstance(elegidas, dict):
                elegidas = {}
            # entradas que la persona ha mirado y ha dicho «ninguna de estas»
            descartadas = set(str(x) for x in (cuerpo.get("descartadas") or []))
            # PRIMERO se resuelve la tanda entera y NO se inserta nada hasta
            # que no quede ninguna ambigua: si se metiera solo una parte, las
            # canciones resueltas por elección caerían DESPUÉS de las
            # automáticas y la lista no conservaría el orden del fichero.
            pendientes = []  # (posición en la tanda, ficha), en orden
            resueltas = 0
            # 1) BUSCAR, a la vez: cada canción de la tanda pregunta a las
            #    fuentes en su propio hilo. Es la parte lenta, y es la que
            #    hacía que importar una lista de YouTube tardara una eternidad.
            from concurrent.futures import ThreadPoolExecutor

            resuelto = [None] * len(tanda)
            if tanda:
                with ThreadPoolExecutor(max_workers=min(10, len(tanda))) as patio:
                    solo = bool(cuerpo.get("soloElegidas"))
                    futuros = [
                        patio.submit(
                            _resolver_entrada_tanda,
                            i,
                            c,
                            elegidas,
                            descartadas,
                            u["id"],
                            solo,
                        )
                        for i, c in enumerate(tanda)
                    ]
                    for f in futuros:
                        try:
                            r = f.result()
                        except Exception:
                            r = None
                        if r is not None and r.get("pos") is not None:
                            resuelto[r["pos"]] = r
            # 2) GUARDAR, en orden: lo que toca hacer ya está decidido, así que
            #    se escribe en el orden del fichero y sin carreras.
            for i, r in enumerate(resuelto):
                c = tanda[i]
                if r is None:
                    noEncontradas.append(
                        {
                            "titulo": c.get("titulo") or "",
                            "artista": c.get("artista") or "",
                        }
                    )
                    continue
                accion = r.get("accion")
                if accion == "no":
                    noEncontradas.append(
                        {
                            "titulo": c.get("titulo") or "",
                            "artista": c.get("artista") or "",
                        }
                    )
                elif accion == "elegidas":
                    # la persona eligió una o varias alternativas: se guardan
                    # en el orden en que las marcó
                    if r.get("auto") == "videoOficial":
                        soloOficial += 1
                    for cand in r.get("elegidos") or []:
                        ficha = _guardar_ficha_candidato(cand, u["id"])
                        if ficha:
                            pendientes.append((i, ficha))
                            resueltas += 1
                    if not r.get("elegidos"):
                        noEncontradas.append(
                            {
                                "titulo": r.get("titulo") or "",
                                "artista": r.get("artista") or "",
                            }
                        )
                elif accion == "ambigua":
                    ambiguas.append(
                        {
                            "titulo": r.get("titulo") or "",
                            "artista": r.get("artista") or "",
                            "entrada": i,
                            "alternativas": r.get("alternativas") or [],
                        }
                    )
                else:  # identificar
                    ficha = _identificar_y_guardar(
                        r.get("titulo") or "", r.get("artista") or "", u["id"]
                    )
                    if ficha:
                        pendientes.append((i, ficha))
                    else:
                        noEncontradas.append(
                            {
                                "titulo": r.get("titulo") or "",
                                "artista": r.get("artista") or "",
                            }
                        )
            # Las que están claras se guardan SIEMPRE, con duda o sin ella:
            # si una tanda se para por una duda, el resto de la tanda y de la
            # lista se quedaban fuera sin que nadie entendiera por qué. Las
            # dudas se guardan aparte y se preguntan al final, todas juntas.
            for _pos, ficha in pendientes:
                if _anadir_ficha_a_lista(lid, ficha):
                    anadidas.append(ficha)
            pend = _importar_pendiente.setdefault(
                str(lid), {"total": total, "procesadas": 0, "dudosas": []}
            )
            pend["total"] = total
            pend["procesadas"] = desde + len(tanda)
            for a in ambiguas:
                a["tanda"] = desde
                pend["dudosas"].append(a)
            self._json(
                {
                    "ok": True,
                    "total": total,
                    "procesadas": desde + len(tanda),
                    "quedan": max(0, total - (desde + len(tanda))),
                    "anadidas": len(anadidas),
                    "resueltas": resueltas,
                    "noEncontradas": noEncontradas,
                    "soloOficial": soloOficial,
                    "ambiguas": ambiguas,
                }
            )
            return

        if ruta == "/api/importar-lista-dudosas":
            """Las canciones que se quedaron con DUDA durante una importación,
            para poder seguir decidiendo sin volver a leer la lista entera.

            Por qué existe: al importar, una tanda con una sola duda se paraba
            y devolvía solo la tanda, así que de una lista de 132 canciones se
            acababan guardando 24 y el resto se perdía sin que nadie supiera
            por qué. Ahora las dudas se van reuniendo mientras la importación
            avanza y aquí se devuelven todas juntas al final, para que la
            persona las resuelva de una vez.

            No se inventa ninguna canción más: solo se recuperan las que el
            motor ya había encontrado de verdad."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cual = str(cuerpo.get("lista") or "")
            lista = _importar_pendiente.get(cual)
            if not lista or not lista.get("dudosas"):
                self._json(
                    {
                        "ok": True,
                        "dudosas": [],
                        "total": lista.get("total") if lista else 0,
                        "procesadas": lista.get("procesadas") if lista else 0,
                    }
                )
                return
            # Se devuelven y se limpian: resueltas o no, no se vuelven a
            # ofrecer las mismas.
            self._json(
                {
                    "ok": True,
                    "dudosas": lista["dudosas"],
                    "total": lista.get("total") or 0,
                    "procesadas": lista.get("procesadas") or 0,
                }
            )
            lista["dudosas"] = []
            return

        if ruta == "/api/importar-alternativas":
            # Las coincidencias posibles de UNA entrada, para que la persona
            # elija cuál es la canción correcta antes de guardarla.
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cands = _candidatos_confiables(
                cuerpo.get("titulo") or "", cuerpo.get("artista") or ""
            )
            self._json(
                {"ok": True, "alternativas": [_candidato_publico(c) for c in cands[:5]]}
            )
            return

        if ruta == "/api/artista":
            """Ficha de un artista: lo que la familia tiene de él y, si
            MusicBrainz le reconoce con seguridad, unos datos de fuera al lado.

            Lo de casa siempre primero: las canciones y los álbumes agrupados
            de verdad. Lo de fuera NUNCA pisa lo de casa."""
            q = parse_qs(urlparse(self.path).query)
            nombre = (q.get("nombre") or [""])[0].strip()
            if not nombre:
                self._json({"ok": False, "error": "falta el nombre del artista"}, 400)
                return
            filas = _db(
                "SELECT * FROM canciones WHERE LOWER(TRIM(artista))=? "
                "ORDER BY album, titulo",
                (_fuentes_norm(nombre),),
            )
            grupos = {}
            for c in filas:
                k = (c.get("album") or "").strip() or "—"
                d = grupos.setdefault(
                    k,
                    {
                        "album": k,
                        "canciones": 0,
                        "portada": "",
                        "anios": set(),
                        "ids": [],
                    },
                )
                d["canciones"] += 1
                if c.get("portada"):
                    d["portada"] = c["portada"]
                if c.get("anadido"):
                    d["anios"].add((c["anadido"] or "")[:4])
                d["ids"].append(c["id"])
            albumes = sorted(grupos.values(), key=lambda x: x["album"].lower())
            for d in albumes:
                d["anios"] = sorted(d["anios"])
            # Lo de fuera: solo si el artista encaja de verdad. Si no encaja,
            # se dice que no hay datos de fuera y santas pazas.
            externo = _mb_artista(nombre)
            fuera = []
            if externo:
                propios = {d["album"] for d in albumes}
                for g in _mb_albumes_de(externo["mbid"]):
                    if any(_parecido(g["titulo"], x) >= 0.95 for x in propios):
                        continue
                    fuera.append(g)
            self._json(
                {
                    "ok": True,
                    "artista": {
                        "nombre": nombre,
                        "total": len(filas),
                        "canciones": [dict(c) for c in filas],
                        "albumes": albumes,
                        "externo": externo,
                        "albumes_fuera": fuera[:20],
                        "sin_datos_fuera": externo is None,
                    },
                }
            )
            return

        # ---- DESCUBRIMIENTOS: lo que no sabías que tenías en casa ----
        # «Nunca has oído a…» y la lista que se renueva cada lunes. Salen de
        # la biblioteca y el historial de esta cuenta: nada inventado.
        # ---- KARAOKE PUNTUADO: tu mejor nota, en el servidor ----
        if ruta == "/api/descubrir/decada-fuera":
            """SALTO DE DÉCADA: música de una década donde andas flojo.

            No se puede saber qué NO tienes: se busca FUERA (MusicBrainz) lo
            más escuchado de esa década y se ofrece como referencia, igual que
            «Semblant». Lo que ya tengas se señala para no traértelo dos
            veces."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            q = parse_qs(urlparse(self.path).query)
            try:
                decada = int((q.get("decada") or ["0"])[0])
            except ValueError:
                decada = 0
            if decada < 1900 or decada > 2100:
                self._json({"ok": False, "error": "década no válida"}, 400)
                return
            desde, hasta = decada, decada + 9
            try:
                # «fuentes» ya viene importado arriba del todo (línea 50).
                # OJO: un «from motor import fuentes» AQUÍ lo volvería local
                # de _api entero y el buscador de más arriba petaría con
                # UnboundLocalError. Nos pasó el 02/12/2026.
                # se busca por décadas: años como texto, que es lo que entienden
                # los buscadores (releasegroups de MusicBrainz, tops de Deezer).
                cands = []
                for anio in (desde + 2, hasta - 2, (desde + hasta) // 2):
                    for f in (fuentes.buscar(str(anio), limite=8) or [])[:8]:
                        tit = f.get("titulo") or ""
                        art = f.get("artista") or ""
                        if (
                            tit
                            and art
                            and not any(
                                x["titulo"] == tit and x["artista"] == art
                                for x in cands
                            )
                        ):
                            cands.append({"titulo": tit, "artista": art, "anio": anio})
                propios = _canciones_de(u)
                claves = {(c.get("titulo") or "").lower() for c in propios}
                for c in cands:
                    c["en_casa"] = (c["titulo"] or "").lower() in claves
                self._json(
                    {
                        "ok": True,
                        "decada": decada,
                        "canciones": cands[:16],
                        "en_casa": sum(1 for c in cands if c["en_casa"]),
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        if ruta == "/api/descubrir/radar":
            """Las tres listas que faltaban: décadas, el mes en casa y lo que
            escucháis juntos. Todas de la base de datos de esta casa."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor import descubrimientos

                bibli = _canciones_de(u)
                mes = time.strftime("%Y-%m")
                self._json(
                    {
                        "ok": True,
                        "decadas": descubrimientos.por_decada(bibli),
                        "mes": descubrimientos.banda_del_mes(
                            _db, bibli, u["id"], mes=mes
                        ),
                        "juntos": descubrimientos.juntos(_db, bibli, u["id"]),
                        "mes_nombre": mes,
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        # ---- SOLICITUDES DE INGRESO: la puerta con cerradura ----
        if ruta == "/api/admin/ytdlp-estado":
            """La alarma del motor de resolución: ¿versión vieja o estrés?"""
            if self._solo_admin(u, ruta):
                return
            q = parse_qs(urlparse(self.path).query)
            forzar = (q.get("forzar") or [""])[0] == "1"
            try:
                from motor import vigia_ytdlp

                est = vigia_ytdlp.estado()
                if forzar:
                    est["nueva"] = vigia_ytdlp.version_nueva(forzar=True)
                    est["hay_nueva"] = vigia_ytdlp.hay_version_nueva()
                    est["alarma"] = bool(est["hay_nueva"] or est["estrangulando"])
                self._json({"ok": True, **est})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        if ruta == "/api/admin/solicitudes":
            """Las solicitudes de ingreso, para el panel del administrador."""
            if self._solo_admin(u, ruta):
                return
            filas = [
                dict(f)
                for f in _db(
                    "SELECT * FROM solicitudes_ingreso ORDER BY id DESC LIMIT 100"
                )
            ]
            # la clave nunca sale del servidor
            for f in filas:
                f.pop("sal", None)
                f.pop("hash", None)
            # Los nombres que YA existen en la app: se avisa en la lista, para
            # que quien acepta no se lleve la sorpresa. Una solicitud con el
            # nombre cogido no se puede aceptar tal cual (Albert, 08/12/2026:
            # «ya existe este nombre, ¿cómo lo gestionamos?»).
            for f in filas:
                f["nombre_ocupado"] = bool(
                    f.get("estado") == "pendiente"
                    and usuario_por_nombre(f.get("usuario"))
                )
            self._json(
                {
                    "ok": True,
                    "solicitudes": filas,
                    "pendientes": sum(
                        1 for f in filas if f.get("estado") == "pendiente"
                    ),
                }
            )
            return

        if ruta == "/api/admin/solicitud-resolver":
            """Aceptar o denegar una solicitud de ingreso.

            Aceptar: crea la cuenta con la contraseña que ella eligió, con 7
            días de prueba (como LibraryDS), y manda el correo de bienvenida.
            Denegar: manda el correo de rechazo, sin pie de baja."""
            if self._solo_admin(u, ruta):
                return
            sid = cuerpo.get("id")
            aceptar = bool(cuerpo.get("aceptar"))
            # Descartar: resuelve la solicitud SIN mandar ningún correo. Es
            # para los duplicados y los errores (la persona se registró dos
            # veces, o se aceptó por otro camino): mandar el correo de rechazo
            # a quien ya está dentro solo confunde (Albert, 08/12/2026).
            descartar = bool(cuerpo.get("descartar"))
            motivo = str(cuerpo.get("motivo") or "")[:200]
            # La contraseña provisional: la pone quien acepta. Si la deja en
            # blanco, la genera el servidor. Se manda en el correo de
            # bienvenida diciendo que hay que cambiarla (Albert, 02/12/2026).
            clave_puesta = str(cuerpo.get("clave") or "").strip()
            filas = _db("SELECT * FROM solicitudes_ingreso WHERE id=?", (sid,))
            if not filas or filas[0].get("estado") != "pendiente":
                self._json({"ok": False, "error": "sol.noPendiente"}, 404)
                return
            sol = filas[0]
            admin_nombre = u.get("usuario") or "admin"
            correo_ok = None
            if aceptar:
                # Contraseña provisional: la que ha puesto quien acepta, o una
                # generada. Se guarda hasheada y se manda EN CLARO una sola
                # vez, en el correo de bienvenida, diciendo que se cambie.
                if clave_puesta:
                    if len(clave_puesta) < MIN_CLAVE:
                        # clave traducible: el panel la muestra tal cual, y
                        # antes decía «la clave necesita 8 caracteres o más»
                        # en castellano aunque la app fuera en catalán
                        # (Albert, 08/12/2026).
                        self._json({"ok": False, "error": "sol.claveCorta"}, 400)
                        return
                    provisional = clave_puesta
                else:
                    provisional = secrets.token_urlsafe(9)
                if usuario_por_nombre(sol["usuario"]):
                    self._json({"ok": False, "error": "sol.nombreOcupado"}, 400)
                    return
                nuevo, err = crear_usuario(
                    sol["usuario"],
                    provisional,
                    sol["email"],
                    "pro",
                    "free",
                    prueba_dias=PRUEBA_NUEVAS_DIAS,
                )
                if err:
                    self._json({"ok": False, "error": err}, 400)
                    return
                idioma = (sol.get("idioma") or "es").lower()
                if idioma not in ("es", "ca"):
                    idioma = "es"
                asunto, texto = _correo_bienvenida(
                    sol["email"],
                    sol["usuario"],
                    PRUEBA_NUEVAS_DIAS,
                    idioma=idioma,
                    clave=provisional,
                )
                correo_ok = enviar_correo(sol["email"], asunto, texto)
                _auditar_admin(
                    "solicitud-aceptada",
                    sol["usuario"],
                    admin_nombre,
                    "correo=%s idioma=%s" % (sol["email"], idioma),
                )
                _auditar_admin(
                    "solicitud-aceptada",
                    sol["usuario"],
                    admin_nombre,
                    "correo=%s" % sol["email"],
                )
            elif descartar:
                _auditar_admin(
                    "solicitud-descartada",
                    sol["usuario"],
                    admin_nombre,
                    "sin correo",
                )
            else:
                asunto, texto = _correo_denegacion(sol["email"], sol["usuario"])
                correo_ok = enviar_correo(sol["email"], asunto, texto)
                _auditar_admin(
                    "solicitud-denegada",
                    sol["usuario"],
                    admin_nombre,
                    motivo or "sin motivo",
                )
            _db(
                "UPDATE solicitudes_ingreso SET estado=?, admin=?, "
                "resuelta=?, motivo=? WHERE id=?",
                (
                    "descartada"
                    if descartar
                    else ("aceptada" if aceptar else "denegada"),
                    admin_nombre,
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    motivo,
                    sid,
                ),
            )
            self._json(
                {
                    "ok": True,
                    "aceptada": aceptar,
                    "correo": bool(correo_ok),
                    # la contraseña provisional, UNA sola vez, para que
                    # quien acepta pueda decírsela por otro canal si hace
                    # falta (no se vuelve a guardar en claro en ningún
                    # sitio)
                    "clave": provisional if aceptar else None,
                    "mensaje": "sol.aceptada"
                    if aceptar
                    else ("sol.descartada" if descartar else "sol.denegada"),
                }
            )
            return

        # ---- SOLICITUDES DE CUENTA PRO (15 €, 365 días) ----
        # Mismo patrón que LibraryDS: el usuario NUNCA se concede Pro a sí
        # mismo; lo aprueba un administrador cuando tiene el pago.
        if ruta == "/api/pro/solicitar":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            correo = (u.get("email") or "").strip()
            if not correo:
                self._json({"ok": False, "error": "pro.sinCorreo"}, 400)
                return
            _db(
                "CREATE TABLE IF NOT EXISTS pro_solicitudes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT, "
                "usuario TEXT, email TEXT, estado TEXT DEFAULT 'pendiente', "
                "pedida TEXT, resuelta TEXT, admin TEXT, motivo TEXT)"
            )
            ya = _db(
                "SELECT 1 FROM pro_solicitudes WHERE usuario_id=? AND "
                "estado='pendiente'",
                (u["id"],),
            )
            if ya:
                self._json({"ok": False, "error": "pro.yaPendiente"}, 400)
                return
            _db(
                "INSERT INTO pro_solicitudes (usuario_id, usuario, email, "
                "estado, pedida) VALUES (?,?,?,?,?)",
                (
                    u["id"],
                    u.get("usuario"),
                    correo,
                    "pendiente",
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            _auditar("pro-solicitada", u.get("usuario"), correo)
            self._json({"ok": True, "mensaje": "pro.enviada"})
            return

        if ruta == "/api/pro/estado":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            _db(
                "CREATE TABLE IF NOT EXISTS pro_solicitudes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id TEXT, "
                "usuario TEXT, email TEXT, estado TEXT DEFAULT 'pendiente', "
                "pedida TEXT, resuelta TEXT, admin TEXT, motivo TEXT)"
            )
            pen = _db(
                "SELECT id, pedida FROM pro_solicitudes WHERE "
                "usuario_id=? AND estado='pendiente' ORDER BY id DESC "
                "LIMIT 1",
                (u["id"],),
            )
            self._json(
                {
                    "ok": True,
                    "pro": _modalidad(u) == "pro",
                    "prueba": _prueba_estado(u),
                    "solicitud_pendiente": bool(pen),
                    "payment_link": PAYMENT_LINK_PRO,
                    "referencia": (u.get("email") or u.get("usuario") or ""),
                    "email": (u.get("email") or ""),
                    "precio": PRO_PRECIO_EUROS,
                    "dias": PRO_DIAS,
                    "pedida": pen[0]["pedida"] if pen else "",
                }
            )
            return

        if ruta == "/api/admin/pro/solicitudes":
            if self._solo_admin(u, ruta):
                return
            filas = [
                dict(f)
                for f in _db("SELECT * FROM pro_solicitudes ORDER BY id DESC LIMIT 100")
            ]
            self._json({"ok": True, "solicitudes": filas})
            return

        if ruta == "/api/admin/pro/resolver":
            """Aprobar (pago recibido) o rechazar una solicitud de Pro.

            Aprobar deja la cuenta en modalidad Pro un año; si ya tenía Pro
            contratado, los días se SUMAN desde la fecha de fin, para no
            perder lo ya pagado (igual que LibraryDS)."""
            if self._solo_admin(u, ruta):
                return
            sid = cuerpo.get("id")
            aprobar = bool(cuerpo.get("aprobar"))
            motivo = str(cuerpo.get("motivo") or "")[:200]
            filas = _db("SELECT * FROM pro_solicitudes WHERE id=?", (sid,))
            if not filas or filas[0].get("estado") != "pendiente":
                self._json({"ok": False, "error": "pro.noPendiente"}, 404)
                return
            sol = filas[0]
            admin_nombre = u.get("usuario") or "admin"
            objetivo = usuario_por_id(sol["usuario_id"])
            if aprobar and not objetivo:
                self._json({"ok": False, "error": "pro.sinCuenta"}, 404)
                return
            if aprobar:
                d = usuarios()
                for x in d["usuarios"]:
                    if x["id"] == sol["usuario_id"]:
                        hasta = x.get("prueba_vence") or ""
                        # Pro se guarda como modalidad y vigencia anual
                        x["modalidad"] = "pro"
                        x["pro"] = True
                        x["pro_desde"] = time.strftime("%Y-%m-%d %H:%M:%S")
                        base = 0
                        try:
                            import calendar

                            partes = (hasta or "").split(" ")[0].split("-")
                            if len(partes) == 3:
                                base = calendar.timegm(
                                    (
                                        int(partes[0]),
                                        int(partes[1]),
                                        int(partes[2]),
                                        12,
                                        0,
                                        0,
                                    )
                                )
                        except Exception:
                            base = 0
                        if base < time.time():
                            base = time.time()
                        x["pro_hasta"] = time.strftime(
                            "%Y-%m-%d %H:%M:%S", time.localtime(base + PRO_DIAS * 86400)
                        )
                        # con Pro la prueba deja de mandar
                        x.pop("prueba_vence", None)
                        x.pop("prueba_inicio", None)
                _escribir_json(RUTA_USUARIOS, d)
            _db(
                "UPDATE pro_solicitudes SET estado=?, admin=?, resuelta=?, "
                "motivo=? WHERE id=?",
                (
                    "aprobada" if aprobar else "rechazada",
                    admin_nombre,
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    motivo,
                    sid,
                ),
            )
            _auditar_admin(
                "pro-" + ("aprobada" if aprobar else "rechazada"),
                sol["usuario"],
                admin_nombre,
                motivo or "",
            )
            self._json({"ok": True, "aprobada": aprobar})
            return

        if ruta == "/api/karaoke/nota":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            cancion_id = str(cuerpo.get("cancion_id") or "")[:40]
            if not cancion_id:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return

            def _entero(k):
                try:
                    return max(0, min(100, int(cuerpo.get(k) or 0)))
                except (TypeError, ValueError):
                    return 0

            nota, afinacion, precision = (
                _entero("nota"),
                _entero("afinacion"),
                _entero("precision"),
            )
            try:
                puntos = max(0, int(cuerpo.get("puntos") or 0))
            except (TypeError, ValueError):
                puntos = 0
            anterior = _db(
                "SELECT nota FROM karaoke_notas WHERE usuario_id=? AND cancion_id=?",
                (u["id"], cancion_id),
            )
            antes = anterior[0]["nota"] if anterior else None
            if antes is None or nota > antes:
                _db(
                    "INSERT OR REPLACE INTO karaoke_notas VALUES (?,?,?,?,?,?,?)",
                    (
                        u["id"],
                        cancion_id,
                        nota,
                        afinacion,
                        precision,
                        puntos,
                        time.strftime("%Y-%m-%d %H:%M:%S"),
                    ),
                )
            self._json(
                {
                    "ok": True,
                    "record": antes is None or nota > antes,
                    "anterior": antes,
                    "nota": nota,
                }
            )
            return

        if ruta == "/api/karaoke/ranking":
            """Tu mejor nota por canción y el ranking de la casa.

            De los demás se ve SOLO el nombre de usuario y la nota: ningún
            correo, ningún dato más. Quien no quiera, no canta y no sale."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            mias = [
                dict(f)
                for f in _db(
                    "SELECT cancion_id AS cid, nota, cuando FROM "
                    "karaoke_notas WHERE usuario_id=? ORDER BY nota DESC",
                    (u["id"],),
                )
            ]
            casa = [
                dict(f)
                for f in _db(
                    "SELECT k.usuario_id AS uid, k.nota AS nota, "
                    "MAX(k.cuando) AS cuando, COUNT(*) AS canciones "
                    "FROM karaoke_notas k GROUP BY k.usuario_id "
                    "ORDER BY nota DESC"
                )
            ]
            nombres = {x["id"]: x["usuario"] for x in usuarios()["usuarios"]}
            media = None
            if mias:
                media = round(sum(f["nota"] for f in mias) / len(mias))
            self._json(
                {
                    "ok": True,
                    "mias": mias,
                    "media": media,
                    "casa": [
                        {
                            "usuario": nombres.get(f["uid"], "—"),
                            "nota": f["nota"],
                            "canciones": f["canciones"],
                            "soy": f["uid"] == u["id"],
                        }
                        for f in casa
                    ],
                }
            )
            return

        if ruta == "/api/descubrir/joyas":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor import descubrimientos

                bibli = _canciones_de(u)
                joyas = descubrimientos.joyas(_db, bibli, u["id"], limite=12)
                self._json({"ok": True, "joyas": joyas, "sin_historial": not joyas})
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        if ruta == "/api/descubrir/semana":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            try:
                from motor import descubrimientos

                bibli = _canciones_de(u)
                lista = descubrimientos.semana(_db, bibli, u["id"], limite=24)
                cumple = descubrimientos.cumpleanios(
                    _db, bibli, u["id"], u.get("creado"), limite=6
                )
                self._json(
                    {
                        "ok": True,
                        "canciones": lista,
                        "semana": descubrimientos._semana_iso()[0],
                        "cambia": descubrimientos.cuando_cambia(),
                        "cumpleanios": cumple,
                        "creado": (u.get("creado") or "")[:10],
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:120]})
            return

        if ruta == "/api/parecida":
            """Música parecida a la que suena, de verdad.

            MusicBrainz dice qué artistas se le parecen y SoundDS se queda
            SOLO con las canciones que están en la biblioteca de casa: nada de
            enlaces de fuera que suenen raro ni de canciones que no tenemos.
            Si no hay red (o MusicBrainz está apagado), se dice y se ofrece lo
            que sí se puede afirmar: más del mismo artista. Nunca se inventa
            una canción que no está."""
            q = parse_qs(urlparse(self.path).query)
            artista = (q.get("artista") or [""])[0].strip()
            if not artista:
                self._json({"ok": False, "error": "falta el artista"}, 400)
                return
            try:
                limite = int((q.get("limite") or ["30"])[0])
            except ValueError:
                limite = 30
            limite = max(5, min(limite, 60))
            # «salvo»: las que ya están en la cola, para no repetirlas.
            salvo = _ids_salto(q.get("salvo") or q.get("salto") or [""])

            parecidos = []
            externo = _mb_artista(artista)
            if externo and externo.get("mbid"):
                parecidos = _mb_similares(externo["mbid"], limite=20)
            claves = [_fuentes_norm(p["nombre"]) for p in parecidos]

            # Los artistas de casa que coinciden con alguno de esos.
            locales = []
            if claves:
                quiero = set(claves)
                for fila in _db(
                    "SELECT DISTINCT LOWER(TRIM(artista)) AS a "
                    "FROM canciones WHERE artista IS NOT NULL "
                    "AND TRIM(artista)<>''"
                ):
                    if _fuentes_norm(fila["a"]) in quiero:
                        locales.append(fila["a"])
            filas = []
            if locales:
                marcas = ",".join(["?"] * len(locales))
                filas = [
                    dict(f)
                    for f in _db(
                        "SELECT * FROM canciones WHERE LOWER(TRIM(artista)) "
                        "IN (%s)" % marcas,
                        tuple(locales),
                    )
                ]
            # Si se ha quedado corto (pocos parecidos en casa), se completa
            # con más del mismo artista, que siempre es música afín.
            if len(filas) < 5:
                mios = [
                    dict(f)
                    for f in _db(
                        "SELECT * FROM canciones WHERE LOWER(TRIM(artista))=?",
                        (_fuentes_norm(artista),),
                    )
                ]
                tengo = {str(f.get("id")) for f in filas}
                filas.extend(f for f in mios if str(f.get("id")) not in tengo)
            # Nada de lo que ya suena ni del propio artista si hay de sobra.
            if len(filas) > 5:
                propios = _fuentes_norm(artista)
                sin_mios = [
                    f for f in filas if _fuentes_norm(f.get("artista") or "") != propios
                ]
                if len(sin_mios) >= 5:
                    filas = sin_mios
            filas = [f for f in filas if str(f.get("id")) not in salvo][:limite]
            for f in filas:
                # La cola lleva el origen: así la radio infinita sabe que
                # puede seguir alargándola sola.
                f["origen"] = "parecida"
            # --- SI EN CASA HAY POCOS, SE BUSCA FUERA ---
            # MusicBrainz ya ha dicho qué artistas se le parecen. Hasta ahora
            # esos nombres solo servían para mirar en la biblioteca propia, y
            # con un artista poco habitual la cola se quedaba en 2 canciones
            # (Albert, 01/12/2026: «debería buscar fuera, como Descobrir»).
            # Ahora se buscan de verdad y se resuelven enteras, como Descobrir.
            if len(filas) < 5:
                from motor.descubrir import resolver_entera as _res_entera

                # Vía 1: los artistas que MusicBrainz dice que se le parecen.
                # Vía 2 (si MusicBrainz no tiene relaciones, que pasa mucho):
                # el top del día, que es música de verdad de fuera y siempre
                # responde. Se queda lo que no sea del propio artista.
                if not parecidos:
                    try:
                        chart = fuentes.top10(limite=40) or []
                    except Exception:
                        chart = []
                    parecidos = [
                        {"nombre": c.get("artista") or ""}
                        for c in chart
                        if (c.get("artista") or "").strip()
                    ]
                    # sin repetir, y sin el propio artista
                    vistos, nuevos = set(), []
                    propio = _fuentes_norm(artista)
                    for p in parecidos:
                        k = _fuentes_norm(p["nombre"])
                        if not k or k == propio or k in vistos:
                            continue
                        vistos.add(k)
                        nuevos.append(p)
                    parecidos = nuevos
                    top10 = True
                else:
                    top10 = False
                try:
                    ya = set()
                    for f in filas:
                        ya.add(
                            _fuentes_norm(
                                (f.get("artista") or "")
                                + "|"
                                + _fuentes_norm(f.get("titulo") or "")
                            )
                        )
                    for p in parecidos[:12]:
                        if len(filas) >= limite:
                            break
                        try:
                            sus = (
                                fuentes.buscar(
                                    p["nombre"], limite=6, incluir=("youtube", "deezer")
                                )
                                or []
                            )
                        except Exception:
                            sus = []
                        for c in sus:
                            if len(filas) >= limite:
                                break
                            k = _fuentes_norm(
                                (c.get("artista") or "")
                                + "|"
                                + _fuentes_norm(c.get("titulo") or "")
                            )
                            if k in ya:
                                continue
                            ya.add(k)
                            entera = _res_entera(c, fuentes)
                            if not entera:
                                continue  # no se inventa: 30 s no vale
                            entera = dict(entera)
                            entera["origen"] = "parecida"
                            entera["de_donde"] = p["nombre"]
                            filas.append(entera)
                except Exception:
                    pass  # si fuera falla, queda lo de casa
            self._json(
                {
                    "ok": True,
                    "artista": artista,
                    "canciones": filas,
                    "parecidos": [p["nombre"] for p in parecidos],
                    "en_casa": len(locales),
                    "origen": (
                        "deezer-fuera"
                        if (top10 and any(f.get("de_donde") for f in filas))
                        else (
                            "musicbrainz-fuera"
                            if any(f.get("de_donde") for f in filas)
                            else ("musicbrainz" if parecidos else "casa")
                        )
                    ),
                }
            )
            return

        def _deezer_album_de_cancion(artista, titulo):
            """El álbum de UNA canción según el catálogo de Deezer.

            Es el RESPALDO de MusicBrainz: si la base de datos libre falla, va
            lenta o no encuentra la canción, se pregunta aquí, que es catálogo
            comercial y tiene casi todo. Devuelve el álbum con sus pistas, o
            None. Nunca inventa uno que no es.

            Se busca por título y, si el artista guardado está mal —pasa mucho
            al importar—, se busca SOLO por título y se devuelve también el
            artista bueno (Albert, 04/12/2026: «debe buscar la info de
            internet»)."""
            import urllib.parse

            def _pistas_del_album(id_album):
                a = _json_fuera("https://api.deezer.com/album/%s" % id_album)
                if not isinstance(a, dict):
                    return []
                fuera = []
                for tr in (a.get("tracks") or {}).get("data") or []:
                    fuera.append(
                        {
                            "titulo": tr.get("title") or "",
                            "artista": ((tr.get("artist") or {}).get("name") or ""),
                            "duracion": float(tr.get("duration") or 0),
                        }
                    )
                return [p for p in fuera if p["titulo"]]

            def _buscar(q):
                d = _json_fuera(
                    "https://api.deezer.com/search?q="
                    + urllib.parse.quote(q)
                    + "&limit=15"
                )
                return (d or {}).get("data") or []

            def _valor(r):
                """Cuánto se parece este resultado a la canción que buscamos."""
                tt = r.get("title") or ""
                base = _parecido(titulo, tt)
                if " - " in titulo:  # «Ja t'ho diré-Si vens»
                    base = max(base, _parecido(titulo.split(" - ")[0], tt))
                art = (r.get("artist") or {}).get("name") or ""
                return min(base, max(_coincidencia_artista(artista, art), 0.35))

            # pasada 1: con artista y título
            for r in sorted(
                _buscar("%s %s" % (artista, titulo)), key=_valor, reverse=True
            ):
                if _valor(r) < 0.55:
                    break
                alb = r.get("album") or {}
                if not alb.get("id"):
                    continue
                pistas = _pistas_del_album(alb["id"])
                if not pistas:
                    continue
                return {
                    "titulo_album": alb.get("title") or "",
                    "artista": ((r.get("artist") or {}).get("name") or artista),
                    "artista_corregido": "",
                    "anio": (alb.get("release_date") or "")[:4],
                    "portada": alb.get("cover_big") or "",
                    "pistas": pistas[:30],
                }
            # pasada 2: solo por el título (el artista guardado está mal)
            for r in sorted(_buscar(titulo), key=_valor, reverse=True):
                if _parecido(titulo, r.get("title") or "") < 0.55:
                    break
                alb = r.get("album") or {}
                if not alb.get("id"):
                    continue
                pistas = _pistas_del_album(alb["id"])
                if not pistas:
                    continue
                artista_bueno = (r.get("artist") or {}).get("name") or ""
                return {
                    "titulo_album": alb.get("title") or "",
                    "artista": artista_bueno or artista,
                    "artista_corregido": (
                        artista_bueno
                        if artista_bueno and artista_bueno != artista
                        else ""
                    ),
                    "anio": (alb.get("release_date") or "")[:4],
                    "portada": alb.get("cover_big") or "",
                    "pistas": pistas[:30],
                }
            return None

        if ruta == "/api/album-de-cancion":
            """El álbum al que pertenece UNA canción, buscado FUERA.

            Es lo que faltaba para que «Veure àlbum» sirva de algo: de las 110
            canciones de Albert ninguna tenía álbum guardado, así que el botón
            siempre decía «no té àlbum». Aquí se le pregunta a MusicBrainz a
            qué álbum pertenece esa canción y se devuelven sus pistas, para
            que se puedan tocar y buscar en YouTube.

            Si no se encuentra con seguridad, se dice: nunca se inventa un
            álbum que no es.
            """
            q = parse_qs(urlparse(self.path).query)
            artista = (q.get("artista") or [""])[0].strip()
            titulo = (q.get("titulo") or [""])[0].strip()
            if not artista or not titulo:
                self._json({"ok": False, "error": "falta artista o título"}, 400)
                return
            # 1) la canción en MusicBrainz
            d = _mb_json(
                "recording/?query=%s&inc=artists&fmt=json&limit=5"
                % quote("recording:(%s) AND artist:(%s)" % (titulo, artista))
            )
            if not isinstance(d, dict):
                # MusicBrainz no ha podido (límite de ritmo, red…): antes se
                # decía «no encontrado» y la persona se quedaba sin saber. Se
                # pregunta a Deezer, que es catálogo comercial (Albert).
                deezer = _deezer_album_de_cancion(artista, titulo)
                if deezer:
                    self._json({"ok": True, "de": "deezer", **deezer})
                    return
                self._json({"ok": False, "error": "sin_datos"}, 404)
                return
            mejor, mejor_val = None, 0.0
            for rec in d.get("recordings", [])[:8]:
                t = rec.get("title") or ""
                # En esta consulta MusicBrainz NO suele traer
                # «artist-credit-phrase» (viene a None), así que se mira
                # también el crédito entero. Sin esto, toda canción se
                # descartaba y el álbum nunca salía.
                candidatos = []
                for ac in rec.get("artist-credit") or []:
                    n = ((ac.get("artist") or {}).get("name") or "").strip()
                    if n:
                        candidatos.append(n)
                frase = (rec.get("artist-credit-phrase") or "").strip()
                if frase:
                    candidatos.append(frase)
                if not candidatos:
                    continue
                parecida = max(_coincidencia_artista(artista, a) for a in candidatos)
                val = min(_parecido(titulo, t), parecida)
                if val > mejor_val:
                    mejor, mejor_val = rec, val
            if not mejor or mejor_val < 0.75:
                deezer = _deezer_album_de_cancion(artista, titulo)
                if deezer:
                    self._json({"ok": True, "de": "deezer", **deezer})
                    return
                self._json({"ok": False, "error": "no_encontrado"}, 404)
                return
            # 2) sus ediciones: de ahí sale el álbum
            ediciones = mejor.get("releases") or []
            if not ediciones:
                deezer = _deezer_album_de_cancion(artista, titulo)
                if deezer:
                    self._json({"ok": True, "de": "deezer", **deezer})
                    return
                self._json({"ok": False, "error": "sin_album"}, 404)
                return
            # Se prefiere el álbum de ESTUDIO de verdad, no el recopilatorio ni el
            # directo. Una canción muy conocida puede tener cincuenta ediciones
            # («Alphabessential» salía antes, un recopilatorio con 54 pistas, en
            # vez de «Abbey Road»). Se descartan recopilatorios, directos y
            # remezclas, y de lo que queda se coge el MÁS ANTIGUO.
            limpios = []
            for e in ediciones:
                rg = e.get("release-group") or {}
                sec = [s.lower() for s in (rg.get("secondary-types") or [])]
                if any(s in ("compilation", "live", "remix", "dj-mix") for s in sec):
                    continue
                if rg.get("primary-type") not in (None, "Album"):
                    continue
                limpios.append(e)
            if not limpios:
                limpios = [
                    e
                    for e in ediciones
                    if (e.get("release-group") or {}).get("primary-type")
                    in (None, "Album")
                ]
            if not limpios:
                limpios = ediciones

            # La más antigua conocida; si no hay fecha, la primera.
            def _anio(e):
                return (
                    (e.get("release-group") or {}).get("first-release-date")
                    or e.get("date")
                    or ""
                )

            limpios.sort(key=lambda e: _anio(e) or "9999")

            # De las candidatas, se mira cuál tiene pinta de ÁLBUM de verdad
            # (entre 8 y 22 pistas) y contiene la canción que buscamos. Es lo
            # que distingue «Abbey Road» de un recopilatorio de 54 pistas: sin
            # esto, The Beatles devolvía «Alphabessential», que es otra cosa.
            edicion = None
            for e in limpios[:7]:
                if not e.get("id"):
                    continue
                rel = _mb_json("release/%s?inc=recordings&fmt=json" % quote(e["id"]))
                if not isinstance(rel, dict):
                    continue
                pistas_rel = []
                artistas_rel = set()
                for m in rel.get("media") or []:
                    for tr in m.get("tracks") or []:
                        pistas_rel.append((tr.get("title") or "").strip())
                        for ac in tr.get("artist-credit") or []:
                            n = (
                                ((ac.get("artist") or {}).get("name") or "")
                                .strip()
                                .lower()
                            )
                            if n:
                                artistas_rel.add(n)
                if not (9 <= len(pistas_rel) <= 20):
                    continue
                # Un álbum de verdad es de uno (o dos) artistas. Si hay más,
                # es un recopilatorio disfrazado: los hay a decenas y no se
                # declaran como tales.
                if len(artistas_rel) > 2:
                    continue
                if max([_parecido(titulo, p) for p in pistas_rel] or [0]) < 0.6:
                    continue
                edicion = e
                break
            if edicion is None:
                # Ninguna cumple: la de menos pistas entre las miradas.
                mejor_n, edicion = 0, None
                for e in limpios[:7]:
                    if not e.get("id"):
                        continue
                    rel = _mb_json(
                        "release/%s?inc=recordings&fmt=json" % quote(e["id"])
                    )
                    if not isinstance(rel, dict):
                        continue
                    n = sum(len(x.get("tracks", [])) for x in (rel.get("media") or []))
                    if not edicion or (n and (not mejor_n or n < mejor_n)):
                        mejor_n, edicion = n, e
            if edicion is None:
                edicion = limpios[0]
            mb_album = edicion.get("id")
            tit_album = edicion.get("title") or ""
            anio = (_anio(edicion) or "")[:4]
            # 3) las pistas de ese álbum
            pistas = []
            rel = _mb_json("release/%s?inc=recordings&fmt=json" % quote(mb_album))
            if isinstance(rel, dict):
                for m in rel.get("media") or []:
                    for tr in m.get("tracks") or []:
                        pistas.append(
                            {
                                "titulo": (tr.get("title") or "").strip(),
                                "artista": artista,
                                "duracion": (tr.get("length") or 0) // 1000,
                                "pista": tr.get("position"),
                                "mbid": (tr.get("recording") or {}).get("id") or "",
                            }
                        )
                if not tit_album:
                    tit_album = rel.get("title") or tit_album
            if not pistas:
                self._json({"ok": False, "error": "sin_pistas"}, 404)
                return
            self._json(
                {
                    "ok": True,
                    "artista": artista,
                    "titulo_album": tit_album,
                    "anio": anio,
                    "portada": _mb_portada(mb_album) or "",
                    "pistas": pistas,
                    "confianza": round(mejor_val, 2),
                }
            )
            return

        if ruta == "/api/album":
            """Ficha de un álbum: sus canciones de verdad y, si hace falta la
            portada y la edición se reconoce con seguridad, una de fuera."""
            q = parse_qs(urlparse(self.path).query)
            artista = (q.get("artista") or [""])[0].strip()
            album = (q.get("album") or [""])[0].strip()
            if not artista or not album:
                self._json({"ok": False, "error": "falta artista o álbum"}, 400)
                return
            filas = _db(
                "SELECT * FROM canciones WHERE LOWER(TRIM(artista))=? "
                "AND LOWER(TRIM(album))=? ORDER BY titulo",
                (_fuentes_norm(artista), _fuentes_norm(album)),
            )
            if not filas:
                self._json(
                    {"ok": False, "error": "ese álbum no está en la biblioteca"}, 404
                )
                return
            portada = next((c["portada"] for c in filas if c.get("portada")), "")
            portada_fuera, edicion = "", None
            if not portada:
                edicion = _mb_release_de_album(artista, album)
                if edicion:
                    portada_fuera = _mb_portada(edicion["mbid"]) or ""
            self._json(
                {
                    "ok": True,
                    "album": {
                        "artista": artista,
                        "album": album,
                        "canciones": [dict(c) for c in filas],
                        "total": len(filas),
                        "portada": portada or portada_fuera,
                        "externo": edicion,
                    },
                }
            )
            return

        if ruta == "/api/experience/hitos":
            """Hitos musicales personales: lo que se puede AFIRMAR con los
            datos de esta cuenta. Sin datos suficientes, se devuelve vacío y
            se dice por qué; nunca se inventa un hito."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            q = parse_qs(urlparse(self.path).query)
            anio = (q.get("anio") or [""])[0].strip() or None
            try:
                from motor.hitos import hitos as _hitos

                res = _hitos(_db, u["id"], anio)
            except Exception as e:
                # Si el cálculo falla, se dice: no se rellena con humo.
                self._json({"ok": False, "error": str(e)[:200]}, 500)
                return
            self._json(
                {
                    "ok": True,
                    "hitos": res["hitos"],
                    "sin_datos": res["sin_datos"],
                    "eventos_mirados": res["eventos_mirados"],
                    "anio": anio,
                }
            )
            return

        if ruta == "/api/experience/calendario":
            """El calendario musical de esta cuenta: qué días escuchó cuánto.

            Solo con los eventos reales de la cuenta que pregunta: otro
            usuario no puede verlos ni pedirlos."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            q = parse_qs(urlparse(self.path).query)
            anio = (q.get("anio") or [""])[0].strip() or None
            try:
                from motor.hitos import calendario as _calendario

                res = _calendario(_db, u["id"], anio)
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]}, 500)
                return
            self._json({"ok": True, "calendario": res})
            return

        if ruta == "/api/admin/smtp":
            """Configuración del correo. El GET nunca devuelve la clave.

            Guardar con la clave vacía deja la que había: así se pueden
            cambiar el host o el remitente sin tener que volver a escribirla."""
            if self.command == "GET":
                if self._solo_admin(u, ruta):
                    return
                self._json({"ok": True, "smtp": smtp_publico()})
                return
            if self._solo_admin(u, ruta):
                return
            cambios = {}
            for k in ("host", "usuario", "from", "desde"):
                if k in cuerpo:
                    cambios[k] = str(cuerpo.get(k) or "")[:120]
            for k in ("puerto", "tls"):
                if k in cuerpo:
                    try:
                        cambios[k] = int(cuerpo.get(k) or 0)
                    except (TypeError, ValueError):
                        cambios[k] = 0
            # Las contraseñas de aplicación de Google se muestran con
            # espacios («abcd efgh ijkl mnop»). Pegadas tal cual, Gmail
            # responde «530 Authentication Required» y no hay manera de
            # adivinar por qué: se quitan los espacios al guardar, sirva
            # como se pegue (el mismo criterio que tenía el bloque antiguo).
            clave = str(cuerpo.get("clave") or "").replace(" ", "").strip()
            if clave:
                cambios["clave"] = clave[:200]
            if not cambios:
                self._json({"ok": False, "error": "nada que guardar"}, 400)
                return
            smtp_guardar(cambios)
            self._json({"ok": True, "smtp": smtp_publico()})
            return

        if ruta == "/api/admin/smtp-probar":
            """Comprueba la conexión SIN enviar ningún correo.

            Abre la sesión, hace EHLO, STARTTLS y LOGIN, y cierra. Si algo
            falla, dice el motivo para que el administrador sepa qué pasa sin
            tener que adivinarlo."""
            if self._solo_admin(u, ruta):
                return
            d = smtp_leer()
            if not (d.get("host") and d.get("usuario") and smtp_clave(d)):
                self._json(
                    {"ok": False, "error": "falta la configuración del correo"}, 400
                )
                return
            try:
                import smtplib

                puerto = int(d.get("puerto") or 587)
                cuenta = str(d.get("usuario"))
                if puerto == 465:
                    s = smtplib.SMTP_SSL(str(d.get("host")), puerto, timeout=20)
                else:
                    s = smtplib.SMTP(str(d.get("host")), puerto, timeout=20)
                # El orden es el que arregla el fallo: presentarse, negociar
                # TLS, volver a presentarse (el servidor cambia lo que ofrece
                # después de cifrar) y SOLO ENTONCES mirar si admite AUTH.
                s.ehlo()
                if puerto != 465 and smtp_tls(d):
                    if not s.has_extn("starttls"):
                        s.quit()
                        self._json(
                            {
                                "ok": False,
                                "error": "el servidor no ofrece STARTTLS: "
                                "revisa el puerto (587 para Gmail)",
                            },
                            400,
                        )
                        return
                    s.starttls()
                    s.ehlo()
                if not s.has_extn("auth"):
                    s.quit()
                    # Sin AUTH no se puede entrar: se dice claro en vez de
                    # dejar que smtplib suelte su mensaje en inglés.
                    self._json(
                        {
                            "ok": False,
                            "error": "el servidor no ha ofrecido "
                            "autenticación: ¿está STARTTLS activado?",
                        },
                        400,
                    )
                    return
                s.login(cuenta, str(smtp_clave(d)))
                s.quit()
            except Exception as e:
                self._json(
                    {"ok": False, "error": "no se pudo conectar: %s" % str(e)[:160]},
                    400,
                )
                return
            self._json(
                {"ok": True, "mensaje": "conexión correcta, no se ha enviado nada"}
            )
            return

        if ruta == "/api/admin/metadatos-lote":
            """Rellenar metadatos EN SEGUNDO PLANO: empezar, mirar o parar.

            El trabajo lo hace el servidor con su propia conexión a la base,
            así que se puede cerrar el navegador (Albert, 07/12/2026)."""
            if self._solo_admin(u, ruta):
                return
            if self.command == "GET":
                with _TRABAJO_CANDADO:
                    info = dict(_TRABAJO_METADATOS)
                self._json({"ok": True, **info})
                return
            accion = cuerpo.get("accion") or "empezar"
            if accion == "parar":
                with _TRABAJO_CANDADO:
                    _TRABAJO_METADATOS["parar"] = True
                self._json({"ok": True})
                return
            with _TRABAJO_CANDADO:
                if _TRABAJO_METADATOS["estado"] == "trabajando":
                    self._json(
                        {"ok": True, "yaEstaba": True, **dict(_TRABAJO_METADATOS)}
                    )
                    return
                _TRABAJO_METADATOS["parar"] = False
            threading.Thread(target=_metadatos_en_segundo_plano, daemon=True).start()
            with _TRABAJO_CANDADO:
                self._json({"ok": True, **dict(_TRABAJO_METADATOS)})
            return

        if ruta == "/api/admin/biblioteca-enriquecer":
            """Completar los metadatos que faltan en la biblioteca (solo
            administración). Sin «seco», escribe; con «seco», solo dice qué
            haría, para poder revisarlo antes."""
            if self._solo_admin(u, ruta):
                return
            seco = bool(cuerpo.get("seco", True))
            limite = cuerpo.get("limite") or 25
            res = _enriquecer_biblioteca(limite=limite, seco=seco)
            self._json(res)
            return

        if ruta == "/api/biblioteca-ficha":
            # La biblioteca de cada uno: SU música y la de la casa. Los datos
            # personales (favoritos, historial, listas) NO viajan aquí, y lo
            # que otro usuario ha guardado tampoco: cada uno ve lo suyo.
            if u:
                filas = _db(
                    "SELECT * FROM canciones WHERE usuario_id=? OR "
                    "usuario_id IS NULL ORDER BY anadido DESC",
                    (u["id"],),
                )
            else:
                filas = _db(
                    "SELECT * FROM canciones WHERE usuario_id IS NULL "
                    "ORDER BY anadido DESC"
                )
            self._json({"canciones": filas})
            return

        if ruta == "/api/favoritos":
            self._json(
                {
                    "ids": [
                        r["cancion_id"]
                        for r in _db(
                            "SELECT cancion_id FROM favoritos WHERE usuario_id=?",
                            (u["id"],),
                        )
                    ]
                }
            )
            return

        if ruta.startswith("/api/radios/sorpresa"):
            """Una emisora que NO has escuchado todavía.

            Se pide entre las que el directorio tiene y se descartan las que
            esta persona ya ha oído. Si se las ha oído todas (con mil
            emisoras, poco probable), se devuelve una cualquiera y se dice.
            No se inventa ninguna emisora: todas salen del directorio."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            import random as _azar

            try:
                from motor.radio_browser import emisoras_espanolas

                grupos = emisoras_espanolas()
                todas = []
                for g in grupos:
                    for e in g["emisoras"]:
                        todas.append(e)
                if not todas:
                    self._json({"ok": False, "error": "sin emisoras"})
                    return
                oidas = {
                    r["uuid"]
                    for r in _db(
                        "SELECT uuid FROM radio_escuchadas WHERE usuario_id=?",
                        (u["id"],),
                    )
                }
                nuevas = [e for e in todas if e["uuid"] not in oidas]
                elegida = _azar.choice(nuevas if nuevas else todas)
                self._json(
                    {
                        "ok": True,
                        "emisora": elegida,
                        "nueva": bool(nuevas),
                        "total": len(todas),
                        "oidas": len(oidas),
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        if ruta.startswith("/api/radios/oida"):
            """Apunta que esta persona ha escuchado esta emisora."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            uuid = str(cuerpo.get("uuid") or "").strip()
            if not uuid or len(uuid) > 64:
                self._json({"ok": True})
                return
            _db(
                "INSERT OR REPLACE INTO radio_escuchadas VALUES (?,?,?)",
                (u["id"], uuid, time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            self._json({"ok": True})
            return

        if ruta.startswith("/api/radio/ahora"):
            """QUÉ suena ahora en una emisora, con su portada si se conoce.

            El navegador no puede leer los metadatos que viajan dentro del
            audio de una emisora entre dominios, así que se leen aquí y se
            devuelven ya limpios. No se guarda nada y apenas se consume: se
            leen unos pocos miles de bytes y se cierra.
            Si la emisora no da metadatos, se dice: no se inventa."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            q = parse_qs(urlparse(self.path).query)
            uuid = (q.get("u") or [""])[0].strip()
            try:
                from motor.radio_browser import ahora

                datos = ahora(uuid)
                if not datos:
                    self._json({"ok": True, "hay": False})
                    return
                self._json(
                    {
                        "ok": True,
                        "hay": True,
                        "texto": datos.get("texto") or "",
                        "artista": datos.get("artista") or "",
                        "titulo": datos.get("titulo") or "",
                        "portada": datos.get("portada") or "",
                        "portada_titulo": datos.get("titulo") or "",
                        "portada_artista": datos.get("artista") or "",
                    }
                )
            except Exception as e:
                self._json({"ok": True, "hay": False})
            return

        # ---- EL MURO DE LA CASA: lo que se ha descubierto esta semana ----
        if ruta.startswith("/api/casa-muro"):
            """Lo que la casa ha descubierto esta semana, SIN decir de quién.

            No es un «me gusta» público: son hechos con datos reales de
            escucha —artistas que se han oído por primera vez, canciones que
            más han sonado, géneros nuevos—. Cada uno con un botón «quiero oír
            eso» que lo echa a la radio de la casa."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            semana = "datetime('now', '-7 days')"
            artistas = []
            try:
                for f in _db(
                    "SELECT c.artista AS artista, MIN(e.cuando) AS primera,"
                    " COUNT(*) AS veces FROM escucha_eventos e "
                    "JOIN canciones c ON e.cancion_id = c.id "
                    "WHERE c.artista IS NOT NULL AND c.artista<>'' "
                    "GROUP BY c.artista HAVING primera >= "
                    + semana
                    + " ORDER BY veces DESC LIMIT 10",
                    (),
                ):
                    artistas.append({"artista": f["artista"], "veces": f["veces"]})
            except Exception:
                artistas = []

            canciones = []
            try:
                for f in _db(
                    "SELECT c.*, COUNT(*) AS veces, MAX(e.cuando) AS ult "
                    "FROM escucha_eventos e JOIN canciones c "
                    "ON e.cancion_id = c.id WHERE e.cuando >= "
                    + semana
                    + " GROUP BY c.id ORDER BY veces DESC LIMIT 10",
                    (),
                ):
                    canciones.append(dict(f))
            except Exception:
                canciones = []

            generos = []
            try:
                for f in _db(
                    "SELECT c.genero AS genero, MIN(e.cuando) AS primera,"
                    " COUNT(*) AS veces FROM escucha_eventos e "
                    "JOIN canciones c ON e.cancion_id = c.id "
                    "WHERE c.genero IS NOT NULL AND c.genero<>'' "
                    "GROUP BY c.genero HAVING primera >= "
                    + semana
                    + " ORDER BY veces DESC LIMIT 8",
                    (),
                ):
                    generos.append({"genero": f["genero"], "veces": f["veces"]})
            except Exception:
                generos = []

            self._json(
                {
                    "ok": True,
                    "artistas": artistas,
                    "canciones": canciones,
                    "generos": generos,
                }
            )
            return

        # ---- LA RADIO DE LA CASA: una cola compartida por toda la familia --
        if ruta.startswith("/api/casa-radio"):
            """La emisora de la casa: la cola que compartís, quién la ha
            echado y quién está escuchando ahora.

            No es un stream de audio: es una cola COMPARTIDA con un «suena
            ahora». Cada persona lo oye en su móvil siguiendo la misma cola;
            así funciona en el coche, en el salón y en el móvil del abuelo sin
            gastar nada del servidor (08/12/2026: «una emisora con MI música,
            no con la de un algoritmo»)."""
            if ruta == "/api/casa-radio/equipo-audio":
                q = parse_qs(urlparse(self.path).query)
                token = (q.get("k") or [""])[0]
                cid = (q.get("id") or [""])[0]
                if not token or token != _casa_secreto():
                    self._json({"ok": False, "clave": "casa.enlaceInvalido", "error": "enlace no válido"}, 403)
                    return
                filas = _db("SELECT archivo FROM canciones WHERE id=?", (cid,))
                archivo = filas[0].get("archivo") if filas else ""
                if not archivo:
                    self._json({"ok": False, "clave": "casa.sinAudioLocal", "error": "sin audio local"}, 404)
                    return
                rel = _nombre_seguro(str(archivo).replace("musica/", "", 1))
                ruta_archivo = os.path.join(RUTA_MUSICA, rel)
                if not os.path.isfile(ruta_archivo):
                    self._json({"ok": False, "clave": "casa.noEncontrado", "error": "no encontrado"}, 404)
                    return
                ext = os.path.splitext(ruta_archivo)[1].lower()
                datos = open(ruta_archivo, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", TIPOS_AUDIO.get(ext, "application/octet-stream"))
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)
                return
            if ruta == "/api/casa-radio/equipo":
                q = parse_qs(urlparse(self.path).query)
                token = (q.get("k") or [""])[0]
                if not token or token != _casa_secreto():
                    self._json({"ok": False, "clave": "casa.enlaceInvalido", "error": "enlace no válido"}, 403)
                    return
                filas = _db("SELECT * FROM casa_radio WHERE id=1", ())
                cola, indice = [], 0
                if filas:
                    try:
                        cola = json.loads(filas[0].get("cola") or "[]")
                    except Exception:
                        cola = []
                    indice = filas[0].get("indice") or 0
                cola = _casa_radio_rellenar(cola)
                cola, cambio = _casa_ordenar_siguiente(cola, indice)
                if cambio:
                    _db("INSERT OR REPLACE INTO casa_radio (id, cola, indice, "
                        "puesta_por, desde) VALUES (1,?,?,?,?)",
                        (json.dumps(cola), indice,
                         filas[0].get("puesta_por") if filas else None,
                         filas[0].get("desde") if filas else ahora))
                canciones = []
                if cola:
                    filas_c = _db("SELECT id,titulo,artista,album,genero,anio,archivo,referencia,fuente,duracion,portada FROM canciones WHERE id IN (%s)" % ",".join("?" * len(cola)), tuple(cola))
                    por_id = {str(f["id"]): dict(f) for f in filas_c}
                    canciones = [por_id.get(str(c)) for c in cola]
                    canciones = [c for c in canciones if c]
                etapa, etapa_sig = _casa_etapa_actual()
                self._json({"ok": True, "cola": canciones, "indice": indice,
                            "etapa": etapa, "etapa_siguiente": etapa_sig,
                            "etapas": _casa_etapas()})
                return
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")

            def _estado_casa():
                filas = _db("SELECT * FROM casa_radio WHERE id=1", ())
                if not filas:
                    return {"cola": [], "indice": 0, "puesta_por": None, "desde": None}
                f = filas[0]
                try:
                    cola = json.loads(f.get("cola") or "[]")
                except Exception:
                    cola = []
                if not isinstance(cola, list):
                    cola = []
                # si la cola se ha quedado corta, se rellena con lo que más
                # se escucha en casa: la radio NUNCA se queda sin música
                cola = _casa_radio_rellenar(cola)
                cola, _cambio = _casa_ordenar_siguiente(
                    cola, f.get("indice") or 0)
                return {
                    "cola": cola,
                    "indice": f.get("indice") or 0,
                    "puesta_por": f.get("puesta_por"),
                    "desde": f.get("desde"),
                }

            def _oyentes():
                filas = _db(
                    "SELECT COUNT(*) AS n FROM casa_radio_oyentes "
                    "WHERE ultimo > datetime('now', '-5 minutes')",
                    (),
                )
                return filas[0]["n"] if filas else 0

            def _votos(cid):
                """Cuántos han votado saltar ESTA canción y cuántos hacen
                falta: la mitad de los oyentes (redondeando arriba), con uno
                como mínimo para que alguien que está solo también pueda."""
                if not cid:
                    return 0, 1
                filas = _db(
                    "SELECT COUNT(*) AS n FROM casa_radio_votos WHERE cancion = ?",
                    (str(cid),),
                )
                votos = filas[0]["n"] if filas else 0
                # MAYORÍA estricta: con 2 oyentes hacen falta 2 votos, con 3
                # bastan 2. Así nadie es saltado por una minoría.
                umbral = max(1, max(1, _oyentes()) // 2 + 1)
                return votos, umbral

            if not cuerpo:
                est = _estado_casa()
                indice = est["indice"]
                cola = est["cola"]
                actual = cola[indice] if 0 <= indice < len(cola) else None
                # quién puso la que suena. Las cuentas viven en un JSON, no
                # en la BD (no hay tabla «usuarios»: eso daba un 502).
                puesta = None
                if est.get("puesta_por"):
                    for cuen in usuarios().get("usuarios", []):
                        if cuen.get("id") == est["puesta_por"]:
                            puesta = cuen.get("usuario")
                            break
                # la ficha completa de cada canción de la cola
                canciones = []
                if cola:
                    marcas = ",".join("?" * len(cola))
                    filas = _db(
                        "SELECT * FROM canciones WHERE id IN (%s)" % marcas, tuple(cola)
                    )
                    por_id = {str(f["id"]): dict(f) for f in filas}
                    canciones = [por_id.get(str(c)) for c in cola]
                    canciones = [c for c in canciones if c]
                # `cola` guarda IDs (cadenas), no fichas: el voto se apunta
                # al id de la canción que suena.
                votos, umbral = _votos(actual)
                etapa, etapa_sig = _casa_etapa_actual()
                self._json(
                    {
                        "ok": True,
                        "cola": canciones,
                        "indice": indice,
                        "oyentes": _oyentes(),
                        "votos": votos,
                        "umbral": umbral,
                        "puesta_por": puesta,
                        "desde": est.get("desde"),
                        "etapas": _casa_etapas(),
                        "etapa": etapa,
                        "etapa_siguiente": etapa_sig,
                        "enlace_equipo": "/radio-equipo.html?k=" + _casa_secreto(True),
                    }
                )
                return

            accion = (cuerpo.get("accion") or "").strip()
            est = _estado_casa()
            cola = list(est["cola"])
            indice = est["indice"]

            if accion == "etapa-anadir":
                hora = str(cuerpo.get("hora") or "").strip()
                nombre = str(cuerpo.get("nombre") or "").strip()[:60]
                filtro = str(cuerpo.get("filtro") or "").strip()[:80]
                if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", hora) or not nombre:
                    self._json({"ok": False, "clave": "casa.etapaInvalida", "error": "hora o nombre no válido"}, 400)
                    return
                _db("INSERT INTO casa_radio_etapas (hora,nombre,filtro,creada_por,cuando) VALUES (?,?,?,?,?)",
                    (hora, nombre, filtro, u["id"], ahora))
                self._json({"ok": True, "etapas": _casa_etapas()})
                return
            if accion == "etapa-quitar":
                try:
                    eid = int(cuerpo.get("id"))
                except Exception:
                    eid = -1
                _db("DELETE FROM casa_radio_etapas WHERE id=?", (eid,))
                self._json({"ok": True, "etapas": _casa_etapas()})
                return
            if accion == "secreto-rotar":
                token = secrets.token_urlsafe(24)
                _db("INSERT OR REPLACE INTO casa_radio_secreto (id,token,cuando) VALUES (1,?,?)",
                    (token, ahora))
                self._json({"ok": True, "enlace_equipo": "/radio-equipo.html?k=" + token})
                return
            if accion == "anadir":
                cid = str(cuerpo.get("cancion") or "").strip()
                if not cid:
                    self._json({"ok": False, "error": "falta la canción"}, 400)
                    return
                if cid not in cola:
                    cola.append(cid)
                _db(
                    "INSERT OR REPLACE INTO casa_radio (id, cola, indice, "
                    "puesta_por, desde) VALUES (1,?,?,?,?)",
                    (json.dumps(cola), indice, u["id"], est.get("desde") or ahora),
                )
                self._json({"ok": True, "total": len(cola)})
                return

            if accion == "quitar":
                pos = cuerpo.get("pos")
                try:
                    pos = int(pos)
                except (TypeError, ValueError):
                    pos = -1
                if 0 <= pos < len(cola):
                    cola.pop(pos)
                    if indice >= len(cola):
                        indice = 0
                _db(
                    "INSERT OR REPLACE INTO casa_radio (id, cola, indice, "
                    "puesta_por, desde) VALUES (1,?,?,?,?)",
                    (json.dumps(cola), indice, u["id"], est.get("desde")),
                )
                self._json({"ok": True, "total": len(cola)})
                return

            if accion == "votar-saltar":
                """Quien está en la radio vota por saltar la que suena.
                Cada persona cuenta una vez por canción. Cuando llegan los
                votos de la mitad de los oyentes, la canción salta para todos
                (así ninguna persona puede mandar sola sobre la de todos)."""
                actual = cola[indice] if 0 <= indice < len(cola) else None
                if not actual:
                    self._json({"ok": False, "error": "no hay nada sonando"}, 400)
                    return
                _db(
                    "INSERT OR REPLACE INTO casa_radio_votos "
                    "(usuario_id, cancion, momento) VALUES (?,?,?)",
                    (u["id"], str(actual), ahora),
                )
                # quien vota está en la radio: su latido también cuenta, para
                # que el umbral no se ponga por encima de quien hay ahora.
                _db(
                    "INSERT OR REPLACE INTO casa_radio_oyentes "
                    "(usuario_id, ultimo) VALUES (?,?)",
                    (u["id"], ahora),
                )
                # los votos de canciones anteriores ya no sirven para nada
                _db("DELETE FROM casa_radio_votos WHERE cancion != ?", (str(actual),))
                votos, umbral = _votos(actual)
                if votos >= umbral:
                    if cola:
                        indice = (indice + 1) % len(cola)
                    _db(
                        "INSERT OR REPLACE INTO casa_radio (id, cola, indice, "
                        "puesta_por, desde) VALUES (1,?,?,?,?)",
                        (json.dumps(cola), indice, u["id"], ahora),
                    )
                    _db("DELETE FROM casa_radio_votos", ())
                    self._json(
                        {
                            "ok": True,
                            "votos": votos,
                            "umbral": umbral,
                            "saltar": True,
                            "indice": indice,
                        }
                    )
                    return
                self._json(
                    {"ok": True, "votos": votos, "umbral": umbral, "saltar": False}
                )
                return

            if accion == "siguiente":
                if cola:
                    indice = (indice + 1) % len(cola)
                _db(
                    "INSERT OR REPLACE INTO casa_radio (id, cola, indice, "
                    "puesta_por, desde) VALUES (1,?,?,?,?)",
                    (json.dumps(cola), indice, u["id"], ahora),
                )
                self._json({"ok": True, "indice": indice})
                return

            if accion == "oyente":
                _db(
                    "INSERT OR REPLACE INTO casa_radio_oyentes "
                    "(usuario_id, ultimo) VALUES (?,?)",
                    (u["id"], ahora),
                )
                self._json({"ok": True, "oyentes": _oyentes()})
                return

            self._json({"ok": False, "error": "qué quieres hacer"}, 400)
            return

        # ---- RADIOS: favoritas de cada persona ----
        if ruta == "/api/radios/favoritas":
            """Las emisoras guardadas. Se devuelve la ficha completa, no solo
            el uuid, para poder enseñarlas aunque el directorio esté caído."""
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            # «cuerpo» es el JSON ya leído por el repartidor de rutas: en un
            # GET viene vacío, y entonces se lista.
            accion = (cuerpo.get("accion") or "").strip()
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")

            if accion in ("anadir", "quitar"):
                uuid = str(cuerpo.get("uuid") or "").strip()
                if not uuid or len(uuid) > 64:
                    self._json({"ok": False, "error": "emisora no válida"}, 400)
                    return
                if accion == "anadir":
                    e = cuerpo.get("emisora") or {}
                    _db(
                        "INSERT OR REPLACE INTO radio_favoritas "
                        "(usuario_id, uuid, nombre, logo, etiquetas, codec, "
                        "por_servidor, cuando) VALUES (?,?,?,?,?,?,?,?)",
                        (
                            u["id"],
                            uuid,
                            str(e.get("nombre") or "")[:200],
                            str(e.get("logo") or "")[:300],
                            str(e.get("etiquetas") or "")[:200],
                            str(e.get("codec") or "")[:20],
                            1 if e.get("por_servidor") else 0,
                            ahora,
                        ),
                    )
                else:
                    _db(
                        "DELETE FROM radio_favoritas WHERE usuario_id=? AND uuid=?",
                        (u["id"], uuid),
                    )
                self._json({"ok": True})
                return

            filas = _db(
                "SELECT * FROM radio_favoritas WHERE usuario_id=? "
                "ORDER BY nombre COLLATE NOCASE",
                (u["id"],),
            )
            self._json(
                {
                    "ok": True,
                    "favoritas": [
                        {
                            "uuid": f["uuid"],
                            "nombre": f["nombre"],
                            "logo": f["logo"],
                            "etiquetas": f["etiquetas"],
                            "codec": f["codec"],
                            "por_servidor": bool(f["por_servidor"]),
                        }
                        for f in filas
                    ],
                }
            )
            return

        # -------- letra (para el karaoke) --------
        if ruta == "/api/letra":
            cid = (parse_qs(urlparse(self.path).query).get("cancion") or [""])[0]
            # La letra de una canción privada de otro usuario no se sirve.
            if not _cancion_visible(u, cid):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            c = filas[0]
            texto = letra_local(cid)
            origen = "local" if texto else None
            # Si no está en el equipo y el administrador lo permite, se busca
            # una vez por internet y se guarda: la siguiente vez ya es local.
            if not texto and config_leer().get("letras_internet"):
                texto = letra_internet(
                    c.get("titulo"), c.get("artista"), c.get("duracion")
                )
                if texto:
                    letra_guardar(cid, texto)
                    origen = "internet"
            if not texto:
                self._json({"ok": True, "letra": None, "origen": None})
                return
            sincronizada = bool(re.search(r"\[\d{1,2}:\d{2}", texto))
            self._json(
                {
                    "ok": True,
                    "letra": texto,
                    "origen": origen,
                    "sincronizada": sincronizada,
                    # Los tres temas de prueba son melodías generadas: no
                    # tienen letra real, así que se avisa en la interfaz.
                    "ejemplo": cid in ("t1", "t2", "t3"),
                }
            )
            return

        # -------- letra del karaoke de la tele (canción de nadie) --------
        # La tele deja elegir entre éxitos conocidos, que no están en la
        # biblioteca de nadie. Su letra se busca en lrclib y NUNCA se
        # guarda en la base: solo en memoria unas horas.
        if ruta == "/api/letra-karaoke":
            ps = parse_qs(urlparse(self.path).query)
            titulo = (ps.get("titulo") or [""])[0].strip()
            artista = (ps.get("artista") or [""])[0].strip()
            if not titulo:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            try:
                texto, sincronizada = letra_karaoke(titulo, artista)
            except Exception as e:
                self._json(
                    {
                        "ok": True,
                        "letra": None,
                        "sincronizada": False,
                        "error": str(e)[:120],
                    }
                )
                return
            self._json(
                {
                    "ok": True,
                    "letra": texto,
                    "sincronizada": sincronizada,
                }
            )
            return

        if ruta == "/api/favorito":
            cid = cuerpo.get("cancion")
            if not cid:
                self._json({"ok": False, "error": "falta la canción"}, 400)
                return
            if _db(
                "SELECT 1 FROM favoritos WHERE usuario_id=? AND cancion_id=?",
                (u["id"], cid),
            ):
                _db(
                    "DELETE FROM favoritos WHERE usuario_id=? AND cancion_id=?",
                    (u["id"], cid),
                )
                self._json({"ok": True, "favorito": False})
            else:
                _db(
                    "INSERT OR REPLACE INTO favoritos VALUES (?,?,?)",
                    (u["id"], cid, time.strftime("%Y-%m-%d %H:%M:%S")),
                )
                self._json({"ok": True, "favorito": True})
            return

        if ruta == "/api/historial":
            if self.command == "GET":
                # "Seguid escuchando": la última vez que se tocó cada canción
                # y por dónde iba. La fila más reciente de cada canción es la
                # que guarda la posición buena.
                ultimas = _db(
                    "SELECT cancion_id AS cid, segundos AS seg, cuando "
                    "FROM historial WHERE usuario_id=? AND rowid IN "
                    "(SELECT MAX(rowid) FROM historial WHERE usuario_id=? "
                    " GROUP BY cancion_id) "
                    "ORDER BY rowid DESC LIMIT 24",
                    (u["id"], u["id"]),
                )
                canciones = []
                for fila in ultimas:
                    filas = _db("SELECT * FROM canciones WHERE id=?", (fila["cid"],))
                    if filas:
                        c = filas[0]
                        c["seguir"] = fila["seg"] or 0
                        c["cuando"] = fila["cuando"]
                        canciones.append(c)
                self._json({"canciones": canciones})
                return
            _db(
                "INSERT INTO historial VALUES (?,?,?,?)",
                (
                    u["id"],
                    cuerpo.get("cancion"),
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    cuerpo.get("segundos") or 0,
                ),
            )
            self._json({"ok": True})
            return

        if ruta == "/api/memoria":
            # MEMORIA MUSICAL VIVA: lo que esta persona ha escuchado, ahora
            # mismo. No es el resumen anual de diciembre: se recalcula cada
            # vez que se abre, con el historial de verdad. Nada de esto lo
            # hacen Spotify ni Apple Music: ellos mandan un wrapped una vez
            # al año; esto se consulta cuando quieres.
            hoy = time.strftime("%Y-%m-%d")
            hace7 = time.strftime("%Y-%m-%d", time.localtime(time.time() - 7 * 86400))
            hace30 = time.strftime("%Y-%m-%d", time.localtime(time.time() - 30 * 86400))
            hace365 = time.strftime(
                "%Y-%m-%d", time.localtime(time.time() - 365 * 86400)
            )
            filas = _db(
                "SELECT cancion_id AS cid, segundos AS seg, cuando "
                "FROM historial WHERE usuario_id=? "
                "ORDER BY rowid DESC LIMIT 3000",
                (u["id"],),
            )
            canciones = {c["id"]: c for c in _db("SELECT * FROM canciones")}

            def suma(desde):
                seg, canciones_vistas = 0.0, set()
                for f in filas:
                    if (f["cuando"] or "")[:10] >= desde:
                        seg += f["seg"] or 0
                        canciones_vistas.add(f["cid"])
                return seg, canciones_vistas

            seg_hoy, _ = suma(hoy)
            seg_sem, set_sem = suma(hace7)
            seg_mes, set_mes = suma(hace30)
            seg_anio, set_anio = suma(hace365)

            # días distintos con música (la racha se calcula hacia atrás)
            dias = sorted({(f["cuando"] or "")[:10] for f in filas})
            racha = 0
            if dias:
                dia = time.localtime()
                for _ in range(400):
                    clave = time.strftime("%Y-%m-%d", dia)
                    if clave in dias:
                        racha += 1
                        dia = time.localtime(time.mktime(dia) - 86400)
                    elif clave == hoy and racha == 0:
                        # hoy aún no ha escuchado: la racha empieza ayer
                        dia = time.localtime(time.mktime(dia) - 86400)
                    else:
                        break

            # artistas descubiertos: los que ha escuchado estas 4 semanas y
            # nunca antes (es la medida honesta de «he encontrado música nueva»)
            antes, ahora = set(), set()
            for f in filas:
                c = canciones.get(f["cid"])
                if not c:
                    continue
                artista = (c["artista"] or "").strip()
                if (f["cuando"] or "")[:10] >= hace30:
                    ahora.add(artista)
                else:
                    antes.add(artista)
            descubiertos = sorted(a for a in ahora - antes if a)

            # top de lo que más ha sonado este mes
            tops = {}
            for f in filas:
                if (f["cuando"] or "")[:10] >= hace30:
                    d = tops.setdefault(f["cid"], 0.0)
                    tops[f["cid"]] = d + (f["seg"] or 0)
            mas = []
            for cid, seg in sorted(tops.items(), key=lambda x: -x[1])[:6]:
                c = canciones.get(cid)
                if c:
                    mas.append(
                        {
                            "titulo": c["titulo"],
                            "artista": c["artista"],
                            "segundos": int(seg),
                            "id": c["id"],
                        }
                    )

            # la hora a la que más escucha: para decirle «tu hora» sin que
            # nadie se lo tenga que contar
            horas = {}
            for f in filas:
                hh = (f["cuando"] or "")[11:13]
                if hh:
                    horas[hh] = horas.get(hh, 0) + (f["seg"] or 0)
            tu_hora = ""
            if horas:
                mejor = max(horas.items(), key=lambda x: x[1])[0]
                try:
                    tu_hora = "%02d:00" % int(mejor)
                except ValueError:
                    tu_hora = ""

            # hace justo un año: ¿qué escuchaba? (la máquina del tiempo)
            mismo_dia = {}
            for f in filas:
                clave = (f["cuando"] or "")[:10]
                if hace365 <= clave:
                    mismo_dia[f["cid"]] = f["seg"]
            un_anyo = []
            for cid in list(mismo_dia.keys())[:6]:
                c = canciones.get(cid)
                if c:
                    un_anyo.append(
                        {
                            "id": c["id"],
                            "titulo": c["titulo"],
                            "artista": c["artista"],
                            "segundos": int(mismo_dia[cid]),
                        }
                    )

            self._json(
                {
                    "ok": True,
                    "minutos_hoy": int(seg_hoy / 60),
                    "minutos_semana": int(seg_sem / 60),
                    "minutos_mes": int(seg_mes / 60),
                    "minutos_anio": int(seg_anio / 60),
                    "canciones_semana": len(set_sem),
                    "canciones_mes": len(set_mes),
                    "canciones_anio": len(set_anio),
                    "racha_dias": racha,
                    "descubiertos": descubiertos[:8],
                    "mas_escuchado": mas,
                    "tu_hora": tu_hora,
                    "hace_un_anyo": un_anyo,
                }
            )
            return

        if ruta == "/api/letra-sincronizada":
            # Guarda la letra que el navegador ha SINCRONIZADO con el sonido.
            # Lo puede hacer cualquier cuenta (no es contenido suyo: son los
            # tiempos de la canción, calculados aquí), y solo se acepta si la
            # canción está visible para esa persona. Si la letra de casa ya
            # traía tiempos (la escribió alguien a mano), NO se pisa: un dato
            # medido a mano siempre manda sobre una alineación automática.
            cid = cuerpo.get("cancion")
            if not _cancion_visible(u, cid):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            texto = cuerpo.get("letra") or ""
            if not re.search(r"\[\d{1,2}:\d{2}", texto):
                self._json({"ok": False, "error": "no está sincronizada"}, 400)
                return
            if len(texto) > 100000:
                self._json({"ok": False, "error": "la letra es demasiado larga"}, 400)
                return
            actual = letra_local(cid) or ""
            if re.search(r"\[\d{1,2}:\d{2}", actual):
                self._json({"ok": True, "ya_estaba": True})
                return
            if not letra_guardar(cid, texto):
                self._json({"ok": False, "error": "no se pudo guardar"}, 500)
                return
            self._json({"ok": True, "letra": letra_local(cid)})
            return

        if ruta == "/api/eq":
            # Ecualizador por canción: leer el de una canción o guardarlo.
            cid = (parse_qs(urlparse(self.path).query).get("cancion") or [""])[0]
            if self.command == "GET":
                filas = _db(
                    "SELECT bandas FROM eq_cancion WHERE usuario_id=? AND cancion_id=?",
                    (u["id"], cid),
                )
                bandas = []
                if filas and filas[0].get("bandas"):
                    try:
                        bandas = json.loads(filas[0]["bandas"])
                    except Exception:
                        bandas = []
                self._json({"ok": True, "bandas": bandas})
                return
            bandas = cuerpo.get("bandas") or []
            cid = cuerpo.get("cancion") or ""
            if not cid or not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción desconocida"}, 404)
                return
            if not isinstance(bandas, list) or len(bandas) != 10:
                self._json({"ok": False, "error": "faltan bandas"}, 400)
                return
            try:
                limpio = [max(-12, min(12, float(x))) for x in bandas]
            except (TypeError, ValueError):
                self._json({"ok": False, "error": "valores no válidos"}, 400)
                return
            _db(
                "INSERT OR REPLACE INTO eq_cancion (usuario_id, cancion_id, "
                "bandas, cuando) VALUES (?,?,?,?)",
                (u["id"], cid, json.dumps(limpio), time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            self._json({"ok": True, "bandas": limpio})
            return

        if ruta == "/api/gustos":
            # QUÉ LE GUSTA A ESTA PERSONA, calculado con su historial de verdad.
            # No es una lista de éxitos: es un modelo que pesa cuatro cosas y
            # de él salen las recomendaciones del inicio:
            #
            #   · REPETICIÓN: cada vez que se escucha una canción, suma.
            #   · MINUTOS: escuchar entera pesa más que empezar y quitarla.
            #   · RECENCIA: lo de esta semana pesa el doble que lo de hace meses
            #     (los gustos cambian; una escucha de enero no manda igual).
            #   · FAVORITOS: el corazón es una señal explícita: pesa mucho.
            #
            # De ahí sale, para cada canción de la biblioteca, una puntuación.
            # Lo que ya conoces de sobra puntúa menos que lo que encaja contigo
            # y todavía no has escuchado: así «Hecho para ti» descubre sin
            # convertirse en un bucle de siempre las mismas.
            hoy = time.strftime("%Y-%m-%d")
            hace7 = time.strftime("%Y-%m-%d", time.localtime(time.time() - 7 * 86400))
            hace30 = time.strftime("%Y-%m-%d", time.localtime(time.time() - 30 * 86400))
            filas = _db(
                "SELECT cancion_id AS cid, segundos AS seg, cuando "
                "FROM historial WHERE usuario_id=? "
                "ORDER BY rowid DESC LIMIT 2000",
                (u["id"],),
            )
            canciones = {c["id"]: dict(c) for c in _db("SELECT * FROM canciones")}
            favs = {
                r["cancion_id"]
                for r in _db(
                    "SELECT cancion_id FROM favoritos WHERE usuario_id=?", (u["id"],)
                )
            }
            medidas = {}
            for r in _db(
                "SELECT cancion_id AS cid, energia, graves, medios, "
                "agudos, pulso FROM medidas_cancion WHERE usuario_id=? "
                "ORDER BY id DESC LIMIT 500",
                (u["id"],),
            ):
                if r["cid"] not in medidas:
                    medidas[r["cid"]] = r

            def edad(fecha):
                d = (fecha or "")[:10]
                if d >= hace7:
                    return 3.0  # esta semana
                if d >= hace30:
                    return 2.0  # este mes
                return 1.0  # más antiguo

            # ---- 1) puntuación por artista y por canción ----
            por_artista = {}
            por_cancion = {}
            energia_pref, horas = {}, {}
            for f in filas:
                cid = f["cid"]
                c = canciones.get(cid)
                if not c:
                    continue
                artista = (c["artista"] or "").strip()
                peso = edad(f["cuando"])
                minutos = (f["seg"] or 0) / 60.0
                por_artista[artista] = por_artista.get(artista, 0.0) + peso
                por_cancion[cid] = por_cancion.get(cid, 0.0) + peso * (1 + minutos)
                m = medidas.get(cid)
                if m and m.get("energia") is not None:
                    energia_pref[m["energia"]] = (
                        energia_pref.get(m["energia"], 0.0) + peso
                    )
                hh = (f["cuando"] or "")[11:13]
                if hh:
                    horas[hh] = horas.get(hh, 0.0) + peso

            # ---- 2) lo que encaja contigo y aún no has escuchado ----
            # Una canción sin escuchar puntúa por su artista favorito y por su
            # energía parecida a la que sueles elegir. Se penaliza lo ya muy
            # escuchado (no tiene sentido recomendarte lo que ya te sabes).
            media_energia = None
            if energia_pref:
                num = sum(k * v for k, v in energia_pref.items())
                den = sum(energia_pref.values()) or 1
                media_energia = num / den
            recomendadas = []
            for c in canciones.values():
                cid = c["id"]
                artista = (c["artista"] or "").strip()
                ya = por_cancion.get(cid, 0.0)
                pts = por_artista.get(artista, 0.0) * 2.0
                if cid in favs:
                    pts += 12.0
                m = medidas.get(cid)
                if m and media_energia is not None and m.get("energia") is not None:
                    pts += 4.0 - abs(m["energia"] - media_energia)
                if ya:
                    pts -= min(ya * 0.9, 8.0)  # lo conocido ya lo tienes
                if pts > 0.2:
                    recomendadas.append(
                        {
                            "id": cid,
                            "titulo": c["titulo"],
                            "artista": c["artista"],
                            "portada": c["portada"],
                            "puntos": round(pts, 2),
                            "por": (
                                "favorito"
                                if cid in favs
                                else (
                                    "artista" if artista in por_artista else "energia"
                                )
                            ),
                        }
                    )
            recomendadas.sort(key=lambda x: -x["puntos"])

            # ---- 3) lo que se dice en la interfaz ----
            artistas_top = sorted(por_artista.items(), key=lambda x: -x[1])[:5]
            tu_hora = ""
            if horas:
                try:
                    tu_hora = "%02d:00" % int(max(horas.items(), key=lambda x: x[1])[0])
                except ValueError:
                    tu_hora = ""
            self._json(
                {
                    "ok": True,
                    "artistas": [
                        {"artista": a, "peso": round(p, 1)} for a, p in artistas_top
                    ],
                    "recomendadas": recomendadas[:12],
                    "tu_hora": tu_hora,
                    "energia_media": round(media_energia, 2)
                    if media_energia is not None
                    else None,
                    "escuchadas_distintas": len(por_cancion),
                    "con_favoritos": len(favs),
                    "total_biblioteca": len(canciones),
                }
            )
            return

        if ruta == "/api/clave":
            if not verificar_clave(cuerpo.get("actual") or "", u["sal"], u["hash"]):
                self._json({"ok": False, "error": "la clave actual no coincide"}, 401)
                return
            nueva = cuerpo.get("nueva") or ""
            if len(nueva) < MIN_CLAVE:
                self._json(
                    {
                        "ok": False,
                        "error": "la clave nueva necesita %d caracteres" % MIN_CLAVE,
                    },
                    400,
                )
                return
            sal = _salt()
            d = usuarios()
            for x in d["usuarios"]:
                if x["id"] == u["id"]:
                    x["sal"] = sal
                    x["hash"] = hash_clave(nueva, sal)
                    x["clave_cambiada"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _escribir_json(RUTA_USUARIOS, d)
            self._json({"ok": True})
            return

        if ruta == "/api/consentimientos":
            if self.command == "GET":
                est = {}
                for f in FINALIDADES:
                    est[f] = {
                        "version": VERSION_TEXTOS,
                        "estado": (
                            "implicito"
                            if f == "servicio"
                            else (
                                "activo"
                                if consent_activo(u["id"], f)
                                else "sin_confirmar"
                            )
                        ),
                    }
                self._json({"ok": True, "finalidades": est})
                return
            fin = (cuerpo.get("finalidad") or "").strip()
            accion = (cuerpo.get("accion") or "aceptar").strip()
            if fin not in FINALIDADES or fin == "servicio":
                self._json({"ok": False, "error": "finalidad no valida"}, 400)
                return
            reg = consent_actualizar(u["id"], fin, accion)
            if not reg:
                self._json({"ok": False, "error": "no se pudo guardar"}, 400)
                return
            self._json({"ok": True, "finalidad": fin, "registro": reg})
            return

        if ruta == "/api/mis-datos":
            """Todo lo que SoundDS guarda de esta cuenta, para consulta y
            exportacion (derecho de acceso). Nunca incluye la sal ni el hash."""
            if not u:
                self._json({"ok": False, "error": "sesion no valida"}, 401)
                return
            uid = u["id"]
            filas_u = usuario_por_id(uid) or {}
            cuenta = {k: v for k, v in filas_u.items() if k not in ("sal", "hash")}
            mis_listas = _db("SELECT * FROM listas WHERE usuario_id=?", (uid,))
            historial = _db(
                "SELECT cancion_id, cuando, segundos, origen, actividad "
                "FROM escucha_detalle WHERE usuario_id=? "
                "ORDER BY id DESC LIMIT 500",
                (uid,),
            )
            datos = {
                "cuenta": cuenta,
                "listas": [dict(l) for l in mis_listas],
                "historial_reciente": [dict(h) for h in historial],
                "consentimientos": consent_de(uid),
                "version": version(),
            }
            self._json({"ok": True, "datos": datos})
            return

        if ruta == "/api/mis-datos.json":
            """Lo mismo, como fichero descargable (exportacion)."""
            if not u:
                self._json({"ok": False, "error": "sesion no valida"}, 401)
                return
            uid = u["id"]
            filas_u = usuario_por_id(uid) or {}
            cuenta = {k: v for k, v in filas_u.items() if k not in ("sal", "hash")}
            datos = {
                "cuenta": cuenta,
                "listas": [
                    dict(l)
                    for l in _db("SELECT * FROM listas WHERE usuario_id=?", (uid,))
                ],
                "historial_reciente": [
                    dict(h)
                    for h in _db(
                        "SELECT cancion_id, cuando, segundos, "
                        "origen, actividad FROM escucha_detalle "
                        "WHERE usuario_id=? ORDER BY id DESC "
                        "LIMIT 500",
                        (uid,),
                    )
                ],
                "consentimientos": consent_de(uid),
                "version": version(),
            }
            crudo = json.dumps(datos, ensure_ascii=False, indent=1).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header(
                "Content-Disposition", 'attachment; filename="mis-datos-soundds.json"'
            )
            self.send_header("Content-Length", str(len(crudo)))
            self.end_headers()
            self.wfile.write(crudo)
            return

        # --- ESCUCHAR JUNTOS ---
        if ruta.startswith("/api/juntos/"):
            _sala_limpiar()
            if ruta == "/api/juntos/crear":
                if not u:
                    self._json({"ok": False, "error": "sesión no válida"}, 401)
                    return
                codigo = _codigo_sala()
                SALAS[codigo] = {
                    "anfitrion": u["id"],
                    "anfitrion_nombre": u["usuario"],
                    "gente": {u["id"]: u["usuario"]},
                    "estado": None,  # lo público el anfitrión
                    "latido": time.time(),
                }
                self._json({"ok": True, "sala": codigo, "anfitrion": u["usuario"]})
                return

            # El código llega en el cuerpo (POST) o en la dirección (GET:
            # /api/juntos/estado?sala=ABC12). Se aceptan los dos.
            codigo = (cuerpo.get("sala") if isinstance(cuerpo, dict) else None) or ""
            if not codigo and self.command == "GET":
                q = parse_qs(urlparse(self.path).query)
                codigo = (q.get("sala") or [""])[0]
            codigo = codigo.strip().upper()
            sala = SALAS.get(codigo)
            if not sala:
                self._json({"ok": False, "error": "sala_no_existe"}, 404)
                return
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return

            if ruta == "/api/juntos/unir":
                sala["gente"][u["id"]] = u["usuario"]
                self._json(
                    {
                        "ok": True,
                        "sala": codigo,
                        "anfitrion": sala["anfitrion_nombre"],
                        "cuantos": len(sala["gente"]),
                    }
                )
                return

            if ruta == "/api/juntos/salir":
                sala["gente"].pop(u["id"], None)
                if not sala["gente"] or u["id"] == sala["anfitrion"]:
                    del SALAS[codigo]  # se va el anfitrión: sala cerrada
                self._json({"ok": True})
                return

            # LEER el estado puede cualquiera que tenga el codigo: el codigo
            # es la llave de la sala.
            if ruta == "/api/juntos/estado":
                self._json(
                    {
                        "ok": True,
                        "estado": sala["estado"],
                        "anfitrion": sala["anfitrion_nombre"],
                        "cuantos": len(sala["gente"]),
                    }
                )
                return

            # PUBLICAR que suena, solo el anfitrion: es quien lleva la voz.
            if ruta == "/api/juntos/latir":
                if u["id"] != sala["anfitrion"]:
                    self._json({"ok": False, "error": "no_eres_anfitrion"}, 403)
                    return
                ficha = cuerpo.get("ficha") if isinstance(cuerpo.get("ficha"), dict) else None
                if ficha:
                    ficha = {k: ficha.get(k) for k in (
                        "id", "titulo", "artista", "album", "archivo",
                        "referencia", "fuente", "id_externo", "previa",
                        "duracion", "portada", "genero", "anio")}
                sala["estado"] = {
                    "cancion": cuerpo.get("cancion"),
                    "ficha": ficha,
                    "segundos": float(cuerpo.get("segundos") or 0),
                    "sonando": bool(cuerpo.get("sonando")),
                }
                sala["latido"] = time.time()
                self._json({"ok": True, "cuantos": len(sala["gente"])})
                return

            self._json({"ok": False, "error": "ruta_no_existe"}, 404)
            return

        # --- DÚO DE KARAOKE ---
        # Dos móviles, la misma canción, cada uno con su MITAD de frases
        # (las pares para una mitad, las impares para la otra) y la nota
        # juntada al final. El patrón es el de «Amb els teus»: el anfitrión
        # manda la posición y el otro se ajusta; la hora de empezar la fija
        # el SERVIDOR, para que los dos móviles arranquen juntos aunque sus
        # relojes no coincidan.
        if ruta.startswith("/api/duo/"):
            _duo_limpiar()
            if ruta == "/api/duo/crear":
                if not u:
                    self._json({"ok": False, "error": "sesión no válida"}, 401)
                    return
                codigo = _codigo_sala(DUOS)
                DUOS[codigo] = {
                    "anfitrion": u["id"],
                    "anfitrion_nombre": u["usuario"],
                    "invitado": None,
                    "invitado_nombre": None,
                    "cancion": str(cuerpo.get("cancion") or ""),
                    "estado": None,  # lo que manda el anfitrión
                    "listos": [],  # quién ha pulsado «listo»
                    "t0": None,  # cuándo empieza (epoch, lo fija aquí)
                    "notas": {},  # uid -> la nota de cada mitad
                    "latido": time.time(),
                }
                self._json(
                    {"ok": True, "sala": codigo, "cancion": DUOS[codigo]["cancion"]}
                )
                return

            # El código llega en el cuerpo (POST) o en la dirección (GET:
            # /api/duo/estado?sala=ABC12). Se aceptan los dos, igual que en
            # «Amb els teus».
            codigo = (cuerpo.get("sala") if isinstance(cuerpo, dict) else None) or ""
            if not codigo and self.command == "GET":
                q = parse_qs(urlparse(self.path).query)
                codigo = (q.get("sala") or [""])[0]
            codigo = codigo.strip().upper()
            duo = DUOS.get(codigo)
            if not duo:
                self._json({"ok": False, "error": "sala_no_existe"}, 404)
                return
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            duo["latido"] = time.time()

            if ruta == "/api/duo/unir":
                if duo["anfitrion"] == u["id"]:
                    mitad = 0
                elif duo["invitado"] in (None, u["id"]):
                    duo["invitado"] = u["id"]
                    duo["invitado_nombre"] = u["usuario"]
                    mitad = 1
                else:
                    # Ya cantan DOS: un tercero no cabe (y menos en un dúo).
                    self._json({"ok": False, "error": "duo_lleno"}, 409)
                    return
                self._json(
                    {
                        "ok": True,
                        "sala": codigo,
                        "mitad": mitad,
                        "anfitrion": duo["anfitrion_nombre"],
                        "cancion": duo["cancion"],
                    }
                )
                return

            if ruta == "/api/duo/salir":
                if u["id"] in (duo["anfitrion"], duo["invitado"]):
                    del DUOS[codigo]  # se va uno: el dúo se acaba
                self._json({"ok": True})
                return

            # LEER el estado: lo pueden las DOS mitades, que es justo lo que
            # necesitan para sincronizarse.
            if ruta == "/api/duo/estado":
                self._json(
                    {
                        "ok": True,
                        "sala": codigo,
                        "anfitrion": duo["anfitrion_nombre"],
                        "invitado": duo["invitado_nombre"],
                        "cancion": duo["cancion"],
                        "estado": duo["estado"],
                        "listos": len(duo["listos"]),
                        "t0": duo["t0"],
                        "notas": list(duo["notas"].values()),
                        "resultado": _duo_juntar(duo),
                    }
                )
                return

            # «LISTO»: cuando han pulsado LOS DOS y hay canción, el servidor
            # fija la hora de empezar con 2,5 s de margen. Así los dos
            # móviles arranquen juntos sin depender del reloj de cada uno.
            if ruta == "/api/duo/listo":
                if u["id"] not in (duo["anfitrion"], duo["invitado"]):
                    self._json({"ok": False, "error": "no_eres_del_duo"}, 403)
                    return
                if str(cuerpo.get("cancion") or ""):
                    duo["cancion"] = str(cuerpo.get("cancion"))
                if u["id"] not in duo["listos"]:
                    duo["listos"].append(u["id"])
                if len(duo["listos"]) >= 2 and duo["cancion"] and duo["t0"] is None:
                    duo["t0"] = time.time() + 2.5
                    duo["notas"] = {}
                self._json(
                    {
                        "ok": True,
                        "listos": len(duo["listos"]),
                        "t0": duo["t0"],
                        "cancion": duo["cancion"],
                        "sala": codigo,
                    }
                )
                return

            # EL LATIDO: solo el anfitrión manda la posición, igual que en
            # «Amb els teus». El otro se ajusta para cantar en el mismo
            # punto de la canción.
            if ruta == "/api/duo/latir":
                if u["id"] != duo["anfitrion"]:
                    self._json({"ok": False, "error": "no_eres_anfitrion"}, 403)
                    return
                duo["estado"] = {
                    "cancion": cuerpo.get("cancion"),
                    "segundos": float(cuerpo.get("segundos") or 0),
                    "sonando": bool(cuerpo.get("sonando")),
                }
                self._json({"ok": True})
                return

            # LA NOTA de cada mitad. Cuando han cantado LAS DOS, el servidor
            # las junta y devuelve el resultado común: el mismo en los dos
            # móviles, calculado una sola vez.
            if ruta == "/api/duo/nota":
                if u["id"] not in (duo["anfitrion"], duo["invitado"]):
                    self._json({"ok": False, "error": "no_eres_del_duo"}, 403)
                    return
                duo["notas"][u["id"]] = {
                    "nombre": u["usuario"],
                    "nota": max(0, min(100, _duo_entero(cuerpo.get("nota")))),
                    "afinacion": _duo_entero(cuerpo.get("afinacion")),
                    "precision": _duo_entero(cuerpo.get("precision")),
                    "puntos": _duo_entero(cuerpo.get("puntos")),
                    "frases": _duo_entero(cuerpo.get("frases")),
                }
                self._json(
                    {
                        "ok": True,
                        "cuantas": len(duo["notas"]),
                        "resultado": _duo_juntar(duo),
                    }
                )
                return

            self._json({"ok": False, "error": "ruta_no_existe"}, 404)
            return

        # --- MEZCLA DE GUSTOS («Amb els teus») ---
        # Dos personas -> una lista con lo que os gusta a los dos. Se punúa
        # cada canción con lo que cada uno ha escuchado y ha marcado, y se
        # da un empujón extra a lo que los DOS tienen en común: esa es la
        # gracia de la mezcla.
        if ruta == "/api/mezcla":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            nombre = (cuerpo.get("con") or "").strip()
            try:
                cuantas = int(cuerpo.get("cuantas") or 30)
            except (TypeError, ValueError):
                cuantas = 30
            cuantas = max(5, min(cuantas, 60))
            if not nombre:
                self._json({"ok": False, "error": "falta_con_quien"}, 400)
                return
            otro = None
            for x in usuarios()["usuarios"]:
                if x["usuario"].lower() == nombre.lower():
                    otro = x
                    break
            if not otro:
                self._json({"ok": False, "error": "no_hay_esa_persona"}, 404)
                return
            if otro["id"] == u["id"]:
                self._json({"ok": False, "error": "no_contigo"}, 400)
                return

            def gusto(uid):
                """canción -> puntuación, con lo que ha escuchado y marcado."""
                puntos = {}
                for r in _db(
                    "SELECT cancion_id AS cid, COUNT(*) AS veces, "
                    "SUM(segundos) AS seg FROM historial "
                    "WHERE usuario_id=? GROUP BY cancion_id",
                    (uid,),
                ):
                    p = min(r["veces"], 40) * 5 + min((r["seg"] or 0) / 60.0, 600) * 2
                    puntos[r["cid"]] = puntos.get(r["cid"], 0) + p
                for r in _db(
                    "SELECT cancion_id AS cid FROM favoritos WHERE usuario_id=?", (uid,)
                ):
                    puntos[r["cid"]] = puntos.get(r["cid"], 0) + 100
                return puntos

            mio = gusto(u["id"])
            suyo = gusto(otro["id"])
            if not mio and not suyo:
                self._json({"ok": False, "error": "mezcla_vacia"}, 404)
                return
            comunes = set(mio) & set(suyo)
            marcadas = []
            for cid, pm in mio.items():
                ps = suyo.get(cid, 0)
                if pm + ps <= 0:
                    continue
                # Lo común pesa el doble: es lo que hace que sea MEZCLA.
                total = pm + ps + (200 if cid in comunes else 0)
                marcadas.append((cid, total))
            marcadas.sort(key=lambda x: -x[1])
            cand = [cid for cid, _ in marcadas[: cuantas * 3]]
            canciones = []
            for fila in _db(
                "SELECT * FROM canciones WHERE usuario_id=? OR usuario_id IS NULL",
                (u["id"],),
            ):
                if fila["id"] in cand:
                    fila = dict(fila)
                    fila["puntos"] = dict(marcadas).get(fila["id"], 0)
                    fila["comun"] = fila["id"] in comunes
                    fila["origen"] = "mezcla"
                    canciones.append(fila)
            canciones.sort(key=lambda c: -c["puntos"])
            canciones = canciones[:cuantas]
            if not canciones:
                self._json({"ok": False, "error": "mezcla_vacia"}, 404)
                return
            self._json(
                {
                    "ok": True,
                    "con": otro["usuario"],
                    "comunes": len(comunes),
                    "canciones": canciones,
                }
            )
            return

        # --- MODO FIESTA ---
        if ruta.startswith("/api/fiesta/"):
            _fiesta_limpiar()
            if ruta == "/api/fiesta/crear":
                if not u:
                    self._json({"ok": False, "error": "sesión no válida"}, 401)
                    return
                codigo = _codigo_sala()
                FIESTAS[codigo] = {
                    "anfitrion": u["id"],
                    "anfitrion_nombre": u["usuario"],
                    "gente": {u["id"]: u["usuario"]},
                    "cola": [],  # [{"cancion": id, "quien": nombre}]
                    "latido": time.time(),
                }
                self._json({"ok": True, "fiesta": codigo})
                return

            codigo = (cuerpo.get("fiesta") if isinstance(cuerpo, dict) else None) or ""
            if not codigo and self.command == "GET":
                codigo = (parse_qs(urlparse(self.path).query).get("fiesta") or [""])[0]
            codigo = codigo.strip().upper()
            fiesta = FIESTAS.get(codigo)
            if not fiesta:
                self._json({"ok": False, "error": "fiesta_no_existe"}, 404)
                return
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return

            if ruta == "/api/fiesta/unir":
                fiesta["gente"][u["id"]] = u["usuario"]
                self._json(
                    {"ok": True, "fiesta": codigo, "cuantos": len(fiesta["gente"])}
                )
                return

            if ruta == "/api/fiesta/salir":
                fiesta["gente"].pop(u["id"], None)
                if not fiesta["gente"] or u["id"] == fiesta["anfitrion"]:
                    del FIESTAS[codigo]
                self._json({"ok": True})
                return

            # Cualquiera de la fiesta añade canciones.
            if ruta == "/api/fiesta/anadir":
                cid = cuerpo.get("cancion")
                if not cid:
                    self._json({"ok": False, "error": "falta_cancion"}, 400)
                    return
                # Solo canciones que existen de verdad.
                if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                    self._json({"ok": False, "error": "cancion_desconocida"}, 404)
                    return
                fiesta["cola"].append({"cancion": cid, "quien": u["usuario"]})
                fiesta["latido"] = time.time()
                self._json({"ok": True, "enCola": len(fiesta["cola"])})
                return

            # El anfitrión quita (o cualquiera quita lo suyo).
            if ruta == "/api/fiesta/quitar":
                cid = cuerpo.get("cancion")
                if u["id"] != fiesta["anfitrion"]:
                    fiesta["cola"] = [
                        x
                        for x in fiesta["cola"]
                        if not (
                            str(x["cancion"]) == str(cid) and x["quien"] == u["usuario"]
                        )
                    ]
                else:
                    fiesta["cola"] = [
                        x for x in fiesta["cola"] if str(x["cancion"]) != str(cid)
                    ]
                fiesta["latido"] = time.time()
                self._json({"ok": True, "enCola": len(fiesta["cola"])})
                return

            if ruta == "/api/fiesta/estado":
                # Se resuelven las canciones que quien pregunta puede ver.
                ids = [str(x["cancion"]) for x in fiesta["cola"]]
                canciones = []
                if u:
                    for fila in _db(
                        "SELECT * FROM canciones WHERE usuario_id=? "
                        "OR usuario_id IS NULL",
                        (u["id"],),
                    ):
                        if str(fila["id"]) in ids:
                            f = dict(fila)
                            f["quien"] = next(
                                x["quien"]
                                for x in fiesta["cola"]
                                if str(x["cancion"]) == str(f["id"])
                            )
                            f["origen"] = "fiesta"
                            canciones.append(f)
                self._json(
                    {
                        "ok": True,
                        "fiesta": codigo,
                        "anfitrion": fiesta["anfitrion_nombre"],
                        "cuantos": len(fiesta["gente"]),
                        "cola": canciones,
                    }
                )
                return

            self._json({"ok": False, "error": "ruta_no_existe"}, 404)
            return

        # --- ENLACE -> ALTERNATIVAS (mejora 3) ---
        # Pegas un enlace y te salen las canciones que encajan, ordenadas por
        # confianza, para que ELIJAS: nunca se queda con la primera
        # coincidencia dudosa. Lee el enlace el motor nuevo (motor/enlaces.py)
        # y busca en las fuentes de siempre.
        if ruta == "/api/enlace":
            if not u:
                self._json({"ok": False, "error": "sesión no válida"}, 401)
                return
            url = (cuerpo.get("url") or "").strip()
            if not url:
                self._json({"ok": False, "error": "falta_enlace"}, 400)
                return
            if len(url) > 2048:
                self._json({"ok": False, "error": "enlace_largo"}, 400)
                return
            ficha = None
            try:
                ficha = enlaces.leer(url)
            except Exception:
                ficha = None
            if not ficha:
                self._json({"ok": False, "error": "enlace_no_legible"}, 415)
                return
            try:
                cands = enlaces.buscar_alternativas(url, limite=12) or []
            except Exception:
                cands = []
            # Lo que se ha leído del enlace viaja también: así la app puede
            # enseñar de qué canción está hablando aunque no haya alternativas.
            self._json({"ok": True, "leido": ficha, "canciones": cands})
            return

        if ruta == "/api/preferencias":
            pref_nuevas = cuerpo.get("pref") or {}
            d = usuarios()
            for x in d["usuarios"]:
                if x["id"] == u["id"]:
                    # Un valor None BORRA la preferencia: vuelve a su valor
                    # por omisión («auto» en la notificación, por ejemplo).
                    for k, v in list(pref_nuevas.items()):
                        if v is None:
                            x.get("pref", {}).pop(k, None)
                            pref_nuevas.pop(k)
                    x.setdefault("pref", {}).update(pref_nuevas)
            _escribir_json(RUTA_USUARIOS, d)
            u2 = usuario_por_id(u["id"]) or u
            self._json({"ok": True, "pref": u2.get("pref", {})})
            return

        # ====================================================================
        # GESTIÓN DE IDENTIDADES EXTERNAS VINCULADAS — requiere sesión
        # ====================================================================
        if ruta == "/api/auth/metodos":
            # Devuelve los métodos de acceso externos vinculados a esta cuenta.
            if not NUCLEO_AUTH_EXTERNO:
                self._json({"ok": True, "metodos": []})
                return
            metodos = NUCLEO_AUTH_EXTERNO.obtener_metodos(u["id"])
            self._json({"ok": True, "metodos": metodos})
            return

        if ruta == "/api/auth/vincular":
            # Vincula una identidad externa (google o microsoft) a la cuenta
            # del usuario autenticado. Se usa cuando el correo del proveedor
            # coincide con una cuenta existente y el usuario quiere vincularla
            # explícitamente tras verificar su titularidad.
            proveedor = cuerpo.get("proveedor")
            id_externo = cuerpo.get("id_externo")
            email = cuerpo.get("email")
            if not proveedor or not id_externo:
                self._json({"ok": False, "error": "datos_faltantes"}, 400)
                return
            if proveedor not in ("google", "microsoft"):
                self._json({"ok": False, "error": "proveedor_no_valido"}, 400)
                return
            ok, err = NUCLEO_AUTH_EXTERNO.vincular_identidad(
                proveedor, id_externo, email, u["id"]
            )
            if not ok:
                self._json({"ok": False, "error": err or "error_desconocido"}, 400)
                return
            self._json({"ok": True, "proveedor": proveedor})
            return

        if ruta == "/api/auth/desvincular":
            # Desvincula una identidad externa de la cuenta del usuario.
            proveedor = cuerpo.get("proveedor")
            id_externo = cuerpo.get("id_externo")
            if not proveedor or not id_externo:
                self._json({"ok": False, "error": "datos_faltantes"}, 400)
                return
            ok = NUCLEO_AUTH_EXTERNO.desvincular_identidad(proveedor, id_externo)
            if not ok:
                self._json({"ok": False, "error": "no_se_encontro_vinculacion"}, 404)
                return
            self._json({"ok": True})
            return

        # -------- administración (solo rol admin) --------
        if ruta == "/api/admin/ia":
            """Estado del orquestador de IA: qué proveedores hay, cuáles
            responden y cuánto llevan. Sin claves, que es lo que se mira desde
            el panel."""
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.orquestador_ia import orquestador

                estado = orquestador.estado()
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:150]}, 500)
                return
            self._json({"ok": True, "ia": estado})
            return

        if ruta == "/api/admin/ia-claves":
            """Las claves de la IA, guardadas desde la propia app (como las
            del correo): en `datos/ia.json`, fuera del repositorio y fuera
            del paquete de despliegue.

            El GET NUNCA devuelve ninguna clave: solo dice si está puesta.
            Guardar con la clave vacía deja la que había, igual que el SMTP.
            """
            if self.command == "GET":
                if self._solo_admin(u, ruta):
                    return
                self._json({"ok": True, "ia": ia_publico()})
                return
            if self._solo_admin(u, ruta):
                return
            provs = cuerpo.get("proveedores")
            if not isinstance(provs, dict):
                self._json({"ok": False, "error": "falta la lista"}, 400)
                return
            ia_guardar(provs, cuerpo.get("orden"))
            try:
                from motor.orquestador_ia import orquestador

                orquestador.recargar()  # en caliente: sin reiniciar
            except Exception:
                pass
            self._json({"ok": True, "ia": ia_publico()})
            return

        if ruta == "/api/admin/ia-probar":
            """Prueba cada proveedor con una pregunta de mentira y dice cuál
            contesta y cuánto tarda. No gasta nada de la cuota de verdad:
            es una pregunta de tres palabras."""
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.orquestador_ia import orquestador
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:150]}, 500)
                return
            resultados = []
            for p in orquestador.proveedores:
                t0 = time.time()
                try:
                    texto = orquestador._llamar(
                        p, "responde solo: ok", {"actividad": "ninguna"}
                    )
                    datos = orquestador._json_del_texto(texto)
                    ms = int((time.time() - t0) * 1000)
                    if datos is not None:
                        resultados.append(
                            {
                                "nombre": p.nombre,
                                "ok": True,
                                "ms": ms,
                                "dijo": str(texto)[:120],
                            }
                        )
                        p.marcar_acierto()
                    else:
                        resultados.append(
                            {
                                "nombre": p.nombre,
                                "ok": False,
                                "ms": ms,
                                "error": "no venía JSON",
                            }
                        )
                        p.marcar_fallo()
                except Exception as e:
                    resultados.append(
                        {
                            "nombre": p.nombre,
                            "ok": False,
                            "ms": int((time.time() - t0) * 1000),
                            "error": str(e)[:120],
                        }
                    )
                    p.marcar_fallo()
            self._json({"ok": True, "resultados": resultados})
            return

        if ruta == "/api/admin/usuarios":
            if self._solo_admin(u, ruta):
                return
            self._json(
                {
                    "usuarios": [
                        dict(
                            {k: v for k, v in x.items() if k not in ("sal", "hash")},
                            modalidad=_modalidad(x),
                            prueba=_prueba_estado(x),
                        )
                        for x in usuarios()["usuarios"]
                    ]
                }
            )
            return

        if ruta == "/api/admin/crear-usuario":
            if self._solo_admin(u, ruta):
                return
            # La clave puede ponerla el administrador a mano (para darle una que
            # la persona recuerde). Si no la pone, se genera en el servidor: no
            # la elige nadie, no viaja por la red y se muestra UNA sola vez.
            clave_puesta = (cuerpo.get("clave") or "").strip()
            generada = not clave_puesta
            clave0 = secrets.token_urlsafe(10) if generada else clave_puesta
            nuevo, err = crear_usuario(
                cuerpo.get("usuario"),
                clave0,
                cuerpo.get("email"),
                cuerpo.get("rol", "pro"),
                cuerpo.get("modalidad") or "pro",
            )
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            enviado = False
            if nuevo.get("email"):
                # Si la clave la puso el administrador, NO se manda por correo:
                # ya la sabe él y no debe viajar por un canal que no controla.
                if generada:
                    cuerpo_correo = (
                        "Se ha creado tu cuenta de SoundDS.\n\n"
                        "Usuario: %s\nClave:   %s\n\nCámbiala al entrar."
                        % (nuevo["usuario"], clave0)
                    )
                else:
                    cuerpo_correo = (
                        "Se ha creado tu cuenta de SoundDS.\n\n"
                        "Usuario: %s\n\nLa contraseña te la dirá quien creó la "
                        "cuenta. Cámbiala al entrar." % nuevo["usuario"]
                    )
                enviado = enviar_correo(
                    nuevo["email"], "Tu cuenta de SoundDS", cuerpo_correo
                )
            if generada:
                self._json(
                    {"ok": True, "clave_inicial": clave0, "correo_enviado": enviado}
                )
            else:
                self._json(
                    {"ok": True, "clave_puesta": True, "correo_enviado": enviado}
                )
            return

        # ---------- propuestas personalizadas (bloque 6) ----------
        if ruta == "/api/admin/propuestas-generar":
            """Prepara las propuestas de TODAS las cuentas con datos.

            No inventa nada: cada propuesta sale de lo que la persona ha
            escuchado de verdad. Si una cuenta no tiene datos suficientes, no
            recibe propuesta (y se dice cuántas se han preparado)."""
            if self._solo_admin(u, ruta):
                return
            preparadas = 0
            for x in usuarios()["usuarios"]:
                if x.get("rol") == "admin":
                    continue
                # no se Duplican las propuestas pendientes de la misma cuenta
                habia = (
                    _uno(
                        "SELECT COUNT(*) FROM propuestas WHERE usuario_id=? "
                        "AND estado='pendiente'",
                        (x["id"],),
                    )
                    or 0
                )
                if habia:
                    continue
                for p in _propuesta_para(x["id"]):
                    iid = "p_" + secrets.token_hex(6)
                    _db(
                        "INSERT INTO propuestas VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            iid,
                            x["id"],
                            _propuesta_numero(x["id"]),
                            p["motivo"],
                            p["contexto"],
                            json.dumps(p["canciones"], ensure_ascii=False),
                            p["titulo"][:60],
                            p["mensaje"][:400],
                            "pendiente",
                            time.strftime("%Y-%m-%d %H:%M:%S"),
                            u.get("usuario"),
                            "",
                            "",
                        ),
                    )
                    preparadas += 1
            self._json({"ok": True, "preparadas": preparadas})
            return

        if ruta == "/api/admin/propuestas":
            """Listado de propuestas para revisar (con su cuenta)."""
            if self._solo_admin(u, ruta):
                return
            try:
                limite = int(cuerpo.get("limite") or 100)
            except (TypeError, ValueError):
                limite = 100
            filas = _db(
                "SELECT * FROM propuestas ORDER BY id DESC LIMIT ?",
                (max(1, min(limite, 300)),),
            )
            por = {x["id"]: x["usuario"] for x in usuarios()["usuarios"]}
            salida = []
            for f in filas:
                canciones = []
                try:
                    canciones = json.loads(f["canciones"] or "[]")
                except Exception:
                    canciones = []
                salida.append(
                    {
                        "id": f["id"],
                        "usuario": por.get(f["usuario_id"], ""),
                        "numero": f["numero"],
                        "motivo": f["motivo"],
                        "contexto": f["contexto"],
                        "titulo": f["titulo"],
                        "mensaje": f["mensaje"],
                        "estado": f["estado"],
                        "cuando": f["cuando"],
                        "admin": f["admin"] or "",
                        "canciones": len(canciones),
                    }
                )
            self._json({"ok": True, "propuestas": salida})
            return

        if ruta == "/api/admin/propuesta-detalle":
            """Una propuesta entera, con sus canciones de verdad."""
            if self._solo_admin(u, ruta):
                return
            filas = _db("SELECT * FROM propuestas WHERE id=?", (cuerpo.get("id"),))
            if not filas:
                self._json({"ok": False, "error": "propuesta desconocida"}, 404)
                return
            f = filas[0]
            try:
                ids = json.loads(f["canciones"] or "[]")
            except Exception:
                ids = []
            canciones = []
            for cid in ids:
                fichas = _db(
                    "SELECT id, titulo, artista, album, duracion "
                    "FROM canciones WHERE id=?",
                    (cid,),
                )
                if fichas:
                    canciones.append(dict(fichas[0]))
            cuenta = usuario_por_id(f["usuario_id"])
            self._json(
                {
                    "ok": True,
                    "propuesta": {
                        "id": f["id"],
                        "usuario": (cuenta or {}).get("usuario") or "",
                        "numero": f["numero"],
                        "motivo": f["motivo"],
                        "contexto": f["contexto"],
                        "titulo": f["titulo"],
                        "mensaje": f["mensaje"],
                        "estado": f["estado"],
                        "cuando": f["cuando"],
                        "admin": f["admin"] or "",
                        "decision": f["decision"] or "",
                        "canciones": canciones,
                    },
                }
            )
            return

        if ruta == "/api/admin/propuesta-editar":
            """Cambiar título, mensaje y las canciones (quitando o reordenando).

            La numeración correlativa POR USUARIO no se toca: editar una
            propuesta no renumera las demás de esa persona."""
            if self._solo_admin(u, ruta):
                return
            iid = cuerpo.get("id")
            filas = _db("SELECT * FROM propuestas WHERE id=?", (iid,))
            if not filas or filas[0]["estado"] != "pendiente":
                self._json(
                    {"ok": False, "error": "solo se editan las propuestas pendientes"},
                    400,
                )
                return
            titulo = str(cuerpo.get("titulo") or "").strip()
            mensaje = str(cuerpo.get("mensaje") or "").strip()
            canciones = cuerpo.get("canciones")
            if titulo:
                _db("UPDATE propuestas SET titulo=? WHERE id=?", (titulo[:60], iid))
            if mensaje:
                _db("UPDATE propuestas SET mensaje=? WHERE id=?", (mensaje[:400], iid))
            if isinstance(canciones, list) and canciones:
                limpios = []
                for cid in canciones[:60]:
                    if _db("SELECT 1 FROM canciones WHERE id=?", (cid,)):
                        limpios.append(str(cid))
                _db(
                    "UPDATE propuestas SET canciones=? WHERE id=?",
                    (json.dumps(limpios, ensure_ascii=False), iid),
                )
            _auditar_admin(
                "propuesta-editada",
                (usuario_por_id(filas[0]["usuario_id"]) or {}).get("usuario") or "",
                u.get("usuario"),
                "propuesta %s" % iid,
            )
            self._json({"ok": True})
            return

        if ruta == "/api/admin/propuesta-estado":
            """Aprobar, descartar o programar una propuesta.

            Aprobar CREA la lista para esa persona (con su numeración
            correlativa) y le deja un aviso dentro de la aplicación. Nada se
            envía por correo y la lista original no se borra: se crea una
            nueva, la que vivirá esa persona."""
            if self._solo_admin(u, ruta):
                return
            iid = cuerpo.get("id")
            estado = str(cuerpo.get("estado") or "")
            if estado not in ("aprobada", "descartada", "programada"):
                self._json({"ok": False, "error": "estado desconocido"}, 400)
                return
            filas = _db("SELECT * FROM propuestas WHERE id=?", (iid,))
            if not filas:
                self._json({"ok": False, "error": "propuesta desconocida"}, 404)
                return
            f = filas[0]
            if f["estado"] != "pendiente":
                self._json(
                    {"ok": False, "error": "esa propuesta ya está resuelta"}, 400
                )
                return
            ahora = time.strftime("%Y-%m-%d %H:%M:%S")
            decision = str(cuerpo.get("cuando") or "")
            _db(
                "UPDATE propuestas SET estado=?, admin=?, decision=?, "
                "cuando_decision=? WHERE id=?",
                (estado, u.get("usuario"), decision[:40], ahora, iid),
            )
            lista_creada = None
            if estado == "aprobada":
                try:
                    ids = json.loads(f["canciones"] or "[]")
                except Exception:
                    ids = []
                if ids:
                    lid = "l_" + secrets.token_hex(6)
                    _db(
                        "INSERT INTO listas (id, usuario_id, nombre, compartida, "
                        "publica, cuando) VALUES (?,?,?,?,?,?)",
                        (lid, f["usuario_id"], f["titulo"][:60], 0, 0, ahora),
                    )
                    for orden, cid in enumerate(ids):
                        if _db("SELECT 1 FROM canciones WHERE id=?", (cid,)):
                            _db(
                                "INSERT INTO lista_canciones VALUES (?,?,?)",
                                (lid, cid, orden + 1),
                            )
                    lista_creada = lid
                    # La persona se entera DENTRO de la aplicación.
                    _aviso_interno(
                        f["usuario_id"],
                        "Te hemos preparado una lista: %s. "
                        "Está en «Listas»." % f["titulo"],
                    )
            _auditar_admin(
                "propuesta-" + estado,
                (usuario_por_id(f["usuario_id"]) or {}).get("usuario") or "",
                u.get("usuario"),
                "propuesta %s" % iid,
            )
            self._json({"ok": True, "estado": estado, "lista": lista_creada})
            return

        if ruta == "/api/admin/auditoria":
            if self._solo_admin(u, ruta):
                return
            try:
                limite = int(cuerpo.get("limite") or 100)
            except (TypeError, ValueError):
                limite = 100
            self._json(
                {"ok": True, "sucesos": _auditoria_leer(max(1, min(limite, 500)))}
            )
            return

        if ruta == "/api/admin/usuario-prueba":
            """Estado de la prueba de una cuenta Free y su ampliación.

            GET  ?usuario=nombre  → el estado (sin tocar nada)
            POST {usuario, dias}  → amplía la prueba esos dias
                                     (desde hoy si estaba vencida)"""
            if self._solo_admin(u, ruta):
                return
            nom = (
                cuerpo.get("usuario")
                or (parse_qs(urlparse(self.path).query).get("usuario") or [""])[0]
            )
            cand = usuario_por_nombre(nom)
            if not cand:
                self._json({"ok": False, "error": "usuario desconocido"}, 404)
                return
            if self.command == "GET":
                est = _prueba_estado(cand) or {}
                self._json(
                    {"ok": True, "usuario": nom, "rol": cand.get("rol"), "prueba": est}
                )
                return
            try:
                dias = int(cuerpo.get("dias") or 0)
            except (TypeError, ValueError):
                dias = 0
            if dias <= 0 or dias > 3650:
                self._json({"ok": False, "error": "días no válidos"}, 400)
                return
            if _modalidad(cand) != "free" and not cand.get("prueba_vence"):
                self._json({"ok": False, "error": "esa cuenta no es de prueba"}, 400)
                return
            # Un cerrojo: dos ampliaciones a la vez no deben perderse la una
            # a la otra (el fichero de usuarios se reescribe entero).
            with _LOCK_USUARIOS:
                cand = usuario_por_nombre(nom) or cand
                est = _prueba_estado(cand) or {}
                if not est.get("inicio"):
                    cand["prueba_inicio"] = time.strftime("%Y-%m-%d %H:%M:%S")
                if est.get("vencida"):
                    # vencida: la ampliación vuelve a empezar desde hoy
                    nuevo_vence = time.time() + dias * 86400
                else:
                    base = time.mktime(
                        time.strptime(cand.get("prueba_vence"), "%Y-%m-%d %H:%M:%S")
                    )
                    nuevo_vence = base + dias * 86400
                cand["prueba_vence"] = time.strftime(
                    "%Y-%m-%d %H:%M:%S", time.localtime(nuevo_vence)
                )
                dias_ampliados = dias
                cand.setdefault("prueba_ampliaciones", []).append(
                    {
                        "dias": dias,
                        "admin": u.get("usuario") or "",
                        "cuando": time.strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
                d = usuarios()
                for x in d["usuarios"]:
                    if x["id"] == cand["id"]:
                        x.update(cand)
                        break
                _escribir_json(RUTA_USUARIOS, d)
                est = _prueba_estado(cand) or {}
                _auditar_admin(
                    "prueba-ampliada",
                    nom,
                    u.get("usuario"),
                    "prueba de %s ampliada %d dias" % (nom, dias),
                )
            self._json({"ok": True, "usuario": nom, "prueba": est})
            return

        if ruta == "/api/admin/usuario-estado":
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            d = usuarios()
            nuevo_estado = None
            for x in d["usuarios"]:
                if x["usuario"] == objetivo and x["usuario"] != u["usuario"]:
                    nuevo_estado = "bloqueado" if x["estado"] == "activo" else "activo"
                    x["estado"] = nuevo_estado
            _escribir_json(RUTA_USUARIOS, d)
            if nuevo_estado:
                _auditar_admin(
                    "usuario-" + nuevo_estado,
                    objetivo,
                    u.get("usuario"),
                    "cambio de estado de la cuenta",
                )
            self._json({"ok": True})
            return

        # ---- BLOQUE ANTIGUO DE SMTP: AQUÍ NO SE LLEGA NUNCA ----
        # Queda identificado y documentado a propósito (no se borra hasta
        # confirmar que nada lo usa): el router de arriba ya contestó
        # /api/admin/smtp y salió con `return`, así que este `if` es
        # inalcanzable. Es la versión anterior del endpoint, con el contrato
        # PLANO (`{"host":..., "claveGuardada":...}`) que consumía el frontal
        # de antes, frente al anidado (`{"smtp": {"clave_puesta":...}}`) que
        # usa ahora `js/app.js` (`smtpCargar` lee `r.smtp.clave_puesta`).
        # Dos comportamientos suyos importantes YA SE PORTARON arriba:
        #   * quitar los espacios a la contraseña de aplicación de Google;
        #   * no devolver nunca la contraseña (lo hace `smtp_publico`).
        # Si algún día se reactivara por error, volvería el contrato viejo y
        # la pantalla de Administración dejaría de mostrar el estado real.
        if ruta == "/api/admin/smtp":
            if self._solo_admin(u, ruta):
                return
            guardo_clave = False
            if cuerpo.get("host") is not None:
                actual = smtp_cfg()
                for k in ("host", "puerto", "usuario", "tls", "from"):
                    if k in cuerpo:
                        actual[k] = cuerpo[k]
                if cuerpo.get("clave"):
                    # Las contraseñas de aplicación de Google se muestran con
                    # espacios («abcd efgh ijkl mnop»). Si se pegan tal cual,
                    # Gmail responde «530 Authentication Required» y no hay
                    # manera de adivinar por qué. Se quitan los espacios al
                    # guardar: sirve la copies como la copies.
                    actual["password"] = cuerpo["clave"].replace(" ", "")
                    guardo_clave = True
                _escribir_json(RUTA_SMTP, actual)
            cfg = smtp_cfg()
            # «claveGuardada» dice si la contraseña de aplicación se ha
            # escrito de verdad en el disco: sin eso, la pantalla decía
            # «Guardado» aunque el envío fallara por contraseña vieja y no
            # había forma de saber si la nueva había entrado.
            self._json(
                {
                    "ok": True,
                    "host": cfg.get("host", ""),
                    "puerto": cfg.get("puerto", 587),
                    "usuario": cfg.get("usuario", ""),
                    "claveGuardada": guardo_clave,
                }
            )
            return

        if ruta == "/api/admin/oauth":
            # Credenciales de Google y Microsoft, desde Administración.
            # GET  → estado público (nunca el secreto)
            # POST → {accion:"guardar"|"borrar", proveedor, client_id,
            #         client_secret, tenant_id}
            if self._solo_admin(u, ruta):
                return
            if self.command == "GET":
                self._json({"ok": True, "proveedores": oauth_estado_todos()})
                return
            prov = (cuerpo.get("proveedor") or "").strip()
            if prov not in PROVEEDORES_OAUTH:
                self._json({"ok": False, "error": "proveedor desconocido"}, 400)
                return
            accion = (cuerpo.get("accion") or "guardar").strip()
            if accion == "borrar":
                oauth_borrar(prov)
                oauth_reiniciar_adaptadores()
                _auditoria_auth("oauth-borrar", u["id"], prov, "desde administracion")
                self._json({"ok": True, "proveedores": oauth_estado_todos()})
                return
            if accion != "guardar":
                self._json({"ok": False, "error": "accion desconocida"}, 400)
                return
            try:
                oauth_guardar(
                    prov,
                    cuerpo.get("client_id"),
                    cuerpo.get("client_secret"),
                    cuerpo.get("tenant_id"),
                )
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, 400)
                return
            oauth_reiniciar_adaptadores()
            _auditoria_auth("oauth-guardar", u["id"], prov, "desde administracion")
            self._json({"ok": True, "proveedores": oauth_estado_todos()})
            return

        if ruta == "/api/admin/invitaciones":
            """Códigos de invitación: crear, listar y borrar. Solo admin."""
            if not u or u.get("rol") != "admin":
                self._json({"ok": False, "error": "solo administración"}, 403)
                return
            accion = (cuerpo.get("accion") or "listar").strip()
            if accion == "crear":
                nota = str(cuerpo.get("nota") or "")[:80]
                try:
                    usos = max(1, min(int(cuerpo.get("usos") or 1), 50))
                except Exception:
                    usos = 1
                # El código se genera aquí, con el generador de secretos del
                # sistema: nada de "1234" ni de nada que se pueda adivinar.
                cod = secrets.token_hex(4).upper()
                _db(
                    "INSERT OR REPLACE INTO invitaciones "
                    "(codigo, creada, nota, usos_max, usos, ultimo_usuario) "
                    "VALUES (?,?,?,?,0,'')",
                    (cod, time.strftime("%Y-%m-%d %H:%M:%S"), nota, usos),
                )
                self._json({"ok": True, "codigo": cod, "usos_max": usos})
                return
            if accion == "revocar":
                cod = re.sub(
                    r"[^A-Za-z0-9]", "", str(cuerpo.get("codigo") or "")
                ).upper()
                if not cod:
                    self._json({"ok": False, "error": "falta_codigo"}, 400)
                    return
                _db("UPDATE invitaciones SET revocada=1 WHERE codigo=?", (cod,))
                self._json({"ok": True})
                return
            if accion == "borrar":
                cod = re.sub(
                    r"[^A-Za-z0-9]", "", str(cuerpo.get("codigo") or "")
                ).upper()
                if not cod:
                    self._json({"ok": False, "error": "falta_codigo"}, 400)
                    return
                _db("DELETE FROM invitaciones WHERE codigo=?", (cod,))
                self._json({"ok": True})
                return
            filas = _db("SELECT * FROM invitaciones ORDER BY creada DESC LIMIT 200")
            self._json(
                {
                    "ok": True,
                    "invitaciones": [dict(f) for f in filas],
                    "activo": bool(config_leer().get("registro_por_invitacion")),
                }
            )
            return

        if ruta == "/api/admin/config":
            if self._solo_admin(u, ruta):
                return
            cambios = {
                k: bool(cuerpo[k])
                for k in ("letras_internet", "registro_por_invitacion")
                if k in cuerpo
            }
            if cambios:
                config_guardar(cambios)
            self._json({"ok": True, "cfg": config_leer()})
            return

        if ruta == "/api/admin/usuario-editar":
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            # Nadie se queda sin administrador: si se edita a sí mismo y le
            # quita el rol, se rechaza (si no, se queda fuera de su panel).
            rol = cuerpo.get("rol")
            if rol is not None and rol not in _ROLES_VALIDOS:
                # Antes un rol desconocido se ignoraba en silencio: quien
                # administraba creía haber puesto «superusuario» y no pasaba
                # nada. Ahora se dice.
                self._json({"ok": False, "error": "rol desconocido: %s" % rol}, 400)
                return
            if rol in ("admin", "pro"):
                if cand["usuario"] == u["usuario"] and rol != "admin":
                    self._json(
                        {
                            "ok": False,
                            "error": "no puedes quitarte a ti mismo el rol de administrador",
                        },
                        400,
                    )
                    return
                cand["rol"] = rol
            # Panel familiar visible o no, para esta cuenta (Albert,
            # 02/12/2026: «un check de activado o no activado para que sea
            # visible por el usuario o no»).
            if cuerpo.get("panel_familiar") is not None:
                cand.setdefault("pref", {})["panel_familiar"] = bool(
                    cuerpo.get("panel_familiar")
                )
            modalidad = str(cuerpo.get("modalidad") or "").strip().lower()
            if modalidad in MODALIDADES_VALIDAS:
                # Cambiar de modalidad conserva TODO: cuenta, listas, datos.
                cand["modalidad"] = modalidad
                cand["pro"] = cand.get("rol") == "admin" or modalidad == "pro"
            if cuerpo.get("email") is not None:
                cand["email"] = (cuerpo.get("email") or "").strip().lower()[:200]
            _escribir_json(RUTA_USUARIOS, d)
            cambios = []
            if rol in ("admin", "pro"):
                cambios.append("rol=%s" % rol)
            if modalidad in MODALIDADES_VALIDAS:
                cambios.append("modalidad=%s" % modalidad)
            if cuerpo.get("email") is not None:
                cambios.append("correo")
            _auditar_admin(
                "usuario-editado",
                objetivo,
                u.get("usuario"),
                ", ".join(cambios) or "sin cambios",
            )
            self._json({"ok": True})
            return

        if ruta == "/api/admin/usuario-clave":
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            clave0 = secrets.token_urlsafe(10)
            sal = _salt()
            cand["sal"] = sal
            cand["hash"] = hash_clave(clave0, sal)
            cand["clave_cambiada"] = time.strftime("%Y-%m-%d %H:%M:%S")
            _escribir_json(RUTA_USUARIOS, d)
            enviado = False
            if cand.get("email"):
                enviado = enviar_correo(
                    cand["email"],
                    "Tu nueva clave de SoundDS",
                    "Se ha restablecido tu clave de SoundDS.\n\nUsuario: %s\nClave:   %s\n\nCámbiala al entrar."
                    % (cand["usuario"], clave0),
                )
            _auditar_admin(
                "usuario-clave",
                objetivo,
                u.get("usuario"),
                "clave restablecida" + (" y enviada por correo" if enviado else ""),
            )
            self._json({"ok": True, "clave_inicial": clave0, "correo_enviado": enviado})
            return

        if ruta == "/api/admin/usuario-borrar":
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            if objetivo == u["usuario"]:
                self._json(
                    {
                        "ok": False,
                        "error": "no puedes borrar tu propia cuenta desde aquí",
                    },
                    400,
                )
                return
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            d["usuarios"] = [x for x in d["usuarios"] if x["usuario"] != objetivo]
            _escribir_json(RUTA_USUARIOS, d)
            # Sus datos personales se van con él: favoritos, historial,
            # sesiones y listas. La biblioteca central NO se toca.
            _db("DELETE FROM favoritos WHERE usuario_id=?", (cand["id"],))
            _db("DELETE FROM historial WHERE usuario_id=?", (cand["id"],))
            _db("DELETE FROM listas WHERE usuario_id=?", (cand["id"],))
            self._json({"ok": True})
            return

        if ruta == "/api/admin/resembrar":
            if self._solo_admin(u, ruta):
                return
            sembrar_biblioteca()
            self._json({"ok": True})
            return

        # -------- subir música de verdad --------
        if ruta == "/api/admin/subir-audio":
            # El cuerpo se lee ANTES de cualquier rechazo: si se responde sin
            # haberlo leído, la conexión queda desincronizada y la petición
            # siguiente se lee como basura (comprobado con una subida real).
            datos = self._leer_bytes(MAX_AUDIO)
            if self._solo_admin(u, ruta):
                return
            q = parse_qs(urlparse(self.path).query)
            nombre = (q.get("nombre") or ["cancion.mp3"])[0]
            titulo = (q.get("titulo") or [os.path.splitext(nombre)[0]])[0]
            artista = (q.get("artista") or [""])[0]
            album = (q.get("album") or [""])[0]
            if not datos:
                self._json(
                    {"ok": False, "error": "no llegó el fichero o es demasiado grande"},
                    400,
                )
                return
            cid = "m_" + secrets.token_hex(6)
            archivo, err = guardar_audio(cid, nombre, datos)
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            genero = (q.get("genero") or [""])[0]
            # El año también se guarda: sin él no se puede saber de qué
            # década es una canción y el perfil musical se queda sin su eje
            # de décadas.
            anio = (q.get("anio") or [""])[0]
            _db(
                "INSERT OR REPLACE INTO canciones (id, titulo, artista, album, "
                "genero, anio, duracion, archivo, portada, anadido) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    cid,
                    titulo[:200],
                    artista[:200],
                    album[:200],
                    genero[:100],
                    anio[:8],
                    0,
                    archivo,
                    "",
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            self._json({"ok": True, "cancion": filas[0]})
            return

        if ruta == "/api/admin/subir-caratura":
            datos = self._leer_bytes(MAX_IMAGEN)
            if self._solo_admin(u, ruta):
                return
            q = parse_qs(urlparse(self.path).query)
            cid = (q.get("cancion") or [""])[0]
            nombre = (q.get("nombre") or ["caratula.jpg"])[0]
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            if not datos:
                self._json(
                    {"ok": False, "error": "no llegó la imagen o es demasiado grande"},
                    400,
                )
                return
            ruta_rel, err = guardar_caratura(cid, datos, nombre)
            if err:
                self._json({"ok": False, "error": err}, 400)
                return
            _db("UPDATE canciones SET portada=? WHERE id=?", (ruta_rel, cid))
            self._json({"ok": True, "portada": ruta_rel})
            return

        if ruta == "/api/admin/cancion-metadatos":
            if self._solo_admin(u, ruta):
                return
            cid = cuerpo.get("id")
            if not _db("SELECT id FROM canciones WHERE id=?", (cid,)):
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            cambios = []
            params = []
            for campo, clave in (
                ("titulo", "titulo"),
                ("artista", "artista"),
                ("album", "album"),
                ("portada", "portada"),
            ):
                if cuerpo.get(clave) is not None:
                    cambios.append(campo + "=?")
                    params.append(str(cuerpo[clave])[:200])
            if cuerpo.get("duracion") is not None:
                cambios.append("duracion=?")
                params.append(float(cuerpo.get("duracion") or 0))
            if cambios:
                params.append(cid)
                _db(
                    "UPDATE canciones SET " + ", ".join(cambios) + " WHERE id=?", params
                )
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            self._json({"ok": True, "cancion": filas[0]})
            return

        if ruta == "/api/admin/cancion-borrar":
            if self._solo_admin(u, ruta):
                return
            cid = cuerpo.get("id")
            filas = _db("SELECT * FROM canciones WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "canción no encontrada"}, 404)
                return
            borrar_archivo_musica(filas[0]["archivo"])
            borrar_archivo_musica(filas[0]["portada"])
            _db("DELETE FROM canciones WHERE id=?", (cid,))
            _db("DELETE FROM favoritos WHERE cancion_id=?", (cid,))
            _db("DELETE FROM lista_canciones WHERE cancion_id=?", (cid,))
            self._json({"ok": True})
            return

        if ruta == "/api/admin/detectar-musica":
            if self._solo_admin(u, ruta):
                return
            nuevas = detectar_musica_nueva()
            self._json({"ok": True, "nuevas": nuevas})
            return

        if ruta == "/api/admin/correo-masivo":
            """Escribe a un usuario, a varios concretos, a un segmento o a todos.

            El trabajo de verdad (a quién le llega, quién se queda fuera,
            límites, no repetir lo ya mandado, reintentos) está en
            `_ejecutar_campana`, que es el mismo que usan las campañas
            programadas: un solo camino, probado una vez.

            En modo simulación se recorre el camino entero pero no se toca el
            SMTP: así se puede probar sin proveedor decidido."""
            if self._solo_admin(u, ruta):
                return
            idioma_admin = (u.get("pref") or {}).get("idioma") or "es"
            cuadro = {
                "idioma_admin": idioma_admin,
                "a": cuerpo.get("a") or "todos",
                "usuarios": cuerpo.get("usuarios"),
                "segmento": cuerpo.get("segmento"),
                "asunto": cuerpo.get("asunto"),
                "cuerpo": cuerpo.get("cuerpo"),
                "plantilla": cuerpo.get("plantilla"),
                "idioma": cuerpo.get("idioma"),
                "remitente": cuerpo.get("remitente"),
                "simular": cuerpo.get("simular"),
                "forzar": cuerpo.get("forzar"),
                "admin": u.get("usuario") or "",
            }
            if cuadro["a"] == "uno":
                cuadro["usuarios"] = (cuerpo.get("usuario") or "").strip()
            res = _ejecutar_campana(cuadro)
            # 400 solo cuando algo FALLA. Una campaña de la que, con razón, se
            # quedó fuera el propio remitente no es un fallo: responde 200 con
            # cero envíos y la explicación.
            estado = 200 if res.get("ok") else 400
            self._json(res, estado)
            return

        if ruta == "/api/admin/correo-programar":
            """Deja una campaña para salir en una fecha con hora.

            No envía nada ahora: la guarda con estado «programada» y el hilo
            de campañas la manda cuando llegue el momento. Se puede cancelar
            mientras tanto (hasta que empieza a enviarse)."""
            if self._solo_admin(u, ruta):
                return
            idioma_admin = (u.get("pref") or {}).get("idioma") or "es"
            tx = _TEXTOS_ENVIO[idioma_admin if idioma_admin in ("es", "ca") else "es"]
            cuando = str(cuerpo.get("cuando") or "")[:16]
            if not _fecha_programada_valida(cuando):
                self._json({"ok": False, "error": tx["fechaInvalida"]}, 400)
                return
            asunto = (cuerpo.get("asunto") or "").strip()
            if not asunto:
                self._json({"ok": False, "error": tx["sinAsunto"]}, 400)
                return
            d = usuarios()
            ids = _destinatarios(
                d,
                cuerpo.get("a") or "todos",
                cuerpo.get("usuarios"),
                cuerpo.get("segmento"),
            )
            con_destino = [i for i in ids if i in {x["id"] for x in d["usuarios"]}]
            # Se comprueba AHORA que haya alguien a quien mandarlo: una campaña
            # sin destinatarios es un error, no una campaña que falla sola
            # madrugada.
            cuantos = 0
            for i in con_destino:
                x = {y["id"]: y for y in d["usuarios"]}.get(i)
                if x and (x.get("email") or "").strip() and not _correo_pref(x)["baja"]:
                    cuantos += 1
            if not cuantos:
                self._json({"ok": False, "error": tx["sinDestinatarios"]}, 400)
                return
            cid = "k_" + secrets.token_hex(6)
            _db(
                "INSERT INTO correo_campanas VALUES "
                "(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    cid,
                    "programada",
                    time.strftime("%Y-%m-%d %H:%M:%S"),  # creada
                    u.get("usuario") or "",  # creada_por
                    cuando + ":00",  # programada (fecha y hora)
                    "",  # enviada, al terminar
                    cuerpo.get("a") or "todos",
                    json.dumps(cuerpo.get("usuarios") or []),
                    json.dumps(_segmentos_validos(cuerpo.get("segmento"))),
                    asunto[:200],
                    (cuerpo.get("cuerpo") or "")[:4000],
                    str(cuerpo.get("plantilla") or "")[:20],
                    str(cuerpo.get("idioma") or "es")[:2],
                    str(cuerpo.get("remitente") or "SoundDS")[:60],
                    1 if cuerpo.get("simular") else 0,  # simular
                    0,  # forzar
                    cuantos,
                    0,
                    0,
                    0,
                    "",
                ),
            )  # destinatarios/enviados/
            # fallos/intentos/error
            self._json(
                {
                    "ok": True,
                    "campaña": _campaña_publica(
                        _db("SELECT * FROM correo_campanas WHERE id=?", (cid,))[0]
                    ),
                }
            )
            return

        if ruta == "/api/admin/campanas":
            if self.command == "GET":
                if self._solo_admin(u, ruta):
                    return
                filas = _db(
                    "SELECT * FROM correo_campanas ORDER BY creada DESC LIMIT 100"
                )
                self._json({"campañas": [_campaña_publica(c) for c in filas]})
                return
        if ruta == "/api/admin/campana-cancelar":
            """Cancela una campaña que todavía no ha salido."""
            if self._solo_admin(u, ruta):
                return
            cid = str(cuerpo.get("campaña") or "")
            filas = _db("SELECT * FROM correo_campanas WHERE id=?", (cid,))
            if not filas:
                self._json({"ok": False, "error": "campaña desconocida"}, 404)
                return
            if filas[0]["estado"] != "programada":
                # Ya está en marcha (o terminada): no se puede dar marcha
                # atrás sin dejar la historia a medias.
                self._json(
                    {
                        "ok": False,
                        "error": "ya no se puede cancelar",
                        "estado": filas[0]["estado"],
                    },
                    400,
                )
                return
            _db("UPDATE correo_campanas SET estado='cancelada' WHERE id=?", (cid,))
            self._json(
                {
                    "ok": True,
                    "campaña": _campaña_publica(
                        _db("SELECT * FROM correo_campanas WHERE id=?", (cid,))[0]
                    ),
                }
            )
            return

        if ruta == "/api/admin/envios":
            """Historial de los ultimos envios (reales y simulados)."""
            if self._solo_admin(u, ruta):
                return
            self._json({"ok": True, "envios": envios_leer(50)})
            return

        if ruta == "/api/admin/correo-previa":
            """Enseña el correo TAL CUAL quedaría, sin enviar nada a nadie.

            Compone el mensaje con el MISMO ayudante que el envío real (mismo
            nombre puesto, mismo pie con su enlace de baja, mismo estilo de
            plantilla) y devuelve el HTML que vería la persona en su programa
            de correo. Así se puede revisar antes de darle a «Enviar»."""
            if self._solo_admin(u, ruta):
                return
            a_quien = cuerpo.get("a") or "todos"
            # A quién se enseña: si se ha elegido a alguien concreto, a ese;
            # si es a todos, al propio administrador (su enlace de baja es el
            # que se ve, que es el que de verdad se usaría para él).
            destino = u
            if a_quien == "uno":
                objetivo = (cuerpo.get("usuario") or "").strip()
                d = usuarios()
                x = next(
                    (
                        p
                        for p in d["usuarios"]
                        if p["usuario"] == objetivo or p["id"] == objetivo
                    ),
                    None,
                )
                if x:
                    destino = x
            elif a_quien == "seleccionados":
                ids = cuerpo.get("usuarios") or []
                if ids:
                    d = usuarios()
                    x = next((p for p in d["usuarios"] if p["id"] == ids[0]), None)
                    if x:
                        destino = x
            asunto_tpl = (cuerpo.get("asunto") or "").strip() or "SoundDS"
            texto_tpl = cuerpo.get("cuerpo") or ""
            plantilla = str(cuerpo.get("plantilla") or "")[:20]
            idioma_correo = cuerpo.get("idioma") or "es"
            if idioma_correo not in ("es", "ca"):
                idioma_correo = "es"
            texto_uso = _quitar_novedades_tecnicas(texto_tpl, idioma_correo)[0]
            asunto, texto = _componer_correo(
                destino,
                asunto_tpl,
                texto_tpl,
                texto_uso,
                plantilla,
                idioma_correo,
                "https://soundds.duckdns.org",
            )
            tema = "vivo" if plantilla == "novedades" else "sereno"
            etiqueta = (_BOTON_CORREO.get(plantilla) or {}).get(idioma_correo, "")
            html = _html_aviso(texto, tema, etiqueta=etiqueta)
            self._json(
                {
                    "ok": True,
                    "asunto": asunto,
                    "texto": texto,
                    "html": html,
                    "para": destino.get("usuario"),
                }
            )
            return

        if ruta == "/api/admin/correo-bajas":
            """Quién no quiere recibir correos, para que el administrador sepa
            a quién se va a excluir y pueda reactivarlo."""
            if self._solo_admin(u, ruta):
                return
            d = usuarios()
            lista = []
            for x in d["usuarios"]:
                c = _correo_pref(x)
                if not c["baja"]:
                    continue
                lista.append(
                    {
                        "usuario": x["usuario"],
                        "email": (x.get("email") or "").strip(),
                        "cuando": c["cuando"],
                        "origen": c["origen"],
                        "reactivado": c["reactivado"],
                    }
                )
            self._json({"ok": True, "bajas": lista})
            return

        if ruta == "/api/admin/correo-reactivar":
            """Reactivar los avisos desde Administración."""
            if self._solo_admin(u, ruta):
                return
            objetivo = (cuerpo.get("usuario") or "").strip()
            d = usuarios()
            cand = next((x for x in d["usuarios"] if x["usuario"] == objetivo), None)
            if not cand:
                self._json({"ok": False, "error": "usuario no encontrado"}, 404)
                return
            _poner_correo_baja(cand, False, "admin", u.get("usuario") or "")
            self._json({"ok": True, "usuario": objetivo})
            return

        if ruta == "/api/admin/probar-correo":
            if self._solo_admin(u, ruta):
                return
            if not u.get("email"):
                self._json(
                    {"ok": False, "error": "el administrador no tiene correo"}, 400
                )
                return
            ok, motivo = enviar_correo_detallado(
                u["email"], "Prueba de SoundDS", "Correo de prueba desde SoundDS.\n"
            )
            self._json({"ok": ok, "error": motivo or None})
            return

        # ---- Estado general del sistema (administración amplia) ----
        if ruta == "/api/admin/estado":
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.memoria import MemoriaMusical

                mem_ok = True
                mem_err = None
            except Exception as e:
                mem_ok = False
                mem_err = str(e)[:200]
            d = usuarios()
            usuarios_lista = d.get("usuarios", [])
            admin_count = sum(1 for x in usuarios_lista if x.get("rol") == "admin")
            # Pro y Free son MODALIDADES distintas (no se confunden con el
            # rol). «Pro en prueba» es una cuenta con prueba activa.
            pro_count = sum(
                1
                for x in usuarios_lista
                if x.get("rol") != "admin" and _modalidad(x) == "pro"
            )
            free_count = sum(
                1
                for x in usuarios_lista
                if x.get("rol") != "admin" and _modalidad(x) == "free"
            )
            prueba_activa = sum(
                1
                for x in usuarios_lista
                if _prueba_estado(x) and _prueba_estado(x)["activa"]
            )
            prueba_por_vencer = sum(
                1
                for x in usuarios_lista
                if _prueba_estado(x)
                and _prueba_estado(x)["activa"]
                and _prueba_estado(x)["dias"] <= 5
            )
            free_bloqueados = sum(1 for x in usuarios_lista if _prueba_vencida(x))
            activos = sum(1 for x in usuarios_lista if x.get("estado") == "activo")
            bloqueados = sum(1 for x in usuarios_lista if x.get("estado") != "activo")
            self._json(
                {
                    "ok": True,
                    "sistema": {
                        "version": version(),
                        "usuarios_total": len(usuarios_lista),
                        "usuarios_admin": admin_count,
                        "usuarios_pro": pro_count,
                        "usuarios_free": free_count,
                        "usuarios_prueba_activa": prueba_activa,
                        "usuarios_prueba_por_vencer": prueba_por_vencer,
                        "usuarios_free_bloqueados": free_bloqueados,
                        "usuarios_activos": activos,
                        "usuarios_bloqueados": bloqueados,
                        "motor_memoria_ok": mem_ok,
                        "motor_memoria_error": mem_err,
                    },
                    "apis": {
                        "memoria": "/api/musica/memoria",
                        "graficas": "/api/musica/graficas",
                        "resumen_mensual": "/api/musica/resumen-mensual",
                        "resumen_anual": "/api/musica/resumen-anual",
                        "memoria_reiniciar": "/api/musica/memoria-reiniciar",
                        "estadisticas_globales": "/api/estadisticas-globales",
                    },
                }
            )
            return

        # ---- Recopilación de datos y eventos (administración amplia) ----
        if ruta == "/api/admin/datos":
            if self._solo_admin(u, ruta):
                return
            try:
                cur = _db("SELECT COUNT(*) as n FROM escucha_detalle")
                total_detalle = cur[0]["n"] if cur else 0
                cur = _db("SELECT COUNT(*) as n FROM escucha_eventos")
                total_eventos = cur[0]["n"] if cur else 0
                cur = _db("SELECT COUNT(*) as n FROM canciones")
                total_canciones = cur[0]["n"] if cur else 0
                cur = _db("SELECT COUNT(DISTINCT usuario_id) as n FROM escucha_detalle")
                usuarios_con_escucha = cur[0]["n"] if cur else 0
                cur = _db(
                    "SELECT tipo, COUNT(*) as n FROM escucha_detalle GROUP BY tipo"
                )
                por_tipo = {x["tipo"]: x["n"] for x in cur} if cur else {}
                cur = _db(
                    "SELECT COUNT(*) as n FROM escucha_detalle WHERE cuando > datetime('now','-7 days')"
                )
                eventos_semana = cur[0]["n"] if cur else 0
                self._json(
                    {
                        "ok": True,
                        "datos": {
                            "eventos_detalle_total": total_detalle,
                            "eventos_legado_total": total_eventos,
                            "canciones_registradas": total_canciones,
                            "usuarios_con_escucha": usuarios_con_escucha,
                            "eventos_ultima_semana": eventos_semana,
                            "eventos_por_tipo": por_tipo,
                            "persistencia": "SQLite (datos/soundds.db)",
                        },
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Estado del motor de memoria musical (administración amplia) ----
        if ruta == "/api/admin/memoria-estado":
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.memoria import MemoriaMusical

                d = usuarios()
                estado_usuarios = []
                for x in d.get("usuarios", []):
                    try:
                        mem = MemoriaMusical(_db).calcular(x["id"])
                        res = mem.get("resumen", {})
                        estado_usuarios.append(
                            {
                                "usuario": x.get("usuario"),
                                "rol": x.get("rol"),
                                "total_eventos": res.get("total_eventos", 0),
                                "total_minutos": res.get("total_minutos", 0),
                                "canciones_distintas": res.get(
                                    "canciones_distintas", 0
                                ),
                                "descubrimientos": res.get("descubrimientos", 0),
                            }
                        )
                    except Exception as e:
                        estado_usuarios.append(
                            {
                                "usuario": x.get("usuario"),
                                "rol": x.get("rol"),
                                "error": str(e)[:100],
                            }
                        )
                self._json(
                    {
                        "ok": True,
                        "motor": "MemoriaMusical",
                        "usuarios": estado_usuarios,
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        # ---- Estado de resúmenes y memoria (administración amplia) ----
        if ruta == "/api/admin/resumen-estado":
            if self._solo_admin(u, ruta):
                return
            try:
                from motor.memoria import MemoriaMusical

                d = usuarios()
                sin_datos = []
                con_datos = 0
                for x in d.get("usuarios", []):
                    try:
                        mem = MemoriaMusical(_db).calcular(x["id"])
                        res = mem.get("resumen", {})
                        if res.get("total_eventos", 0) > 0:
                            con_datos += 1
                        else:
                            sin_datos.append(x.get("usuario"))
                    except Exception:
                        sin_datos.append(x.get("usuario") + " (error de cálculo)")
                self._json(
                    {
                        "ok": True,
                        "resumen": {
                            "usuarios_con_datos": con_datos,
                            "usuarios_sin_datos": sin_datos,
                            "motor_memoria_disponible": True,
                        },
                    }
                )
            except Exception as e:
                self._json({"ok": False, "error": str(e)[:200]})
            return

        self._json({"ok": False, "error": "ruta desconocida"}, 404)


class Servidor(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


_CASA_NO_RESPONDE = [0.0]  # hasta cuándo no se vuelve a preguntar
_CASA_FALLOS = 0
_CASA_SIRVE_AUDIO = [0.0, False]  # [cuándo se comprobó, sirve /audio]
# 23/12/2026 (Albert): la Pi es la casa y lleva la domótica. Como mucho 3
# resoluciones a la vez hacia ella; el resto espera en cola con límite y,
# si no le toca en 12 s, sigue por la cadena de respaldo (SoundCloud…)
# en vez de tumbar la Pi con 50 peticiones simultáneas.
import threading as _threading_casa

_CASA_SEMAFORO = _threading_casa.BoundedSemaphore(3)
CASA_MAX_SIMULTANEAS = 3
CASA_ESPERA_COLA_SEGUNDOS = 12


def _casa_sirve_audio(url, token):
    """¿El resolvedor de casa sabe servir el audio él mismo (/audio)?

    Desde la v1.2 del resolvedor (22/12/2026) sí. Se comprueba en /salud
    y se recuerda 10 minutos: con una Pi vieja no se transforma nada y
    todo sigue como antes, sin romper el camino que ya funcionaba."""
    if time.time() - _CASA_SIRVE_AUDIO[0] < 600:
        return _CASA_SIRVE_AUDIO[1]
    sirve = False
    try:
        import urllib.request

        pet = urllib.request.Request(
            url.rstrip("/") + "/salud", headers={"X-Token": token}
        )
        with urllib.request.urlopen(pet, timeout=5) as f:
            d = json.loads(f.read().decode("utf-8", "replace"))
        partes = str(d.get("version") or "0").split(".")
        sirve = (int(partes[0]), int(partes[1] if len(partes) > 1 else 0)) >= (1, 2)
    except Exception:
        sirve = False
    _CASA_SIRVE_AUDIO[0] = time.time()
    _CASA_SIRVE_AUDIO[1] = sirve
    return sirve


def _preguntar_a_casa_sin_cola(ficha):
    """Le pide la dirección del audio al resolvedor de casa (el Mac).

    Devuelve el contrato de siempre o None si no contesta. Si no contesta NO
    se insiste: se apunta el fallo y no se vuelve a preguntar hasta dentro de
    un rato. Si no, con el Mac apagado cada canción se pasaría 40 segundos
    esperando una respuesta que no va a llegar (Albert, 07/12/2026)."""
    global _CASA_FALLOS
    cfg = config_leer()
    url = (cfg.get("resolvedor_casa_url") or "").strip()
    token = (cfg.get("resolvedor_casa_token") or "").strip()
    if not url or not token:
        return None
    ahora = time.time()
    if ahora < _CASA_NO_RESPONDE[0]:
        return None  # está dormido: no se molesta
    import urllib.request

    pet = urllib.request.Request(
        url.rstrip("/") + "/resolver",
        data=json.dumps({"ficha": ficha}).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Token": token},
    )
    try:
        with urllib.request.urlopen(pet, timeout=25) as f:
            r = json.loads(f.read().decode("utf-8", "replace"))
        if isinstance(r, dict) and r.get("ok"):
            _CASA_FALLOS = 0
            # 22/12/2026: la dirección que devuelve la casa viene firmada
            # para la IP de casa; pedida desde el VPS, googlevideo da 403
            # siempre. Si la casa sabe servir el audio (/audio, v1.2+), la
            # dirección que viaja es la de la casa y el proxy de audio la
            # pide por la tailnet con token: la fuente solo ve la IP
            # residencial. El token NO va en la dirección (lo pone el
            # proxy al pedirla), así no sale al cliente.
            destino = str(r.get("url") or "")
            if destino.startswith("https://") and _casa_sirve_audio(url, token):
                from urllib.parse import quote as _quote

                r = dict(r)
                r["url"] = (
                    url.rstrip("/") + "/audio?url=" + _quote(destino, safe="")
                )
                r["via_casa"] = True
            return r
    except Exception:
        pass
    # no ha contestado: dos fallos seguidos y se deja tranquilo 10 minutos
    _CASA_FALLOS += 1
    if _CASA_FALLOS >= 2:
        _CASA_NO_RESPONDE[0] = time.time() + 600
        _CASA_FALLOS = 0
    return None


def _preguntar_a_casa(ficha):
    """Como _preguntar_a_casa_sin_cola, pero con cola hacia la Pi.

    Máximo CASA_MAX_SIMULTANEAS resoluciones a la vez; quien no entra en
    CASA_ESPERA_COLA_SEGUNDOS devuelve None y la cadena de respaldo sigue
    por SoundCloud/archive.org. La domótica manda (23/12/2026)."""
    if not _CASA_SEMAFORO.acquire(timeout=CASA_ESPERA_COLA_SEGUNDOS):
        print("[casa] cola llena: se sigue por el respaldo sin tocar la Pi")
        return None
    try:
        return _preguntar_a_casa_sin_cola(ficha)
    finally:
        _CASA_SEMAFORO.release()


# El gancho está puesto SIEMPRE: dentro se mira si hay dirección y token, y
# si no hay devuelve None (la cadena sigue igual). Así, ponerlo en el panel
# surte efecto sin reiniciar el servidor (Albert, 06/12/2026).
fuentes.CASA_DISPONIBLE = _preguntar_a_casa


def main():
    puerto = 8901
    if len(sys.argv) > 1:
        try:
            puerto = int(sys.argv[1])
        except ValueError:
            print("puerto no válido: %r" % sys.argv[1])
            sys.exit(1)

    sembrar_biblioteca()
    sembrar_letras()
    _limpiar_titulos_guardados()  # adornos de publicación fuera de los títulos
    rellenar_calidad()  # bits y frecuencia reales de los ficheros
    # Género automático: el bucle de fondo rellena lo que falte (género,
    # álbum, portada, duración) sin que nadie lo pida en Admin.
    threading.Thread(target=_bucle_genero_auto, daemon=True).start()

    # Usuario administrador de primer arranque.
    #
    # Dos formas de crearlo, ambas sin que la clave viaje por ningún sitio
    # que no sea tu propio panel:
    #
    #   1. SOUNDDS_ADMIN_CLAVE puesta en las variables de entorno del
    #      contenedor: la clave es la TUYA, escrita por ti en el panel. El
    #      servidor nunca la imprime ni la registra. Es la forma recomendada
    #      para producción (y la que permite desplegar sin que nadie más que
    #      tú conozca la clave de administrador).
    #   2. Si no se pone esa variable, se genera una aleatoria y se muestra
    #      UNA sola vez por consola; después solo vive el hash.
    #
    # SOUNDDS_ADMIN_USUARIO (por omisión "admin") permite usar otro nombre
    # de usuario. La clave se puede cambiar desde la app al entrar.
    if not usuarios()["usuarios"]:
        admin_usuario = os.environ.get("SOUNDDS_ADMIN_USUARIO") or "admin"
        clave_puesta = os.environ.get("SOUNDDS_ADMIN_CLAVE") or ""
        if clave_puesta:
            clave = clave_puesta
            crear_usuario(admin_usuario, clave, "", rol="admin")
            print("=" * 62)
            print("  SoundDS — administrador creado con la clave de")
            print("  SOUNDDS_ADMIN_CLAVE (la del panel, no se muestra aquí).")
            print("  usuario: %s" % admin_usuario)
            print("  Ya puedes entrar y cambiarla desde la app.")
            print("=" * 62)
        else:
            clave = secrets.token_urlsafe(10)
            crear_usuario(admin_usuario, clave, "", rol="admin")
            print("=" * 62)
            print("  SoundDS — usuario administrador creado")
            print("  usuario: %s" % admin_usuario)
            print("  clave:   %s" % clave)
            print("  Guárdala: no se volverá a mostrar. Cámbiala al entrar.")
            print("=" * 62)

    Handler = partial(Manejador, directory=BASE)
    # Dirección de escucha. Por omisión 0.0.0.0 (todas las redes) para que
    # SoundDS también se alcance desde el móvil y el resto de aparatos de la
    # casa por la IP local del Mac, por ejemplo http://192.168.0.17:8901/.
    # Para volver a escuchar solo en este equipo: SOUNDDS_HOST=127.0.0.1.
    # AVISO DE SEGURIDAD: 0.0.0.0 deja SoundDS abierto a toda la red local.
    # La app sigue pidiendo usuario y contraseña, pero cualquiera en el mismo
    # Wi-Fi puede intentar entrar. En producción debería ir detrás de HTTPS.
    host = os.environ.get("SOUNDDS_HOST") or "0.0.0.0"

    # URL base pública para construir las URIs de callback de OAuth.
    # SOUNDDS_URL_BASE permite forzarla (producción: https://soundds.duckdns.org).
    # Si no se pone, se construye desde host/puerto (desarrollo local).
    url_base = os.environ.get("SOUNDDS_URL_BASE")
    if not url_base:
        proto = "https" if host not in ("0.0.0.0", "127.0.0.1", "localhost") else "http"
        url_base = "%s://%s:%d" % (proto, host, puerto)

    # Inicializar autenticación externa (Google y Microsoft).
    # No falla si no hay credenciales: los adaptadores simplemente no están
    # configurados y el acceso tradicional sigue funcionando.
    inicializar_auth_externo(url_base)

    # El hilo de campañas: manda los correos que quedaron programados. Es
    # de mentira (daemon) y no comparte nada con las peticiones: si nadie ha
    # programado nada, se limita a mirar la tabla y dormir.
    try:
        cada = float(os.environ.get("SOUNDDS_CAMPANAS_CADA") or 20)
        _hilo_campanas = threading.Thread(
            target=_gestionar_campanas, args=(threading.Event(), cada), daemon=True
        )
        _hilo_campanas.start()
    except Exception:
        pass

    print("SoundDS escuchando en http://%s:%d" % (host, puerto))
    Servidor((host, puerto), Handler).serve_forever()


def _cerrar_ordenado(sig, _h):
    """Cierre ordenado.

    OuiHeberg (Pterodactyl) envía SIGTERM al parar el contenedor. Los datos ya
    se guardan en cada operación (SQLite con commit y JSON con os.replace), así
    que no hay nada que perder, pero conviene salir sin dejar medias peticiones
    colgadas."""
    print("[SoundDS] señal %s recibida: cerrando." % sig)
    sys.exit(0)


if __name__ == "__main__":
    import signal

    signal.signal(signal.SIGTERM, _cerrar_ordenado)
    main()
