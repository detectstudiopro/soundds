# Buenos días 🌅 — la 4.0.0 está SUBIDA (falta tu reinicio)

## Qué hay que hacer (2 minutos)

1. **Reinicia el contenedor** de SoundDS (como siempre).
2. Entra en **Experience** y toca uno de los dos botones nuevos:

| Botón | Qué escribirá | Qué debe pasar |
|---|---|---|
| **Estoy apagado, súbeme el ánimo** | la frase ya escrita | cola con TU música, de la más suave a la más alegre, y debajo un texto que dice por qué (*«Lo he escogido con mimo: 5 canciones… · «X» — la has escuchado 6 veces»*) |
| **Estoy nervioso, cita importante** | la frase ya escrita | cola zen, sin subidones, con su explicación |

También puedes escribir la frase a mano, en español o en catalán
(*estic apagat, anima'm* / *estic nerviosa, tinc una cita important*).

## Lo que promete la 4.0.0

- **Entiende cómo estás sin IA** (diccionario local es+ca) → contesta al instante
- **Te dice por qué con números de verdad**: veces que has escuchado esa canción, género medido. Nada inventado
- **También trae música de fuera** parecida a la tuya cuando queda hueco (comunidad, Deezer, tus artistas), diciendo de dónde viene
- **Pocos datos**: te dice *«Aún no has escuchado mucha música en SoundDS, pero creo que puedo ayudarte con esto; ya me dirás qué te parece»* y te propone igualmente lo que hay
- **Todo en català i español** (incluido el texto de los botones)

## Si algo no cuadra

Escríbelo tal cual lo viste (pantalla y texto) y lo arreglo con prueba real.

## Nota honesta

La app no guarda los BPM (los mide el móvil en vivo), así que el «subir/bajar
la energía» se ordena por el **género real** de cada canción (pop/rock arriba,
clásica/ambient/jazz abajo). Es una regla fija y probada, no un dato inventado.

## Lo que dio de sí la noche (para que confíes en el paquete)

| Hallazgo | Qué era |
|---|---|
| Un fallo REAL en la notificación | hacía fallar los controles del coche (Android Auto / pantalla de bloqueo). Lo cazó la suite completa y está arreglado |
| Un texto sin traducir | la opción «Automático» de la notificación no tenía texto en catalán. Ya lo tiene |
| Un test que mentía | el del voto para saltar exigía el código en una sola línea. Corregido |
| El paquete podía salir incompleto | la lista de ficheros era fija; ahora el script de subida NO sube si falta un fichero nuevo |
