// Original ViceHook 0.16/0.31 adapter. MIT, ImPanick. SDK headers are external.
#include <windows.h>
#include "natives.h"
#include "living_world.hpp"
#include "encounters.hpp"
#include "sdk_bindings.hpp"
#include <atomic>
#include <cstring>

namespace lw=living_world;
namespace {
HMODULE module_handle{};
lw::SocialWorld world;
lw::EncounterDirector director;
std::atomic<bool> open_requested{}, greet_requested{}, help_requested{}, ignore_requested{}, capture_requested{};
bool menu_open{}, mission_event{}, save_event{}, stopped{};
bool encounters_enabled{true};
lw::AreaStyle chosen_style{lw::AreaStyle::quiet};
int menu_page{}, enable_item{-1};
std::uint32_t subtitle_handle{};
unsigned scan_cursor{};
int help_prompt{};

void discard_inputs() {greet_requested=false;help_requested=false;ignore_requested=false;capture_requested=false;}
void clear_prompt() {
    if(help_prompt && getHookFeature("hudPromptDelete")==1)hudPromptDelete(help_prompt);
    help_prompt=0;
}
void clear_subtitle() {
    if(subtitle_handle && getHookFeature("hudSubtitleClear")==1)hudSubtitleClear(subtitle_handle);
    subtitle_handle=0;
}

lw::Ref ref(Entity e) { return {e.a,e.b}; }
Entity entity(lw::Ref e) { Entity r; r.a=e.a;r.b=e.b;return r; }
lw::Position position(Vector3 p) { return {p.x,p.y,p.z}; }
Vector3 vector(lw::Position p) { Vector3 v;v.x=p.x;v.y=p.y;v.z=p.z;return v; }

bool feature(const char* name) { return getHookFeature(name)==1; }
bool bindings() {
    const auto version=getHookVersion();
    if ((version!=0x001000 && version!=0x001f00) || !feature("worldGetAll") || !feature("getFlowState") ||
        !feature("hudSubtitle") || !feature("autosaveRunning")) return false;
    for (const auto& binding : living_world_required_natives) if (!nativeExists(binding.id)) return false;
    return true;
}
bool encounter_bindings() {
    for(const auto& binding:living_world_encounter_natives)if(!nativeExists(binding.id))return false;
    return true;
}

lw::Context context() {
    lw::Context out;
    out.sdk_ready=bindings();
    if (!out.sdk_ready) return out;
    lw::NativeScope access;
    out.authorization=access.authorization();
    if(!access.allowed())return out;
    VhFlow flow{};
    out.story_known=gameStoryKnown() && access.read([&]{return getFlowState(&flow);})==TRUE;
    out.flow_running=flow.running==TRUE;out.flow_ticking=flow.ticking==TRUE;out.flow_busy=flow.busy!=FALSE;
    out.foreground=access.read([]{return gameInView();})==TRUE;
    out.menu_open=menu_open;out.interrupted=mission_event || save_event || stopped;
    const int saving=access.read([]{return autosaveRunning();});out.autosave_known=saving==0 || saving==1;out.autosave=saving!=0;
    if(!out.story_known || !out.flow_running || !out.flow_ticking || out.flow_busy || !out.foreground ||
       !out.autosave_known || out.autosave || out.interrupted || !access.allowed())return out;
    out.encounters_ready=encounter_bindings();
    if(out.encounters_ready) {
        out.hour=access.read([]{return CLOCK::GET_CLOCK_HOURS();});out.rain=access.read([]{return MISC::GET_RAIN_LEVEL();});
        out.environment_known=out.hour>=0 && out.hour<24 && std::isfinite(out.rain) && out.rain>=0 && out.rain<=1;
    }
    out.loading=access.read([]{return DLC::GET_IS_LOADING_SCREEN_ACTIVE();})!=FALSE;
    out.faded_in=access.read([]{return CAM::IS_SCREEN_FADED_IN();})==TRUE;
    Ped me=access.read([]{return PLAYER::PLAYER_PED_ID();});out.player=ref(me);
    if (!me.valid() || access.read([&]{return ENTITY::DOES_ENTITY_EXIST(me);})!=TRUE) return {};
    out.position=position(access.read([&]{return ENTITY::GET_ENTITY_COORDS(me,TRUE);}));
    out.player_dead=access.read([&]{return ENTITY::IS_ENTITY_DEAD(me);})!=FALSE;
    out.player_in_vehicle=access.read([&]{return PED::IS_PED_IN_ANY_VEHICLE(me,FALSE,FALSE,FALSE);})!=FALSE;
    out.player_combat=access.read([&]{return PED::IS_PED_IN_MELEE_COMBAT(me);})!=FALSE || access.read([&]{return PED::IS_PED_SHOOTING(me);})!=FALSE;
    if(!access.allowed())return {};
    return out;
}

lw::Actor snapshot(Entity ped) {
    lw::Actor out;out.id=ref(ped);
    lw::NativeScope access;
    if (!ped.valid() || access.read([&]{return ENTITY::DOES_ENTITY_EXIST(ped);})!=TRUE) return out;
    out.exists=true;
    out.player=access.read([&]{return PED::IS_PED_A_PLAYER(ped);})!=FALSE;
    out.mission=access.read([&]{return ENTITY::IS_ENTITY_A_MISSION_ENTITY(ped);})!=FALSE;
    if (out.player || out.mission) return out;
    out.human=access.read([&]{return PED::IS_PED_HUMAN(ped);})==TRUE;
    out.dead=access.read([&]{return ENTITY::IS_ENTITY_DEAD(ped);})!=FALSE;
    out.on_screen=access.read([&]{return ENTITY::IS_ENTITY_ON_SCREEN(ped);})==TRUE;
    if (!out.human || out.dead || !out.on_screen) return out;
    out.position=position(access.read([&]{return ENTITY::GET_ENTITY_COORDS(ped,TRUE);}));
    out.speed=access.read([&]{return ENTITY::GET_ENTITY_SPEED(ped);});
    out.stopped=access.read([&]{return PED::IS_PED_STOPPED(ped);})==TRUE;
    out.in_vehicle=access.read([&]{return PED::IS_PED_IN_ANY_VEHICLE(ped,FALSE,FALSE,FALSE);})!=FALSE;
    out.fleeing=access.read([&]{return PED::IS_PED_FLEEING(ped);})!=FALSE;
    out.scenario=access.read([&]{return PED::IS_PED_USING_ANY_SCENARIO(ped,FALSE);})!=FALSE;
    Ped me=access.read([]{return PLAYER::PLAYER_PED_ID();});
    out.combat=access.read([&]{return PED::IS_PED_IN_MELEE_COMBAT(ped);})!=FALSE || !me.valid() ||
        access.read([&]{return PED::IS_PED_IN_COMBAT(ped,me);})!=FALSE || access.read([&]{return PED::IS_PED_IN_COMBAT(me,ped);})!=FALSE;
    out.shooting=access.read([&]{return PED::IS_PED_SHOOTING(ped);})!=FALSE;
    out.ragdoll=access.read([&]{return PED::IS_PED_RAGDOLL(ped);})!=FALSE;
    out.injured=access.read([&]{return PED::IS_PED_FATALLY_INJURED(ped);})!=FALSE;
    out.speaking=access.read([&]{return AUDIO::IS_ANY_SPEECH_PLAYING(ped);})!=FALSE;
    if(!access.allowed())return {};
    return out;
}

class GamePort final: public lw::Port {
    lw::Ref frame_player_{};
    lw::RuntimeAuthorization frame_authorization_{};
    bool allowed(const lw::Context& current,const lw::Actor& actor) {
        if(!current.safe() || !lw::same_authorization(current.authorization,frame_authorization_) || current.player!=frame_player_ || !world.armed() || !actor.safe() || lw::distance2(actor.position,current.position)>225.f)return false;
        if(!director.reserved(actor.id))return true;
        if(!current.encounters_ready || !current.environment_known || current.player!=director.scene().player || director.areas.locate(current.position)!=director.scene().area)return false;
        std::array<lw::Actor,3> people{};
        for(unsigned i=0;i<director.scene().count;++i) {
            auto who=director.scene().people[i];people[i]=who==actor.id?actor:snapshot(entity(who));
            if(!people[i].safe() || lw::distance2(people[i].position,current.position)>225.f || director.areas.locate(people[i].position)!=director.scene().area)return false;
            if(director.scene().helped && lw::distance2(people[i].position,current.position)>36.f)return false;
            for(unsigned j=0;j<i;++j)if(lw::distance2(people[i].position,people[j].position)>16.f)return false;
        }
        return true;
    }
public:
    void begin_frame(const lw::Context& state) {frame_player_=state.player;frame_authorization_=state.authorization;}
    bool pause(lw::Ref actor,unsigned duration) override {
        auto current=context();
        if(!current.safe() || !current.encounters_ready || !current.environment_known || !world.armed() || duration<1 || duration>1500)return false;
        auto ped=snapshot(entity(actor));
        if(!allowed(current,ped) || !lw::authorized_now(current.authorization))return false;
        TASK::TASK_STAND_STILL(entity(actor),static_cast<int>(duration));
        return true;
    }
    bool turn(lw::Ref actor,lw::Position target,unsigned duration) override {
        // Recheck live context and exact entity immediately before every mutation.
        auto current=context();
        if (!current.safe() || !world.armed() || duration>1500 || !lw::finite(target) || lw::distance2(target,current.position)>225.f) return false;
        auto ped=snapshot(entity(actor));
        if (!allowed(current,ped) || !lw::authorized_now(current.authorization)) return false;
        TASK::TASK_TURN_PED_TO_FACE_COORD(entity(actor),vector(target),static_cast<int>(duration));
        return true; // Request issued, never native completion/reward proof.
    }
    void subtitle(const std::string& text,unsigned duration) override {
        auto current=context();
        if (!current.safe() || !lw::same_authorization(current.authorization,frame_authorization_) || text.empty() || text.size()>255) return;
        clear_subtitle();
        if(!lw::authorized_now(current.authorization))return;
        subtitle_handle=hudSubtitle(text.c_str(),static_cast<int>(duration));
    }
} port;

void keyboard(DWORD key,WORD,BYTE,BOOL,BOOL with_alt,BOOL was_down,BOOL is_up) {
    if (is_up || was_down || with_alt || (GetAsyncKeyState(VK_CONTROL)&0x8000)) return;
    if (key==VK_PRIOR) open_requested=true;
    if (key==VK_NEXT) greet_requested=true;
    if (key==VK_END) help_requested=true;
    if (key==VK_HOME) ignore_requested=true;
}
void event(const char* name,const char*,void*) {
    if (!std::strcmp(name,"menu_opened")) {menu_open=true;clear_prompt();discard_inputs();}
    else if (!std::strcmp(name,"menu_closed")) menu_open=false;
    else if (!std::strcmp(name,"mission_started")) { mission_event=true;world.reset();clear_prompt();discard_inputs(); }
    else if (!std::strcmp(name,"mission_ended")) mission_event=false;
    else if (!std::strcmp(name,"save_started")) { save_event=true;world.reset();clear_prompt();discard_inputs(); }
    else if (!std::strcmp(name,"save_done")) save_event=false;
    else if (!std::strcmp(name,"player_spawned") || !std::strcmp(name,"player_died")) {
        lw::revoke_authorization();world.arm(false);clear_prompt();discard_inputs();director.cancel(GetTickCount64());if (menu_page && enable_item>=0) menuItemSet(menu_page,enable_item,0);
    }
}
void option(int,int,int value,void* context_id) {
    const auto id=reinterpret_cast<std::uintptr_t>(context_id);
    if (id==1) {
        world.arm(value==1 && lw::arm_authorization());
        if(!world.armed()) {lw::revoke_authorization();director.cancel(GetTickCount64());clear_prompt();clear_subtitle();discard_inputs();if(menu_page && enable_item>=0)menuItemSet(menu_page,enable_item,0);}
    }
    else if (id==2) {encounters_enabled=value==1;if(!encounters_enabled){director.cancel(GetTickCount64());clear_prompt();}}
    else if (id==3) world.settings.greetings=value==1;
    else if (id==4 && value>=0 && value<=2) director.settings.chance_permyriad=static_cast<unsigned>(value)*50;
    else if (id==5) greet_requested=true;
    else if (id==6 && value>=0 && value<=3)chosen_style=static_cast<lw::AreaStyle>(value);
    else if (id==7)capture_requested=true;
}
void add(const char* label,int kind,int value,std::uintptr_t id,const char* options=nullptr,int max=1) {
    VhMenuItem item{};item.size=sizeof(item);item.kind=kind;item.label=label;item.options=options;
    item.value=value;item.min=0;item.max=max;item.step=1;item.callback=option;item.ctx=reinterpret_cast<void*>(id);
    int index=menuItemAdd(menu_page,&item);if (id==1) enable_item=index;
}
void unload() {
    stopped=true;lw::revoke_authorization();world.arm(false);
    director.cancel(GetTickCount64());clear_prompt();
    clear_subtitle();
    // No global task clearing: previously issued facing tasks expire within 1.5 s.
}
void script_main() {
    world.settings.ambient=false; // The staged director owns automatic encounters.
    keyboardHandlerRegister(keyboard);
    unloadHandlerRegister(module_handle,unload);
    for (const char* name : {"menu_opened","menu_closed","mission_started","mission_ended","save_started","save_done","player_spawned","player_died"})
        eventSubscribe(module_handle,name,event,nullptr);
    menu_page=menuPageAdd(module_handle,"Living World");
    if (menu_page) {
        add("Enable offline story social encounters",VH_ITEM_TOGGLE,0,1);
        add("Staged NPC social encounters",VH_ITEM_TOGGLE,1,2);
        add("Player greetings",VH_ITEM_TOGGLE,1,3);
        add("Random encounter density",VH_ITEM_CHOICE,1,4,"Off\nRare\nOccasional",2);
        add("Greet a nearby idle NPC",VH_ITEM_ACTION,0,5);
        add("Area social profile",VH_ITEM_CHOICE,0,6,"Quiet neighborhood\nBusy market\nEvening social\nTransit area",3);
        add("Use my position as this area's center (60m)",VH_ITEM_ACTION,0,7);
        add("PageUp menu; PageDown greet; End help; Home ignore",VH_ITEM_INFO,0,0);
    }
    logLine("Living World: gameplay gated; reviewed SDK lacks host-verified offline authorization");
    std::uint64_t next_poll=0;
    for (;;) {
        if (open_requested.exchange(false) && menu_page) menuPageOpen(menu_page);
        if(help_prompt && lw::runtime_authorization().permits() && feature("hudPromptPressed") && hudPromptPressed(help_prompt)==TRUE)help_requested=true;
        const auto now=static_cast<std::uint64_t>(GetTickCount64());
        if (now>=next_poll) {
            const bool greet=greet_requested.exchange(false);
            const bool help=help_requested.exchange(false),ignore=ignore_requested.exchange(false);
            next_poll=now+250;
            auto state=context();std::vector<lw::Actor> actors;
            if(!state.authorization.permits()) {
                lw::revoke_authorization();world.arm(false);director.cancel(now);clear_prompt();clear_subtitle();discard_inputs();
            }
            if (world.armed() && state.safe()) {
                std::array<Entity,128> pool{};
                lw::NativeScope scan(state.authorization);
                const int total=scan.read([&]{return worldGetAll(VH_WORLD_PEDS,pool.data(),static_cast<int>(pool.size()));});
                const unsigned count=total<0?0:std::min<unsigned>(static_cast<unsigned>(total),static_cast<unsigned>(pool.size()));
                for (unsigned i=0;i<std::min(16u,count);++i) {
                    const auto candidate=pool[(scan_cursor+i)%count];
                    if (candidate==entity(state.player)) continue;
                    if(scan.read([&]{return ENTITY::DOES_ENTITY_EXIST(candidate);})!=TRUE)continue;
                    const auto at=position(scan.read([&]{return ENTITY::GET_ENTITY_COORDS(candidate,TRUE);}));
                    if(lw::finite(at) && lw::distance2(at,state.position)<=225.f && scan.allowed())actors.push_back(snapshot(candidate));
                }
                if (count) scan_cursor=(scan_cursor+16)%count;
                // Refresh at most three reserved handles outside rotating discovery.
                for(unsigned i=0;i<director.scene().count;++i) {
                    auto who=director.scene().people[i];bool present=false;
                    for(const auto& actor:actors)if(actor.id==who)present=true;
                    if(!present)actors.push_back(snapshot(entity(who)));
                }
            }
            auto calibration=state;calibration.menu_open=false; // Read-only, explicitly requested area configuration.
            if(capture_requested.exchange(false) && calibration.safe() && world.armed()) {
                if(director.areas.add({state.position,chosen_style,60}))logLine("Living World: session-only social area configured");
                else logLine("Living World: area refused (duplicate, invalid or 16-area capacity)");
            }
            auto input=help?lw::Intervention::help:ignore?lw::Intervention::ignore:greet?lw::Intervention::manual_greeting:lw::Intervention::none;
            port.begin_frame(state);
            auto episode_actors=actors;
            episode_actors.erase(std::remove_if(episode_actors.begin(),episode_actors.end(),[&](const lw::Actor& actor){return !director.reserved(actor.id) && !world.available(actor.id,now);}),episode_actors.end());
            director.tick(state,episode_actors,now,input,port,world.armed() && encounters_enabled);
            bool prompt_ready=world.armed() && encounters_enabled && !director.scene().ignored && director.can_help(state,episode_actors);
            if(prompt_ready && feature("hudPrompt") && feature("hudPromptPressed") && feature("hudPromptDelete") && lw::authorized_now(state.authorization)) {
                if(!help_prompt)help_prompt=hudPrompt("Offer calm help (optional)");
            } else clear_prompt();
            actors.erase(std::remove_if(actors.begin(),actors.end(),[&](const lw::Actor& actor){return director.reserved(actor.id) || director.cooling(actor.id,now);}),actors.end());
            world.tick(state,actors,now,greet && !help,port);
        }
        scriptWait(0);
    }
}
}

BOOL APIENTRY DllMain(HMODULE module,DWORD reason,LPVOID) {
    if (reason==DLL_PROCESS_ATTACH) {module_handle=module;DisableThreadLibraryCalls(module);scriptRegister(module,script_main);}
    if (reason==DLL_PROCESS_DETACH) {keyboardHandlerUnregister(keyboard);scriptUnregister(module);}
    return TRUE;
}
