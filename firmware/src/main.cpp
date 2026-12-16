#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_NeoPixel.h>
#include "display.h"

using namespace clawd;
Adafruit_NeoPixel matrix(64,14,NEO_RGB + NEO_KHZ800);
Display screen;
Lift lift;
uint8_t imu=0;
uint32_t beacon=0, frame=0, sampleTime=0;
char line[72];
size_t used=0;

bool writeReg(uint8_t reg,uint8_t v){
  Wire.beginTransmission(imu); Wire.write(reg); Wire.write(v);
  return Wire.endTransmission()==0;
}
bool readRegs(uint8_t reg,uint8_t *dst,uint8_t n){
  Wire.beginTransmission(imu); Wire.write(reg);
  if(Wire.endTransmission(false)!=0 || Wire.requestFrom(imu,n)!=n) return false;
  for(int i=0;i<n;i++)dst[i]=Wire.read();
  return true;
}
void beginIMU(){
  Wire.begin(11,12,400000); Wire.setTimeOut(20);
  uint8_t who=0;
  for(uint8_t a=0x6a;a<=0x6b;a++){
    imu=a;
    if(!readRegs(0,&who,1) || who!=5)continue;
    // Auto increment, stop, +/-4 g, +/-512 dps, run both axes.
    if(writeReg(2,0x40)&&writeReg(8,0)&&writeReg(3,0x16)&&writeReg(4,0x56)&&writeReg(8,3))return;
  }
  imu=0; // the status display still works
}
void motion(uint32_t now){
  uint8_t raw[12];
  if(!readRegs(0x35,raw,12))return;
  float v[6];
  for(int i=0;i<6;i++)v[i]=int16_t(raw[2*i]|(raw[2*i+1]<<8))/(i<3?8192.f:64.f);
  float g=sqrtf(v[3]*v[3]+v[4]*v[4]+v[5]*v[5]);
  if(lift.sample(v[0],v[1],v[2],g))screen.pickup(now);
}
void setup(){
  Serial.begin(115200);
  matrix.begin(); matrix.clear(); matrix.show();
  delay(60); beginIMU();
}
void loop(){
  uint32_t now=millis();
  if(now-beacon>=750){
    beacon=now;
    if(Serial) Serial.println(imu?"CLAWD64/1 IMU=1":"CLAWD64/1 IMU=0");
  }
  for(int i=0;i<256 && Serial.available();i++){
    char c=Serial.read();
    if(c=='\n'){
      if(used==71){
        line[71]=0;
        if(screen.packet(line,now))Serial.println("C1 OK");
      }
      used=0;
    }else if(c!='\r'&&used<sizeof(line))line[used++]=c;
  }
  if(imu&&screen.motion&&now-sampleTime>=20){sampleTime=now;motion(now);}
  if(now-frame>=40){
    frame=now;
    RGB out[64];
    screen.render(now); screen.output(out);
    for(int i=0;i<64;i++)matrix.setPixelColor(i,out[i]);
    matrix.show();
  }
  delay(2);
}
