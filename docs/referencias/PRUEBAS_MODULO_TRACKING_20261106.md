# Prueba del módulo con nuestra GUI

## Material recibido y diferencias
SOFIA_Tracking.ino controla directamente dos PCA9685 (0x40 y 0x41, canal 0), SDA21/SCL22. No contiene Bluetooth. La versión en esp32/src/main.cpp añade Bluetooth clásico sOFIa-Modulo a ese firmware, mantiene USB y RS-485 y retiene la consigna cuando detecta desconexión Bluetooth.
El original se conserva en docs/referencias/. La versión anterior de ping Bluetooth también se conserva allí.
El PDF previo describe una maestra WiFi y otro nodo RS-485: no es el recorrido directo de esta primera prueba.
El código recibido cambia VMAX a 150, AMAX a 120 y máximo de pulso a 2100 us. No usar las duraciones ni límites del PDF anterior. Centros 1675/1780 us requieren confirmación con el montaje real.
STREAM/TRACK siguen disponibles solo por USB en el firmware y no se usan desde nuestra GUI. Aplican referencias sin rampa; la referencia al HTML es un comentario del firmware, no un archivo HTML adjunto.

## Antes de mover
Confirmar con quien armó el módulo los centros, signos, alimentación y límites. La primera habilitación ARM comanda el centro directamente; no tiene sensores que certifiquen posición real. Mantener acceso al corte de alimentación de servos. STOP retiene PWM; OFF desactiva los pulsos por I2C y no corta potencia. No cargar firmware con la potencia de servos encendida.
Cerrar HTML, monitor serie y otros programas que estén usando el mismo puerto. No controlar simultáneamente por USB/Bluetooth/RS-485.

## Primera prueba: USB, sin cambiar firmware
Si la placa ya tiene SOFIA_Tracking, probar primero por USB. En esta revisión Windows enumera COM7 como CP210x; verificar de nuevo si se desconecta la placa.
Desde Lab_DST con el entorno activado:

    python pc/gui.py --com COM7

Pulsar Conectar y STATUS. Debe identificar proto=SOFIA_TRACK1 y health=1. Solo conectar/consultar no envía ARM ni MOVE. Ante health=0 revisar los dos PCA, cableado y alimentación de lógica. No habilitar hasta resolverlo.
Tras confirmar calibración y montaje, pulsar ARM (solicita confirmación). Probar PUNO, después PAZ, SALUDO, PULSO, GIRO individualmente. Patrones provisionales de +/-5 grados, no equivalen a calibración. Observar cada recorrido y verificar STOP antes de activar automatismo.

## Bluetooth
Para Bluetooth hay que cargar esp32/src/main.cpp usando PlatformIO. No se ha cargado automáticamente. Con potencia de servos desconectada y puerto USB identificado, usar Upload en esp32dev. El firmware está preparado para WROOM-32.
En Windows agregar dispositivo Bluetooth sOFIa-Modulo. En configuración de puertos Bluetooth identificar el COM SALIENTE asociado a ese nombre (no asumir el antiguo COM8). Elegir ese COM en nuestra GUI. STATUS y ARM siguen el mismo procedimiento que USB.
No usar herramientas/comunicacion.py para este firmware: ese script antiguo espera ping/pong y COM8 fijo; este módulo habla STATUS/ARM/MOVE.

## Reconocimiento y pruebas
Con movimiento manual comprobado: Iniciar reconocimiento y marcar Enviar posturas detectadas. Detener pausa detección y pide STOP; STOP/OFF desactivan el envío automático. Una postura nueva reemplaza la anterior y el controlador envía STOP antes de la nueva secuencia.
La reconexión intenta cada 3 segundos; exige ARM manual y volver a marcar envío automático. No repite movimientos pendientes.
El hilo único de comunicación consulta STATUS entre pasos para esperar busy=0; no usa tiempos del PDF ni encola una lista indefinida de gestos.
Los registros CSV en evidencias/resultados/modulo_*.csv contienen fecha, TX/RX e inicio/fin reportado por firmware. La etiqueta GESTURE_DONE_REPORTED no verifica posición mecánica: complementarla con video.

## Matriz de pruebas físicas pendiente
Para cada postura: tres repeticiones manuales y tres con cámara; anotar detección, comando aceptado, movimiento observado y error. Después probar cambios rápidos, dos personas, iluminación normal/tenue/contraluz, cámara desconectada y pérdida/recuperación Bluetooth. Mantener espacio libre y acceso al corte de potencia.
No se realizaron movimientos ni pruebas físicas durante la preparación. Se compila firmware y se prueba el controlador con dispositivo serie simulado. Los CSV SIMULATED_ONLY pertenecen a esas pruebas, no a hardware real.
