# SoundDS en Android: pantalla bloqueada y Android Auto

Investigación del 22/11/2026. Objetivo: explicar por qué en iPhone funciona
y en Android se corta al bloquear la pantalla, y qué se puede hacer sin
romper CarPlay ni gastar dinero.

## 1. Qué hace hoy SoundDS (verificado en el código)

| Componente | Estado |
|---|---|
| Elemento de audio | `<audio id="audio">` con una **URL normal** (`/musica/…` o `/api/audio-remoto` con rangos). No es un blob ni un stream inventado: es lo que mejor trata Android. |
| Service Worker (`sw.js`) | **No interviene en el audio**: `/musica/`, `/api/` y los `.mp3` van siempre por red. No puede ser la causa del corte. |
| Al bloquear/ocultar la página | Solo **guarda el progreso** (`guardarProgreso`). **No pausa** el audio. |
| Controles del sistema | `publicarMediaSession()` publica título, artista, álbum, carátula, estado y posición, y registra play, pause, **stop** y **seekto** (añadidos hoy), más anterior/siguiente o los ±10 s según la preferencia de cada cuenta. |
| CarPlay (iOS) | Funciona. **No se ha tocado nada de iOS**: los cambios de esta tarea son añadidos (`stop`, `seekto`) que iOS ignora si no los usa. |

Prueba que lo cubre: `tests/test_media_session.js` (13 comprobaciones)
ejecuta `publicarMediaSession` de verdad y comprueba cada handler.

## 2. Por qué se corta en Android al bloquear la pantalla

La app web hace lo correcto; lo que queda fuera de su alcance:

1. **El sistema, no la página.** Cuando la pantalla se apaga, Android puede
   suspender la pestaña de Chrome (congelación para ahorrar memoria/batería).
   Una pestaña con audio en reproducción está protegida, pero si el buffer se
   agota porque la **red también se suspende** (Doze), la reproducción se para
   aunque la página siga viva. No hay forma de evitarlo desde la web sin un
   `WakeLock`, y el encargo prohíbe usarlo como sustituto de una arquitectura
   correcta.
2. **Optimizaciones de batería del fabricante** (Xiaomi, Samsung, Huawei…)
   matan Chrome en segundo plano. Depende del teléfono, no de SoundDS.
3. **Si se ha salido de Chrome** (deslizado de las apps recientes), se corta:
   es el comportamiento esperado.

**Conclusión del objetivo A**: la arquitectura web es la correcta y se ha
completado (stopyseekto). No se puede *garantizar* desde la web que ninguna
configuración de batería de un fabricante concreto no mate la pestaña; eso
solo se garantiza con una app nativa que use un servicio en primer plano.

## 3. Android Auto: por qué hace falta un componente nativo

Android Auto **no admite aplicaciones web**. Exige una app Android con
`MediaBrowserService` (Android Media3) que el coche descubra y controle. El
mensaje «Chrome no permite conectarse conduciendo» es la política de Google:
los navegadores no pueden ser apps de Android Auto.

Requisitos oficiales (documentación de Android Auto para apps de audio):
- `MediaLibraryService`/`MediaBrowserService` con un `MediaBrowserService`
  que exponga un árbol navegable (listas, cola).
- `PlaybackState` correcto (PLAYING/PAUSED, posición, velocidad).
- Notificación multimedia con el contenido del coche (título, artista,
  carátula) y acciones.
- Servicio en **primer plano** mientras suena: es lo que mantiene la
  reproducción con la pantalla bloqueada de forma garantizada.

## 4. Arquitectura mínima que se propone (sin construir aún)

Un único módulo Android, **nada de app completa**:

```
soundds-android/          (proyecto Gradle, Kotlin, Media3)
  ├─ reproductor/         MediaSessionService + MediaBrowserService
  │                        · árbol: «Raíz → Listas de SoundDS → Canciones»
  │                        · cola y PlaybackState
  │                        · servicio en primer plano (notificación del coche)
  ├─ red/                 cliente del backend actual de SoundDS
  │                        · inicio de sesión con el token de sesión
  │                        · /api/listas, /api/lista, /api/mis-datos
  │                        · audio: /musica/… y /api/audio-remoto?url=…
  └─ ui/                  mínima (lista de reproducción y controles)
```

**No duplica nada**: usuarios, listas, biblioteca, historial y memoria
siguen en SoundDS; el componente Android es un *mando* que habla con el
mismo backend.

**Estado**: **diseñado, no construido.** Este Mac no tiene el SDK de Android
(`gradle`, `sdkmanager`, `adb` y `~/Library/Android/sdk` no existen; sí hay
`java`/`javac`), así que no se puede compilar ni verificar aquí. Escribir un
proyecto que no se puede construir sería código muerto: se deja el diseño y
el contrato de API listos para construirlo donde haya SDK.

## 5. Contrato de API que necesita el componente (todo existe ya)

| Llamada | Para qué |
|---|---|
| `POST /api/entrar` (usuario/clave) | token de sesión del componente |
| `GET /api/listas` | el árbol del coche |
| `GET /api/lista?id=…` | las canciones de una lista |
| `GET /api/mis-datos` | perfiles y preferencias |
| `/musica/<archivo>` y `/api/audio-remoto?url=…` | el audio, con rangos |
| `POST /api/historial` | que el historial sea el mismo |

Falta solo decidir cómo viaja el token en el componente (cookie de sesión o
cabecera), que es una decisión de implementación, no de arquitectura.

## 6. Qué se ha cambiado hoy (y no toca CarPlay)

- `js/app.js`: `publicarMediaSession` registra además **`stop`** y
  **`seekto`** (Android). iOS ignora lo que no usa.
- `tests/test_media_session.js`: 13 comprobaciones reales de los handlers.

## 7. Sesión de validación física (para cuando haya teléfono y coche)

Orden, para hacerla **una sola vez**, con el móvil y el coche:

1. Instalar SoundDS como PWA («Añadir a pantalla de inicio») y abrirla.
2. Reproducir una canción **de casa** (`/musica/…`) y bloquear la pantalla:
   ¿sigue sonando? ¿salen los controles al encender?
3. Repetir con una canción **de internet** (stream con rangos).
4. Esperar 5 y 15 minutos con la pantalla apagada: ¿llega al final la canción?
5. Desde los controles: pausar, reanudar, anterior, siguiente, mover la barra.
6. Conectar Android Auto: ¿aparece SoundDS? **Hoy NO aparecerá** (no hay
   componente nativo); anotar el mensaje exacto.
7. Comprobar que al terminar, el historial y Experience se han guardado.

## 8. Recuperación

Cambios de esta tarea: `js/app.js` (dos handlers) y pruebas. Se revierten
con la copia `soundds-bloque10-0.24.12-20261122.tar.gz`.
