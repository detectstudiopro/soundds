# Autenticación con Google y Microsoft — SoundDS

## Resumen

SoundDS soporta inicio de sesión con **Google** y **Microsoft Entra ID** además del
sistema tradicional de usuario/contraseña. La integración es **coherente y
compartida**: ambos proveedores usan un núcleo común de autenticación externa
(OAuth 2.0 / OpenID Connect) y el mismo sistema de vinculación de identidades,
sesiones (`soundds_sesion`), permisos y datos de usuario.

La autenticación tradicional **sigue funcionando igual**: no se elimina ni se
sustituye.

---

## 1. Arquitectura

### Núcleo compartido (`motor/auth_externo.py`)

Provee la lógica común a todos los proveedores:

* **Almacén de estados y nonces** (`AlmacenEstados`): estado OAuth aleatorio por
  cada intento de autorización (anti-CSRF) y nonce de un solo uso
  (anti-repetición). Guardados en SQLite con expiración (10 min).
* **Gestor de identidades externas** (`GestorIdentidades`): vincula el
  identificador estable de cada proveedor (`sub` de Google, `oid` de Microsoft)
  con una cuenta SoundDS. Tabla `auth_identidades_externas` con unicidad de
  `(proveedor, id_externo)`.
* **Núcleo de auth externa** (`NucleoAuthExterno`): genera URLs de autorización,
  procesa callbacks, valida estado/nonce, crea o vincula cuentas SoundDS, crea
  la sesión `soundds_sesion` y registra auditoría.

### Adaptadores de proveedor

* `motor/auth_google.py` — Google Identity / OAuth 2.0 + OIDC.
* `motor/auth_microsoft.py` — Microsoft Identity Platform / Entra ID.

Cada adaptador define su propia URL de autorización, endpoint de token y
validación de token ID, pero delega en el núcleo común para el estado, el nonce,
la vinculación y la creación de sesión.

### Servidor (`servidor.py`)

Endpoints públicos (sin sesión):

| Endpoint | Método | Descripción |
|---|---|---|
| `/api/auth/google/iniciar` | GET | Devuelve la URL de autorización de Google |
| `/api/auth/google/callback` | GET | Callback de Google: intercambia código, valida token, crea sesión, redirige |
| `/api/auth/microsoft/iniciar` | GET | Devuelve la URL de autorización de Microsoft |
| `/api/auth/microsoft/callback` | GET | Callback de Microsoft: igual que Google |

Endpoints que requieren sesión:

| Endpoint | Método | Descripción |
|---|---|---|
| `/api/auth/metodos` | GET | Lista los proveedores externos vinculados a la cuenta |
| `/api/auth/vincular` | POST | Vincula una identidad externa a la cuenta actual |
| `/api/auth/desvincular` | POST | Desvincula una identidad externa |

### Modelo de vinculación (una sola cuenta por persona)

1. Un usuario se registra con usuario y contraseña tradicional.
2. Puede vincular Google o Microsoft a esa misma cuenta desde su perfil.
3. Puede entrar con cualquiera de los métodos vinculados.
4. Si entra con una identidad externa cuyo correo coincide con una cuenta
   existente, **no se vincula automáticamente**: se requiere vinculación
   explícita desde la cuenta ya autenticada (evita suplantaciones).
5. Si la identidad externa ya está vinculada, inicia sesión directamente en la
   cuenta SoundDS correspondiente.
6. El usuario puede consultar y gestionar sus métodos vinculados desde su
   cuenta.

No se usa únicamente el correo como identificador permanente: se usa el
identificador estable del proveedor (`sub` de Google, `oid` de Microsoft).

---

## 2. Funcionamiento de Google

### Flujo

1. El usuario pulsa «Continuar con Google» en la pantalla de acceso.
2. El frontend consulta `/api/auth/google/iniciar`, que devuelve la URL de
   autorización de Google (con estado y nonce generados por el servidor).
3. El navegador se redirige a Google. El usuario consiente y Google redirige de
   vuelta a `/api/auth/google/callback` con `code` y `state`.
4. El servidor intercambia el `code` por tokens en el endpoint de token de
   Google.
5. Valida el `id_token` con el endpoint público `tokeninfo` de Google (verifica
   firma, issuer, audience, expiración).
6. Obtiene `sub` (identificador estable) y correo.
7. Si el `sub` ya está vinculado → entra en esa cuenta. Si el correo coincide
   con una cuenta existente pero no vinculado → pide vinculación explícita.
   Si no existe → crea cuenta nueva vinculada a Google.
8. Crea la sesión `soundds_sesion` y redirige a la app.

### Alcances

Solo `openid email profile`: lo mínimo para identificar al usuario. No se
solicita acceso a datos de Google.

### Validación criptográfica

El `id_token` se valida mediante el endpoint `tokeninfo` de Google, que
verifica la firma criptográfica, el issuer (`accounts.google.com`), la
audience (`GOOGLE_CLIENT_ID`) y la expiración.

---

## 3. Funcionamiento de Microsoft

### Flujo

Idéntico al de Google, pero contra Microsoft Identity Platform:

1. El usuario pulsa «Continuar con Microsoft».
2. El frontend consulta `/api/auth/microsoft/iniciar`.
3. Redirige a `login.microsoftonline.com` (tenant configurado o `common`).
4. Microsoft redirige al callback con `code` y `state`.
5. Intercambia el `code` por tokens.
6. Valida el `id_token` criptográricamente con las claves públicas JWKS de
   Microsoft (firma RS256/EC256), verificando issuer, audience, expiración y
   nonce.
7. Obtiene `oid` (identificador estable) y correo.
8. Misma lógica de vinculación que Google.

### Tipos de cuenta

Por defecto se aceptan cuentas del tenant configurado en `MICROSOFT_TENANT_ID`.
Si no se configura, se usa `common` (cuentas personales de Microsoft).

### Alcances

Solo `openid email profile`. No se solicita acceso a Microsoft Graph.

### Validación criptográfica

Se descargan las claves públicas JWKS del tenant (`discovery/v2.0/keys`) y se
valida la firma del JWT con la biblioteca `cryptography` del sistema
(RS256 o ES256 según el `alg` del encabezado).

---

## 4. Variables de entorno

| Variable | Descripción | Obligatoria |
|---|---|---|
| `GOOGLE_CLIENT_ID` | ID de cliente de Google Cloud Console | Sí (para Google) |
| `GOOGLE_CLIENT_SECRET` | Secreto de cliente de Google | Sí (para Google) |
| `MICROSOFT_CLIENT_ID` | ID de cliente (aplicación) de Entra ID | Sí (para Microsoft) |
| `MICROSOFT_CLIENT_SECRET` | Secreto de cliente de Entra ID | Sí (para Microsoft) |
| `MICROSOFT_TENANT_ID` | ID de tenant (o `common` para personales) | No (por defecto `common`) |
| `SOUNDDS_URL_BASE` | URL base pública para callbacks | No (se infiere si no se pone) |

**No incluyas credenciales reales en el código ni en el repositorio.** Si
faltan las credenciales de un proveedor, el servidor arranca normalmente y ese
proveedor simplemente no está disponible; el acceso tradicional sigue
funcionando.

Ejemplo de archivo `.env` (sin secretos reales):

```env
GOOGLE_CLIENT_ID=TU_CLIENT_ID_DE_GOOGLE
GOOGLE_CLIENT_SECRET=TU_CLIENT_SECRET_DE_GOOGLE
MICROSOFT_CLIENT_ID=TU_CLIENT_ID_DE_MICROSOFT
MICROSOFT_CLIENT_SECRET=TU_CLIENT_SECRET_DE_MICROSOFT
MICROSOFT_TENANT_ID=common
SOUNDDS_URL_BASE=https://soundds.duckdns.org
```

---

## 5. Callbacks y URIs definitivas

| Entorno | URL base | Callback Google | Callback Microsoft |
|---|---|---|---|
| Producción | `https://soundds.duckdns.org` | `https://soundds.duckdns.org/api/auth/google/callback` | `https://soundds.duckdns.org/api/auth/microsoft/callback` |
| Desarrollo | `http://127.0.0.1:8901` | `http://127.0.0.1:8901/api/auth/google/callback` | `http://127.0.0.1:8901/api/auth/microsoft/callback` |
| Validación local | `http://127.0.0.1:8951` | `http://127.0.0.1:8951/api/auth/google/callback` | `http://127.0.0.1:8951/api/auth/microsoft/callback` |
| Validación local (red) | `http://192.168.0.17:8951` | `http://192.168.0.17:8951/api/auth/google/callback` | `http://192.168.0.17:8951/api/auth/microsoft/callback` |

**URIs de redirección** (a introducir en cada portal): las de la columna
«Callback» de arriba, una por entorno que se vaya a usar.

**Orígenes JavaScript autorizados**: no son necesarios para este flujo, ya que
la autorización se hace mediante redirección del servidor (no flujo implícito
desde el navegador).

No uses callbacks estimados: deben coincidir exactamente con los endpoints
implementados (`/api/auth/google/callback` y `/api/auth/microsoft/callback`).

---

## 6. Configuración en Google Cloud Console

1. Ir a [Google Cloud Console](https://console.cloud.google.com/) → APIs y
   servicios → Credenciales.
2. Crear credenciales → ID de cliente de OAuth 2.0 → Tipo: Aplicación web.
3. Nombre: «SoundDS».
4. URIs de redirección autorizadas: añadir los callbacks de Google de la tabla
   anterior (producción y/o desarrollo según se necesite).
5. Copiar el **ID de cliente** a `GOOGLE_CLIENT_ID` y el **Secreto del cliente**
   a `GOOGLE_CLIENT_SECRET`.
6. No hace falta habilitar APIs adicionales (solo OpenID Connect).

---

## 7. Configuración en Microsoft Entra ID

1. Ir a [Microsoft Entra ID](https://entra.microsoft.com/) → Registros de
   aplicación → Nuevo registro.
2. Nombre: «SoundDS».
3. Tipos de cuenta soportados: elegir según `MICROSOFT_TENANT_ID`
   (solo este directorio organizacional, o cualquier directorio organizacional +
   cuentas personales Microsoft para `common`).
4. URI de redirección: Plataforma Web, añadir los callbacks de Microsoft de la
   tabla anterior.
5. Copiar el **ID de cliente (aplicación)** a `MICROSOFT_CLIENT_ID`.
6. En Certificados y secretos → Nuevo secreto de cliente: copiar el valor a
   `MICROSOFT_CLIENT_SECRET`.
7. Si se usa un tenant concreto, poner su ID de directorio (tenant) en
   `MICROSOFT_TENANT_ID`; si no, dejar `common`.

No hace falta añadir permisos de Microsoft Graph (solo se usa OpenID Connect).

---

## 8. Base de datos y migraciones

Se añaden dos tablas al archivo SQLite existente `datos/soundds.db`:

```sql
CREATE TABLE IF NOT EXISTS auth_estados (
  estado TEXT PRIMARY KEY, proveedor TEXT NOT NULL,
  creado_en REAL NOT NULL, expira_en REAL NOT NULL, usado INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS auth_nonces (
  nonce TEXT PRIMARY KEY, proveedor TEXT NOT NULL,
  creado_en REAL NOT NULL, expira_en REAL NOT NULL, usado INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS auth_identidades_externas (
  id TEXT PRIMARY KEY, proveedor TEXT NOT NULL, id_externo TEXT NOT NULL,
  email TEXT, usuario_id TEXT NOT NULL, creado_en REAL NOT NULL,
  UNIQUE(proveedor, id_externo)
);
```

La migración es **aditiva e idempotente**: se ejecuta en `_init()` de cada
clase y solo crea lo que falta. No se pierden usuarios, sesiones ni datos
familiares. Los permisos y roles existentes permanecen intactos.

---

## 9. Seguridad

* Cookies `soundds_sesion`: `HttpOnly`, `SameSite=Lax`, `Max-Age=30 días`. En
  producción debe añadirse `Secure` (HTTPS).
* Estado OAuth aleatorio por intento, de un solo uso y con expiración (anti-CSRF).
* Nonce de un solo uso en el token ID (anti-repetición).
* Validación criptográfica de tokens (Google: `tokeninfo`; Microsoft: JWKS +
  `cryptography`).
* No se vincula automáticamente por correo coincidente: evita suplantación de
  cuentas existentes.
* No se registran tokens ni secretos en la auditoría.
* Las respuestas de error no revelan si existe una cuenta.
* Las credenciales OAuth solo viven en variables de entorno, nunca en el código.
* El servidor arranca sin credenciales OAuth: solo el acceso tradicional está
  disponible.

---

## 10. Qué queda pendiente para activar los accesos reales

1. Obtener credenciales reales de Google Cloud Console y Microsoft Entra ID.
2. Configurarlas como variables de entorno (`GOOGLE_CLIENT_ID`,
   `GOOGLE_CLIENT_SECRET`, `MICROSOFT_CLIENT_ID`,
   `MICROSOFT_CLIENT_SECRET`, opcionalmente `MICROSOFT_TENANT_ID`).
3. Registrar las URIs de callback exactas (tabla de la sección 5) en cada
   portal.
4. En producción, asegurar que SoundDS va detrás de HTTPS y que la cookie usa
   `Secure`.
5. Probar el flujo completo con cuentas reales de Google y Microsoft.

Sin los pasos 1-3, los botones no se muestran en la pantalla de acceso y el
acceso tradicional sigue siendo el único método disponible.
