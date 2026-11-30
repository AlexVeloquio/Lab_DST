# sOFIa · Equipo 4 · LabDST ITESO

**Integrantes** — Juan Mauricio Serna Gómez, Alejandro Rodríguez Veloquio, Francisco Uriel Padilla Pedroza y Diego Rosales Rojas.

sOFIa es una superficie cinética interactiva que interpreta gestos de la mano frente a una cámara y orienta paneles hexagonales con dos ejes por módulo. El prototipo de la entrega tiene siete módulos físicos. El artículo documenta el montaje modular, la calibración, las pruebas de banco y un modelo de trayectoria correspondiente al diseño original de 16 módulos.

## Estructura del repositorio

| Ruta | Contenido |
| --- | --- |
| [`Equipo 4 - cuarto corte/`](Equipo%204%20-%20cuarto%20corte/) | Paquete del artículo: LaTeX, bibliografía, figuras, PDF compilado y carta de respuesta. |
| [`algorithms/`](Equipo%204%20-%20cuarto%20corte/algorithms/) del corte 4 | Análisis de mediciones, simulaciones Python/MATLAB y sketches de banco para calibración, movimiento y RS-485. |
| [`cads/`](Equipo%204%20-%20cuarto%20corte/cads/) del corte 4 | Piezas y ensambles de SolidWorks y archivos STL/3MF de la base y soporte. |
| [`documents/mediciones_corte4/`](Equipo%204%20-%20cuarto%20corte/documents/mediciones_corte4/) | CSV de calibración, corriente, watchdog, enlace RS-485, visión y reemplazo modular. La BOM preliminar está en el paper. |
| [`esp32/`](esp32/) y [`Pruebas_conexion/`](Pruebas_conexion/) | Firmware principal PlatformIO para `esp32dev` (ESP32 clásico) y prueba separada de servos. |
| [`pc/`](pc/), [`herramientas/`](herramientas/) y [`pruebas/`](pruebas/) | Interfaz, detección de manos y gestos, comunicación, diagnósticos y pruebas. |
| [`evidencias/`](evidencias/) y [`docs/`](docs/) | Capturas, resultados y documentación técnica e histórica. |

## Reproducir el artículo

El [PDF compilado](Equipo%204%20-%20cuarto%20corte/Equipo%204%20-%20cuarto%20corte.pdf), la [fuente LaTeX](Equipo%204%20-%20cuarto%20corte/Equipo%204%20-%20cuarto%20corte.tex), la [bibliografía](Equipo%204%20-%20cuarto%20corte/bibliography.bib) y las [figuras](Equipo%204%20-%20cuarto%20corte/figures/) se conservan juntos. Desde la raíz, con una distribución LaTeX y `latexmk` instalados:

```powershell
Push-Location 'Equipo 4 - cuarto corte'
latexmk -pdf 'Equipo 4 - cuarto corte.tex'
Pop-Location
```

Con Python 3.10 o 3.11, desde un entorno virtual activo:

```powershell
python -m pip install "numpy<2" matplotlib
Push-Location 'Equipo 4 - cuarto corte'
python algorithms/analyze_measurements.py
python algorithms/microtest_firmware_limits.py
python algorithms/microtest_target_plane_sweep.py
Pop-Location
```

El primer script recalcula los indicadores a partir de los CSV y actualiza `documents/mediciones_corte4/resultados_para_latex.txt`. Los microtests reproducen la trayectoria virtual del paper y verifican sus límites; el replay actualiza archivos en `figures/`. Para repetir los ensayos físicos, consulta el [protocolo de mediciones del cuarto corte](Equipo%204%20-%20cuarto%20corte/documents/PROTOCOLO_MEDICIONES_CORTE4.md). Los resultados de esa campaña corresponden a su configuración de banco.

## Ejecutar la interfaz y el firmware principal

Instala Python 3.10 o 3.11, PlatformIO y usa una cámara para probar la percepción. Desde la raíz del repositorio en Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
pio run -d esp32
python pc/gui.py --com COM7
```

En PlatformIO, abre `esp32/` y carga el firmware al conectar la placa. Sustituye `COM7` por el puerto USB que tenga asignado. La conexión activa de esta GUI usa USB a 115200 baudios. Las variantes Bluetooth y RS-485 del repositorio corresponden a referencias o pruebas separadas en `docs/referencias/` y en los algoritmos del corte 4.

```powershell
python pruebas/test_module_link.py
python pruebas/test_offline.py
python pruebas/evaluacion.py --help
python pruebas/metricas.py --help
```

### Centro del módulo

1. Conecta por USB y consulta `STATUS`. `ARM` habilita el módulo en el cero eléctrico del firmware.
2. Comprueba la referencia mecánica con movimientos pequeños, esperando a que termine cada uno. Los botones Q1/Q2 desplazan ±5° respecto al centro actual.
3. Con el módulo habilitado y detenido, pulsa **Guardar centro** y confirma visualmente. La GUI lee la consigna de `STATUS` y la guarda sin mover el módulo.
4. **Volver al centro** envía un `MOVE` a esa pareja de ángulos. Las cinco posturas usan esa referencia para sus desplazamientos.
5. La GUI conserva los centros en `config/centros.json` en la PC. Al reconectar, recupera el perfil y espera autorización de movimiento.

Las consignas son posiciones ordenadas. Los centros eléctricos de referencia son 1675 y 1780 µs. Si cambias la calibración del firmware, revisa la referencia antes de guardar el centro de nuevo. El perfil se asocia con VID, PID y número de serie USB; en placas que comparten la serie `0001`, comprueba la referencia antes de intercambiar módulos.

## Esquemas y evidencias

- [Esquema de electrónica del corte 4](Equipo%204%20-%20cuarto%20corte/figures/Schematic.jpeg) y [protocolo Modbus RTU sobre RS-485](Equipo%204%20-%20cuarto%20corte/documents/Protocolo_Modbus_RTU_RS485.pdf).
- [Capturas de la interfaz](evidencias/figuras/).
- [Videos de demostración y evidencias de sOFIa en Google Drive](https://drive.google.com/drive/folders/13BuiBT7ddx3ezF-zYym62JSMNjnPRt5M?usp=sharing).
