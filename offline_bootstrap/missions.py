"""Original local missions and scene state."""

from __future__ import annotations

from dataclasses import dataclass

from .battle import Encounter, Outcome, Stats

BEACON_ALIGNED = "local_beacon_aligned"
SYMBOLS = ("Dawn", "Noon", "Dusk")
BEACON_SOLUTION = (0, 1, 2)


@dataclass(frozen=True)
class Mission:
    identifier: str
    title: str
    category: str
    briefing: str
    scene: tuple[str, ...]
    waves: tuple[Encounter, ...]
    xp: int
    gold: int
    required_level: int = 1
    prerequisite: Mission | None = None
    puzzle_flag: str | None = None
    daily: bool = False


BEACON = Mission(
    "local_beacon", "Relight the Beacon", "Story",
    "Watchkeeper — “Set the beacon dials to Dawn, Noon, and Dusk from left to right. "
    "Then cross the gate and clear both sentries.”",
    ("#######", "#S..P.#", "###.###", "#..G.E#", "#######"),
    (
        Encounter("local_beacon_wave_1", "Beacon · Wave 1", "Paper Sentry", Stats(17, 3, 3, 7), 0, 0),
        Encounter("local_beacon_wave_2", "Beacon · Wave 2", "Tin Sentry", Stats(24, 6, 4, 8), 0, 0),
    ),
    15, 12, puzzle_flag=BEACON_ALIGNED,
)
PATROL = Mission(
    "local_patrol", "Lower Walk Patrol", "Daily",
    "Follow the lower walk and challenge the loose clockwork sentry.",
    ("#######", "#S....#", "###.#E#", "#.....#", "#######"),
    (
        Encounter("local_patrol_wave_1", "Lower Walk · Patrol", "Clockwork Stray",
                  Stats(30, 6, 4, 8), 0, 0),
    ),
    8, 6, required_level=2, prerequisite=BEACON, daily=True,
)
MISSIONS = (BEACON, PATROL)


class MissionError(ValueError):
    """The requested scene action is unavailable."""


class MissionRun:
    def __init__(self, mission, character_id, puzzle_solved=False):
        self.mission = mission
        self.character_id = character_id
        self.x, self.y = next(
            (line.index("S"), row) for row, line in enumerate(mission.scene) if "S" in line
        )
        self.dials = [0] * len(BEACON_SOLUTION) if mission.puzzle_flag else []
        self.puzzle_solved = puzzle_solved
        self.wave_index = 0
        self.carry = None
        self.battle = None
        self.finished = False

    @property
    def tile(self):
        return self.mission.scene[self.y][self.x]

    def move(self, dx, dy):
        if self.finished or self.battle or abs(dx) + abs(dy) != 1:
            return
        x, y = self.x + dx, self.y + dy
        if not (0 <= y < len(self.mission.scene) and 0 <= x < len(self.mission.scene[y])):
            return
        tile = self.mission.scene[y][x]
        if tile != "#" and (tile != "G" or self.puzzle_solved):
            self.x, self.y = x, y

    def turn_dial(self, index):
        self.dials[index] = (self.dials[index] + 1) % len(SYMBOLS)

    def check_puzzle(self):
        if self.tile != "P" or self.puzzle_solved or tuple(self.dials) != BEACON_SOLUTION:
            raise MissionError("The beacon dials must match the watchkeeper's sequence.")

    @property
    def next_wave(self):
        if (
            not self.finished and self.battle is None and self.tile == "E"
            and (self.mission.puzzle_flag is None or self.puzzle_solved)
        ):
            return self.mission.waves[self.wave_index]
        return None

    @property
    def final_victory(self):
        return (
            not self.finished and self.wave_index == len(self.mission.waves) - 1
            and self.battle is not None and self.battle.outcome is Outcome.WON
        )

    def resolve_wave(self):
        battle = self.battle
        if battle is None or battle.outcome is not Outcome.WON:
            raise MissionError("Win this wave first.")
        self.carry = (battle.player.hp, battle.player.cp)
        self.wave_index += 1
        self.finished = self.wave_index == len(self.mission.waves)
        self.battle = None
