/* sOFIa: ESP32 clasico WROOM / DevKit 38 pines, NO ESP32-C3.
   PCA q1=0x40, PCA q2=0x41 (A0 a VCC). Canal 0 de cada placa.
   I2C SDA21 SCL22. OE de ambos PCA a GND. GPIO23 DESCONECTADO; no se usa.
   MAX485: TX26->DI, RO->adaptador 5V/3V3->RX27, DE+/RE->GPIO25.
   MAX485 a 5V; PCA VCC a 3V3; servos V+ a fuente 5V separada.
   Comandos USB 115200: ARM, MOVE 10 -10, CIRCLE, STOP, OFF, STATUS.
   RS485 19200 8N1: @1 ARM\n etc. Un maestro, ID unico por nodo.
   ASCII propio, NO Modbus. Sin librerias externas (solo core ESP32).
   No se inicia movimiento al encender. Centros calibrados por el usuario: 1675 / 1780 us.
   Perfil diapositiva 21: triangular o trapezoidal segun distancia.
   Correccion ARM: conservar bits altos del ancho PWM.
   OFF via registros I2C; no corta alimentacion.
   R4 experimental: vigilante de perdida de comunicacion (USB o RS-485),
   requiere PING/STATUS periodicos tras ARM. Aun NO probado en hardware.
   Si I2C falla con OE a GND, NO se garantiza detener PWM;
   se requiere interbloqueo OE o corte de potencia como medida independiente.
   Encender fuente de servos DESPUES del mensaje Listo: los PCA pueden
   conservar pulsos anteriores mientras se reinicia o programa el ESP32.
*/
#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

constexpr uint8_t PCA[2]={0x40,0x41};
constexpr int DIR485=25, TX485=26, RX485=27;
constexpr unsigned NODE_ID=1;
constexpr uint32_t TS_MS=20; // muestreo de consigna; NO periodo PWM
constexpr uint32_t LINK_TIMEOUT_MS=1500; // R4: valor provisional, por validar
constexpr float OSC_HZ[2]={25000000.0f,25000000.0f}; // calibrar si se mide
constexpr uint8_t PRESCALE=121; // ~50.03 Hz con oscilador nominal 25 MHz
constexpr float Q_LIMIT=20.0f, RADIUS=15.0f;
constexpr float VMAX=30.0f, AMAX=60.0f; // grados/s, grados/s^2 de consigna
constexpr int POINTS=24;
// Centros y escala proporcionados por el usuario. Limites de pulso conservados.
constexpr float CENTER_US[2]={1675.0f,1780.0f};
constexpr float US_PER_DEG[2]={11.6667f,11.6667f};
constexpr int SIGN[2]={1,1}; // invertir eje: -1
constexpr float MIN_US[2]={800,800}, MAX_US[2]={2000,2000};
HardwareSerial Bus(2);
bool healthy=false, armed=false, moving=false, circle=false;
enum class ControlLink:uint8_t { NONE, USB, RS485 };
ControlLink controlling=ControlLink::NONE;
bool linkTimedOut=false;
uint32_t lastControlMs=0;
float q[2]={0,0}, startQ[2], targetQ[2], duration=0;
float distance=0, tAcc=0, tCruise=0, vPeak=0, dAcc=0;
uint32_t started=0, tick=0;
int circleIndex=0;
char usbLine[96], rsLine[96];
size_t usbN=0, rsN=0;
bool usbDrop=false, rsDrop=false;

bool regWrite(uint8_t addr,uint8_t reg,uint8_t value){
  Wire.beginTransmission(addr); Wire.write(reg); Wire.write(value);
  return Wire.endTransmission()==0;
}
bool channelWrite(uint8_t addr,uint8_t ch,uint16_t ticks,bool off=false){
  Wire.beginTransmission(addr); Wire.write(uint8_t(0x06+4*ch));
  Wire.write(uint8_t(0)); Wire.write(uint8_t(0));
  Wire.write(uint8_t(ticks & 255));
  Wire.write(uint8_t(off?0x10:((ticks>>8)&15)));
  return Wire.endTransmission()==0;
}
bool initPCA(uint8_t addr){
  // AI=1, SLEEP=1; ALLCALL y SUBCALL desactivados.
  if(!regWrite(addr,0x00,0x30)) return false;
  if(!regWrite(addr,0xFE,PRESCALE)) return false;
  if(!regWrite(addr,0x01,0x04)) return false; // totem pole; OE alto -> LOW
  if(!regWrite(addr,0x00,0x20)) return false;
  delay(2);
  if(!regWrite(addr,0x00,0xA0)) return false; // RESTART, AI
  for(uint8_t ch=0;ch<16;ch++) if(!channelWrite(addr,ch,0,true)) return false;
  return true;
}
bool allOff(){
  // ALL_LED_OFF_H escribe FULL_OFF en todos los canales. No es un latch separado.
  bool a=regWrite(PCA[0],0xFD,0x10);
  bool b=regWrite(PCA[1],0xFD,0x10);
  return a && b;
}
void fault(){
  healthy=false; armed=false; moving=false; circle=false; controlling=ControlLink::NONE;
  bool stopped=allOff();
  Serial.println(stopped?"ERROR I2C; apagado por registros confirmado. Reiniciar.":
    "ERROR I2C; no se garantiza apagar PWM con OE a GND. Cortar fuente servos y revisar.");
}
bool validTarget(float a,float b){
  float target[2]={a,b};
  for(int i=0;i<2;i++){
    if(!isfinite(target[i]) || fabsf(target[i])>Q_LIMIT) return false;
    float us=CENTER_US[i]+SIGN[i]*US_PER_DEG[i]*target[i];
    if(us<MIN_US[i] || us>MAX_US[i]) return false;
  }
  return true;
}
bool outputQ(){
  for(int a=0;a<2;a++){
    float us=CENTER_US[a]+SIGN[a]*US_PER_DEG[a]*q[a];
    us=fmaxf(MIN_US[a],fminf(MAX_US[a],us));
    uint16_t count=uint16_t(lroundf(us*OSC_HZ[a]/((PRESCALE+1)*1000000.0f)));
    if(!channelWrite(PCA[a],0,count)){fault();return false;}
  }
  return true;
}
// Perfil de la diapositiva 21 sobre d=max(|Delta q1|,|Delta q2|).
// Ambos ejes comparten avance; el menor desplazamiento usa menores v y a.
// Tiempo total correcto: 2*tAcc+tCruise. Sin minimo artificial de 1 s.
float progress(float elapsed){
  if(distance<=0 || elapsed>=duration) return 1.0f;
  if(elapsed<=0) return 0.0f;
  float x;
  if(elapsed<tAcc) x=0.5f*AMAX*elapsed*elapsed;
  else if(elapsed<tAcc+tCruise) x=dAcc+vPeak*(elapsed-tAcc);
  else {float remaining=duration-elapsed; x=distance-0.5f*AMAX*remaining*remaining;}
  return fmaxf(0.0f,fminf(1.0f,x/distance));
}
void plan(float a,float b){
  startQ[0]=q[0]; startQ[1]=q[1]; targetQ[0]=a; targetQ[1]=b;
  distance=fmaxf(fabsf(a-q[0]),fabsf(b-q[1]));
  if(distance<=VMAX*VMAX/AMAX){
    tAcc=sqrtf(distance/AMAX); tCruise=0; vPeak=AMAX*tAcc;
  }else{
    tAcc=VMAX/AMAX; vPeak=VMAX;
    tCruise=(distance-VMAX*VMAX/AMAX)/VMAX;
  }
  dAcc=0.5f*AMAX*tAcc*tAcc;
  duration=2*tAcc+tCruise;
  started=millis(); moving=true;
}
void nextCircle(){
  float phi=2*PI*circleIndex/POINTS;
  plan(RADIUS*cosf(phi),RADIUS*sinf(phi));
}
void updateMotion(){
  if(!armed || !moving) return;
  float elapsed=uint32_t(millis()-started)*0.001f;
  float s=progress(elapsed);
  for(int a=0;a<2;a++) q[a]=startQ[a]+(targetQ[a]-startQ[a])*s;
  if(!outputQ()) return;
  if(elapsed>=duration){
    moving=false;
    if(circle){
      if(circleIndex<POINTS){++circleIndex; nextCircle();}
      else circle=false; // una vuelta completa; mantiene el ultimo punto
    }
  }
}
// Renueva el contador solo con comandos reconocidos del enlace que controla.
// El watchdog detiene el PWM por I2C; NO sustituye un OE independiente.
void refreshControl(bool rs){
  ControlLink src=rs?ControlLink::RS485:ControlLink::USB;
  if(controlling==src) lastControlMs=millis();
}
void watchdog(){
  if(!armed || controlling==ControlLink::NONE) return;
  if(uint32_t(millis()-lastControlMs)<=LINK_TIMEOUT_MS) return;
  moving=false;circle=false;armed=false;linkTimedOut=true;
  controlling=ControlLink::NONE;
  if(!allOff()){
    fault();
    Serial.println("R4 TIMEOUT: I2C OFF FALLIDO; CORTAR POTENCIA DE SERVOS");
  }else Serial.println("R4 TIMEOUT: PWM OFF por I2C; potencia sigue conectada");
}
void reply(bool rs,const char* msg){
  if(!rs){Serial.println(msg);return;}
  // Responder solo a direccion propia. El maestro espera respuesta antes de enviar.
  delayMicroseconds(2000);
  digitalWrite(DIR485,HIGH); delayMicroseconds(30);
  Bus.printf("@%u %s\n",NODE_ID,msg); Bus.flush();
  delayMicroseconds(100); digitalWrite(DIR485,LOW);
}
void execute(char* line,bool rs){
  if(rs){
    unsigned id; int n=0;
    if(sscanf(line,"@%u %n",&id,&n)!=1 || n==0 || id!=NODE_ID) return;
    line+=n;
  }
  char cmd[16]={0}, extra; float a,b;
  if(sscanf(line,"%15s",cmd)!=1) return;
  if(strcmp(line,"OFF")==0){
    armed=false;moving=false;circle=false;controlling=ControlLink::NONE;
    if(!allOff()){fault();reply(rs,"ERR OFF no confirmado; revisar potencia");return;}
    reply(rs,"OK OFF por registros; potencia sigue conectada");return;
  }
  if(strcmp(line,"STATUS")==0){
    refreshControl(rs);
    char out[128];snprintf(out,sizeof(out),"OK health=%d armed=%d busy=%d timeout=%d link=%d q1=%.2f q2=%.2f",healthy,armed,moving,linkTimedOut,int(controlling),q[0],q[1]);
    reply(rs,out);return;
  }
  if(strcmp(line,"PING")==0){
    refreshControl(rs);
    reply(rs,healthy?"OK PING":"ERR I2C");return;
  }
  if(!healthy){reply(rs,"ERR I2C reiniciar");return;}
  if(strcmp(line,"ARM")==0){
    if(armed){
      if(controlling!=(rs?ControlLink::RS485:ControlLink::USB)){
        reply(rs,"ERR control de otro enlace; OFF primero");return;
      }
      refreshControl(rs);reply(rs,"OK ya habilitado");return;
    }
    // Sin sensor: NO se conoce la posicion fisica. Puede haber salto al habilitar.
    q[0]=0;q[1]=0;
    if(!outputQ()){reply(rs,"ERR I2C");return;}
    // outputQ ya escribe los 4 registros de CH0, incluido FULL_OFF=0.
    // NO escribir ALL_LED_OFF_H=0: borraria los bits altos del pulso.
    armed=true; controlling=rs?ControlLink::RS485:ControlLink::USB;
    lastControlMs=millis();linkTimedOut=false;
    reply(rs,"OK centro comandado; enviar PING cada <1500ms");return;
  }
  if(!armed){reply(rs,"ERR enviar ARM primero");return;}
  if(controlling!=(rs?ControlLink::RS485:ControlLink::USB)){
    reply(rs,"ERR enlace no autorizado; OFF y ARM para cambiar");return;
  }
  if(strcmp(line,"STOP")==0){
    refreshControl(rs);moving=false;circle=false;
    reply(rs,"OK retiene ultima consigna; watchdog sigue activo");return;
  }
  if(moving){reply(rs,"ERR BUSY; esperar o STOP");return;}
  if(strcmp(line,"CIRCLE")==0){
    if(!validTarget(RADIUS,RADIUS)||!validTarget(-RADIUS,-RADIUS)){
      reply(rs,"ERR radio excede limites de angulo/pulso");return;
    }
    refreshControl(rs);circle=true;circleIndex=0;nextCircle();reply(rs,"OK circulo por tramos");return;}
  if(strcmp(cmd,"MOVE")==0 && sscanf(line,"%15s %f %f %c",cmd,&a,&b,&extra)==3){
    if(!validTarget(a,b)){reply(rs,"ERR angulo/pulso fuera de rango; q2 positivo max aprox 18.85 grados");return;}
    refreshControl(rs);circle=false;plan(a,b);reply(rs,"OK MOVE");return;
  }
  reply(rs,"ERR comando");
}
void poll(Stream& port,char* buf,size_t& n,bool& dropping,bool rs){
  // Presupuesto por loop para que una entrada continua no monopolice el control.
  for(int k=0;k<64 && port.available();k++){
    char c=port.read();
    if(c=='\r')continue;
    if(c=='\n'){
      if(!dropping){buf[n]=0;execute(buf,rs);}
      n=0;dropping=false;
    }else if(!dropping){
      if(n<95)buf[n++]=c;else {n=0;dropping=true;}
    }
  }
}
void setup(){
  // OE a GND. GPIO23 no se configura ni se conecta.
  digitalWrite(DIR485,LOW);pinMode(DIR485,OUTPUT);
  Serial.begin(115200);
  Bus.begin(19200,SERIAL_8N1,RX485,TX485);
  if(!Wire.begin(21,22,100000)){fault();return;}
  Wire.setTimeOut(20);
  if(!allOff()){fault();return;}
  bool a=initPCA(PCA[0]), b=initPCA(PCA[1]);
  healthy=a && b;
  if(!validTarget(0,0)){allOff();healthy=false;Serial.println("ERR centros fuera de limites");return;}
  if(!healthy){fault();return;}
  Serial.println("Perfil: VMAX=30 grados/s, AMAX=60 grados/s^2. OE a GND; OFF por I2C.");
  Serial.println("R4 watchdog experimental 1500ms: enviar PING o STATUS periodico; no probado en hardware.");
  Serial.println("Listo: ARM, PING, MOVE q1 q2, CIRCLE, STOP, OFF, STATUS. Fin de linea NL.");
}
void loop(){
  uint32_t now=millis();
  watchdog(); // antes de actualizar movimiento, incluso si no llegan bytes
  if(uint32_t(now-tick)>=TS_MS){tick=now;updateMotion();}
  poll(Serial,usbLine,usbN,usbDrop,false);
  poll(Bus,rsLine,rsN,rsDrop,true);
}
