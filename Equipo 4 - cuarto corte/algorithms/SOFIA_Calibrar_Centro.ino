/* Calibracion manual de CENTRO sOFIa, dos servos.
 ESP32 WROOM clasico: SDA21, SCL22; PCA q1=0x40, q2=0x41, CH0 ambos.
 OE de AMBOS PCA a GND; GPIO23 DESCONECTADO de OE, no se utiliza.
 VCC PCA=3.3V; V+ servos=fuente externa 5V; GND comun. Sin MAX485.
 Serial 115200, Nueva linea. No necesita bibliotecas adicionales.
 ON 1 / ON 2: habilitar eje al ultimo pulso (inicial 1500us).
 US 1 1510: pulso absoluto. STEP 1 -5: cambiar -5us.
 CENTER 1 / CENTER 2: marcar pulso actual como centro mecanico q=0.
 SHOW: estado, ticks y centros. EXPORT: imprimir CENTER_US para programa principal.
 OFF: apagar pulsos via I2C; OE permanece en GND. No corta potencia.
 Centros SOLO en RAM: copiar EXPORT antes de reiniciar o cargar otro sketch.
 Calibra offset, NO escala grados/us ni limites mecanicos. No mide el angulo.
 IMPORTANTE: encender potencia servos despues de ver LISTO; el PCA puede
 conservar pulsos del sketch anterior durante un reset del ESP32.
*/
#include <Arduino.h>
#include <Wire.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
constexpr uint8_t PCA[2]={0x40,0x41};
constexpr uint8_t PRESCALE=121;
constexpr float OSC_HZ=25000000.0f;
constexpr float MIN_US=1000, MAX_US=2000; // limites provisionales, NO barrido automatico
float pulse[2]={1500,1500}, center[2]={1500,1500};
bool enabled[2]={false,false}, marked[2]={false,false}, healthy=false;
char lineBuffer[80]; unsigned used=0; bool discardLine=false;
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

float tickUs(){return (PRESCALE+1)*1000000.0f/OSC_HZ;}
uint16_t ticksFor(float us){return uint16_t(lroundf(us/tickUs()));}
void fail(){
  healthy=false;
  // Mejor esfuerzo: con OE a GND, un bus averiado puede impedir apagar pulsos.
  bool a=regWrite(PCA[0],0xFD,0x10);
  bool b=regWrite(PCA[1],0xFD,0x10);
  enabled[0]=enabled[1]=false;
  Serial.printf("ERR I2C. OFF confirmado: q1=%d q2=%d. Cortar potencia si es necesario; reiniciar.\n",a,b);
}
void show(){
  for(int a=0;a<2;a++){
    Serial.printf("q%d: %s, solicitado=%.1f us, ticks=%u, pulso nominal=%.2f us\n",
       a+1,enabled[a]?"ON":"OFF",pulse[a],unsigned(ticksFor(pulse[a])),ticksFor(pulse[a])*tickUs());
    if(marked[a]) Serial.printf("  CENTRO=%.1f us; correccion respecto a 1500us=%+.1f us\n",center[a],center[a]-1500);
    else Serial.println("  CENTRO pendiente de confirmar con CENTER.");
  }
}
bool applyPulse(int a,float us){
  if(!isfinite(us)||us<MIN_US||us>MAX_US){Serial.println("ERR rango permitido: 1000-2000 us.");return false;}
  if(!channelWrite(PCA[a],0,ticksFor(us))){fail();return false;}
  pulse[a]=us; enabled[a]=true;return true;
}
void command(char* line){
  char cmd[16]={0}, extra;int axis;float val;
  if(strcmp(line,"SHOW")==0){show();return;}
  if(strcmp(line,"EXPORT")==0){
    if(!marked[0]||!marked[1]){Serial.println("ERR confirmar CENTER 1 y CENTER 2 primero.");return;}
    Serial.println("// Orden: q1 (0x40), q2 (0x41). Copiar al programa principal:");
    Serial.printf("constexpr float CENTER_US[2] = {%.1ff, %.1ff};\n",center[0],center[1]);
    Serial.printf("// Correcciones respecto a 1500 us: q1=%+.1f us, q2=%+.1f us\n",center[0]-1500,center[1]-1500);
    Serial.println("// No guardado en flash; copiar antes de reset. Mismos prescaler y oscilador.");return;
  }
  if(strcmp(line,"OFF")==0){
    bool a=channelWrite(PCA[0],0,0,true),b=channelWrite(PCA[1],0,0,true);
    if(!a||!b){fail();return;}
    enabled[0]=enabled[1]=false;Serial.println("OK OFF por registro PWM (sin cortar potencia).");return;
  }
  if(!healthy){Serial.println("ERR I2C: revisar y reiniciar.");return;}
  if(sscanf(line,"%15s %d %c",cmd,&axis,&extra)==2 && axis>=1 && axis<=2){
    int a=axis-1;
    if(strcmp(cmd,"ON")==0){if(applyPulse(a,pulse[a]))show();return;}
    if(strcmp(cmd,"CENTER")==0){
      if(!enabled[a]){Serial.println("ERR habilitar eje con ON primero.");return;}
      center[a]=pulse[a];marked[a]=true;show();return;
    }
  }
  if(sscanf(line,"%15s %d %f %c",cmd,&axis,&val,&extra)==3 && axis>=1 && axis<=2){
    int a=axis-1;
    if(strcmp(cmd,"US")==0||strcmp(cmd,"STEP")==0){
      if(!enabled[a]){Serial.println("ERR enviar ON para ese eje primero.");return;}
      float next=strcmp(cmd,"STEP")==0?pulse[a]+val:val;
      if(applyPulse(a,next))show();return;
    }
  }
  Serial.println("Comandos: ON 1 | ON 2 | US 1 1510 | STEP 1 -5 | CENTER 1 | CENTER 2 | SHOW | EXPORT | OFF");
}
void setup(){
  // GPIO23 intencionalmente sin configurar: OE conectado directamente a GND.
  Serial.begin(115200);
  if(!Wire.begin(21,22,100000)){fail();return;}
  Wire.setTimeOut(20);
  // ALL_LED_OFF apaga posibles pulsos heredados del programa anterior.
  bool a=regWrite(PCA[0],0xFD,0x10),b=regWrite(PCA[1],0xFD,0x10);
  if(!a||!b){fail();return;}
  a=initPCA(PCA[0]);b=initPCA(PCA[1]);
  if(!a||!b){fail();return;}
  // Canales individuales ya apagados; quitar override global.
  a=regWrite(PCA[0],0xFD,0);b=regWrite(PCA[1],0xFD,0);
  if(!a||!b){fail();return;}
  healthy=true;
  Serial.println("LISTO. OE a GND; GPIO23 desconectado. Encender fuente servos y enviar ON 1 / ON 2.");
  Serial.println("Ajustar con STEP eje +/-5 o US eje pulso. Confirmar CENTER eje, luego EXPORT.");
  show();
}
void loop(){
  while(Serial.available()){
    char c=Serial.read();if(c=='\r')continue;
    if(c=='\n'){
      if(!discardLine){lineBuffer[used]=0;command(lineBuffer);}
      else Serial.println("ERR linea demasiado larga.");
      used=0;discardLine=false;
    }else if(!discardLine){
      if(used<sizeof(lineBuffer)-1)lineBuffer[used++]=c;
      else discardLine=true;
    }
  }
}
