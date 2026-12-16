#include "../firmware/src/display.h"
#include <cassert>
#include <string>
#include <cstdio>
using namespace clawd;
using std::string;

string msg(string state, char mode='N'){
    state.resize(64,'.');
    return string("C11501")+mode+state;
}
void push(Display& d, const string& s, unsigned now){
    assert(d.packet(s.c_str(), now));d.render(now);
}
int lit(Display &d) {
    int count=0; for(auto p:d.pixels)count+=(p!=0);return count;
}
int main() {
    Display d;
    d.render(0);assert(!d.linked && lit(d)==4);
    assert(!d.packet("C11501N",0));
    assert(!d.packet(msg("?",'Z').c_str(),0));
    assert(!d.packet(msg("B").replace(2,2,"16").c_str(),0));
    push(d,msg("BTWRED"),10);assert(lit(d)==6);
    d.pickup(11);assert(d.effect=='N'); // a prompt always wins
    push(d,msg("BT"),20);d.pickup(21);assert(d.effect=='P');
    d.render(250);assert(lit(d)==2);
    d.render(600);assert(lit(d)==20); // eyes
    d.render(2550);assert(lit(d)>0);
    push(d,msg("B"),3100);d.render(5021);assert(d.effect=='N');
    d.pickup(6000);assert(d.effect=='N'); // cooldown
    d.render(7200);assert(!d.linked && lit(d)==4);
    push(d,msg("",'Z'),18000);d.pickup(18100);assert(d.effect=='P');
    push(d,msg("EEE",'F'),18200);assert(d.effect=='F');
    push(d,msg("EEEEE",'G'),18700);assert(d.effect=='G');
    push(d,msg("EEEEEEEE",'H'),19100);assert(d.effect=='H');
    push(d,msg("EEEW"),19300);assert(d.effect=='N' && lit(d)==4);
    push(d,msg("DD",'C'),20000);assert(d.effect=='C');
    push(d,msg("B"),20100);assert(d.effect=='N');
    for(char m:string("CFGHpZ")){
        Display fx;
        string pattern=fire(m)?"EEEEEEEE":m=='C'?"DD":m=='p'?"B":"";
        for(unsigned t=0;t<5100;t+=40) {
            if(t%1000==0)push(fx,msg(pattern,t && m!='Z'?'N':m),t);
            fx.render(t);
            RGB out[64];fx.output(out);
            unsigned total=0;
            for(RGB px:out)for(unsigned j=0;j<3;j++){
                unsigned ch=(px>>(8*j))&255;assert(ch<=38);total+=ch;
            }
            assert(total<=1200);
            if(t>=5000)assert(fx.effect=='N');
        }
    }
    Display full;
    push(full,msg(string(64,'D')),200);assert(lit(full)==64);
    RGB out[64];
    for(int r=0;r<4;r++){
        full.rotation=r;full.output(out);
        for(auto c:out)assert(c!=0);
    }
    Lift sensor;
    for(int j=0;j<50;j++)assert(!sensor.sample(0,0,1,1));
    assert(!sensor.sample(.3f,0,1.3f,40)); // short tap
    for(int j=0;j<10;j++)assert(!sensor.sample(0,0,1,2));
    for(int j=0;j<3;j++)assert(!sensor.sample(.4f,0,.91f,40));
    assert(sensor.sample(.4f,0,.91f,40));
    puts("PASS: packet parser, 64 LEDs, all scenes, motion, alerts, timeout, brightness");
}
