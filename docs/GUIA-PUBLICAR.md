# Guía para publicar SoundDS (1.0.0)

Todo está preparado. Esta guía son **los pasos que solo puedes hacer tú**, en
orden, con el comando exacto de cada uno. Ninguno cuesta dinero.

**Estado actual:** la copia pública ya está hecha en `/tmp/soundds-publico`
(3,7 MB, 174 ficheros). Lo que NO está dentro, a propósito: tus datos, el
audio con derechos de autor, los procedimientos de despliegue de tu servidor,
los paquetes viejos y las copias de seguridad.

---

## Paso 1 — Crear la cuenta y el repositorio en GitHub (5 min)

1. Entra en <https://github.com> y créate una cuenta si no la tienes. Gratis.
2. Arriba a la derecha, el **+** → **New repository**.
3. Rellénalo así:

| Campo | Qué poner |
|---|---|
| Repository name | `soundds` |
| Description | `Aplicación de música para la familia: biblioteca, listas, karaoke con puntuación y escuchar juntos. Gratis y sin cuentas en la nube.` |
| Visibility | **Public** (para que la vea todo el mundo) |
| Initialize | **Nada marcado** (ni README, ni licencia, ni .gitignore: ya los tenemos) |

4. Pulsa **Create repository**. Te saldrá una página vacía con unas
   instrucciones: no hagas caso de lo que pone, usa los comandos de abajo.

## Paso 2 — Decirle a tu Mac quién eres (2 min)

Git necesita saber con qué nombre firma los cambios. Solo se hace una vez:

```bash
git config --global user.name "Albert Ruiz"
git config --global user.email "tu-correo@ejemplo.com"
```

Para que no te pida la contraseña de GitHub cada vez, lo más cómodo hoy es un
*token*:

1. GitHub → tu foto → **Settings** → **Developer settings** → **Personal
   access tokens** → **Tokens (classic)** → **Generate new token (classic)**.
2. Marca solo el permiso **`repo`**.
3. Cópialo: es una tira larga que empieza por `ghp_`. **Guárdalo**, solo se
   muestra una vez.

## Paso 3 — Subir el código (1 min)

```bash
cd /tmp/soundds-publico
git init -b main
git add -A
git commit -m "SoundDS 1.0.0: aplicación de música para la familia"
git branch -M main
git remote add origin https://github.com/detectstudiopro/soundds.git
git push -u origin main
```

Cuando pida usuario: tu usuario de GitHub. Cuando pida contraseña: **pega el
token**, no tu contraseña (GitHub ya no acepta contraseñas).

## Paso 4 — Comprobar que ha subido bien (1 min)

Entra en `https://github.com/detectstudiopro/soundds` y mira que:

- Se ve el **README en castellano**, y arriba el enlace al catalán.
- Hay **174 ficheros** y pesa sobre 3,7 MB.
- **NO** hay ninguna carpeta `datos/`, `audio/` ni `despliegue/`.

Si ves algo de eso, para y me lo dices antes de seguir.

## Paso 5 — Que GitHub lo presente bien (5 min)

En la página del repo, arriba a la derecha, la rueda de **Settings** del repo
(no la de tu cuenta):

1. **General → Features**: marca *Issues* y *Discussions*. Desmarca *Wikis* y
   *Projects* si no los vas a usar.
2. **General → Topics** (a la derecha del todo): añade estas etiquetas, que
   son las que la gente busca:

   `music-player` `pwa` `karaoke` `python` `javascript` `sqlite` `self-hosted`
   `offline-first` `spanish` `catalan` `family` `open-source` `mit-license`

3. **General → Social preview**: sube una imagen de 1280×640. Si no tienes
   ninguna, dímelo y te la preparo.

## Cómo se publican las mejoras de ahora en adelante

**Un solo mando.** Cada vez que cambiemos algo en el código:

```bash
bash despliegue/publicar-en-github.sh
```

Ese mando, por dentro:

1. copia a la carpeta pública solo lo que se puede ver (nada de `datos/`,
   `audio/`, `despliegue/` ni `docs/`);
2. **revisa que no se haya colado nada privado**, y si se cuela, para y no
   publica nada;
3. hace el commit con la versión de `version.txt` y lo sube a GitHub.

Antes de usarlo hay que haber subido la versión (`version.txt`), que es lo que
da nombre al commit.

**La copia pública vive en `~/MusicDetectStudio/soundds-publico`**, fuera del
árbol de trabajo: así no se empaqueta al desplegar y no se mezcla con lo
privado. Su `.git` está conectado a GitHub y **nunca se borra** (el script lo
protege).

## Cosas que NO se publican, a propósito

| Carpeta | Por qué |
|---|---|
| `datos/` | usuarios, claves, historial y letras reales |
| `audio/` | música real con derechos de autor |
| `despliegue/` | procedimientos de subida a tu servidor |
| `docs/` | notas internas de trabajo |
| `motor/yt_dlp/` | yt-dlp empaquetado, se instala con `pip` |

## Si algo sale mal

| Problema | Solución |
|---|---|
| `remote origin already exists` | `git remote set-url origin https://github.com/detectstudiopro/soundds.git` |
| pide contraseña y no acepta la tuya | es normal: pega el **token**, no la contraseña |
| subió algo que no debía | dímelo: se borra el commit y se vuelve a subir. Rápido. |
| `git push` se queda colgado | vuelve a intentarlo; si sigue, hay proxy o token caducado |

## Después, cuando quieras

- **Añadir una imagen de portada** para el repo (te la preparo).
- **Poner la app en otro servidor** público de verdad, con página de entrada
  propia: eso ya tiene costes y temas legales, va aparte.
- **Responder a la gente** que abra *Issues*: se contesta desde la web de
  GitHub, no hace falta nada más.

---

*Preparado el 30 de noviembre de 2026, con la versión 1.0.0.*