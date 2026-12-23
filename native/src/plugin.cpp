// Original ViceHook 0.16 adapter. MIT, ImPanick. SDK headers are external.
#include <windows.h>
#include "natives.h"
#include "living_world.hpp"
#include "sdk_bindings.hpp"
#include <atomic>
#include <cstring>

namespace lw=living_world;
namespace {
HMODULE module_handle{};
lw::SocialWorld world;
std::atomic<bool> open_requested{}, greet_requested{};
bool menu_open{}, mission_event{}, save_event{}, stopped{};
int menu_page{}, enable_item{-1};
std::uint32_t subtitle_handle{};
unsigned scan_cursor{};

lw::Ref ref(Entity e) { return {e.a,e.b}; }
Entity entity(lw::Ref e) { Entity r; r.a=e.a;r.b=e.b;return r; }
lw::Position position(Vector3 p) { return {p.x,p.y,p.z}; }
Vector3 vector(lw::Position p) { Vector3 v;v.x=p.x;v.y=p.y;v.z=p.z;return v; }

bool feature(const char* name) { return getHookFeature(name)==1; }
bool bindings() {
    if (getHookVersion()!=0x001000 || !feature("worldGetAll") || !feature("getFlowState") ||
        !feature("hudSubtitle") || !feature("autosaveRunning")) return false;
    for (const auto& binding : living_world_required_natives) if (!nativeExists(binding.id)) return false;
    return true;
}

lw::Context context() {
    lw::Context out;
    out.sdk_ready=bindings();
    if (!out.sdk_ready) return out;
    VhFlow flow{};
    out.story_known=gameStoryKnown() && getFlowState(&flow)==TRUE;
    out.flow_running=flow.running==TRUE;out.flow_ticking=flow.ticking==TRUE;out.flow_busy=flow.busy!=FALSE;
    out.foreground=gameInView()==TRUE;
    out.menu_open=menu_open;out.interrupted=mission_event || save_event || stopped;
    const int saving=autosaveRunning();out.autosave_known=saving==0 || saving==1;out.autosave=saving!=0;
    out.loading=DLC::GET_IS_LOADING_SCREEN_ACTIVE()!=FALSE;
    out.faded_in=CAM::IS_SCREEN_FADED_IN()==TRUE;
    Ped me=PLAYER::PLAYER_PED_ID();out.player=ref(me);
    if (!me.valid() || ENTITY::DOES_ENTITY_EXIST(me)!=TRUE) return out;
    out.position=position(ENTITY::GET_ENTITY_COORDS(me,TRUE));
    out.player_dead=ENTITY::IS_ENTITY_DEAD(me)!=FALSE;
    out.player_in_vehicle=PED::IS_PED_IN_ANY_VEHICLE(me,FALSE,FALSE,FALSE)!=FALSE;
    out.player_combat=PED::IS_PED_IN_MELEE_COMBAT(me)!=FALSE || PED::IS_PED_SHOOTING(me)!=FALSE;
    return out;
}

lw::Actor snapshot(Entity ped) {
    lw::Actor out;out.id=ref(ped);
    if (!ped.valid() || ENTITY::DOES_ENTITY_EXIST(ped)!=TRUE) return out;
    out.exists=true;
    out.player=PED::IS_PED_A_PLAYER(ped)!=FALSE;
    out.mission=ENTITY::IS_ENTITY_A_MISSION_ENTITY(ped)!=FALSE;
    if (out.player || out.mission) return out;
    out.human=PED::IS_PED_HUMAN(ped)==TRUE;
    out.dead=ENTITY::IS_ENTITY_DEAD(ped)!=FALSE;
    out.on_screen=ENTITY::IS_ENTITY_ON_SCREEN(ped)==TRUE;
    if (!out.human || out.dead || !out.on_screen) return out;
    out.position=position(ENTITY::GET_ENTITY_COORDS(ped,TRUE));
    out.speed=ENTITY::GET_ENTITY_SPEED(ped);
    out.stopped=PED::IS_PED_STOPPED(ped)==TRUE;
    out.in_vehicle=PED::IS_PED_IN_ANY_VEHICLE(ped,FALSE,FALSE,FALSE)!=FALSE;
    out.fleeing=PED::IS_PED_FLEEING(ped)!=FALSE;
    out.scenario=PED::IS_PED_USING_ANY_SCENARIO(ped,FALSE)!=FALSE;
    Ped me=PLAYER::PLAYER_PED_ID();
    out.combat=PED::IS_PED_IN_MELEE_COMBAT(ped)!=FALSE || !me.valid() ||
        PED::IS_PED_IN_COMBAT(ped,me)!=FALSE || PED::IS_PED_IN_COMBAT(me,ped)!=FALSE;
    out.shooting=PED::IS_PED_SHOOTING(ped)!=FALSE;
    return out;
}

class GamePort final: public lw::Port {
public:
    bool turn(lw::Ref actor,lw::Position target,unsigned duration) override {
        // Recheck live context and exact entity immediately before every mutation.
        auto current=context();
        if (!current.safe() || !world.armed() || duration>1500 || !lw::finite(target) || lw::distance2(target,current.position)>225.f) return false;
        auto ped=snapshot(entity(actor));
        if (!ped.safe() || lw::distance2(ped.position,current.position)>225.f) return false;
        TASK::TASK_TURN_PED_TO_FACE_COORD(entity(actor),vector(target),static_cast<int>(duration));
        return true; // Request issued, never native completion/reward proof.
    }
    void subtitle(const std::string& text,unsigned duration) override {
        if (!context().safe() || text.empty() || text.size()>255) return;
        if (subtitle_handle) hudSubtitleClear(subtitle_handle);
        subtitle_handle=hudSubtitle(text.c_str(),static_cast<int>(duration));
    }
} port;

void keyboard(DWORD key,WORD,BYTE,BOOL,BOOL with_alt,BOOL was_down,BOOL is_up) {
    if (is_up || was_down || with_alt || (GetAsyncKeyState(VK_CONTROL)&0x8000)) return;
    if (key==VK_PRIOR) open_requested=true;
    if (key==VK_NEXT) greet_requested=true;
}
void event(const char* name,const char*,void*) {
    if (!std::strcmp(name,"menu_opened")) menu_open=true;
    else if (!std::strcmp(name,"menu_closed")) menu_open=false;
    else if (!std::strcmp(name,"mission_started")) { mission_event=true;world.reset(); }
    else if (!std::strcmp(name,"mission_ended")) mission_event=false;
    else if (!std::strcmp(name,"save_started")) { save_event=true;world.reset(); }
    else if (!std::strcmp(name,"save_done")) save_event=false;
    else if (!std::strcmp(name,"player_spawned") || !std::strcmp(name,"player_died")) {
        world.arm(false);if (menu_page && enable_item>=0) menuItemSet(menu_page,enable_item,0);
    }
}
void option(int,int,int value,void* context_id) {
    const auto id=reinterpret_cast<std::uintptr_t>(context_id);
    if (id==1) world.arm(value==1);
    else if (id==2) world.settings.ambient=value==1;
    else if (id==3) world.settings.greetings=value==1;
    else if (id==4 && value>=0 && value<=2) world.settings.chance_permyriad=static_cast<unsigned>(value)*50;
    else if (id==5) greet_requested=true;
}
void add(const char* label,int kind,int value,std::uintptr_t id,const char* options=nullptr,int max=1) {
    VhMenuItem item{};item.size=sizeof(item);item.kind=kind;item.label=label;item.options=options;
    item.value=value;item.min=0;item.max=max;item.step=1;item.callback=option;item.ctx=reinterpret_cast<void*>(id);
    int index=menuItemAdd(menu_page,&item);if (id==1) enable_item=index;
}
void unload() {
    stopped=true;world.arm(false);
    if (subtitle_handle && feature("hudSubtitleClear")) hudSubtitleClear(subtitle_handle);
    subtitle_handle=0;
    // No global task clearing: previously issued facing tasks expire within 1.5 s.
}
void script_main() {
    keyboardHandlerRegister(keyboard);
    unloadHandlerRegister(module_handle,unload);
    for (const char* name : {"menu_opened","menu_closed","mission_started","mission_ended","save_started","save_done","player_spawned","player_died"})
        eventSubscribe(module_handle,name,event,nullptr);
    menu_page=menuPageAdd(module_handle,"Living World");
    if (menu_page) {
        add("Enable offline story social encounters",VH_ITEM_TOGGLE,0,1);
        add("NPC-to-NPC conversations",VH_ITEM_TOGGLE,1,2);
        add("Player greetings",VH_ITEM_TOGGLE,1,3);
        add("Random encounter density",VH_ITEM_CHOICE,1,4,"Off\nRare\nOccasional",2);
        add("Greet a nearby idle NPC",VH_ITEM_ACTION,0,5);
        add("PageUp: menu; PageDown: greet",VH_ITEM_INFO,0,0);
    }
    logLine("Living World: ViceHook 0.16 experimental social adapter; disabled until player enables it");
    std::uint64_t next_poll=0;
    for (;;) {
        if (open_requested.exchange(false) && menu_page) menuPageOpen(menu_page);
        const auto now=static_cast<std::uint64_t>(GetTickCount64());
        const bool greet=greet_requested.exchange(false);
        if (now>=next_poll || greet) {
            next_poll=now+250;
            auto state=context();std::vector<lw::Actor> actors;
            if (world.armed() && state.safe()) {
                std::array<Entity,128> pool{};
                const int total=worldGetAll(VH_WORLD_PEDS,pool.data(),static_cast<int>(pool.size()));
                const unsigned count=total<0?0:std::min<unsigned>(static_cast<unsigned>(total),static_cast<unsigned>(pool.size()));
                for (unsigned i=0;i<std::min(16u,count);++i) {
                    const auto candidate=pool[(scan_cursor+i)%count];
                    if (candidate==entity(state.player)) continue;
                    if (ENTITY::DOES_ENTITY_EXIST(candidate)!=TRUE) continue;
                    const auto at=position(ENTITY::GET_ENTITY_COORDS(candidate,TRUE));
                    if (lw::finite(at) && lw::distance2(at,state.position)<=225.f) actors.push_back(snapshot(candidate));
                }
                if (count) scan_cursor=(scan_cursor+16)%count;
            }
            world.tick(state,actors,now,greet,port);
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
