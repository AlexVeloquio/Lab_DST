# Preparación de entrega: integración PC / ESP32

Revisión inicial: 2 de noviembre de 2026.

## Estado observado
- GUI con detección y envío de eventos; transportes UDP y BLE.
- Cinco gestos: PUNO, PAZ, SALUDO, PULSO y GIRO.
- Protocolo con CRC, secuencia, ACK, reintentos, PING/PONG y heartbeat.
- Simulador UDP con pérdida configurable de paquetes.
- Firmware UDP: onGesture implementa GIRO; las otras cuatro acciones están pendientes.
- Hay mecanismos de recuperación, pero falta verificar su comportamiento ante caída silenciosa y recuperación del dispositivo.

## Verificación inicial
Ejecutado: tests/test_offline.py con el Python de .venv.
Pasaron las primeras 10 secciones: geometría, gestos, separación de posturas, mapeo, suavizado y coherencia del catálogo.
Falló la sección PING/PONG: el segundo ping devolvió None y el formato de impresión produjo TypeError. Causa de la falta de respuesta pendiente de investigar. Las dos secciones siguientes no se ejecutaron.
No se realizaron pruebas con cámara, ESP32 ni robot.

## Trabajo siguiente sin placa
1. Investigar el fallo PING/PONG y conservar resultados reproducibles.
2. Probar los cinco comandos contra simulador y registrar ACK y latencia.
3. Simular pérdida de paquetes, apagar/reiniciar el simulador y comprobar recuperación automática.
4. Definir las cinco acciones y su prioridad frente al flujo MATRIX16: el flujo continuo no debe borrar inmediatamente una animación.
5. Revisar control de errores de cámara y comunicación sin bloquear la GUI.

## Matriz de evidencia pendiente
| Caso | Condición | Evidencia a registrar |
|---|---|---|
| Cada uno de los cinco gestos | Operación normal | Detección, comando, ACK, latencia y acción |
| Desconexión | Apagar/reiniciar receptor | Error visible, GUI operativa y recuperación |
| Pérdida de paquetes | Simulador con --perdida 0.1 | Intentos, confirmaciones y fallos |
| Cambios rápidos | Alternar gestos | Duplicados, orden y estabilidad |
| Varios usuarios | Dos personas frente a cámara | Conflictos y criterio de selección |
| Iluminación | Normal, tenue y contraluz | Aciertos, falsos positivos y pérdidas |
| Cámara ausente | Desconectar y reconectar | Mensaje y recuperación sin cierre |

## Uso local del simulador
Desde Lab_DST, en dos terminales con el entorno activado:

    python esp32_simulador.py --host 127.0.0.1
    python gui.py --host 127.0.0.1

Consultar --help si la versión local no acepta --host en el simulador; por defecto escucha en todas las interfaces.

El ACK confirma recepción del comando, no demuestra movimiento físico. La ejecución de acciones, límites de servos y recuperación real BLE/WiFi deben verificarse con la placa y el robot.
