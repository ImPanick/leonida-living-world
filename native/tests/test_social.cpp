#include "living_world.hpp"
#include <cassert>
#include <iostream>
#include <limits>

using namespace living_world;
struct Fake final: Port {
    struct Turn { Ref actor; Position target; unsigned duration; };
    std::vector<Turn> turns;std::vector<std::string> messages;bool accept{true};unsigned attempts{}, reject_attempt{};
    bool turn(Ref a,Position p,unsigned d) override {++attempts;if (!accept || attempts==reject_attempt) return false;turns.push_back({a,p,d});return true;}
    void subtitle(const std::string& text,unsigned) override {messages.push_back(text);}
};
Context safe_context() {
    Context c;c.authorization={RuntimeMode::offline_story,1,true};c.player={1,1};c.sdk_ready=c.story_known=c.flow_running=c.flow_ticking=c.foreground=c.faded_in=c.autosave_known=true;return c;
}
Actor safe_actor(std::uint64_t id=2) {
    Actor a;a.id={id,1};a.position={1,0,0};a.exists=a.human=a.on_screen=a.stopped=true;return a;
}
int main() {
    unsigned cases=0;
    for(auto mode:{RuntimeMode::unknown,RuntimeMode::online,RuntimeMode::transitioning}) {
        SocialWorld w;w.arm(true);Fake p;auto c=safe_context();c.authorization.mode=mode;
        w.tick(c,{safe_actor()},0,true,p);assert(p.turns.empty() && p.messages.empty());++cases;
    }
    {SocialWorld w;Fake p;w.tick(safe_context(),{safe_actor()},0,true,p);assert(p.turns.empty());++cases;}
    {SocialWorld w;w.arm(true);Fake p;auto c=safe_context();
     for (unsigned i=0;i<8;++i) w.tick(c,{safe_actor()},i==0?0:i==1?1000:(i-1)*5000,true,p);
     assert(p.turns.size()==7);assert(p.messages[3]=="I need to get going.");
     for (const auto& turn:p.turns) { assert(turn.duration==1500); } ++cases;}
    for (unsigned i=0;i<13;++i) {SocialWorld w;w.arm(true);Fake p;auto c=safe_context();
        switch(i) {case 0:c.sdk_ready=false;break;case 1:c.story_known=false;break;case 2:c.flow_ticking=false;break;
        case 3:c.flow_busy=true;break;case 4:c.autosave_known=false;break;case 5:c.autosave=true;break;
        case 6:c.menu_open=true;break;case 7:c.foreground=false;break;case 8:c.loading=true;break;
        case 9:c.faded_in=false;break;case 10:c.interrupted=true;break;case 11:c.player_in_vehicle=true;break;case 12:c.player_dead=true;break;}
        w.tick(c,{safe_actor()},0,true,p);assert(p.turns.empty());++cases;}
    for (unsigned i=0;i<12;++i) {SocialWorld w;w.arm(true);Fake p;auto a=safe_actor();
        switch(i) {case 0:a.mission=true;break;case 1:a.player=true;break;case 2:a.on_screen=false;break;
        case 3:a.in_vehicle=true;break;case 4:a.fleeing=true;break;case 5:a.scenario=true;break;
        case 6:a.combat=true;break;case 7:a.shooting=true;break;case 8:a.dead=true;break;
        case 9:a.speed=1;break;case 10:a.exists=false;break;case 11:a.position.x=100;break;}
        w.tick(safe_context(),{a},0,true,p);assert(p.turns.empty());++cases;}
    {SocialWorld w;w.arm(true);Fake p;p.accept=false;w.tick(safe_context(),{safe_actor()},0,true,p);assert(p.messages.empty());++cases;}
    {SocialWorld w;w.arm(true);Fake p;auto c=safe_context();w.tick(c,{safe_actor()},0,true,p);c.player={1,2};w.tick(c,{safe_actor()},6000,true,p);assert(!w.armed());assert(p.turns.size()==1);++cases;}
    {SocialWorld w;w.arm(true);Fake p;auto a=safe_actor(),b=safe_actor(3);b.position={2,0,0};
     for (unsigned i=0;i<100000;++i) w.tick(safe_context(),{a,b},static_cast<std::uint64_t>(i)*5000,false,p);
     assert(p.turns.size()>0 && p.turns.size()<2000);for(auto& t:p.turns) assert(t.actor!=safe_context().player);++cases;}
    {SocialWorld w;w.arm(true);Fake p;std::vector<Actor> actors(65,safe_actor());w.tick(safe_context(),actors,0,true,p);assert(p.turns.empty());++cases;}
    {SocialWorld w;w.arm(true);Fake p;w.settings.chance_permyriad=0;for(unsigned i=0;i<100;++i)w.tick(safe_context(),{safe_actor(),safe_actor(3)},i*5000,false,p);assert(p.turns.empty());++cases;}
    for(unsigned guard=0;guard<8;++guard) {SocialWorld w;w.arm(true);Fake p;auto c=safe_context();auto a=safe_actor();
        switch(guard) {case 0:c.flow_running=false;break;case 1:c.player_combat=true;break;case 2:c.player={};break;
        case 3:c.position.x=std::numeric_limits<float>::quiet_NaN();break;case 4:a.human=false;break;
        case 5:a.speed=-1;break;case 6:a.id={};break;case 7:a.speed=std::numeric_limits<float>::infinity();break;}
        w.tick(c,{a},0,true,p);assert(p.turns.empty());++cases;}
    {SocialWorld w;w.arm(true);Fake p;w.settings.radius_m=16;w.tick(safe_context(),{safe_actor()},0,true,p);assert(!w.armed());assert(p.turns.empty());++cases;}
    {SocialWorld w;w.arm(true);Fake p;w.tick(safe_context(),{safe_actor()},0,true,p);w.arm(false);w.tick(safe_context(),{safe_actor()},6000,true,p);assert(p.turns.size()==1);++cases;}
    {SocialWorld w;w.arm(true);w.settings.chance_permyriad=2000;Fake p;p.reject_attempt=2;
     for(unsigned i=0;i<100 && p.attempts<2;++i) w.tick(safe_context(),{safe_actor(),safe_actor(3)},i*5000,false,p);
     assert(p.attempts==2 && p.turns.size()==1 && p.messages.empty());++cases;}
    {SocialWorld w;w.arm(true);Fake p;
     for(unsigned i=0;i<64;++i) w.tick(safe_context(),{safe_actor(i+2)},i*100,true,p);
     w.tick(safe_context(),{safe_actor(1000)},6500,true,p);assert(p.turns.size()==64);++cases;}
    std::cout<<"Native policy fixtures passed: "<<cases<<"\n";
}
