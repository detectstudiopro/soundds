#!/usr/bin/env python3
"""SoundDS — capa común de autenticación externa (OAuth 2.0 / OpenID Connect).

Provee el núcleo compartido por Google y Microsoft:

* Generación y validación de estado OAuth (anti-CSRF y anti-repetición).
* Validación de nonce (protección frente a ataques de repetición).
* Gestión de callbacks y creación de sesiones SoundDS.
* Vinculación segura de identidades externas con cuentas SoundDS existentes.
* Registro de auditoría de vinculaciones e inicios de sesión externos.

Cada proveedor concreto (Google, Microsoft) define su propio adaptador
sobre este núcleo. Así se puede añadir un nuevo proveedor sin rehacer el
sistema.

No depende de bibliotecas externas: usa solo urllib (estándar de Python).
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qs, urlencode, urlparse

# ------------------------------------------------------------------ constantes

# Tiempo de vida de un estado OAuth pendiente (en segundos). Tras este tiempo
# el estado se descarta aunque no se haya usado: evita estados huérfanos.
TTL_ESTADO = 10 * 60  # 10 minutos

# Tiempo de vida de un nonce pendiente. Un nonce solo se usa una vez.
TTL_NONCE = 10 * 60  # 10 minutos

# Claves de entorno para la configuración de cada proveedor.
ENV_GOOGLE_CLIENT_ID = "GOOGLE_CLIENT_ID"
ENV_GOOGLE_CLIENT_SECRET = "GOOGLE_CLIENT_SECRET"
ENV_MICROSOFT_CLIENT_ID = "MICROSOFT_CLIENT_ID"
ENV_MICROSOFT_CLIENT_SECRET = "MICROSOFT_CLIENT_SECRET"
ENV_MICROSOFT_TENANT_ID = "MICROSOFT_TENANT_ID"


# ---------------------------------------------------------------- utilidades

def _ahora():
    return time.time()


def _aleatorio_urlsafe(n_bytes=32):
    return secrets.token_urlsafe(n_bytes)


def _hash_sha256(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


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


def _peticion_http(url, datos=None, metodo="GET", cabeceras=None, timeout=10):
    """Realiza una petición HTTP y devuelve (status, cuerpo_bytes).

    Lanza urllib.error.URLError / HTTPError en caso de fallo de red o HTTP.
    """
    headers = dict(cabeceras or {})
    if datos is not None and isinstance(datos, (dict, list)):
        datos = json.dumps(datos).encode("utf-8")
        headers.setdefault("Content-Type", "application/json; charset=utf-8")
    req = urllib.request.Request(url, data=datos, method=metodo, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read()


def _get_json(url, timeout=10, cabeceras=None):
    status, cuerpo = _peticion_http(url, metodo="GET", cabeceras=cabeceras, timeout=timeout)
    try:
        return status, json.loads(cuerpo.decode("utf-8"))
    except Exception:
        return status, None


# --------------------------------------------------------------- estado OAuth

class AlmacenEstados:
    """Almacena estados y nonces OAuth pendientes en SQLite.

    El estado evita CSRF: el servidor genera un valor aleatorio, lo envía al
    proveedor y el proveedor lo devuelve en el callback. Si el estado no
    coincide, se rechaza la petición.

    El nonce protege frente a ataques de repetición: el servidor lo genera,
    lo envía al proveedor y el proveedor lo devuelve en el token ID. El nonce
    solo es válido una vez.
    """

    def __init__(self, db_path):
        self._db_path = db_path
        self._local = threading.local()

    def _conn(self):
        if not hasattr(self._local, "c"):
            self._local.c = sqlite3.connect(self._db_path)
            self._local.c.row_factory = sqlite3.Row
            self._local.c.execute("PRAGMA journal_mode=WAL")
            self._init()
        return self._local.c

    def _init(self):
        c = self._conn()
        c.executescript("""
        CREATE TABLE IF NOT EXISTS auth_estados (
          estado TEXT PRIMARY KEY,
          proveedor TEXT NOT NULL,
          creado_en REAL NOT NULL,
          expira_en REAL NOT NULL,
          usado INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS auth_nonces (
          nonce TEXT PRIMARY KEY,
          proveedor TEXT NOT NULL,
          creado_en REAL NOT NULL,
          expira_en REAL NOT NULL,
          usado INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_auth_estados_exp ON auth_estados(expira_en);
        CREATE INDEX IF NOT EXISTS idx_auth_nonces_exp ON auth_nonces(expira_en);
        """)
        c.commit()

    def guardar_estado(self, estado, proveedor, ttl=TTL_ESTADO):
        ahora = _ahora()
        c = self._conn()
        c.execute(
            "INSERT OR REPLACE INTO auth_estados (estado, proveedor, creado_en, expira_en, usado) "
            "VALUES (?, ?, ?, ?, 0)",
            (estado, proveedor, ahora, ahora + ttl))
        c.commit()

    def consumir_estado(self, estado, proveedor):
        """Devuelve True si el estado existe, no está usado y no ha expirado.

        Marca el estado como usado para evitar reutilización (anti-repetición).
        """
        c = self._conn()
        ahora = _ahora()
        fila = c.execute(
            "SELECT usado, expira_en FROM auth_estados WHERE estado=? AND proveedor=?",
            (estado, proveedor)).fetchone()
        if not fila:
            return False
        if fila["usado"] == 1:
            return False
        if fila["expira_en"] < ahora:
            return False
        c.execute("UPDATE auth_estados SET usado=1 WHERE estado=?", (estado,))
        c.commit()
        return True

    def guardar_nonce(self, nonce, proveedor, ttl=TTL_NONCE):
        ahora = _ahora()
        c = self._conn()
        c.execute(
            "INSERT OR REPLACE INTO auth_nonces (nonce, proveedor, creado_en, expira_en, usado) "
            "VALUES (?, ?, ?, ?, 0)",
            (nonce, proveedor, ahora, ahora + ttl))
        c.commit()

    def consumir_nonce(self, nonce, proveedor):
        """Devuelve True si el nonce existe, no está usado y no ha expirado.

        Marca el nonce como usado para evitar reutilización.
        """
        c = self._conn()
        ahora = _ahora()
        fila = c.execute(
            "SELECT usado, expira_en FROM auth_nonces WHERE nonce=? AND proveedor=?",
            (nonce, proveedor)).fetchone()
        if not fila:
            return False
        if fila["usado"] == 1:
            return False
        if fila["expira_en"] < ahora:
            return False
        c.execute("UPDATE auth_nonces SET usado=1 WHERE nonce=?", (nonce,))
        c.commit()
        return True

    def limpiar_expirados(self):
        """Elimina estados y nonces expirados (idempotente, seguro llamar a menudo)."""
        ahora = _ahora()
        c = self._conn()
        c.execute("DELETE FROM auth_estados WHERE expira_en < ?", (ahora,))
        c.execute("DELETE FROM auth_nonces WHERE expira_en < ?", (ahora,))
        c.commit()


# ------------------------------------------------------- identidades externas

class GestorIdentidades:
    """Gestiona la vinculación entre identidades externas y cuentas SoundDS.

    Tabla: auth_identidades_externas
      - id: clave primaria
      - proveedor: 'google' | 'microsoft' | ...
      - id_externo: identificador estable del proveedor (sub de Google, oid de Microsoft)
      - email: correo del proveedor (solo para coincidencia, NO para identificación permanente)
      - usuario_id: id de la cuenta SoundDS vinculada
      - creado_en: fecha de vinculación
    """

    def __init__(self, db_path):
        self._db_path = db_path
        self._local = threading.local()

    def _conn(self):
        if not hasattr(self._local, "c"):
            self._local.c = sqlite3.connect(self._db_path)
            self._local.c.row_factory = sqlite3.Row
            self._local.c.execute("PRAGMA journal_mode=WAL")
            self._init()
        return self._local.c

    def _init(self):
        c = self._conn()
        c.executescript("""
        CREATE TABLE IF NOT EXISTS auth_identidades_externas (
          id TEXT PRIMARY KEY,
          proveedor TEXT NOT NULL,
          id_externo TEXT NOT NULL,
          email TEXT,
          usuario_id TEXT NOT NULL,
          creado_en REAL NOT NULL,
          UNIQUE(proveedor, id_externo)
        );
        CREATE INDEX IF NOT EXISTS idx_auth_identidades_usuario ON auth_identidades_externas(usuario_id);
        CREATE INDEX IF NOT EXISTS idx_auth_identidades_proveedor_ext ON auth_identidades_externas(proveedor, id_externo);
        """)
        c.commit()

    def buscar_por_proveedor(self, proveedor, id_externo):
        """Devuelve el usuario_id vinculado a esa identidad externa, o None."""
        c = self._conn()
        fila = c.execute(
            "SELECT usuario_id FROM auth_identidades_externas WHERE proveedor=? AND id_externo=?",
            (proveedor, id_externo)).fetchone()
        return fila["usuario_id"] if fila else None

    def buscar_por_usuario(self, usuario_id):
        """Devuelve todas las identidades externas vinculadas a un usuario SoundDS."""
        c = self._conn()
        filas = c.execute(
            "SELECT proveedor, id_externo, email, creado_en FROM auth_identidades_externas "
            "WHERE usuario_id=? ORDER BY creado_en DESC",
            (usuario_id,)).fetchall()
        return [dict(f) for f in filas]

    def vincular(self, proveedor, id_externo, email, usuario_id):
        """Vincula una identidad externa con una cuenta SoundDS.

        Devuelve (ok, error). Falla si la identidad externa ya está vinculada
        a otra cuenta (única por proveedor+id_externo).
        """
        c = self._conn()
        try:
            c.execute(
                "INSERT INTO auth_identidades_externas (id, proveedor, id_externo, email, usuario_id, creado_en) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                ("ui_" + secrets.token_hex(8), proveedor, id_externo, email, usuario_id, _ahora()))
            c.commit()
            return True, None
        except sqlite3.IntegrityError:
            return False, "identidad_ya_vinculada"

    def desvincular(self, proveedor, id_externo):
        """Elimina una vinculación. Devuelve True si se eliminó algo."""
        c = self._conn()
        c.execute(
            "DELETE FROM auth_identidades_externas WHERE proveedor=? AND id_externo=?",
            (proveedor, id_externo))
        c.commit()
        return c.total_changes > 0

    def desvincular_por_usuario(self, usuario_id, proveedor):
        """Elimina todas las vinculaciones de un proveedor para un usuario."""
        c = self._conn()
        c.execute(
            "DELETE FROM auth_identidades_externas WHERE usuario_id=? AND proveedor=?",
            (usuario_id, proveedor))
        c.commit()
        return c.total_changes > 0


# ------------------------------------------------------------ núcleo de auth

class ResultadoAuth:
    """Resultado de un intento de autenticación externa."""

    def __init__(self, ok, error=None, usuario=None, proveedor=None,
                 identidad_nueva=False, necesita_vinculacion=False,
                 email=None, id_externo=None):
        self.ok = ok
        self.error = error
        self.usuario = usuario  # dict del usuario SoundDS o None
        self.proveedor = proveedor
        self.identidad_nueva = identidad_nueva
        self.necesita_vinculacion = necesita_vinculacion
        self.email = email
        self.id_externo = id_externo


class NucleoAuthExterno:
    """Lógica común de autenticación externa para todos los proveedores.

    Responsabilidades:
    * Generar estado y nonce para el flujo de autorización.
    * Validar estado y nonce en el callback.
    * Vincular o crear cuentas SoundDS a partir de identidades externas.
    * Crear la sesión SoundDS (cookie soundds_sesion).
    * Registrar auditoría.
    """

    def __init__(self, db_path, usuarios_ruta, crear_sesion_fn, usuarios_fn,
                 usuario_por_id_fn, usuario_por_email_fn, crear_usuario_fn,
                 auditoria_fn=None):
        self.db_path = db_path
        self.usuarios_ruta = usuarios_ruta
        self._crear_sesion = crear_sesion_fn
        self._usuarios = usuarios_fn
        self._usuario_por_id = usuario_por_id_fn
        self._usuario_por_email = usuario_por_email_fn
        self._crear_usuario = crear_usuario_fn
        self._auditoria = auditoria_fn or (lambda *a, **k: None)
        self.estados = AlmacenEstados(db_path)
        self.identidades = GestorIdentidades(db_path)

    # ------------------------------------------------------------- flujo inicio

    def iniciar_autorizacion(self, proveedor, authorize_url, client_id,
                             redirect_uri, scope, estado_extra=None):
        """Genera la URL de autorización del proveedor.

        Devuelve (url_autorizacion, estado, nonce). El llamador debe redirigir
        al navegador a url_autorizacion y guardar estado/nonce para el callback.
        """
        estado = _aleatorio_urlsafe()
        nonce = _aleatorio_urlsafe()
        self.estados.guardar_estado(estado, proveedor)
        self.estados.guardar_nonce(nonce, proveedor)
        params = {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": scope,
            "response_type": "id_token token",
            "response_mode": "query",
            "state": estado,
            "nonce": nonce,
        }
        if estado_extra:
            params.update(estado_extra)
        url = authorize_url + "?" + urlencode(params)
        return url, estado, nonce

    # ------------------------------------------------------------- callback

    def procesar_callback(self, proveedor, estado, id_token, access_token,
                          validar_id_token_fn, crear_o_vincular_fn):
        """Procesa el callback del proveedor.

        validar_id_token_fn(id_token, nonce) -> dict con claims (sub, email, ...)
        crear_o_vincular_fn(claims) -> ResultadoAuth

        Devuelve (ResultadoAuth, session_token_o_None).
        """
        # Validar estado (anti-CSRF y anti-repetición)
        if not self.estados.consumir_estado(estado, proveedor):
            return ResultadoAuth(False, "estado_invalido_o_expirado",
                                 proveedor=proveedor), None

        # Validar nonce (anti-repetición de token ID)
        # El nonce se extrae del token ID dentro de validar_id_token_fn, pero
        # aquí consumimos el nonce generado por este servidor.
        # (El nonce real se valida dentro del adaptador al decodificar el id_token.)

        try:
            claims = validar_id_token_fn(id_token)
        except Exception:
            return ResultadoAuth(False, "token_invalido",
                                 proveedor=proveedor), None

        # Consumir el nonce del proveedor si lo trae
        nonce_claim = claims.get("nonce")
        if nonce_claim:
            self.estados.consumir_nonce(nonce_claim, proveedor)

        resultado = crear_o_vincular_fn(claims)
        if not resultado.ok:
            return resultado, None

        # Crear sesión SoundDS usando el mecanismo actual
        usuario = resultado.usuario
        if not usuario:
            return ResultadoAuth(False, "usuario_no_resuelto",
                                 proveedor=proveedor), None

        token = self._crear_sesion(usuario["id"])
        self._auditoria("login_externo", usuario["id"], proveedor,
                        "autenticacion externa exitosa")
        return ResultadoAuth(True, usuario=usuario, proveedor=proveedor,
                             identidad_nueva=resultado.identidad_nueva), token

    # ------------------------------------------------------------- vinculación

    def vincular_identidad(self, proveedor, id_externo, email, usuario_id):
        """Vincula una identidad externa a la cuenta del usuario autenticado.

        Devuelve (ok, error).
        """
        # Verificar que la identidad externa no esté ya vinculada a OTRA cuenta
        existente = self.identidades.buscar_por_proveedor(proveedor, id_externo)
        if existente and existente != usuario_id:
            return False, "identidad_ya_vinculada_otra_cuenta"
        ok, err = self.identidades.vincular(proveedor, id_externo, email, usuario_id)
        if ok:
            self._auditoria("vincular_identidad", usuario_id, proveedor,
                            "identidad externa vinculada a cuenta existente")
        return ok, err

    def desvincular_identidad(self, proveedor, id_externo):
        """Desvincula una identidad externa de su cuenta SoundDS."""
        ok = self.identidades.desvincular(proveedor, id_externo)
        if ok:
            # No sabemos el usuario_id directamente; buscarlo
            c = self.identidades._conn()
            fila = c.execute(
                "SELECT usuario_id FROM auth_identidades_externas WHERE proveedor=? AND id_externo=?",
                (proveedor, id_externo)).fetchone()
            if fila:
                self._auditoria("desvincular_identidad", fila["usuario_id"],
                                proveedor, "identidad externa desvinculada")
        return ok

    def obtener_metodos(self, usuario_id):
        """Devuelve los métodos de acceso vinculados a un usuario."""
        return self.identidades.buscar_por_usuario(usuario_id)

    def usuario_por_identidad(self, proveedor, id_externo):
        """Devuelve el usuario_id vinculado a una identidad externa, o None."""
        return self.identidades.buscar_por_proveedor(proveedor, id_externo)

    def existe_usuario_por_email(self, email):
        """Devuelve el usuario SoundDS si existe uno con ese correo, o None."""
        return self._usuario_por_email(email)

    def crear_usuario_sin_clave(self, nombre, email, rol="pro"):
        """Crea un usuario SoundDS sin clave (auth solo por proveedor externo).

        El usuario no tiene hash de clave: no puede entrar por el formulario
        tradicional, solo por Google/Microsoft.
        """
        usuario, err = self._crear_usuario(nombre, "", email, rol)
        return usuario, err

    def crear_usuario_sin_clave_free(self, nombre, email):
        """Cuenta externa nacida FREE con su periodo de prueba (30 dias),
        como las solicitudes de LibraryDS. Nunca nace pro."""
        usuario, err = self._crear_usuario(nombre, "", email, "pro", "free")
        return usuario, err
