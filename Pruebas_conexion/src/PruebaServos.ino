#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

Adafruit_PWMServoDriver pcaQ1(0x40);
Adafruit_PWMServoDriver pcaQ2(0x41);

bool iniciarPCA(Adafruit_PWMServoDriver& pca, uint8_t direccion) {
  if (!pca.begin()) {
    Serial.print("No se detecta el PCA9685 en 0x");
    Serial.println(direccion, HEX);
    return false;
  }

  pca.setPWMFreq(50);
  pca.setPWM(0, 0, 4096);  // CH0 apagado hasta recibir un comando
  return true;
}

void probarServo(Adafruit_PWMServoDriver& pca, uint16_t centro) {
  pca.writeMicroseconds(0, centro);
  delay(700);
  pca.writeMicroseconds(0, centro + 80);
  delay(700);
  pca.writeMicroseconds(0, centro - 80);
  delay(700);
  pca.writeMicroseconds(0, centro);
  Serial.println("Prueba terminada.");
}

bool q1Listo = false;
bool q2Listo = false;
constexpr int centroQ1 = 1675;
constexpr int centroQ2 = 1780;
int posicionQ1 = centroQ1;
int posicionQ2 = centroQ2;

void ajustarServo(Adafruit_PWMServoDriver& pca, int& posicion, int centro, int paso) {
  posicion = constrain(posicion + paso, centro - 80, centro + 80);
  pca.writeMicroseconds(0, posicion);
  Serial.print("Pulso: ");
  Serial.print(posicion);
  Serial.println(" us");
}

void setup() {
  Serial.begin(115200);
  Wire.begin(21, 22);

  q1Listo = iniciarPCA(pcaQ1, 0x40);
  q2Listo = iniciarPCA(pcaQ2, 0x41);

  if (q1Listo) Serial.println("q1 listo. Envia 1 para probarlo.");
  if (q2Listo) Serial.println("q2 listo. Envia 2 para probarlo.");
  Serial.println("Ajuste fino: a/d para Q1, j/l para Q2.");
}

void loop() {
  int comando = Serial.read();

  if (comando == '1' && q1Listo) {
    probarServo(pcaQ1, centroQ1);
    posicionQ1 = centroQ1;
  }
  if (comando == '2' && q2Listo) {
    probarServo(pcaQ2, centroQ2);
    posicionQ2 = centroQ2;
  }
  if (comando == 'a' && q1Listo) ajustarServo(pcaQ1, posicionQ1, centroQ1, -10);
  if (comando == 'd' && q1Listo) ajustarServo(pcaQ1, posicionQ1, centroQ1, 10);
  if (comando == 'j' && q2Listo) ajustarServo(pcaQ2, posicionQ2, centroQ2, -10);
  if (comando == 'l' && q2Listo) ajustarServo(pcaQ2, posicionQ2, centroQ2, 10);
}
