# Pruebas USB y centro guardado — 20 de noviembre de 2026

## Conexion actual
Usar unicamente USB. El puerto detectado es COM7 (CP210x). Cerrar monitor serie, HTML y otras aplicaciones que usen ese puerto antes de conectar nuestra GUI.

Desde Lab_DST, con el entorno activado:

    python pc/gui.py --com COM7

Conectar solo consulta STATUS. Seleccionar Puertos muestra adaptadores USB, excluyendo los COM Bluetooth guardados. El firmware esperado responde proto=SOFIA_TRACK1. La fuente de servos debe permanecer apagada mientras se programa o se verifica el arranque.

## Dos referencias diferentes
- Centro electrico: firmware, CENTER_US = 1675/1780 us, escala 11.6667 us/grado, signo +1/+1. No se modificaron estos valores.
- Centro de reposo guardado: coordenadas q1/q2 comandadas que el operador reconoce como posicion de reposo correcta. Se guardan en la PC, en config/centros.json; no en la ESP32.

STATUS reporta consignas, no mediciones de angulo. Sin sensores no se puede certificar desde software que el mecanismo llego fisicamente. Comprobarlo visualmente y registrar video.

## Habilitar, guardar y regresar
1. Conectar y verificar health=1, armed=0, busy=0. Confirmar calibracion y zona libre antes de encender potencia y habilitar.
2. ARM habilita en q=(0,0) del firmware y puede mover directamente al centro electrico. No calibra ni recupera automaticamente la referencia guardada en la PC. Si ya esta habilitado, ARM no mueve.
3. Los campos q1/q2 de la GUI son desplazamientos relativos al centro mostrado. Cambiar un campo no envia nada; pulsar Enviar aplica ese destino.
4. Primera referencia: se muestra 0/0 provisional hasta guardar. Ajustar en pasos pequenos y observar la posicion. El limite de desplazamiento manual es +/-5 grados y el destino absoluto debe quedar dentro de +/-20 grados del firmware.
5. Cuando el modulo este habilitado, detenido y fisicamente en el lugar deseado, pulsar Guardar centro. Confirmar la referencia observada. El hilo USB lee STATUS de nuevo y rechaza el guardado si hay movimiento, error, STREAM activo u ordenes pendientes. Guardar no envia MOVE.
6. Tras guardar, poner desplazamiento q1=1 y q2=0, pulsar Enviar y esperar a que termine. Pulsar Volver al centro envia las coordenadas guardadas. No aumentar amplitud para compensar una falta de movimiento.
7. Repetir y observar si el mecanismo regresa a la misma referencia. Luego probar las cinco posturas: sus secuencias son relativas al centro guardado y finalizan en esa referencia.
8. Cerrar y abrir la GUI para verificar persistencia; no debe habilitar ni mover automaticamente. Tras reconexion requiere ARM manual y reactivar envio automatico.

Ejemplo: guardar centro (2,-1). Desplazamiento (1,0) envia MOVE 3 -1. Volver al centro envia MOVE 2 -1. No usar este ejemplo como calibracion real del montaje.

## Identidad del modulo
El archivo se asocia a VID/PID/numero de serie USB para no depender del numero COM. Algunas placas CP210x comparten el serial 0001: antes de intercambiar placas hay que identificar fisicamente cada modulo y revisar la referencia. Esta version se prueba con un modulo. Si se modifica la calibracion del firmware o el montaje, revisar y volver a guardar el centro.
Conservar copia de config/centros.json junto al montaje, sin asumir que sustituye la calibracion mecanica.

## Parada y registro
STOP retiene PWM; OFF quita pulsos por I2C, pero no corta potencia. Ambos desactivan envio automatico en la GUI. Una consulta STATUS no interrumpe una secuencia. Perder camara o procesamiento durante envio automatico solicita STOP; una desconexion USB impide garantizar que el STOP haya llegado.
Los CSV en evidencias/resultados registran consignas y respuestas. GESTURE_DONE_REPORTED indica fin reportado por firmware, no posicion medida.

## Verificacion automatica

    python pruebas/test_module_link.py

Prueba modulo serie simulado: persistencia y recarga de centro, retorno de posturas, limites, aislamiento por identidad, rechazo de Bluetooth, guardado solo en reposo y recuperacion sin movimientos automaticos. No abre hardware. La compilacion del firmware se ejecuta por separado con PlatformIO.
Las pruebas fisicas requieren observacion del equipo y no se consideran aprobadas solo por recibir OK.
