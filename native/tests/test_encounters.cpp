// Original policy/property fixtures; no SDK or game is executed here.
#include "encounters.hpp"
#include <cassert>
#include <iostream>
#include <limits>

using namespace living_world;
struct PortFixture final:Port {
    unsigned turns{},pauses{},messages{},attempts{},refuse_attempt{};
    std::vector<Ref> targeted;
    bool turn(Ref ref,Position target,unsigned duration) override {
        ++attempts;if(attempts==refuse_attempt)return false;
        assert(finite(target) && duration<=1500 && ref!=Ref({1,1}));++turns;targeted.push_back(ref);return true;
    }
    bool pause(Ref ref,unsigned duration) override {
        ++attempts;if(attempts==refuse_attempt)return false;
        assert(duration==1000 && ref!=Ref({1,1}));++pauses;targeted.push_back(ref);return true;
    }
    void subtitle(const std::string& text,unsigned duration) override {assert(!text.empty() && duration==2500);++messages;}
};
Context ready() {
    Context c;c.authorization={RuntimeMode::offline_story,1,true};c.player={1,1};c.sdk_ready=c.story_known=c.flow_running=c.flow_ticking=c.foreground=c.faded_in=c.autosave_known=true;
    c.encounters_ready=c.environment_known=true;c.hour=14;c.rain=0;return c;
}
std::vector<Actor> people() {
    std::vector<Actor> out;
    for(unsigned i=0;i<5;++i) {Actor a;a.id={i+2,0x100000001ull};a.position={3.f+i*0.4f,0,0};a.exists=a.human=a.on_screen=a.stopped=true;out.push_back(a);}
    return out;
}
std::uint64_t begin(EncounterDirector& d,Context& c,std::vector<Actor>& a,PortFixture& p,bool helpable=false) {
    d.settings.chance_permyriad=2000;assert(d.areas.add({c.position,AreaStyle::transit,60}));
    for(std::uint64_t now=0;now<1000000;now+=250) {
        d.tick(c,a,now,Intervention::none,p);
        if(d.scene().active() && (!helpable || d.can_help(c,a)))return now;
    }
    assert(false && "deterministic fixture did not discover eligible event");return 0;
}
int main() {
    unsigned cases=0;
    {Areas areas;assert(areas.locate({0,0,0})==0);
     assert(!areas.add({{std::numeric_limits<float>::quiet_NaN(),0,0},AreaStyle::quiet,60}));
     assert(!areas.add({{0,0,0},AreaStyle::quiet,0}));assert(!areas.add({{0,0,0},static_cast<AreaStyle>(99),60}));
     for(unsigned i=0;i<16;++i)assert(areas.add({{static_cast<float>(i)*100,0,0},static_cast<AreaStyle>(i%4),60}));
     assert(!areas.add({{2000,0,0},AreaStyle::quiet,60}));assert(areas.count()==16);assert(areas.locate({100,0,0})==2);++cases;}
    {auto quiet=profile(AreaStyle::quiet,23,0),evening=profile(AreaStyle::evening,23,0);
     assert(quiet.activity<evening.activity);assert(profile(AreaStyle::quiet,14,1).activity<profile(AreaStyle::quiet,14,0).activity);
     assert(profile(AreaStyle::transit,14,0).weights!=profile(AreaStyle::market,14,0).weights);++cases;}
    for(unsigned guard=0;guard<10;++guard) {
        EncounterDirector d;PortFixture p;auto c=ready();auto a=people();bool enabled=true;
        switch(guard) {case 0:c.encounters_ready=false;break;case 1:c.environment_known=false;break;case 2:c.hour=-1;break;
        case 3:c.hour=24;break;case 4:c.rain=std::numeric_limits<float>::quiet_NaN();break;case 5:c.rain=2;break;
        case 6:c.menu_open=true;break;case 7:c.autosave=true;break;case 8:enabled=false;break;case 9:a.resize(65);break;}
        d.settings.chance_permyriad=2000;
        for(unsigned i=0;i<1000;++i)d.tick(c,a,i*1000,Intervention::none,p,enabled);
        assert(d.stats().started==0 && p.attempts==0);++cases;
    }
    {EncounterDirector d;PortFixture p;auto c=ready();auto a=people();
     for(unsigned i=0;i<1000;++i)d.tick(c,a,i*500,Intervention::manual_greeting,p);
     assert(d.stats().started==0);++cases;}
    for(unsigned change=0;change<11;++change) {
        EncounterDirector d;PortFixture p;auto c=ready();auto a=people();auto now=begin(d,c,a,p);auto participants=d.scene().people;unsigned tasks=p.attempts;
        auto target=std::find_if(a.begin(),a.end(),[&](const Actor& actor){return actor.id==participants[0];});assert(target!=a.end());
        switch(change) {case 0:target->mission=true;break;case 1:target->id.b++;break;case 2:target->on_screen=false;break;
        case 3:target->position.x=40;break;case 4:target->speaking=true;break;case 5:target->ragdoll=true;break;
        case 6:target->injured=true;break;case 7:c.player.b++;break;case 8:c.encounters_ready=false;break;
        case 9:a.erase(target);break;case 10:a.push_back(*target);break;}
        d.tick(c,a,now+2000,Intervention::none,p);
        assert(!d.scene().active() && p.attempts==tasks && d.stats().cancelled==1);++cases;
    }
    {EncounterDirector d;PortFixture p;auto c=ready();auto a=people();auto now=begin(d,c,a,p,true);unsigned count=d.scene().count;
     d.tick(c,a,now+250,Intervention::help,p);unsigned tasks=p.attempts;
     assert(d.stats().interventions==1 && d.scene().helped);
     for(unsigned i=2;i<6;++i)d.tick(c,a,now+i*250,Intervention::help,p);
     assert(d.stats().interventions==1 && p.attempts==tasks);
     d.tick(c,a,now+2000,Intervention::none,p);assert(!d.scene().active());assert(count<=3);++cases;}
    {EncounterDirector d;PortFixture p;auto c=ready();auto a=people();auto now=begin(d,c,a,p,true);
     d.tick(c,a,now+250,Intervention::ignore,p);assert(d.scene().active() && d.scene().ignored);
     for(unsigned i=1;i<7;++i)d.tick(c,a,now+i*1000,Intervention::none,p);
     assert(d.stats().finished>0 && d.stats().interventions==0 && p.pauses>0);++cases;}
    {EncounterDirector d;PortFixture p;auto c=ready();auto a=people();p.refuse_attempt=2;begin(d,c,a,p);
     // A later successful episode may start after refusal; the refused one is cancelled and never rewards.
     assert(d.stats().cancelled>=1);++cases;}
    {EncounterDirector d;PortFixture p;auto c=ready();auto a=people();auto now=begin(d,c,a,p);unsigned tasks=p.attempts;
     d.tick(c,a,now+31000,Intervention::none,p);assert(!d.scene().active() && p.attempts==tasks);++cases;}
    {EncounterDirector d;PortFixture p;auto c=ready();auto a=people();auto now=begin(d,c,a,p);unsigned tasks=p.attempts;
     d.tick(c,a,now+250,Intervention::none,p,false);assert(!d.scene().active() && p.attempts==tasks);++cases;}
    std::array<std::uint64_t,2> rates{};
    for(unsigned district=0;district<2;++district) {
        EncounterDirector d;PortFixture p;auto c=ready();auto a=people();assert(d.areas.add({c.position,district?AreaStyle::market:AreaStyle::quiet,60}));
        std::array<unsigned,5> kinds{};std::uint64_t last_start=0,last_completed=0;
        for(unsigned i=0;i<500000;++i) {
            unsigned before=p.attempts;auto started=d.stats().started;
            d.tick(c,a,static_cast<std::uint64_t>(i)*1000,Intervention::none,p);
            assert(p.attempts-before<=3 && d.scene().count<=3);
            if(d.stats().started!=started) {
                if(last_start)assert(i*1000-last_start>=30000);
                if(last_completed)assert(i*1000-last_completed>=90000);
                last_start=i*1000;++kinds[static_cast<unsigned>(d.scene().kind)];
            }
            if(d.stats().finished>d.stats().started)assert(false);
            if(d.stats().finished && !d.scene().active() && last_completed<last_start)last_completed=i*1000;
        }
        assert(d.stats().started>50 && d.stats().started*100<d.stats().opportunities);
        assert(d.stats().cancelled==0 && d.stats().finished>0 && p.pauses>0);
        for(auto count:kinds)assert(count>0);
        rates[district]=d.stats().started;
        std::cout<<(district?"market":"quiet")<<" starts="<<d.stats().started<<" eligible-opportunities="<<d.stats().opportunities<<"\n";++cases;
    }
    assert(rates[1]>rates[0]);
    std::cout<<"Native encounter director fixtures passed: "<<cases<<" (authored policy, not game runtime)\n";
}
