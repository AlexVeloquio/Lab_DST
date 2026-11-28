/* sOFIa - Prueba del enlace RS-485 DEL DISENO (revision R3.2, Corte 3).
   Placa: ESP32 clasico WROOM / DevKit 38 pines (maestro de prueba).
   Cableado IGUAL al de la Fig. 5 del articulo, en AMBAS placas:
     GPIO26 (UART2 TX) -> MAX485 DI
     MAX485 RO -> 74LVC1G17 (VCC 3.3 V) -> GPIO27 (UART2 RX)
     GPIO25 -> MAX485 DE + /RE   (pull-down 10 k a GND)
     MAX485 a 5 V; A-A, B-B y GND comun entre las dos placas (par trenzado).
   Esclavo: el modulo SOFIA con SOFIA_Trapezoidal_Corregido.ino o
   SOFIA_Trapezoidal_Watchdog_Prototipo.ino (NODE_ID = 1, 19200 8N1).

   El maestro envia N tramas "@1 STATUS\n", espera la respuesta "@1 OK ..."
   y cuenta respuestas integras, respuestas malformadas y timeouts.
   Al final imprime una linea CSV lista para rs485_enlace.csv
   (falta agregar a mano gpio27_high_V medido con multimetro y cable_m).
   No mueve servos: STATUS solo consulta el estado.
*/
#include <Arduino.h>

constexpr int DIR485 = 25, TX485 = 26, RX485 = 27;
constexpr uint32_t BAUD = 19200;
constexpr unsigned NODE_ID = 1;
constexpr int N_FRAMES = 100;          // tramas por prueba
constexpr uint32_t TIMEOUT_MS = 100;   // espera maxima de respuesta
constexpr uint32_t PERIOD_MS = 200;    // una trama cada 200 ms
HardwareSerial Bus(2);

void sendFrame(const char* msg) {
  digitalWrite(DIR485, HIGH); delayMicroseconds(30);   // modo transmisor
  Bus.printf("@%u %s\n", NODE_ID, msg);
  Bus.flush();                                         // espera el ultimo byte
  delayMicroseconds(100); digitalWrite(DIR485, LOW);   // vuelve a escuchar
}

// 1 = respuesta integra, 0 = malformada, -1 = timeout
int readReply(char* buf, size_t len) {
  size_t n = 0; uint32_t t0 = millis();
  while (millis() - t0 < TIMEOUT_MS) {
    while (Bus.available()) {
      char c = Bus.read();
      if (c == '\r') continue;
      if (c == '\n') {
        buf[n] = 0;
        char prefix[8]; snprintf(prefix, sizeof(prefix), "@%u OK", NODE_ID);
        return strncmp(buf, prefix, strlen(prefix)) == 0 ? 1 : 0;
      }
      if (n < len - 1) buf[n++] = c;
    }
  }
  buf[n] = 0;
  return n ? 0 : -1;
}

void runTest() {
  int ok = 0, bad = 0, tout = 0; char buf[128];
  Serial.printf("Prueba RS-485: %d tramas @%u STATUS a %lu baud\n", N_FRAMES, NODE_ID, (unsigned long)BAUD);
  for (int i = 1; i <= N_FRAMES; i++) {
    while (Bus.available()) Bus.read();               // limpia eco/ruido previo
    sendFrame("STATUS");
    int r = readReply(buf, sizeof(buf));
    if (r == 1) ok++; else if (r == 0) { bad++; Serial.printf("  #%d malformada: '%s'\n", i, buf); }
    else { tout++; Serial.printf("  #%d timeout\n", i); }
    delay(PERIOD_MS);
  }
  Serial.printf("Resultado: %d/%d integras, %d malformadas, %d timeouts\n", ok, N_FRAMES, bad, tout);
  Serial.println("CSV (frames_sent,replies_ok,replies_bad,timeouts,gpio27_high_V,cable_m):");
  Serial.printf("%d,%d,%d,%d,,\n", N_FRAMES, ok, bad, tout);
  Serial.println("Escribe T + Enter para repetir.");
}

void setup() {
  digitalWrite(DIR485, LOW); pinMode(DIR485, OUTPUT);
  Serial.begin(115200);
  Bus.begin(BAUD, SERIAL_8N1, RX485, TX485);
  delay(1500);
  runTest();
}

void loop() {
  if (Serial.available() && toupper(Serial.read()) == 'T') runTest();
}
