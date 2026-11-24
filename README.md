# Lab DST — sOFIa

## Carpetas
- `pc/`: GUI, reconocimiento, procesamiento y modelos.
- `esp32/`: firmware USB SOFIA_TRACK1; Bluetooth desactivado en la version actual.
- `herramientas/`: diagnóstico, prueba ping/pong por COM y simulador UDP.
- `pruebas/`: pruebas automáticas, evaluación y métricas.
- `evidencias/`: resultados y figuras existentes.
- `docs/`: documentación y referencias anteriores.

## Ejecutar desde Lab_DST con el entorno activado
```powershell
python pc/gui.py --com COM7
python pruebas/test_module_link.py
python pruebas/test_offline.py
python pruebas/evaluacion.py --help
python pruebas/metricas.py --help
```

La conexion activa de la GUI es solo USB. La lista de puertos filtra los adaptadores USB presentes. Los scripts antiguos de Bluetooth quedan como referencia y no forman parte de este flujo.

### Centro del modulo
1. Conectar USB y consultar STATUS. ARM habilita en el cero electrico del firmware; no calibra ni vuelve al centro guardado de la PC.
2. Tras comprobar mecanicamente la referencia, usar movimientos pequenos y esperar a que termine cada uno. q1/q2 de la GUI son desplazamientos de +/-5 grados respecto al centro actual.
3. Con el modulo habilitado y detenido, pulsar Guardar centro y confirmar visualmente. Se lee STATUS de nuevo y se guarda su consigna; no se envia movimiento.
4. Volver al centro envia MOVE con la pareja guardada. Las cinco posturas usan desplazamientos respecto a ella y terminan en esa referencia.
5. El centro se conserva en config/centros.json y se recarga al abrir la aplicacion. No se mueve ni habilita automaticamente al reconectar.

Los valores son consignas, no posiciones medidas. Los centros electricos 1675/1780 us siguen en el firmware. Cambiar la calibracion del firmware requiere revisar y volver a guardar la referencia. El guardado es en la PC, no en la memoria de la ESP32.
El perfil se asocia a VID/PID/numero de serie USB. Algunas placas clonadas comparten el numero 0001: antes de intercambiar modulos hay que comprobar su referencia y usar identificadores fisicos propios; este flujo se esta probando con un modulo.
No se han verificado movimientos fisicos ni calibracion. El firmware USB se compila, pero no se carga automaticamente.

Abrir esp32/ como proyecto PlatformIO para compilar/cargar src/main.cpp.
El workspace ya apunta a esta copia local. El proyecto original en Documentos se conserva como respaldo y no se usa desde el workspace.

La documentación en docs/ conserva referencias históricas a rutas y transportes antiguos; para ejecutar usar los comandos de este README.
Los __pycache__ existentes se conservaron. app.py sigue en pc/ porque evaluación utiliza su clase de cámara.
