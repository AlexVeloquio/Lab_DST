/* SOFIA: ESP32 WROOM clasico; q1 PCA0x40/CH0, q2 PCA0x41/CH0.
   SDA21 SCL22; OE de ambos PCA a GND. GPIO23 sin usar.
   MAX485: TX26 DI, RX27 RO mediante adaptador 5V/3V3, DIR25 DE+/RE.
   Centros 1525/1450 us; escala 11.6667 us/grado; SIGN +1/+1.
   USB 115200; RS485 19200 ASCII @1 comando, no Modbus.
   MOVE/CIRCLE: perfil triangular/trapezoidal. STREAM + TRACK: sin ese perfil.
   STREAM y TRACK solo por USB. 500ms sin TRACK: retener ultima consigna.
   OE a GND: STOP retiene PWM; OFF por I2C no corta potencia.
   Encender fuente de servos DESPUES de Listo y estado confirmado.
*/
#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
constexpr uint8_t PCA[2]={0x40,0x41};
constexpr int DIR485=25,TX485=26,RX485=27;
constexpr unsigned NODE_ID=1;
constexpr uint32_t TS_MS=20,TRACK_TIMEOUT_MS=500;
constexpr float OSC_HZ[2]={25000000.0f,25000000.0f};
constexpr uint8_t PRESCALE=121;
constexpr float Q_LIMIT=20,RADIUS=15,VMAX=150,AMAX=120;
constexpr int POINTS=24;
constexpr float CENTER_US[2]={1525,1450},US_PER_DEG[2]={11.6667f,11.6667f};
constexpr int SIGN[2]={1,1};
constexpr float MIN_US[2]={1050,1000},MAX_US[2]={2050,2000};
constexpr int MAX_STEP_US=50;
constexpr float Q1_BACKLASH_HALF=3.0f,Q1_DIRECTION_THRESHOLD=1.0f;
float q1DirectionReference=0,q1BacklashOffset=0;
HardwareSerial Bus(2);
bool healthy=false,armed=false,moving=false,circle=false,streaming=false;
int calibrationAxis=-1;
float calibrationPulse=0;
bool calibrationOutputActive=false;
// Por eje: límite de pulso inferior, centro y límite superior.
float calibrationMarks[2][3]={};
float q[2]={0,0},startQ[2],targetQ[2],trackQ[2]={0,0},duration=0;
float distance=0,tAcc=0,tCruise=0,vPeak=0,dAcc=0;
uint32_t started=0,tick=0,lastTrack=0;
int circleIndex=0;
char usbLine[96],rsLine[96];size_t usbN=0,rsN=0;bool usbDrop=false,rsDrop=false;
bool regWrite(uint8_t addr,uint8_t reg,uint8_t value){
 Wire.beginTransmission(addr);Wire.write(reg);Wire.write(value);return Wire.endTransmission()==0;
}
bool channelWrite(uint8_t addr,uint8_t ch,uint16_t ticks,bool off=false){
 Wire.beginTransmission(addr);Wire.write(uint8_t(0x06+4*ch));
 Wire.write(uint8_t(0));Wire.write(uint8_t(0));Wire.write(uint8_t(ticks&255));
 Wire.write(uint8_t(off?0x10:((ticks>>8)&15)));return Wire.endTransmission()==0;
}
bool initPCA(uint8_t addr){
 if(!regWrite(addr,0x00,0x30)||!regWrite(addr,0xFE,PRESCALE)||!regWrite(addr,0x01,0x04)||!regWrite(addr,0x00,0x20))return false;
 delay(2);if(!regWrite(addr,0x00,0xA0))return false;
 for(uint8_t ch=0;ch<16;ch++)if(!channelWrite(addr,ch,0,true))return false;
 return true;
}
bool allOff(){bool a=regWrite(PCA[0],0xFD,0x10),b=regWrite(PCA[1],0xFD,0x10);return a&&b;}
void hold(){moving=false;circle=false;streaming=false;trackQ[0]=q[0];trackQ[1]=q[1];}
void fault(){
 healthy=false;armed=false;calibrationAxis=-1;hold();bool stopped=allOff();
 Serial.println(stopped?"ERROR I2C; apagado por registros confirmado. Reiniciar.":"ERROR I2C; no se garantiza apagar PWM con OE a GND. Cortar fuente servos y revisar.");
}
bool validTarget(float a,float b){
 float target[2]={a,b};for(int i=0;i<2;i++){
  if(!isfinite(target[i])||fabsf(target[i])>Q_LIMIT)return false;
  float us=CENTER_US[i]+SIGN[i]*US_PER_DEG[i]*target[i];if(us<MIN_US[i]||us>MAX_US[i])return false;
 }return true;
}
bool outputQ(){
 // Los dos flancos quedan separados por las seis unidades medidas.
 const float delta=q[0]-q1DirectionReference;
 if(fabsf(delta)>=Q1_DIRECTION_THRESHOLD){
  q1BacklashOffset=copysignf(Q1_BACKLASH_HALF,delta);
  q1DirectionReference=q[0];
 }
 for(int a=0;a<2;a++){
  const float compensated=a==0?q[a]+q1BacklashOffset:q[a];
  const float angle=fmaxf(-Q_LIMIT,fminf(Q_LIMIT,compensated));
  float us=CENTER_US[a]+SIGN[a]*US_PER_DEG[a]*angle;us=fmaxf(MIN_US[a],fminf(MAX_US[a],us));
  uint16_t count=uint16_t(lroundf(us*OSC_HZ[a]/((PRESCALE+1)*1000000.0f)));
  if(!channelWrite(PCA[a],0,count)){fault();return false;}
 }return true;
}
float progress(float elapsed){
 if(distance<=0||elapsed>=duration)return 1;
 if(elapsed<=0)return 0;
 float x;
 if(elapsed<tAcc)x=0.5f*AMAX*elapsed*elapsed;
 else if(elapsed<tAcc+tCruise)x=dAcc+vPeak*(elapsed-tAcc);
 else {float remaining=duration-elapsed;x=distance-0.5f*AMAX*remaining*remaining;}
 return fmaxf(0,fminf(1,x/distance));
}
void plan(float a,float b){
 startQ[0]=q[0];startQ[1]=q[1];targetQ[0]=a;targetQ[1]=b;
 distance=fmaxf(fabsf(a-q[0]),fabsf(b-q[1]));
 if(distance<=VMAX*VMAX/AMAX){tAcc=sqrtf(distance/AMAX);tCruise=0;vPeak=AMAX*tAcc;}
 else {tAcc=VMAX/AMAX;vPeak=VMAX;tCruise=(distance-VMAX*VMAX/AMAX)/VMAX;}
 dAcc=0.5f*AMAX*tAcc*tAcc;duration=2*tAcc+tCruise;started=millis();moving=true;
}
void nextCircle(){float phi=2*PI*circleIndex/POINTS;plan(RADIUS*cosf(phi),RADIUS*sinf(phi));}
void updateMotion(){
 if(!armed)return;
 if(streaming){
  if(uint32_t(millis()-lastTrack)>TRACK_TIMEOUT_MS){hold();Serial.println("EVENT TRACK_TIMEOUT HOLD");return;}
  // La referencia ya viene filtrada del HTML. Sin perfil adicional ni rampa.
  q[0]=trackQ[0];q[1]=trackQ[1];outputQ();return;
 }
 if(!moving)return;
 float elapsed=uint32_t(millis()-started)*0.001f,s=progress(elapsed);
 for(int a=0;a<2;a++)q[a]=startQ[a]+(targetQ[a]-startQ[a])*s;
 if(!outputQ())return;
 if(elapsed>=duration){moving=false;if(circle){if(circleIndex<POINTS){++circleIndex;nextCircle();}else circle=false;}}
}
void reply(bool rs,const char* msg){
 if(!rs){Serial.println(msg);return;}delayMicroseconds(2000);digitalWrite(DIR485,HIGH);delayMicroseconds(30);
 Bus.printf("@%u %s\n",NODE_ID,msg);Bus.flush();delayMicroseconds(100);digitalWrite(DIR485,LOW);
}
bool outputCalibration(){
 const int axis=calibrationAxis;
 const auto ticks=uint16_t(lroundf(calibrationPulse*OSC_HZ[axis]/((PRESCALE+1)*1000000.0f)));
 if(!channelWrite(PCA[axis],0,ticks)){fault();return false;}
 Serial.printf("OK Q%d pulso=%.0f us\n",axis+1,calibrationPulse);
 return true;
}

void calibrate(const char* line,const char* cmd){
 int axis,step;
 char extra;
 if(strcmp(cmd,"CAL")==0&&sscanf(line,"CAL %d %c",&axis,&extra)==1&&axis>=1&&axis<=2){
  if(armed||calibrationAxis>=0){Serial.println("ERR enviar OFF antes de CAL");return;}
  calibrationAxis=axis-1;
  calibrationPulse=CENTER_US[calibrationAxis];
  calibrationOutputActive=false;
  Serial.printf("OK Q%d seleccionado, PWM apagado; STEP 0 aplica %.0f us\n",axis,calibrationPulse);
  return;
 }
 if(strcmp(line,"CALSHOW")==0){
  for(int i=0;i<2;i++){
   Serial.printf("Q%d MIN=%.0f CENTER=%.0f MAX=%.0f us (0 = sin marcar)\n",
     i+1,calibrationMarks[i][0],calibrationMarks[i][1],calibrationMarks[i][2]);
  }
  return;
 }
 if(calibrationAxis<0){Serial.println("ERR primero CAL 1 o CAL 2");return;}
 if(strcmp(cmd,"STEP")==0){
  if(sscanf(line,"STEP %d %c",&step,&extra)!=1||step < -MAX_STEP_US||step > MAX_STEP_US){
   Serial.printf("ERR usar STEP entre -%d y %d us\n",MAX_STEP_US,MAX_STEP_US);return;
  }
  const float next=calibrationPulse+step;
  if(next<MIN_US[calibrationAxis]||next>MAX_US[calibrationAxis]){
   Serial.println("ERR limite de pulso del firmware");return;
  }
  calibrationPulse=next;
  calibrationOutputActive=outputCalibration();
  return;
 }
 int mark=-1;
 if(strcmp(line,"MARK MIN")==0)mark=0;
 if(strcmp(line,"MARK CENTER")==0)mark=1;
 if(strcmp(line,"MARK MAX")==0)mark=2;
 if(mark<0){Serial.println("ERR usar STEP o MARK MIN/CENTER/MAX");return;}
 if(!calibrationOutputActive){Serial.println("ERR aplica el pulso con STEP primero");return;}
 calibrationMarks[calibrationAxis][mark]=calibrationPulse;
 Serial.printf("OK Q%d pulso anotado: %.0f us\n",calibrationAxis+1,calibrationPulse);
}

void execute(char* line,bool rs){
 if(rs){unsigned id;int n=0;if(sscanf(line,"@%u %n",&id,&n)!=1||n==0||id!=NODE_ID)return;line+=n;}
 char cmd[16]={0},extra;float a,b;if(sscanf(line,"%15s",cmd)!=1)return;
 if(strcmp(line,"OFF")==0){armed=false;calibrationAxis=-1;hold();if(!allOff()){fault();reply(rs,"ERR OFF no confirmado; revisar potencia");return;}reply(rs,"OK OFF por registros; potencia sigue conectada");return;}
 if(strcmp(line,"STATUS")==0){
  char out[144];snprintf(out,sizeof(out),"OK health=%d armed=%d busy=%d q1=%.2f q2=%.2f proto=SOFIA_TRACK1 stream=%d",healthy,armed,moving,q[0],q[1],streaming);
  reply(rs,out);return;
 }
 if(!healthy){reply(rs,"ERR I2C reiniciar");return;}
 if(strcmp(cmd,"CAL")==0||strcmp(cmd,"STEP")==0||strcmp(cmd,"MARK")==0||strcmp(cmd,"CALSHOW")==0){
  if(rs){reply(rs,"ERR calibracion solo por USB");return;}
  calibrate(line,cmd);return;
 }
 if(calibrationAxis>=0){reply(rs,"ERR calibracion activa; enviar OFF para salir");return;}
 if(strcmp(line,"ARM")==0){
  if(armed){reply(rs,"OK ya habilitado");return;}q[0]=0;q[1]=0;hold();
  q1DirectionReference=0;q1BacklashOffset=0;
  if(!outputQ()){reply(rs,"ERR I2C");return;}armed=true;reply(rs,"OK centro comandado");return;
 }
 if(!armed){reply(rs,"ERR enviar ARM primero");return;}
 if(strcmp(line,"STOP")==0){hold();reply(rs,"OK retiene ultima consigna");return;}
 if(strcmp(line,"STREAM")==0){
  if(rs){reply(rs,"ERR STREAM solo USB");return;}
  if(streaming){reply(rs,"OK STREAM activo");return;}
  if(moving){reply(rs,"ERR BUSY; esperar o STOP");return;}
  hold();streaming=true;lastTrack=millis();reply(rs,"OK STREAM filtros HTML");return;
 }
 if(strcmp(cmd,"TRACK")==0&&sscanf(line,"%15s %f %f %c",cmd,&a,&b,&extra)==3){
  if(rs){reply(rs,"ERR TRACK solo USB");return;}
  if(!streaming){reply(rs,"ERR enviar STREAM primero");return;}
  if(!validTarget(a,b)){reply(rs,"ERR angulo/pulso fuera de rango");return;}
  trackQ[0]=a;trackQ[1]=b;lastTrack=millis();reply(rs,"OK TRACK");return;
 }
 if(streaming){reply(rs,"ERR STREAM activo; STOP antes de MOVE o CIRCLE");return;}
 if(moving){reply(rs,"ERR BUSY; esperar o STOP");return;}
 if(strcmp(line,"CIRCLE")==0){
  if(!validTarget(RADIUS,RADIUS)||!validTarget(-RADIUS,-RADIUS)){reply(rs,"ERR radio excede limites");return;}
  circle=true;circleIndex=0;nextCircle();reply(rs,"OK circulo por tramos");return;
 }
 if(strcmp(cmd,"MOVE")==0&&sscanf(line,"%15s %f %f %c",cmd,&a,&b,&extra)==3){
  if(!validTarget(a,b)){reply(rs,"ERR angulo/pulso fuera de rango; limite angular +/-20 grados");return;}
  circle=false;plan(a,b);reply(rs,"OK MOVE");return;
 }
 reply(rs,"ERR comando");
}
void poll(Stream& port,char* buf,size_t& n,bool& dropping,bool rs){
 for(int k=0;k<64&&port.available();k++){
  char c=port.read();if(c=='\r')continue;
  if(c=='\n'){if(!dropping){buf[n]=0;execute(buf,rs);}n=0;dropping=false;}
  else if(!dropping){if(n<95)buf[n++]=c;else{n=0;dropping=true;}}
 }
}
void setup(){
 digitalWrite(DIR485,LOW);pinMode(DIR485,OUTPUT);Serial.begin(115200);Bus.begin(19200,SERIAL_8N1,RX485,TX485);
 if(!Wire.begin(21,22,100000)){fault();return;}Wire.setTimeOut(20);
 if(!allOff()){fault();return;}bool a=initPCA(PCA[0]),b=initPCA(PCA[1]);healthy=a&&b;
 if(!validTarget(0,0)){allOff();healthy=false;Serial.println("ERR centros fuera de limites");return;}
 if(!healthy){fault();return;}
 Serial.println("MOVE/CIRCLE: VMAX=150 grados/s, AMAX=120 grados/s^2. TRACK: filtros HTML, sin perfil adicional.");
 Serial.println("Listo: ARM, MOVE q1 q2, CIRCLE, STOP, OFF, STATUS, STREAM, TRACK q1 q2. Fin de linea NL.");
 Serial.printf("Calibracion USB: CAL 1/2, STEP -%d..%d, MARK MIN/CENTER/MAX, CALSHOW, OFF.\n",
   MAX_STEP_US,MAX_STEP_US);
}
void loop(){
 uint32_t now=millis();if(uint32_t(now-tick)>=TS_MS){tick=now;updateMotion();}
 poll(Serial,usbLine,usbN,usbDrop,false);poll(Bus,rsLine,rsN,rsDrop,true);
}
