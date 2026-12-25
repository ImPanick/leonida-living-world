// Original Living World gameplay policy. MIT, ImPanick.
#pragma once
#include "runtime_authorization.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>

namespace living_world {

struct Ref {
    std::uint64_t a{}, b{};
    bool valid() const { return a != 0 || b != 0; }
    bool operator==(const Ref& other) const { return a == other.a && b == other.b; }
    bool operator!=(const Ref& other) const { return !(*this == other); }
};
struct Position { float x{}, y{}, z{}; };
inline bool finite(Position p) {
    return std::isfinite(p.x) && std::isfinite(p.y) && std::isfinite(p.z) &&
           std::abs(p.x) <= 100000 && std::abs(p.y) <= 100000 && std::abs(p.z) <= 100000;
}
inline float distance2(Position a, Position b) {
    return (a.x-b.x)*(a.x-b.x)+(a.y-b.y)*(a.y-b.y)+(a.z-b.z)*(a.z-b.z);
}

struct Actor {
    Ref id;
    Position position;
    bool exists{}, human{}, player{}, mission{}, on_screen{}, stopped{}, in_vehicle{}, fleeing{}, scenario{}, combat{}, shooting{}, dead{};
    bool ragdoll{}, injured{}, speaking{};
    float speed{};
    bool safe() const {
        return id.valid() && exists && human && !player && !mission && on_screen && stopped &&
               !in_vehicle && !fleeing && !scenario && !combat && !shooting && !dead && !ragdoll && !injured && !speaking &&
               finite(position) && std::isfinite(speed) && speed >= 0 && speed <= 0.2f;
    }
};
struct Context {
    RuntimeAuthorization authorization;
    Ref player;
    Position position;
    bool sdk_ready{}, story_known{}, flow_running{}, flow_ticking{}, flow_busy{}, foreground{}, loading{}, faded_in{},
         autosave_known{}, autosave{}, menu_open{}, interrupted{}, player_dead{}, player_in_vehicle{}, player_combat{};
    bool encounters_ready{}, environment_known{};
    int hour{-1};
    float rain{-1.f};
    bool safe() const {
        return authorization.permits() && player.valid() && finite(position) && sdk_ready && story_known && flow_running && flow_ticking &&
               !flow_busy && foreground && !loading && faded_in && autosave_known && !autosave &&
               !menu_open && !interrupted && !player_dead && !player_in_vehicle && !player_combat;
    }
};
struct Settings {
    bool ambient{true}, greetings{true};
    unsigned interval_ms{5000}, chance_permyriad{50}, radius_m{10};
    bool valid() const {
        return interval_ms >= 5000 && interval_ms <= 60000 && chance_permyriad <= 2000 && radius_m >= 2 && radius_m <= 15;
    }
};

class Port {
public:
    virtual ~Port() = default;
    virtual bool turn(Ref actor, Position target, unsigned duration_ms) = 0;
    virtual bool pause(Ref, unsigned) { return false; }
    virtual void subtitle(const std::string& text, unsigned duration_ms) = 0;
};

class SocialWorld {
    struct Memory { Ref actor; std::uint64_t until{}, window{}; unsigned replies{}; };
    std::array<Memory,64> memory_{};
    Ref player_{};
    std::uint64_t clock_{}, next_scan_{};
    std::uint32_t random_{171};
    bool armed_{};

    Memory* memory(Ref ref, std::uint64_t now) {
        for (auto& row : memory_) if (row.actor == ref) return &row;
        for (auto& row : memory_) if (!row.actor.valid() || row.until + 120000 <= now) {
            row = Memory{ref,0,now,0}; return &row;
        }
        return nullptr;
    }
    bool cooling(Ref ref, std::uint64_t now) const {
        for (const auto& row : memory_) if (row.actor == ref && now < row.until) return true;
        return false;
    }
    std::uint32_t draw(unsigned bound) {
        random_ = random_ * 1664525u + 1013904223u;
        return static_cast<std::uint32_t>((static_cast<std::uint64_t>(random_) * bound) >> 32);
    }
    static std::vector<Actor> candidates(const Context& context, const std::vector<Actor>& supplied, unsigned radius) {
        std::vector<Actor> result;
        if (supplied.size() > 64) return result;
        for (const auto& actor : supplied) if (actor.safe() && actor.id != context.player &&
            distance2(actor.position, context.position) <= static_cast<float>(radius*radius)) result.push_back(actor);
        std::sort(result.begin(), result.end(), [&](const Actor& a, const Actor& b) {
            float da=distance2(a.position,context.position), db=distance2(b.position,context.position);
            return da == db ? (a.id.a == b.id.a ? a.id.b < b.id.b : a.id.a < b.id.a) : da < db;
        });
        return result;
    }
public:
    Settings settings;
    bool armed() const { return armed_; }
    bool available(Ref ref, std::uint64_t now) const { return !cooling(ref, now); }
    void arm(bool enabled) { armed_=enabled; if (!enabled) reset(); }
    void reset() { memory_={}; next_scan_=0; }
    void tick(const Context& context, const std::vector<Actor>& actors, std::uint64_t now, bool greet, Port& port) {
        if (!settings.valid()) { arm(false); return; }
        if (clock_ && (now < clock_ || now-clock_ > 30000)) { reset(); }
        clock_=now;
        if (player_.valid() && player_ != context.player) { arm(false); }
        player_=context.player;
        if (!armed_ || !context.safe()) { reset(); return; }
        auto available=candidates(context,actors,settings.radius_m);
        if (greet && settings.greetings) {
            if (available.empty()) return;
            const Actor& actor=available.front();
            if (cooling(actor.id,now)) return;
            Memory* row=memory(actor.id,now);
            if (!row) return;
            if (now-row->window >= 30000) { row->window=now; row->replies=0; }
            if (!port.turn(actor.id,context.position,1500)) return;
            static constexpr const char* greetings[] = {"Hello there.","Hope your day's going well.","Good to see you."};
            port.subtitle(row->replies < 3 ? greetings[row->replies%3] : "I need to get going.",2500);
            ++row->replies; row->until=now+5000;
            return;
        }
        if (!settings.ambient || now < next_scan_) return;
        next_scan_=now+settings.interval_ms;
        if (draw(10000) >= settings.chance_permyriad) return;
        for (std::size_t i=0;i<available.size();++i) for (std::size_t j=i+1;j<available.size();++j) {
            const auto& a=available[i];const auto& b=available[j];
            if (a.id == b.id || cooling(a.id,now) || cooling(b.id,now) || distance2(a.position,b.position)>16.f) continue;
            Memory* ma=memory(a.id,now);Memory* mb=memory(b.id,now);
            if (!ma || !mb) return;
            // Timed tasks expire naturally. No unrelated task clearing or actor spawning.
            if (!port.turn(a.id,b.position,1500)) return;
            ma->until=now+30000;
            if (!port.turn(b.id,a.position,1500)) return;
            mb->until=now+30000;
            static constexpr const char* exchanges[] = {"Nice day for a quiet walk.","Excuse me. There's room for both of us.","Thanks for stopping. Take care."};
            port.subtitle(exchanges[draw(3)],2500);
            return; // One bounded, nonviolent encounter per opportunity.
        }
    }
};
}
