import serial
import time

PUERTO = 'COM8'
BAUD_RATE = 115200

try:
    print(f"Conectando al puerto {PUERTO}...")
    esp32 = serial.Serial(PUERTO, BAUD_RATE, timeout=5)
    
    # Pausa para que la ESP32 termine de reiniciar
    time.sleep(2) 

    # --- LA SOLUCIÓN ---
    # Limpiamos cualquier mensaje de arranque (como el ets Jul 29...)
    esp32.reset_input_buffer() 

    comando = "ping\n"
    print(f"Enviando: {comando.strip()}")
    esp32.write(comando.encode('utf-8'))

    # Leer la respuesta real al comando
    respuesta = esp32.readline().decode('utf-8').strip()
    print(f"Respuesta de la ESP32: {respuesta}")

    esp32.close()

except serial.SerialException as e:
    print(f"Error de puerto serial: {e}")
except Exception as e:
    print(f"Error inesperado: {e}")