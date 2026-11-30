"""Rules for the standalone prototype's original training encounter."""

from dataclasses import dataclass, field
from enum import Enum

MISSION_ID = "local_training_ring"
REWARD_XP = 20
REWARD_GOLD = 10


class Action(Enum):
    ATTACK = "Attack"
    DODGE = "Dodge"
    CHARGE = "Charge"
    PULSE = "Pulse · 7 CP"
    MEND = "Mend · 5 CP"
    RUN = "Run"


class Outcome(Enum):
    WON = "Victory"
    LOST = "Defeat"
    FLED = "Retreated"


class BattleError(ValueError):
    """The requested action is unavailable."""


@dataclass(frozen=True)
class Stats:
    hp: int
    cp: int
    power: int
    agility: int


@dataclass(frozen=True)
class Encounter:
    mission_id: str
    title: str
    enemy: str
    stats: Stats
    xp: int
    gold: int
    required_level: int = 1
    required_rank: str | None = None
    promoted_rank: str | None = None


TRAINING = Encounter(
    MISSION_ID, "Training Ring", "Glass Sentinel", Stats(44, 10, 5, 8), REWARD_XP, REWARD_GOLD
)


@dataclass
class Combatant:
    name: str
    stats: Stats
    hp: int = field(init=False)
    cp: int = field(init=False)
    next_turn: int = field(init=False)
    guarding: bool = False
    pulse_turns: int = 0

    @property
    def turn_delay(self):
        return (100 + self.stats.agility - 1) // self.stats.agility

    def __post_init__(self):
        self.hp = self.stats.hp
        self.cp = self.stats.cp
        self.next_turn = self.turn_delay


@dataclass(frozen=True)
class Skill:
    cost: int
    bonus_damage: int = 0
    healing: int = 0
    pulse_turns: int = 0


SKILLS = {
    Action.PULSE: Skill(cost=7, bonus_damage=4, pulse_turns=2),
    Action.MEND: Skill(cost=5, healing=12),
}


def player_stats(level, attributes):
    return Stats(
        hp=40 + 3 * (level - 1) + 3 * attributes.get("vitality", 0),
        cp=14 + attributes.get("focus", 0),
        power=7 + level - 1 + attributes.get("power", 0),
        agility=10 + attributes.get("agility", 0),
    )


class Battle:
    def __init__(self, player_name, level, attributes, encounter=TRAINING, carry=None):
        self.encounter = encounter
        self.player = Combatant(player_name, player_stats(level, attributes))
        if carry is not None:
            hp, cp = carry
            self.player.hp = min(hp, self.player.stats.hp)
            self.player.cp = min(cp, self.player.stats.cp)
        self.enemy = Combatant(encounter.enemy, encounter.stats)
        self.enemy_turns = 0
        self.outcome = None
        self.log = [f"{encounter.title} · Defeat {encounter.enemy}."]
        self.advance()

    def can_use(self, action):
        if not isinstance(action, Action) or self.outcome is not None:
            return False
        skill = SKILLS.get(action)
        return skill is None or self.player.cp >= skill.cost

    def act(self, action):
        if not self.can_use(action):
            raise BattleError("That action is unavailable.")
        if action is Action.RUN:
            self.outcome = Outcome.FLED
            self.log.append(f"{self.player.name} left the encounter.")
            return

        self.perform(self.player, self.enemy, action)
        self.player.next_turn += self.player.turn_delay
        self.advance()

    def advance(self):
        """Resolve enemy turns and start the next player turn."""
        while self.outcome is None and self.enemy.next_turn < self.player.next_turn:
            if not self.start_turn(self.enemy):
                return
            self.enemy_turns += 1
            if self.enemy_turns % 3 == 0:
                action = Action.DODGE
            elif self.enemy.cp >= SKILLS[Action.PULSE].cost:
                action = Action.PULSE
            elif self.enemy.cp <= 2:
                action = Action.CHARGE
            else:
                action = Action.ATTACK
            self.perform(self.enemy, self.player, action)
            self.enemy.next_turn += self.enemy.turn_delay
        if self.outcome is None:
            self.start_turn(self.player)

    def start_turn(self, actor):
        actor.guarding = False
        if actor.pulse_turns:
            actor.pulse_turns -= 1
            self.damage(actor, 3, "Lingering pulse")
        return self.outcome is None

    def perform(self, actor, target, action):
        if action is Action.CHARGE:
            recovery = min(actor.stats.cp - actor.cp, 6)
            actor.cp += recovery
            self.log.append(f"{actor.name} restored {recovery} CP.")
        elif action is Action.DODGE:
            actor.guarding = True
            self.log.append(f"{actor.name} prepared to dodge the next hit.")
        elif action is Action.ATTACK:
            self.hit(target, actor.stats.power, f"{actor.name}'s attack")
        else:
            skill = SKILLS[action]
            actor.cp -= skill.cost
            if skill.healing:
                recovered = min(actor.stats.hp - actor.hp, skill.healing)
                actor.hp += recovered
                self.log.append(f"{actor.name} spent {skill.cost} CP and recovered {recovered} HP.")
            else:
                self.log.append(f"{actor.name} spent {skill.cost} CP.")
                if self.hit(target, actor.stats.power + skill.bonus_damage, f"{actor.name}'s pulse"):
                    if target.hp:
                        target.pulse_turns = skill.pulse_turns
                        self.log.append(f"{target.name} has lingering pulse for two turns.")

    def hit(self, target, amount, source):
        if target.guarding:
            target.guarding = False
            self.log.append(f"{target.name} dodged {source}.")
            return False
        self.damage(target, amount, source)
        return True

    def damage(self, target, amount, source):
        lost = min(amount, target.hp)
        target.hp -= lost
        self.log.append(f"{source} dealt {lost} damage to {target.name}.")
        if target.hp == 0:
            self.outcome = Outcome.LOST if target is self.player else Outcome.WON
