"""Pure rules. Integer units, original dialogue, no random or role-based blame."""

from .model import Actor, Event


TEXT = {
    "friendly": ("Hey, good to see you.", "Hello there.", "Hope your day's going well."),
    "neutral": ("Hello.", "Hey there.", "Good day."),
    "decline": ("I need to get going.", "Can't talk right now.", "Maybe another time."),
    "cautious": ("Let's give each other some space.",),
    "directions": ("The public square is along this street.",),
    "space": ("Could you leave a little room, please?",),
    "apology": ("Thanks for saying that. Let's take a moment.",),
}


def distance_squared(a: Actor, b: Actor) -> int:
    return (a.x_mm - b.x_mm) ** 2 + (a.y_mm - b.y_mm) ** 2


def visible(observer: Actor, subject: Actor, occluded: tuple[str, ...]) -> bool:
    if observer.ref in occluded or distance_squared(observer, subject) > 30000**2:
        return False
    dx, dy = subject.x_mm - observer.x_mm, subject.y_mm - observer.y_mm
    dot = {"east": dx, "west": -dx, "north": dy, "south": -dy}[observer.facing]
    return dot >= 0  # A documented, inclusive 180-degree synthetic field of view.


def responsibility(event: Event) -> dict:
    facts = event.details
    result = {"responsible": [], "shares_percent": {}, "reason": "insufficient_evidence"}
    if not facts["evidence_complete"]:
        return result
    actor, target = event.actor, event.target
    if facts["actor_breach"] and facts["target_breach"]:
        return {"responsible": [actor, target], "shares_percent": {actor: 50, target: 50}, "reason": "shared_breach"}
    culprit = None
    reason = "insufficient_evidence"
    if facts["actor_breach"] != facts["target_breach"]:
        culprit = actor if facts["actor_breach"] else target
        reason = "single_breach"
    elif facts["contact"] == "rear_end" and facts["rear_actor"] != "unknown":
        culprit = actor if facts["rear_actor"] == "actor" else target
        reason = "rear_contact"
    elif facts["contact"] == "parked" and facts["moving_actor"] != "unknown":
        culprit = actor if facts["moving_actor"] == "actor" else target
        reason = "moving_into_parked"
    elif facts["contact"] == "crossing" and facts["right_of_way"] != "unknown":
        culprit = target if facts["right_of_way"] == "actor" else actor
        reason = "yield_failure"
    if culprit:
        return {"responsible": [culprit], "shares_percent": {culprit: 100}, "reason": reason}
    return result


def social_response(event: Event, count: int, irritation: int, recent_harm: bool) -> tuple[str, str]:
    if irritation >= 3 or recent_harm or event.details.get("tone") == "rude":
        style = "cautious"
    elif count >= 3 or event.details.get("intent") == "decline":
        style = "decline"
    elif event.details.get("intent") == "directions":
        style = "directions"
    else:
        style = "friendly" if event.details.get("tone") == "friendly" else "neutral"
    choices = TEXT[style]
    return style, choices[count % len(choices)]
