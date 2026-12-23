// Original bounded NPC encounter director. MIT, ImPanick.
#pragma once
#include "living_world.hpp"
#include <limits>

namespace living_world {
enum class SocialKind : unsigned { exchange, disagreement, group, assistance, courtesy };
enum class AreaStyle : unsigned { quiet, market, evening, transit };
enum class Intervention { none, help, ignore, manual_greeting };

struct SocialProfile {
    unsigned activity;
    std::array<unsigned,5> weights;
};
inline SocialProfile profile(AreaStyle style, int hour, float rain) {
    static constexpr SocialProfile profiles[] = {
        {60, {60,4,12,18,6}}, {110,{34,12,18,16,20}},
        {90, {38,12,30,12,8}}, {70, {25,4,8,23,40}}
    };
    auto out=profiles[static_cast<unsigned>(style)];
    if (hour<6 || hour>=22) {
        out.activity=out.activity*(style==AreaStyle::evening?140u:50u)/100;
        out.weights[2]=style==AreaStyle::evening?40u:4u;
    }
    if (rain>=0.2f) { out.activity=out.activity*70/100;out.weights[2]/=2;out.weights[4]+=15; }
    return out;
}

struct Area {
    Position center;
    AreaStyle style{AreaStyle::quiet};
    float radius{60};
};
class Areas {
    std::array<Area,16> areas_{};
    unsigned count_{};
public:
    unsigned count() const { return count_; }
    bool add(Area area) {
        if (count_==areas_.size() || !finite(area.center) || !std::isfinite(area.radius) || area.radius<10 || area.radius>200 || static_cast<unsigned>(area.style)>3) return false;
        for(unsigned i=0;i<count_;++i) if(distance2(areas_[i].center,area.center)<1.f) return false;
        areas_[count_++]=area;return true;
    }
    unsigned locate(Position at) const {
        unsigned result=0;float nearest=std::numeric_limits<float>::max();
        for(unsigned i=0;i<count_;++i) {
            float d=distance2(at,areas_[i].center);
            if(d<=areas_[i].radius*areas_[i].radius && d<nearest) {nearest=d;result=i+1;}
        }
        return result;
    }
    AreaStyle style(unsigned area) const { return area && area<=count_?areas_[area-1].style:AreaStyle::quiet; }
};

struct EncounterSettings {
    unsigned chance_permyriad{50}, interval_ms{5000};
    unsigned global_cooldown_ms{30000}, area_cooldown_ms{90000}, actor_cooldown_ms{120000};
    bool valid() const {
        return chance_permyriad<=2000 && interval_ms>=5000 && interval_ms<=60000 &&
            global_cooldown_ms>=15000 && global_cooldown_ms<=600000 && area_cooldown_ms>=30000 && area_cooldown_ms<=600000 &&
            actor_cooldown_ms>=30000 && actor_cooldown_ms<=600000;
    }
};
struct SocialScene {
    SocialKind kind{SocialKind::exchange};
    unsigned area{}, count{}, phase{};
    std::array<Ref,3> people{};
    Ref player;
    std::uint64_t started{}, next{};
    bool helped{}, ignored{};
    bool active() const { return count>0; }
};
struct EncounterStats {
    std::uint64_t opportunities{}, started{}, finished{}, cancelled{}, interventions{}, ignored{}, task_requests{};
};

class EncounterDirector {
    struct Memory {Ref person;std::uint64_t until{};};
    std::array<Memory,64> memory_{};
    std::array<std::uint64_t,17> area_until_{};
    std::uint64_t global_until_{}, next_opportunity_{}, last_time_{};
    bool clock_known_{};
    Ref player_{};
    std::uint32_t random_{171};
    SocialScene scene_{};
    EncounterStats stats_{};
    unsigned draw(unsigned bound) {
        random_=random_*1664525u+1013904223u;
        return static_cast<unsigned>((static_cast<std::uint64_t>(random_)*bound)>>32);
    }
    static const Actor* find(const std::vector<Actor>& actors,Ref who) {
        const Actor* found=nullptr;
        for(const auto& actor:actors) if(actor.id==who) {if(found)return nullptr;found=&actor;}
        return found;
    }
    static bool environment(const Context& c) {
        return c.safe() && c.encounters_ready && c.environment_known && c.hour>=0 && c.hour<24 &&
            std::isfinite(c.rain) && c.rain>=0 && c.rain<=1;
    }
    bool room(Ref who,std::uint64_t now) const {
        for(const auto& row:memory_) if(row.person==who || !row.person.valid() || row.until<=now) return true;
        return false;
    }
    void cool(Ref who,std::uint64_t now) {
        for(auto& row:memory_) if(row.person==who) {row.until=now+settings.actor_cooldown_ms;return;}
        for(auto& row:memory_) if(!row.person.valid() || row.until<=now) {row={who,now+settings.actor_cooldown_ms};return;}
    }
    bool reserve_rows(const std::array<Ref,3>& people,unsigned count,std::uint64_t now) {
        unsigned free=0,missing=0;
        for(const auto& row:memory_) if(!row.person.valid() || row.until<=now)++free;
        for(unsigned i=0;i<count;++i) {
            bool known=false;
            for(const auto& row:memory_) if(row.person==people[i] && row.until>now)known=true;
            if(!known)++missing;
        }
        if(missing>free)return false;
        for(unsigned i=0;i<count;++i)cool(people[i],now);
        return true;
    }
    static unsigned preference(Ref person,unsigned kind) {
        // Authored session-only tendencies, never an assertion about native factions or personality.
        constexpr unsigned weights[4][5]={{5,1,4,3,2},{2,1,1,3,4},{3,1,2,6,4},{2,2,1,2,6}};
        auto role=static_cast<unsigned>((person.a^(person.b*0x9e3779b97f4a7c15ull))%4);
        return weights[role][kind];
    }
    void finish(std::uint64_t now,bool cancelled) {
        if(!scene_.active())return;
        for(unsigned i=0;i<scene_.count;++i) cool(scene_.people[i],now);
        global_until_=now+settings.global_cooldown_ms;
        area_until_[scene_.area]=now+settings.area_cooldown_ms;
        if(cancelled)++stats_.cancelled;else ++stats_.finished;
        scene_={};
    }
    bool local(const Context& c,const Actor& a) const {
        return a.safe() && a.id!=c.player && distance2(a.position,c.position)<=225.f;
    }
    bool valid_scene(const Context& c,const std::vector<Actor>& actors) const {
        if(c.player!=scene_.player || areas.locate(c.position)!=scene_.area) return false;
        for(unsigned i=0;i<scene_.count;++i) {
            const Actor* a=find(actors,scene_.people[i]);
            if(!a || !local(c,*a) || areas.locate(a->position)!=scene_.area)return false;
            for(unsigned j=0;j<i;++j) {
                const Actor* b=find(actors,scene_.people[j]);
                if(!b || distance2(a->position,b->position)>16.f)return false;
            }
        }
        return true;
    }
    bool requests(const Context& c,const std::vector<Actor>& actors,Port& port,bool helped,bool wait) {
        for(unsigned i=0;i<scene_.count;++i) {
            const Actor* actor=find(actors,scene_.people[i]);
            if(!actor || !local(c,*actor))return false;
            bool issued;
            if(wait) issued=port.pause(actor->id,1000);
            else {
                const Actor* other=find(actors,scene_.people[(i+1)%scene_.count]);
                if(!other)return false;
                issued=port.turn(actor->id,helped?c.position:other->position,1500);
            }
            if(!issued)return false;
            ++stats_.task_requests;
        }
        return true;
    }
    static const char* opening(SocialKind kind) {
        static const char* lines[]={"Living World: a friendly exchange nearby.","Living World: a disagreement. You can offer to calm things down.",
            "Living World: a small group pauses to catch up.","Living World: someone offers a little help. You can join in.","Living World: a polite pause to make room for each other."};
        return lines[static_cast<unsigned>(kind)];
    }
public:
    Areas areas;
    EncounterSettings settings;
    const SocialScene& scene() const { return scene_; }
    const EncounterStats& stats() const {return stats_;}
    bool cooling(Ref who,std::uint64_t now) const {
        for(const auto& row:memory_) if(row.person==who && now<row.until)return true;
        return false;
    }
    bool reserved(Ref who) const {
        for(unsigned i=0;i<scene_.count;++i)if(scene_.people[i]==who)return true;
        return false;
    }
    void cancel(std::uint64_t now) {finish(now,true);next_opportunity_=now+settings.interval_ms;}
    bool can_help(const Context& c,const std::vector<Actor>& actors) const {
        if(!scene_.active() || scene_.helped || !environment(c) || !valid_scene(c,actors))return false;
        if(scene_.kind!=SocialKind::disagreement && scene_.kind!=SocialKind::assistance && scene_.kind!=SocialKind::courtesy)return false;
        for(unsigned i=0;i<scene_.count;++i) if(distance2(c.position,find(actors,scene_.people[i])->position)>36.f)return false;
        return true;
    }
    void tick(const Context& c,const std::vector<Actor>& actors,std::uint64_t now,Intervention input,Port& port,bool enabled=true) {
        if(!settings.valid()) {cancel(now);return;}
        if(clock_known_ && (now<last_time_ || now-last_time_>30000)) {
            finish(now,true);memory_={};area_until_={};global_until_=now+settings.global_cooldown_ms;next_opportunity_=now+settings.interval_ms;
        }
        last_time_=now;clock_known_=true;
        if(player_.valid() && c.player!=player_) {cancel(now);global_until_=now+settings.global_cooldown_ms;}
        player_=c.player;
        if(!enabled || !environment(c) || actors.size()>64) {cancel(now);return;}
        if(scene_.active()) {
            if(!valid_scene(c,actors) || now-scene_.started>8000) {finish(now,true);return;}
            if(input==Intervention::ignore && !scene_.ignored) {scene_.ignored=true;++stats_.ignored;}
            if(input==Intervention::help && can_help(c,actors)) {
                scene_.helped=true; // Enforce intervention range during each live adapter recheck too.
                if(!requests(c,actors,port,true,false)) {finish(now,true);return;}
                scene_.phase=3;scene_.next=now+1500;++stats_.interventions;
                port.subtitle("Living World: your offer of help brings the exchange to a calm close.",2500);return;
            }
            if(now<scene_.next)return;
            if(scene_.phase>=2) {finish(now,false);return;}
            const bool wait=scene_.phase==0;
            if(!requests(c,actors,port,false,wait)) {finish(now,true);return;}
            ++scene_.phase;scene_.next=now+2000;
            port.subtitle(wait?"Living World: the NPCs pause and give each other time to respond.":"Living World: the exchange ends without a confrontation.",2500);
            return;
        }
        if(input!=Intervention::none || now<next_opportunity_)return;
        next_opportunity_=now+settings.interval_ms;
        unsigned area=areas.locate(c.position);
        if(now<global_until_ || now<area_until_[area])return;
        auto selected=profile(areas.style(area),c.hour,c.rain);
        unsigned chance=std::min(2000u,settings.chance_permyriad*selected.activity/100);
        ++stats_.opportunities;
        if(draw(10000)>=chance)return;
        unsigned total=0;for(auto weight:selected.weights)total+=weight;
        unsigned ticket=draw(total),kind=0;
        while(ticket>=selected.weights[kind]) {ticket-=selected.weights[kind];++kind;}
        std::vector<const Actor*> choices;
        for(const auto& a:actors) if(local(c,a) && distance2(a.position,c.position)>=4.f && areas.locate(a.position)==area &&
            !cooling(a.id,now) && room(a.id,now) && find(actors,a.id)==&a)choices.push_back(&a);
        std::sort(choices.begin(),choices.end(),[](const Actor* a,const Actor* b){return a->id.a==b->id.a?a->id.b<b->id.b:a->id.a<b->id.a;});
        if(choices.size()<2)return;
        unsigned role_total=0;for(auto actor:choices)role_total+=preference(actor->id,kind);
        unsigned role_ticket=draw(role_total),first=0;
        while(role_ticket>=preference(choices[first]->id,kind)) {role_ticket-=preference(choices[first]->id,kind);++first;}
        std::array<Ref,3> people{};people[0]=choices[first]->id;unsigned count=1;
        for(unsigned offset=1;offset<choices.size() && count<(kind==2?3u:2u);++offset) {
            auto candidate=choices[(first+offset)%choices.size()];bool pair_local=true;
            for(unsigned i=0;i<count;++i) if(distance2(candidate->position,find(actors,people[i])->position)>16.f)pair_local=false;
            if(pair_local)people[count++]=candidate->id;
        }
        if(count<(kind==2?3u:2u))return;
        if(!reserve_rows(people,count,now))return;
        scene_={static_cast<SocialKind>(kind),area,count,0,people,c.player,now,now+2000,false,false};
        if(!requests(c,actors,port,false,false)) {finish(now,true);return;}
        ++stats_.started;port.subtitle(opening(scene_.kind),2500);
    }
};
}
