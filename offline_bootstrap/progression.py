"""Original progression rules for the local prototype."""

from bisect import bisect_right
from dataclasses import dataclass

from .battle import Encounter, Stats

XP_THRESHOLDS = (0, 20, 50, 95, 155)
POINTS_PER_LEVEL = 2
ATTRIBUTES = ("power", "vitality", "focus", "agility")
RANKS = ("trainee", "wayfarer", "vanguard", "warden", "luminary")
DIVISIONS = {
    "bulwark": ("vitality", 2),
    "swiftstep": ("agility", 2),
}
UPGRADE_COSTS = (6, 10, 14)


@dataclass(frozen=True)
class Study:
    title: str
    branch: str
    rank: str
    attribute: str


STUDIES = {
    "forcework": Study("Forcework", "talent", "vanguard", "power"),
    "clarity": Study("Clarity", "senjutsu", "warden", "focus"),
}


TRIALS = {
    "trainee": Encounter(
        "local_trial_lantern", "Lantern Trial", "Lantern Wisp", Stats(49, 10, 5, 8),
        30, 15, 2, "trainee", "wayfarer",
    ),
    "wayfarer": Encounter(
        "local_trial_cinder", "Cinder Trial", "Cinder Effigy", Stats(55, 10, 6, 9),
        45, 20, 3, "wayfarer", "vanguard",
    ),
    "vanguard": Encounter(
        "local_trial_echo", "Echo Trial", "Echo Construct", Stats(61, 10, 7, 9),
        60, 25, 4, "vanguard", "warden",
    ),
    "warden": Encounter(
        "local_trial_dawn", "Dawn Trial", "Dawn Automaton", Stats(67, 10, 8, 10),
        70, 30, 5, "warden", "luminary",
    ),
}


def level_for_xp(xp):
    return bisect_right(XP_THRESHOLDS, xp)


def has_rank(current, required):
    return current in RANKS and RANKS.index(current) >= RANKS.index(required)
