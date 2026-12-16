#pragma once
#include <stdint.h>
#include <string.h>
#include <math.h>

// Pure display engine; runs unchanged in the native regression tests.
namespace clawd {
using RGB = uint32_t;
constexpr RGB sky=0x40bfff, ice=0xbcedff, mint=0x3dff7e, sea=0x15efad, sun=0xffce2f;
constexpr RGB lilac=0xb277ff, pink=0xff459a, red=0xff1804, orange=0xff6904;
inline RGB dim(RGB c, unsigned k) {
  return ((((c>>16)*k)/255)<<16) | (((((c>>8)&255)*k)/255)<<8) | ((c&255)*k/255);
}
inline int pulse(uint32_t t, int period, int lo) {
  return lo + int((255-lo)*(.5f-.5f*cosf((t%period)*6.2831853f/period)));
}
inline bool fire(char m) { return m=='F' || m=='G' || m=='H'; }

struct Display {
  RGB pixels[64]={}, frozen[64]={};
  char grid[65]={}, effect='N';
  bool linked=false, sleeping=false, motion=true, waiting=false, working=false;
  int brightness=15, rotation=0;
  uint32_t last=0, start=0, reviewed=0;
  bool cooldown=false;

  void put(int x,int y,RGB c,int k=255) {
    if ((unsigned)x<8 && (unsigned)y<8) pixels[8*y+x]=dim(c,k);
  }
  void set(char mode,uint32_t now) { effect=mode; start=now; }
  void pickup(uint32_t now, bool demo=false) {
    if (!linked || waiting || fire(effect) || effect=='P') return;
    if (!demo && (!motion || (!working && !sleeping) || (cooldown && now-reviewed<15000))) return;
    memcpy(frozen,pixels,sizeof(frozen)); set('P',now); reviewed=now; cooldown=true;
  }
  bool packet(const char *s,uint32_t now) {
    if (strlen(s)!=71 || s[0]!='C'||s[1]!='1' || s[2]<'0'||s[2]>'1' || s[3]<'0'||s[3]>'9' ||
        s[4]<'0'||s[4]>'3' || s[5]<'0'||s[5]>'1'|| !strchr("NZCFGHp",s[6])) return false;
    int b=(s[2]-'0')*10+s[3]-'0';
    if (b<1||b>15 || strspn(s+7,".BTWRDE")!=64) return false;
    brightness=b; rotation=s[4]-'0'; motion=s[5]=='1';
    memcpy(grid,s+7,65);
    bool busy=strpbrk(grid,"BTR")!=nullptr;
    waiting=strchr(grid,'W')!=nullptr;
    working=busy||waiting;
    char m=s[6];
    linked=true; last=now; sleeping=m=='Z'&&!working&&!strchr(grid,'E');
    if (waiting || (effect=='C' && (working||strchr(grid,'E')))) set('N',now);
    if (!waiting) {
      if (fire(m)) {
        if (fire(effect)) effect=m; else set(m,now);
      } else if (m=='p') pickup(now,true);
      else if (m=='C' && !working && !strchr(grid,'E') && effect=='N') set('C',now);
    }
    return true;
  }
  void dashboard(uint32_t now) {
    for (unsigned i=0;i<64;i++) {
      switch (grid[i]) {
      case 'B': pixels[i]=dim(0x298bff,pulse(now+i*83,2000,74)); break;
      case 'T': pixels[i]=dim(0xbd47ff,pulse(now+i*67,770,90)); break;
      case 'R': pixels[i]=dim(orange,pulse(now,1060,85)); break;
      case 'W': pixels[i]=dim(sun,now%800<440?255:24); break;
      case 'D': pixels[i]=mint; break;
      case 'E': pixels[i]=dim(red,pulse(now,1200,95)); break;
      }
    }
  }
  void zee(int x,int y,int h,int k) {
    for (int j=0;j<h;j++){ put(x+j,y,sky,k); put(x+j,y+h-1,sky,k); }
    for (int j=1;j<h-1;j++) put(x+h-1-j,y+j,sky,k);
  }
  void burst(int x,int y,int f,RGB c) {
    if (f<0||f>=11) return;
    if (f<3) { put(x,y,0xffed92); return; }
    for(int dx=-1;dx<=1;dx++) for(int dy=-1;dy<=1;dy++) if(dx||dy) {
      int r=1+(f-3)/((dx&&dy)?5:3);
      put(x+r*dx,y+r*dy+(f>=9),c,255-25*(f-3));
    }
  }
  void success(int f) {
    if(f<16||f>=36) {
      const int y[]={4,5,6,5,4,3,2,1};
      for (int x=0;x<8&&x<=f;x++){put(x,y[x],mint);put(x,y[x]-1,mint,172);}
    } else {
      burst(2,2,f-16,sun); burst(5,4,f-19,lilac); burst(2,5,f-22,sea); burst(5,2,f-25,pink);
    }
  }
  void flames(int f) {
    const int base[]={2,3,4,3,4,4,3,2};
    for (int x=0;x<8;x++) {
      if(effect!='H') {
        put(x,5,0x99b9c9);
        if (x>0&&x<7){put(x,6,x==2||x==5?0x8babb4:0x567989);put(x,7,0x7395a5);}
      }
      int h=base[x]+int(roundf(.88f*sinf(x*2.7f+f*.5236f)+.52f*cosf(x+f*.7854f)));
      h+=effect=='H'?4:effect=='G'?1:-1;
      int bottom=effect=='H'?7:4;
      for (int j=0;j<h;j++) put(x,bottom-j,j==h-1?red:j>=h-3?orange:sun);
    }
    for(int i=0;i<2;i++){int k=(f+i*6)%12; if(k<5)put(1+5*i,1-k/3,orange,245-35*k);}
  }
  void review(int f,uint32_t now) {
    if(f<5){memcpy(pixels,frozen,sizeof(pixels));return;}
    if(f<20) {
      bool blink=f==12||f==13;
      for(int a=0;a<2;a++) for(int y=2;y<=5;y++) for(int x=0;x<3;x++) {
        if(blink ? y!=4 : ((y==3||y==4)&&x==(f<12?0:2)))continue;
        put(a*5+x,y,ice);
      }
    } else if(f<40) {
      int lines[]={4,6,3,7,5,6,3};
      for(int i=0;i<7;i++) {
        int y=1+i*2-(f>=28?(f-28)/3*2:0), len=(f-20-i*3)*3+1;
        for(int x=0;x<lines[i]&&x<len;x++) put(x,y,i%2?sky:sea,195);
        if((f-20)/3==i) put(len>lines[i]?lines[i]:len,y,0xfff9da);
      }
    } else dashboard(now);
  }
  void render(uint32_t now) {
    memset(pixels,0,sizeof(pixels));
    if(cooldown&&now-reviewed>=15000) cooldown=false;
    if(!linked||now-last>=4000) {
      linked=false; effect='N';
      for(int x=2;x<6;x++) put(x,4,red,pulse(now,2600,24)/3);
      return;
    }
    uint32_t elapsed=now-start;
    if(elapsed>=5000) effect='N';
    int f=elapsed/100;
    if (fire(effect)) flames(f);
    else if(effect=='P') review(f,now);
    else if(effect=='C') success(f);
    else if(sleeping) {
      int dy=(now/1500)%2; int k=pulse(now,3000,70);
      zee(0,4-dy,4,k/2); zee(5,1-dy,3,k/3);
    } else dashboard(now);
  }
  // 15% per channel maximum, plus a total channel budget on dense scenes.
  void output(RGB *dst) const {
    unsigned sum=0;
    for (auto v:pixels) sum+=(v>>16)+((v>>8)&255)+(v&255);
    unsigned k=brightness*255/100;
    if(sum*k>1200*255)k=1200*255/sum;
    for(int i=0;i<64;i++){
      int x=i%8,y=i/8;
      for(int r=0;r<rotation;r++){int a=x;x=7-y;y=a;}
      dst[y*8+x]=dim(pixels[i],k);
    }
  }
};

// Require a period at rest and sustained movement; a desk tap should not be enough.
struct Lift {
  float ref[3]={}; int stable=0, moving=0;
  bool sample(float x,float y,float z,float gyro) {
    float a=sqrtf(x*x+y*y+z*z);
    if(a<.1f || a>3.9f){stable=moving=0;return false;}
    if(!stable){ref[0]=x;ref[1]=y;ref[2]=z;}
    float dx=x-ref[0],dy=y-ref[1],dz=z-ref[2];
    float tilt=sqrtf(dx*dx+dy*dy+dz*dz);
    if(stable>=25 && ((gyro>22&&tilt>.10f)||fabsf(a-1)>.14f||tilt>.35f)) {
      if(++moving>=4) { stable=moving=0; return true; }
    } else {
      if(moving>0)--moving;
      if(fabsf(a-1)<.09f&&gyro<10) {
        if(stable<25) ++stable;
        ref[0]+=dx*.06f;ref[1]+=dy*.06f;ref[2]+=dz*.06f;
      } else if(stable<25) stable=0;
    }
    return false;
  }
};
}
