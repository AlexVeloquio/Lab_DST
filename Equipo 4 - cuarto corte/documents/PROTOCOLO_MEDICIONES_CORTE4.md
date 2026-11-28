# Protocolo de mediciones — Corte 4 (Equipo 4, SOFIA)

Procedimientos con los que se obtuvieron los datos de las Tablas XI y XII y de las Secciones IV-B y IV-C del artículo. Los datos crudos están en `documents/mediciones_corte4/`, y `python algorithms/analyze_measurements.py` calcula todos los valores reportados (media ± DE muestral y n). Además, los guarda en `resultados_para_latex.txt`.

## 1. Calibración angular (R4.2) — `calibracion_angulos.csv`
- Tres servos MG90S sin montar (S1, S2, S3). Transportador impreso de 360° con resolución de 1° y referencia fija pegada a la mesa.
- Pulsos de 900, 1425 y 1950 µs (nominal 0°, 45° y 90°), comandados con `SOFIA_Calibrar_Centro.ino`. Antes de cada lectura, el servo se lleva a otra posición y se regresa al pulso.
- Se hacen tres repeticiones por punto, para un total de 27 lecturas.

## 2. Ventana de velocidad (R4.2) — `ventana_velocidad.csv`
- Con Ts = 20 ms, se comanda 0 → 90° a 340.91, 444.55 y 600 deg/s, tres veces cada uno, y se lee el ángulo final alcanzado.

## 3. Corriente (R4.2) — `corriente.csv`
- Multímetro digital en serie con el riel de 5 V de servos, escala de 10 A.
- Lecturas: 1 servo en movimiento (5), 2 servos en movimiento (5) y bloqueo breve de 1 servo (< 2 s, con límite de corriente en la fuente) (3).

## 4. Watchdog ante pérdida de enlace (R3.1) — `watchdog.csv`
- Firmware: `SOFIA_Trapezoidal_Watchdog_Prototipo.ino` (timeout de 1500 ms).
- El ESP32 se alimenta también por J3 (+5V_LOGICA), para que al desconectar el USB solo se pierda el enlace.
- `python algorithms/watchdog_test_host.py <puerto>` envía ARM, CIRCLE y PING cada 500 ms.
- Video a 240 fps. Se mide del cuadro en que el conector sale al último cuadro con movimiento. Cinco repeticiones; tras cada una, `STATUS` debe indicar `timeout=1` y exigir ARM.

## 5. Enlace RS-485 del diseño (R3.2) — `rs485_enlace.csv`
- Dos ESP32 de 38 pines cableados como la Fig. 5: GPIO26→DI, RO→74LVC1G17 (3.3 V)→GPIO27, GPIO25→DE+/RE con pull-down de 10 k, MAX485 a 5 V, y 1.5 m de par trenzado.
- Esclavo: `SOFIA_Trapezoidal_Corregido.ino` (NODE_ID 1). Maestro: `SOFIA_RS485_Maestro_Prueba.ino`, que envía 100 tramas `@1 STATUS`.
- El nivel alto en GPIO27 se mide con multímetro.
- Referencia: la práctica de Modbus del curso usó ESP32-C3, MAX485 a 5 V y RO directo al GPIO, sin búfer.

## 6. Reconocimiento de gestos (R4.2) — `gestos.csv`, `metricas_vision.csv`
- `app.py --metricas metricas_vision.csv`. Un participante hace 20 intentos de cada uno de los cinco gestos, y un observador anota cada intento como `correct`, `missed` o `wrong`.
- Se cuentan los eventos falsos en 2 min sin gestos. El tiempo de lazo se toma de la columna `latencia_ms`.

## 7. Base impresa y MR1 (R4.1) — `mr1.csv`, `datos_generales.csv`
- Una base BDif1 en PLA (capas de 0.2 mm, 20 % de relleno), con el tiempo y la masa de impresión registrados.
- Línea base: cinco retiros y reinstalaciones de un panel en el demostrador.
- Cinco pares de reemplazo con la base modular, con el mismo operador, módulo y herramientas, en orden alternado.
- En cada ensayo se registran el tiempo, las operaciones, los reposicionamientos y los paneles vecinos aflojados.

## 8. Figuras y repositorio
- Fig. 2(a): `motionHexArray_Corte1_corrected.m` y luego `export_fig2a_ieee.m` (8 pt, tamaño de impresión).
- Fig. 2(b): `microtest_firmware_limits.py`. Fig. 3: `plot_array_view_ieee.py`. Fig. 5: `figures/schematic_tikz.tex`.
- Repositorio: https://github.com/AlexVeloquio/Lab_DST, con un tag por corte (este corte: `corte-4`):

```bash
git clone https://github.com/AlexVeloquio/Lab_DST.git && cd Lab_DST
# copiar aquí todo el contenido de la carpeta "Equipo 4 - cuarto corte"
git add . && git commit -m "Corte 4: measurements, figures and response letter"
git tag -a corte-4 -m "Corte 4" && git push origin main --tags
```
