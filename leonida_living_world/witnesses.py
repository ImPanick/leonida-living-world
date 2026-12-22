"""One perception policy shared by crime and contextual collision observations."""

from .model import Actor, Event, Observation
from .rules import distance_squared, visible


def observe(event: Event, actors: dict[str, Actor], at_ms: int, delay_ms: int, limit: int):
    subject = actors[event.actor]
    candidates = []
    checks = 0
    for witness in sorted(actors.values(), key=lambda a: a.ref):
        if witness.ref == subject.ref or not witness.eligible:
            continue
        if event.details.get("offense") == "fictional_deal" and witness.ref == event.target:
            continue  # The consenting fictional counterpart is not its own victim/report source.
        checks += 1
        dist = distance_squared(witness, subject)
        if visible(witness, subject, event.details["occluded_from"]):
            sense, confidence, suspect = "sight", 100, subject.ref
        elif dist <= 20000**2:
            sense, confidence, suspect = "hearing", 25, None
        else:
            continue
        report_at = at_ms if witness.role == "police" and sense == "sight" else at_ms + delay_ms
        obs = Observation(witness.ref, sense, confidence, suspect, report_at, witness.can_report)
        candidates.append(((-confidence, dist, witness.ref), obs))
    candidates.sort(key=lambda pair: pair[0])
    return tuple(obs for _, obs in candidates[:limit]), checks, len(candidates) > limit
