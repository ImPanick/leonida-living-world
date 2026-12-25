// Original offline authorization boundary. MIT, ImPanick.
#pragma once
#include <cstdint>

namespace living_world {
enum class RuntimeMode { unknown, offline_story, online, transitioning };
struct RuntimeAuthorization {
    RuntimeMode mode{RuntimeMode::unknown};
    std::uint64_t session{};
    bool host_reported{};
    bool permits() const { return host_reported && session && mode==RuntimeMode::offline_story; }
};

// Only authored host fixtures provide this symbol. The production SDKs reviewed
// here expose build support/story flow, not authoritative offline session state.
// No user toggle, build-name inference or guessed export can open this gate.
#if defined(LIVING_WORLD_FIXTURE_HOST)
RuntimeAuthorization fixture_runtime_authorization();
#endif
inline RuntimeAuthorization host_authorization() {
#if defined(LIVING_WORLD_FIXTURE_HOST)
    return fixture_runtime_authorization();
#else
    return {};
#endif
}
inline bool same_authorization(RuntimeAuthorization a,RuntimeAuthorization b) {
    return a.permits() && b.permits() && a.session==b.session;
}
inline RuntimeAuthorization accepted_authorization{};
inline void revoke_authorization() { accepted_authorization={}; }
inline bool arm_authorization() {
    accepted_authorization=host_authorization();
    if(!accepted_authorization.permits())revoke_authorization();
    return accepted_authorization.permits();
}
inline RuntimeAuthorization runtime_authorization() {
    const auto current=host_authorization();
    if(!same_authorization(accepted_authorization,current)) {
        revoke_authorization();
        return {};
    }
    return current;
}
inline bool authorized_now(RuntimeAuthorization expected) {
    return same_authorization(expected,runtime_authorization());
}

// Check before each gameplay read and latch any lost/changed authorization.
// Production builds cannot reach these calls with the reviewed SDK profiles.
class NativeScope {
    RuntimeAuthorization expected_;
    bool valid_;
public:
    NativeScope():NativeScope(runtime_authorization()) {}
    explicit NativeScope(RuntimeAuthorization expected):expected_(expected),valid_(expected.permits()) {}
    RuntimeAuthorization authorization() const { return expected_; }
    bool allowed() { valid_=valid_ && authorized_now(expected_);return valid_; }
    template<class Call> auto read(Call call)->decltype(call()) {
        using Result=decltype(call());
        if(!allowed())return Result{};
        auto value=call();
        return allowed()?value:Result{};
    }
};
}
