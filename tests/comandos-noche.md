# Comandos de la noche — copiar y pegar

Todo se ejecuta desde `/Users/albertruiz/MusicDetectStudio/soundds`.

## 1. Comprobar que nada está roto de sintaxis

```
cd /Users/albertruiz/MusicDetectStudio/soundds && python3 tests/verificar_noche.py
```

## 2. Relevar el servidor de prueba (con el código nuevo)

```
cd /Users/albertruiz/MusicDetectStudio/soundds && bash simulador/parar-pruebas.sh && bash simulador/levantar-pruebas.sh
```

## 3. Verificar el motor de hitos (Bloque 7)

```
cd /Users/albertruiz/MusicDetectStudio/soundds && python3 -m unittest tests.test_hitos 2>&1 | grep -E "^(FAIL|ERROR):|^Ran|^OK|^FAILED"
```

## 4. Verificar el importador con el fichero real de Albert

```
cd /Users/albertruiz/MusicDetectStudio/soundds && python3 -m unittest tests.test_importar_archivo 2>&1 | grep -E "^(FAIL|ERROR):|^Ran|^OK|^FAILED"
```

## 5. Verificar las fichas de artista/álbum (Bloque 1 de la misión anterior)

```
cd /Users/albertruiz/MusicDetectStudio/soundds && python3 -m unittest tests.test_fichas_artista_album 2>&1 | grep -E "^(FAIL|ERROR):|^Ran|^OK|^FAILED"
```

## 6. Verificar la lógica de la cola (velocidad, tono, muestras)

```
cd /Users/albertruiz/MusicDetectStudio/soundds && node tests/test_cola.js 2>&1 | tail -3
```

## 7. SMTP: login y comprobación con la clave enmascarada

```
cd /Users/albertruiz/MusicDetectStudio/soundds && curl -s -c /tmp/c.txt -X POST http://127.0.0.1:8951/api/entrar -H 'Content-Type: application/json' -d '{"usuario":"admin","clave":"PruebaLocal-2026"}' > /dev/null; echo "--- SMTP ---"; curl -s -b /tmp/c.txt http://127.0.0.1:8951/api/admin/smtp; echo; echo "--- conexion sin enviar ---"; curl -s -b /tmp/c.txt -X POST http://127.0.0.1:8951/api/admin/smtp-probar; echo
```

## 8. Suite completa (regresión de todo)

```
cd /Users/albertruiz/MusicDetectStudio/soundds && python3 -m unittest tests.test_servidor 2>&1 | grep -E "^(FAIL|ERROR):|^Ran|^OK|^FAILED"
```