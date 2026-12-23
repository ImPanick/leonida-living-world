"""Unfilled field cards: a test plan is never an observed baseline."""

CASES = {
    "greetings": {
        "id": "F01", "actions_ms": [0, 1000, 5000, 10000, 15000, 20000, 25000, 30000],
        "action": "Repeat neutral harmless greeting to the same ambient actor.",
        "acceptance": ["No aggression, crime report or police targeting from harmless greetings.",
                       "Record cooldown, variety, decline and local memory bounds."],
    },
    "sidewalk": {
        "id": "F02", "actions_ms": [1000, 4000, 8000, 13000],
        "action": "Stand still, then obstruct a pedestrian route with and without a safe detour.",
        "acceptance": ["Wait, request space or detour without fabricated crime or violence."],
    },
    "collision": {
        "id": "F03", "actions_ms": [],
        "action": "Compare rear contact, shared breach and incomplete evidence; swap player/NPC roles.",
        "acceptance": ["Same facts yield the same responsibility regardless of actor role."],
    },
    "witnesses": {
        "id": "F04", "actions_ms": [],
        "action": "Compare sight, hearing, occlusion, duplicate report and missing actor cases.",
        "acceptance": ["Hearing alone cannot identify a suspect; one finite local response per incident."],
    },
    "protection": {
        "id": "F05", "actions_ms": [],
        "action": "Interrupt each scene with protected actors, mission/menu/load/slot and time changes.",
        "acceptance": ["No leaked tasks, native save edits or deferred actions through unsafe context."],
    },
    "ambient": {
        "id": "F06", "actions_ms": [],
        "action": "Compare supplied district weights at controlled density/time/weather; record independent actor intentions and caps.",
        "acceptance": ["Distinct quiet-area mixtures; no protected participation, catch-up burst or duplicate actor reservations."],
    },
    "robbery": {
        "id": "F07", "actions_ms": [],
        "action": "In a fictional simulation compare ignore, voluntary help and secondary robbery followed by restitution.",
        "acceptance": ["Original and secondary offenders stay distinct; helping creates no crime, minted reward or forced combat."],
    },
    "stash": {
        "id": "F08", "actions_ms": [],
        "action": "Compare verified standalone transfers through retry, capacity, revision conflict, cancellation, reopen and restitution.",
        "acceptance": ["Conservation, existing stash only, one operation per completion, native capability unavailable."],
    },
    "burglary": {
        "id": "F09", "actions_ms": [],
        "action": "In the offline fixture compare ignore, voluntary help and timed synthetic interception across residential/commercial profiles and protected transitions.",
        "acceptance": ["Player and mission inventory unchanged; finite encounter props conserved, once-only synthetic receipts, cancellation cleanup.",
                       "Native burglary and rewards unavailable; no actual game baseline is implied."],
    },
    "rarity": {
        "id": "F10", "actions_ms": [],
        "action": "Compare large fixed-seed opportunities across authored districts and repeat with density zero, cooldowns and unavailable visibility.",
        "acceptance": ["Ordinary life predominates; affluent crime lower but nonzero; no catch-up burst or mandatory player focus."],
    },
    "native-encounters": {
        "id": "F11", "actions_ms": [0, 250, 2000, 4000, 6000],
        "action": "After an observed native social-scene onset, compare ignoring, Home dismissal and End/context-prompt help in counterbalanced trials; record calibrated area, clock/rain, actor references, task requests and interruptions.",
        "acceptance": ["Only eligible NPCs receive short requests; help is voluntary, repeated input cannot repeat the branch, and dismissal leaves NPC stages running.",
                       "Menu/save/mission/disable/generation changes stop future requests and remove only owned prompts. Verify actual task timing, baseline and quest/save effects separately.",
                       "No crime accusation, law dispatch, player inventory change or reward authority comes from this social scene. Native observations remain NOT_RUN until recorded."],
    },
}


def field_card(case):
    return {"schema_version": 1, "status": "NOT_RUN", "case": CASES[case],
            "runtime": {"build": None, "platform": None, "legitimate_adapter": None,
                        "tester": None, "utc": None, "mods": [], "save_profile_token": None},
            "controls": {"location": None, "density": None, "time_weather": None,
                         "visibility": None, "actor_generations": None, "police_location": None,
                         "mission_cutscene_menu_online": None,
                         "comparison_order": "counterbalance at least three fresh baseline/candidate pairs"},
            "baseline_observation": None, "candidate_observation": None,
            "measurement_template": {"responses": None, "declines": None, "aggression_count": None,
                                     "crime_reports": None, "police_targets": None, "response_latency_ms": None,
                                     "owned_tasks_leaked": None, "safety_skips": None},
            "owned_resources_before_after": None, "cpu_memory_distributions": None,
            "recording_or_log_reference": None, "deviations": [], "result": "NOT_RUN",
            "note": "Synthetic fixtures are separate evidence; no native behavior was observed."}
