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
std::vector<std::uint64_t> arguments;
std::vector<VhMenuItem> items;
std::map<std::string,VhEventHandler> subscriptions;
void (*entry)(){};
void (*unloader)(){};
KeyboardHandler input{};
std::function<void(unsigned)> frame;
unsigned frame_number{}, task_count{}, subtitle_count{}, unregister_count{}, clear_count{}, queries{}, protect_after{};
int pool_total{2};
bool supported{true}, story{true}, saving{}, unknown_save{}, busy{}, ticking{true}, loading{}, protected_actor{}, offscreen{}, reject_native{}, foreground{true};
std::vector<std::vector<std::uint64_t>> tasks;
std::string binding_name() {
    for (const auto& binding:living_world_required_natives) if(binding.id==native_id) return binding.name;
    throw std::runtime_error("unreviewed native called");
}
void reset() {
    world=lw::SocialWorld{};world.settings.ambient=false;
    menu_open=mission_event=save_event=stopped=false;menu_page=0;enable_item=-1;subtitle_handle=0;scan_cursor=0;
    open_requested=false;greet_requested=false;
    clock_ms=0;frame_number=task_count=subtitle_count=unregister_count=clear_count=queries=protect_after=0;
    pool_total=2;
    supported=story=ticking=foreground=true;saving=unknown_save=busy=loading=protected_actor=offscreen=reject_native=false;
    items.clear();subscriptions.clear();tasks.clear();input=nullptr;unloader=nullptr;
}
void key() { assert(input);input(VK_NEXT,0,0,FALSE,FALSE,FALSE,FALSE); }
void enable() { assert(items.size()==6);items[0].callback(1,0,1,items[0].ctx); }
void run(const std::function<void(unsigned)>& action) {
    reset();frame=action;
    assert(DllMain(reinterpret_cast<HMODULE>(1),DLL_PROCESS_ATTACH,nullptr)==TRUE);assert(entry);
    try { entry(); } catch(const End&) {}
    assert(input && unloader);unloader();assert(!world.armed());
    DllMain(reinterpret_cast<HMODULE>(1),DLL_PROCESS_DETACH,nullptr);
    assert(unregister_count==1);
}
}

BOOL DisableThreadLibraryCalls(HMODULE) { return TRUE; }
SHORT GetAsyncKeyState(int) { return 0; }
std::uint64_t GetTickCount64() { return fixture::clock_ms; }
extern "C" {
void scriptRegister(HMODULE,void (*main)()) {fixture::entry=main;}
void scriptUnregister(HMODULE) {++fixture::unregister_count;}
void scriptWait(DWORD) {
    if (++fixture::frame_number>5) throw fixture::End{};
    fixture::clock_ms+=250;fixture::frame(fixture::frame_number);
}
void keyboardHandlerRegister(KeyboardHandler handler) {fixture::input=handler;}
void keyboardHandlerUnregister(KeyboardHandler) {fixture::input=nullptr;}
void unloadHandlerRegister(HMODULE,void (*handler)()) {fixture::unloader=handler;}
DWORD getHookVersion() {return fixture::supported?0x001000:0x000f00;}
int getHookFeature(const char*) {return fixture::supported?1:0;}
BOOL nativeExists(std::uint64_t) {return fixture::reject_native?FALSE:TRUE;}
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
void logLine(const char*) {}
int worldGetAll(int kind,Entity* out,int cap) {
    assert(kind==VH_WORLD_PEDS && cap==128);
    for(int i=0;i<std::min(cap,fixture::pool_total);++i) out[i]=Entity{static_cast<std::uint64_t>(i+2),1};
    return fixture::pool_total;
}
void nativeInit(std::uint64_t id) {fixture::native_id=id;fixture::arguments.clear();}
void nativePush64(std::uint64_t value) {fixture::arguments.push_back(value);}
std::uint64_t* nativeCall() {
    using namespace fixture;
    result[0]=result[1]=0;auto name=binding_name();
    if(name=="PLAYER_PED_ID") {result[0]=1;result[1]=1;}
    else if(name=="DOES_ENTITY_EXIST" || name=="IS_PED_HUMAN" || name=="IS_PED_STOPPED" || name=="IS_SCREEN_FADED_IN") result[0]=1;
    else if(name=="IS_ENTITY_A_MISSION_ENTITY") {++queries;result[0]=protected_actor || (protect_after && queries>=protect_after);}
    else if(name=="IS_ENTITY_ON_SCREEN") result[0]=!offscreen;
    else if(name=="GET_IS_LOADING_SCREEN_ACTIVE") result[0]=loading;
    else if(name=="GET_ENTITY_COORDS") {assert(arguments.size()==3);Vector3 p{};p.x=arguments[0]==1?0.f:1.f;std::memcpy(result,&p,sizeof(p));}
    else if(name=="TASK_TURN_PED_TO_FACE_COORD") {
        assert(arguments.size()==5);assert(arguments[0]==2 || arguments[0]==3);assert(arguments[1]==1 && arguments[4]==1500);
        tasks.push_back(arguments);++task_count;
    }
    return result;
}
}

int main() {
    using namespace fixture;
    unsigned cases=0;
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
    std::cout<<"Actual adapter entry-point fixtures passed: "<<cases<<" (fake SDK; no game executed)\n";
}
