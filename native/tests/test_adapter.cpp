// Original host fixture exercises the actual plugin entry point and SDK ABI.
// It simulates SDK results; it is not game runtime evidence.
#include "../../native/src/plugin.cpp"
#include <cassert>
#include <functional>
#include <iostream>
#include <map>
#include <stdexcept>

namespace fixture {
struct End {};
std::uint64_t clock_ms{}, native_id{}, result[2]{};
std::uint64_t npc_generation{0x100000001ull};
std::uint64_t player_generation{1};
unsigned player_queries{},swap_player_on_query{};
float episode_distance{3};
bool move_during_help{};
std::vector<std::uint64_t> arguments;
std::vector<VhMenuItem> items;
std::map<std::string,VhEventHandler> subscriptions;
void (*entry)(){};
void (*unloader)(){};
KeyboardHandler input{};
std::function<void(unsigned)> frame;
unsigned frame_number{}, task_count{}, subtitle_count{}, unregister_count{}, clear_count{}, queries{}, protect_after{};
unsigned max_frames{5}, pause_count{}, prompt_count{}, prompt_deletes{}, protected_after_task{}, game_commands{};
unsigned tasks_at_interrupt{};
unsigned frame_step_ms{250};
lw::RuntimeAuthorization authorization{lw::RuntimeMode::offline_story,1,true};
unsigned native_calls{},scan_calls{},mode_loss_after_native{},calls_at_mode_loss{};
bool episode_positions{}, prompt_press{}, missing_encounter{}, talking{}, ragdoll{}, injured{};
int pool_total{2};
DWORD sdk_version{0x001000};
bool supported{true}, story{true}, saving{}, unknown_save{}, busy{}, ticking{true}, loading{}, protected_actor{}, offscreen{}, reject_native{}, foreground{true};
std::vector<std::vector<std::uint64_t>> tasks;
std::string binding_name() {
    for (const auto& binding:living_world_required_natives) if(binding.id==native_id) return binding.name;
    for (const auto& binding:living_world_encounter_natives) if(binding.id==native_id) return binding.name;
    throw std::runtime_error("unreviewed native called");
}
void reset() {
    world=lw::SocialWorld{};world.settings.ambient=false;
    lw::revoke_authorization();authorization={lw::RuntimeMode::offline_story,1,true};
    native_calls=scan_calls=mode_loss_after_native=calls_at_mode_loss=0;
    director=lw::EncounterDirector{};encounters_enabled=true;chosen_style=lw::AreaStyle::quiet;help_prompt=0;
    menu_open=mission_event=save_event=stopped=false;menu_page=0;enable_item=-1;subtitle_handle=0;scan_cursor=0;
    open_requested=false;greet_requested=false;
    help_requested=false;ignore_requested=false;capture_requested=false;
    clock_ms=0;frame_number=task_count=subtitle_count=unregister_count=clear_count=queries=protect_after=0;
    npc_generation=0x100000001ull;
    player_generation=1;player_queries=swap_player_on_query=0;episode_distance=3;move_during_help=false;
    pool_total=2;
    sdk_version=0x001000;
    max_frames=5;pause_count=prompt_count=prompt_deletes=protected_after_task=game_commands=0;
    tasks_at_interrupt=0;
    frame_step_ms=250;
    episode_positions=prompt_press=missing_encounter=talking=ragdoll=injured=false;
    supported=story=ticking=foreground=true;saving=unknown_save=busy=loading=protected_actor=offscreen=reject_native=false;
    items.clear();subscriptions.clear();tasks.clear();input=nullptr;unloader=nullptr;
}
void key() { assert(input);input(VK_NEXT,0,0,FALSE,FALSE,FALSE,FALSE); }
void enable() { assert(items.size()==8);items[0].callback(1,0,1,items[0].ctx); }
void run(const std::function<void(unsigned)>& action) {
    reset();frame=action;
    assert(DllMain(reinterpret_cast<HMODULE>(1),DLL_PROCESS_ATTACH,nullptr)==TRUE);assert(entry);
    try { entry(); } catch(const End&) {}
    assert(input && unloader);unloader();assert(!world.armed());
    DllMain(reinterpret_cast<HMODULE>(1),DLL_PROCESS_DETACH,nullptr);
    assert(unregister_count==1);
}
}

#if defined(LIVING_WORLD_FIXTURE_HOST)
living_world::RuntimeAuthorization living_world::fixture_runtime_authorization() {return fixture::authorization;}
#endif

BOOL DisableThreadLibraryCalls(HMODULE) { return TRUE; }
SHORT GetAsyncKeyState(int) { return 0; }
std::uint64_t GetTickCount64() { return fixture::clock_ms; }
extern "C" {
void scriptRegister(HMODULE,void (*main)()) {fixture::entry=main;}
void scriptUnregister(HMODULE) {++fixture::unregister_count;}
void scriptWait(DWORD) {
    if (++fixture::frame_number>fixture::max_frames) throw fixture::End{};
    fixture::clock_ms+=fixture::frame_step_ms;fixture::frame(fixture::frame_number);
}
void keyboardHandlerRegister(KeyboardHandler handler) {fixture::input=handler;}
void keyboardHandlerUnregister(KeyboardHandler) {fixture::input=nullptr;}
void unloadHandlerRegister(HMODULE,void (*handler)()) {fixture::unloader=handler;}
DWORD getHookVersion() {return fixture::supported?fixture::sdk_version:0x000f00;}
int getHookFeature(const char*) {return fixture::supported?1:0;}
BOOL nativeExists(std::uint64_t id) {
    if(fixture::reject_native)return FALSE;
    for(const auto& binding:living_world_encounter_natives)if(binding.id==id && fixture::missing_encounter)return FALSE;
    return TRUE;
}
bool gameStoryKnown() {return fixture::story;}
BOOL gameInView() {return fixture::foreground?TRUE:FALSE;}
BOOL getFlowState(VhFlow* flow) {flow->running=TRUE;flow->ticking=fixture::ticking?TRUE:FALSE;flow->busy=fixture::busy?TRUE:FALSE;return TRUE;}
int autosaveRunning() {return fixture::unknown_save?-1:fixture::saving?1:0;}
int eventSubscribe(HMODULE,const char* name,VhEventHandler handler,void*) {fixture::subscriptions[name]=handler;return 1;}
int menuPageAdd(HMODULE,const char*) {return 1;}
int menuItemAdd(int,const VhMenuItem* item) {fixture::items.push_back(*item);return static_cast<int>(fixture::items.size())-1;}
BOOL menuItemSet(int,int,int) {return TRUE;}
BOOL menuPageOpen(int) {return TRUE;}
std::uint32_t hudSubtitle(const char* text,int ms) {assert(text && ms==2500);return ++fixture::subtitle_count;}
BOOL hudSubtitleClear(std::uint32_t) {++fixture::clear_count;return TRUE;}
int hudPrompt(const char*) {return static_cast<int>(++fixture::prompt_count);}
BOOL hudPromptPressed(int) {bool pressed=fixture::prompt_press;fixture::prompt_press=false;return pressed?TRUE:FALSE;}
void hudPromptDelete(int handle) {assert(handle>0);++fixture::prompt_deletes;}
void logLine(const char*) {}
int worldGetAll(int kind,Entity* out,int cap) {
    ++fixture::scan_calls;
    assert(kind==VH_WORLD_PEDS && cap==128);
    for(int i=0;i<std::min(cap,fixture::pool_total);++i) out[i]=Entity{static_cast<std::uint64_t>(i+2),fixture::npc_generation};
    return fixture::pool_total;
}
void nativeInit(std::uint64_t id) {fixture::native_id=id;fixture::arguments.clear();}
void nativePush64(std::uint64_t value) {fixture::arguments.push_back(value);}
std::uint64_t* nativeCall() {
    using namespace fixture;
    assert(authorization.permits());
    ++native_calls;
    result[0]=result[1]=0;auto name=binding_name();
    if(name=="PLAYER_PED_ID") {++player_queries;if(swap_player_on_query && player_queries>=swap_player_on_query)player_generation=2;result[0]=1;result[1]=player_generation;}
    else if(name=="DOES_ENTITY_EXIST") {assert(arguments.size()==2);result[0]=arguments[0]==1?arguments[1]==player_generation:arguments[1]==npc_generation;}
    else if(name=="IS_PED_HUMAN" || name=="IS_PED_STOPPED" || name=="IS_SCREEN_FADED_IN") result[0]=1;
    else if(name=="IS_ENTITY_A_MISSION_ENTITY") {++queries;result[0]=protected_actor || (protect_after && queries>=protect_after);}
    else if(name=="IS_ENTITY_ON_SCREEN") result[0]=!offscreen;
    else if(name=="GET_IS_LOADING_SCREEN_ACTIVE") result[0]=loading;
    else if(name=="GET_ENTITY_COORDS") {assert(arguments.size()==3);Vector3 p{};p.x=arguments[0]==1?0.f:episode_positions?episode_distance:1.f;std::memcpy(result,&p,sizeof(p));}
    else if(name=="GET_CLOCK_HOURS")result[0]=14;
    else if(name=="IS_ANY_SPEECH_PLAYING")result[0]=talking;
    else if(name=="IS_PED_RAGDOLL")result[0]=ragdoll;
    else if(name=="IS_PED_FATALLY_INJURED")result[0]=injured;
    else if(name=="TASK_TURN_PED_TO_FACE_COORD") {
        assert(arguments.size()==5);assert(arguments[0]>=2);assert(arguments[1]==npc_generation && arguments[4]==1500);
        tasks.push_back(arguments);++task_count;
        if(protected_after_task && task_count>=protected_after_task)protected_actor=true;
        if(move_during_help && director.scene().helped)episode_distance=9;
    }
    else if(name=="TASK_STAND_STILL") {assert(arguments.size()==3 && arguments[0]>=2 && arguments[1]==npc_generation && arguments[2]==1000);++pause_count;}
    if(mode_loss_after_native && native_calls>=mode_loss_after_native) {
        calls_at_mode_loss=native_calls;authorization.mode=lw::RuntimeMode::transitioning;
    }
    return result;
}
}

int main() {
    using namespace fixture;
#if !defined(LIVING_WORLD_FIXTURE_HOST)
    run([](unsigned i){if(i==1){enable();key();}});
    assert(native_calls==0 && scan_calls==0 && task_count==0 && subtitle_count==0 && prompt_count==0);
    assert(!world.armed());
    std::cout<<"Production entry-point gate passed: no offline capability; zero gameplay calls (fake SDK; no game)\n";
#else
    unsigned cases=0;
    for(auto mode:{lw::RuntimeMode::unknown,lw::RuntimeMode::online,lw::RuntimeMode::transitioning}) {
        run([mode](unsigned i){if(i==1){calls_at_mode_loss=native_calls;authorization.mode=mode;enable();key();}});
        // Initial disabled poll may inspect the fake authorized story context;
        // the negative interval itself must make no native calls or effects.
        assert(native_calls==calls_at_mode_loss && task_count==0 && scan_calls==0 && subtitle_count==0 && prompt_count==0);++cases;
    }
    run([](unsigned i){if(i==1){authorization.host_reported=false;enable();key();}});
    assert(task_count==0 && scan_calls==0 && subtitle_count==0 && prompt_count==0);++cases;
    run([](unsigned i){if(i==1){authorization.session=0;enable();key();}});
    assert(task_count==0 && scan_calls==0);++cases;
    run([](unsigned i){if(i==1){enable();native_calls=0;mode_loss_after_native=3;key();}});
    assert(calls_at_mode_loss==3 && native_calls==3 && scan_calls==0 && task_count==0 && subtitle_count==0);++cases;
    for(unsigned loss:{1u,6u,15u,25u,50u,75u,100u}) {
        run([loss](unsigned i){if(i==1){enable();native_calls=0;mode_loss_after_native=loss;key();}});
        assert(calls_at_mode_loss==loss && native_calls==loss);++cases;
    }
    run([](unsigned i){if(i==1) key();});assert(task_count==0);++cases;
    run([](unsigned i){if(i==1){enable();key();}});assert(task_count==1 && subtitle_count==1 && clear_count==1);++cases;
    for (unsigned guard=0;guard<12;++guard) {
        run([guard](unsigned i){if(i==1){enable();
            switch(guard) {
                case 0:supported=false;break;case 1:story=false;break;case 2:saving=true;break;
                case 3:unknown_save=true;break;case 4:busy=true;break;case 5:ticking=false;break;
                case 6:loading=true;break;case 7:protected_actor=true;break;case 8:offscreen=true;break;
                case 9:reject_native=true;break;case 10:foreground=false;break;
                case 11:subscriptions.at("mission_started")("mission_started","{}",nullptr);break;
            }key();}});assert(task_count==0);++cases;
    }
    run([](unsigned i){if(i==1){enable();protect_after=3;key();}});assert(task_count==0);++cases;
    run([](unsigned i){if(i==1){enable();input(VK_NEXT,0,0,FALSE,FALSE,TRUE,FALSE);}});assert(task_count==0);++cases;
    run([](unsigned i){if(i==1){enable();subscriptions.at("player_died")("player_died","{}",nullptr);key();}});assert(task_count==0);++cases;
    run([](unsigned i){if(i==1){pool_total=10000;enable();}});assert(queries==80 && task_count==0);++cases;
    run([](unsigned i){if(i==1){pool_total=-1;enable();key();}});assert(queries==0 && task_count==0);++cases;
    for(unsigned i=0;i<3;++i) {
        run([i](unsigned frame){if(frame==1){enable();talking=i==0;ragdoll=i==1;injured=i==2;key();}});
        assert(task_count==0);++cases;
    }
    run([](unsigned i){if(i==1){missing_encounter=true;enable();key();}});assert(task_count==1 && pause_count==0);++cases;
    run([](unsigned i){if(i==1){episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;}});
    assert(director.stats().started>0 && director.stats().finished>0 && pause_count>0 && task_count>pause_count);++cases;
    run([](unsigned i){if(i==1){episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;}
        if(help_prompt)prompt_press=true;});
    assert(director.stats().interventions>0 && prompt_deletes==prompt_count);++cases;
    run([](unsigned i){if(i==1){episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;}
        if(help_prompt)input(VK_HOME,0,0,FALSE,FALSE,FALSE,FALSE);});
    assert(director.stats().ignored>0 && director.stats().interventions==0 && prompt_deletes==prompt_count);++cases;
    run([](unsigned i){if(i==1){episode_positions=true;max_frames=400;enable();director.settings.chance_permyriad=2000;protected_after_task=1;}});
    assert(director.stats().cancelled>0 && director.stats().finished==0 && pause_count==0 && task_count==1);++cases;
    run([](unsigned i){if(i==1){enable();menu_open=true;items[5].callback(1,5,1,items[5].ctx);items[6].callback(1,6,0,items[6].ctx);}});
    assert(director.areas.count()==1 && director.areas.style(1)==lw::AreaStyle::market && task_count==0);++cases;
    for(unsigned interruption=0;interruption<3;++interruption) {
        run([interruption](unsigned i){if(i==1){episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;}
            if(director.scene().active() && !tasks_at_interrupt) {
                tasks_at_interrupt=task_count;max_frames=i+12;
                if(interruption==0)subscriptions.at("save_started")("save_started","{}",nullptr);
                if(interruption==1)items[0].callback(1,0,0,items[0].ctx);
                if(interruption==2)subscriptions.at("menu_opened")("menu_opened","{}",nullptr);
            }});
        assert(tasks_at_interrupt>0 && task_count==tasks_at_interrupt && director.stats().cancelled>0 && prompt_count==prompt_deletes);++cases;
    }
    run([](unsigned i){if(i==1){episode_positions=true;pool_total=128;max_frames=2000;enable();director.settings.chance_permyriad=2000;}});
    assert(director.stats().finished>0 && pause_count>0);++cases;
    run([](unsigned i){if(i==1){sdk_version=0x001f00;episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;}});
    assert(director.stats().finished>0 && pause_count>0);++cases;
    run([](unsigned i){if(i==1){sdk_version=0x002000;enable();key();}});assert(task_count==0);++cases;
    run([](unsigned i){if(i==1){episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;}
        if(director.scene().active() && !tasks_at_interrupt){tasks_at_interrupt=task_count;npc_generation++;max_frames=i+12;}});
    assert(tasks_at_interrupt>0 && task_count==tasks_at_interrupt && director.stats().cancelled>0);++cases;
    run([](unsigned i){if(i==1){frame_step_ms=50;max_frames=21;pool_total=128;enable();encounters_enabled=false;}
        input(VK_NEXT,0,0,FALSE,FALSE,FALSE,FALSE);});
    // Rotation can offer different NPCs, but inputs cannot force more than five scans/tasks here.
    assert(task_count>0 && task_count<=5 && queries<=85);++cases;
    run([](unsigned i){if(i==1){enable();player_queries=0;swap_player_on_query=4;key();}});
    assert(task_count==0);++cases;
    run([](unsigned i){if(i==1){episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;move_during_help=true;}
        if(help_prompt){prompt_press=true;max_frames=i+12;}});
    assert(episode_distance==9 && director.stats().interventions==0 && director.stats().cancelled>0);++cases;
    for(unsigned interruption=0;interruption<5;++interruption) {
        unsigned native_at_loss=0,scan_at_loss=0,subtitle_at_loss=0,prompt_at_loss=0,pauses_at_loss=0;
        run([&](unsigned i){
            if(i==1){episode_positions=true;pool_total=3;max_frames=2000;enable();director.settings.chance_permyriad=2000;}
            if(help_prompt && !tasks_at_interrupt) {
                tasks_at_interrupt=task_count;native_at_loss=native_calls;scan_at_loss=scan_calls;
                subtitle_at_loss=subtitle_count;prompt_at_loss=prompt_count;pauses_at_loss=pause_count;max_frames=i+12;
                if(interruption==0)authorization.mode=lw::RuntimeMode::online;
                if(interruption==1)authorization.mode=lw::RuntimeMode::unknown;
                if(interruption==2)authorization.mode=lw::RuntimeMode::transitioning;
                if(interruption==3)authorization.host_reported=false;
                if(interruption==4)supported=false;
            }
        });
        assert(tasks_at_interrupt>0 && task_count==tasks_at_interrupt && pause_count==pauses_at_loss);
        assert(native_calls==native_at_loss && scan_calls==scan_at_loss && subtitle_count==subtitle_at_loss && prompt_count==prompt_at_loss);
        assert((prompt_deletes==prompt_count || interruption==4) && !world.armed());++cases;
    }
    unsigned native_before_session_change=0;
    run([&](unsigned i){if(i==1){enable();key();}if(i==2){native_before_session_change=native_calls;++authorization.session;key();}});
    assert(task_count==1 && native_calls==native_before_session_change);++cases;
    run([](unsigned i){if(i==1){enable();mode_loss_after_native=1;key();}
        if(i==2){authorization.mode=lw::RuntimeMode::offline_story;key();}});
    assert(native_calls==1 && task_count==0);++cases;
    run([](unsigned i){if(i==1){enable();mode_loss_after_native=1;key();}
        if(i==2){authorization.mode=lw::RuntimeMode::offline_story;key();}
        if(i==3){assert(native_calls==1 && !world.armed());mode_loss_after_native=0;enable();key();}});
    assert(native_calls>1 && task_count==1);++cases;
    std::cout<<"Actual adapter entry-point fixtures passed: "<<cases<<" (fake SDK; no game executed)\n";
#endif
}
