"""
digital_twin.py — FitTwin Digital Twin Engine

Real, explainable sports-science formulas (not a black box):
- Session load  : Foster's session-RPE method     -> load = duration_min * RPE
- Training ratio: Gabbett's ACWR (Acute:Chronic Workload Ratio)
- Heart rate    : Karvonen-style intensity mapping on Heart Rate Reserve
- Fatigue/Recovery/Hydration: simple, transparent projections driven by ACWR & activity type

This module has zero UI code on purpose — it can be unit-tested or reused
in a mobile/web backend later without touching the Streamlit app.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional


# ---------------------------------------------------------------------------
# Activity model — MET values (Compendium of Physical Activities) and
# per-activity impact factors on fatigue / recovery / hydration.
# Sign convention for "recovery": negative = costs recovery (decreases it),
# positive = beneficial (increases it) — this is why Yoga's recovery value
# is positive: it's the one activity that leaves you *more* recovered.
# Hydration values are always negative: every activity costs some hydration.
# ---------------------------------------------------------------------------
ACTIVITY_MODEL = {
    "Running":  {"met": 9.0, "intensity": 0.75, "fatigue": 28, "recovery": -14, "hydration": -18},
    "Cycling":  {"met": 7.0, "intensity": 0.68, "fatigue": 20, "recovery": -10, "hydration": -14},
    "Strength": {"met": 6.0, "intensity": 0.60, "fatigue": 24, "recovery": -12, "hydration": -10},
    "Yoga":     {"met": 3.0, "intensity": 0.35, "fatigue": 6,  "recovery": 8,   "hydration": -4},
}

DURATIONS = [20, 30, 45]  # minutes, offered in the "What if..." simulation


def clamp(value: float, lo: float = 0, hi: float = 100) -> float:
    """Keep any percentage-like score within [lo, hi]."""
    return max(lo, min(hi, round(value)))


@dataclass
class Profile:
    name: str
    age: int
    height_cm: float
    weight_kg: float
    sport: str
    goal: str


@dataclass
class Session:
    day_offset: int      # 0 = 27 days ago ... 27 = today, for the demo dataset
    duration_min: float
    rpe: int              # rate of perceived exertion, 1-10
    activity: str = "Running"

    @property
    def load(self) -> float:
        """Foster's session-RPE training load."""
        return self.duration_min * self.rpe


@dataclass
class TwinState:
    """The Digital Twin's current physiological snapshot."""
    heart_rate_rest: int = 68
    energy: float = 80
    hydration: float = 75
    recovery: float = 78
    fatigue: float = 24
    fitness_score: float = 50


def build_demo_history() -> list[Session]:
    """
    28 days of realistic training history: three stable weeks, then a sharp
    load spike in the last 7 days -> pushes ACWR into the risk zone, which
    is exactly what makes the simulation/recommendation demo compelling.
    """
    durations = [30, 40, 35, 0, 45, 50, 0,
                 35, 40, 45, 0, 50, 40, 0,
                 40, 45, 50, 0, 55, 45, 0,
                 60, 70, 65, 55, 75, 60, 50]
    rpes = [5, 6, 5, 0, 6, 7, 0,
            5, 6, 6, 0, 7, 6, 0,
            6, 6, 7, 0, 7, 7, 0,
            8, 9, 8, 7, 9, 8, 7]
    return [Session(day_offset=i, duration_min=d, rpe=r) for i, (d, r) in enumerate(zip(durations, rpes))]


def acute_chronic_workload(history: list[Session]) -> dict:
    """
    ACWR = mean daily load over the last 7 days / mean daily load over the last 28 days.
    Zones (Gabbett, 2016):
        < 0.8        -> undertraining
        0.8 - 1.3    -> sweet spot (optimal)
        1.3 - 1.5    -> caution
        > 1.5        -> high injury risk
    """
    last28 = history[-28:] if len(history) >= 1 else history
    last7 = last28[-7:]
    acute_avg = sum(s.load for s in last7) / 7 if last7 else 0
    chronic_avg = sum(s.load for s in last28) / 28 if last28 else 0
    acwr = acute_avg / chronic_avg if chronic_avg > 0 else 1.0
    return {
        "acute_avg": acute_avg,
        "chronic_avg": chronic_avg,
        "acwr": acwr,
        "zone": acwr_zone(acwr),
    }


def acwr_zone(acwr: float) -> dict:
    if acwr < 0.8:
        return {"key": "undertraining", "label": "Undertraining", "color": "#7A7188"}
    if acwr <= 1.3:
        return {"key": "good", "label": "Sweet spot", "color": "#2C9B6B"}
    if acwr <= 1.5:
        return {"key": "caution", "label": "Caution", "color": "#F5821F"}
    return {"key": "danger", "label": "High risk", "color": "#E62E8B"}


def fatigue_score(acute_avg: float, chronic_avg: float) -> float:
    """
    Map the ACWR itself onto a 0-100 fatigue scale, rather than stacking two
    incompatible scales. ACWR of 0.5 -> 0% fatigue, ACWR of 2.0 -> 100% fatigue.
    This keeps room for the simulation below to actually differentiate between
    activities instead of everything saturating at 100%.
    """
    if chronic_avg <= 0:
        return 20
    acwr = acute_avg / chronic_avg
    return clamp((acwr - 0.5) / 1.5 * 100)


def _projected_acwr(history: list[Session], hypothetical_load: float) -> float:
    """
    Recompute ACWR as if one more day (with `hypothetical_load`) were added,
    dropping the oldest day from the acute (7-day) window. The chronic (28-day)
    baseline is treated as unchanged, since one extra session moves it very
    little — the same simplification used in real ACWR dashboards.
    """
    last7 = [s.load for s in history[-6:]] + [hypothetical_load]
    last28 = [s.load for s in history[-28:]]
    chronic_avg = sum(last28) / 28 if last28 else 0
    acute_avg = sum(last7) / 7
    return acute_avg / chronic_avg if chronic_avg > 0 else 1.0


def project_session(activity: str, duration_min: int, twin: TwinState, age: int,
                     history: list[Session]) -> dict:
    """
    Project the physiological impact of ONE hypothetical session, without
    committing it to history yet. Used by the 'What if...' simulation screen.

    Fatigue/recovery are derived from a genuinely projected ACWR (not a naive
    addition on top of the current fatigue score), so different activities
    and durations produce visibly different, trustworthy projections.
    """
    model = ACTIVITY_MODEL[activity]
    max_hr = 220 - age
    predicted_hr = round(twin.heart_rate_rest + (max_hr - twin.heart_rate_rest) * model["intensity"])

    # Approximate an RPE-equivalent load for this activity/intensity so it can
    # be projected on the same ACWR scale as the rest of the training history.
    implied_rpe = model["intensity"] * 10
    hypothetical_load = duration_min * implied_rpe
    proj_acwr = _projected_acwr(history, hypothetical_load)
    fatigue = clamp((proj_acwr - 0.5) / 1.5 * 100)

    factor = duration_min / 60
    recovery = clamp(twin.recovery + model["recovery"] * factor)  # negative recovery impact => decreases recovery; Yoga's positive value increases it
    hydration = clamp(twin.hydration + model["hydration"] * factor)

    return {
        "activity": activity,
        "duration": duration_min,
        "predicted_hr": predicted_hr,
        "calories": round(model["met"] * 65 * factor),  # placeholder, overwritten with real weight below
        "fatigue": fatigue,
        "recovery": recovery,
        "hydration": hydration,
        "projected_acwr": proj_acwr,
    }


def project_session_with_weight(activity: str, duration_min: int, twin: TwinState, age: int,
                                 weight_kg: float, history: list[Session]) -> dict:
    """Same as project_session but with the real user weight for calorie accuracy."""
    result = project_session(activity, duration_min, twin, age, history)
    model = ACTIVITY_MODEL[activity]
    result["calories"] = round(model["met"] * weight_kg * (duration_min / 60))
    return result


def best_recommendation(twin: TwinState, age: int, weight_kg: float, history: list[Session]) -> dict:
    """
    Search every (activity, duration) combination and return the one whose
    projected ACWR-driven fatigue lands closest to a healthy ~45% target,
    while keeping projected recovery at or above 50%.
    """

    best, best_score = None, float("inf")
    for activity in ACTIVITY_MODEL:
        for duration in DURATIONS:
            proj = project_session_with_weight(activity, duration, twin, age, weight_kg, history)
            if proj["recovery"] >= 50:
                score = abs(proj["fatigue"] - 45)
                if score < best_score:
                    best_score, best = score, proj
    return best or project_session_with_weight("Yoga", 20, twin, age, weight_kg, history)


def recommendation_reasons(twin: TwinState) -> list[str]:
    reasons = []
    if twin.recovery >= 70:
        reasons.append("Good recovery")
    if twin.hydration >= 65:
        reasons.append("Well hydrated")
    if twin.fatigue < 35:
        reasons.append("Low fatigue")
    if len(reasons) < 3:
        reasons.append("Balanced training load")
    return reasons[:3]


def apply_session(twin: TwinState, projection: dict) -> TwinState:
    """Commit a (simulated or logged) session's effects onto the Twin state."""
    before_fatigue = twin.fatigue
    twin.fatigue = projection["fatigue"]
    twin.recovery = projection["recovery"]
    twin.hydration = projection["hydration"]
    twin.energy = clamp(twin.energy - (twin.fatigue - before_fatigue) * 0.3)
    twin.fitness_score = clamp(twin.fitness_score + projection["duration"] / 8, lo=0, hi=999)
    return twin


def build_twin_from_profile(profile: Profile) -> TwinState:
    """Initial baseline calibration from onboarding answers."""
    age_factor = 1.0 if profile.age < 30 else (0.93 if profile.age < 45 else 0.86)
    return TwinState(
        heart_rate_rest=68,
        energy=round(80 * age_factor),
        hydration=75,
        recovery=78,
        fatigue=30 if profile.goal == "Perform better" else 22,
        fitness_score=50,
    )
