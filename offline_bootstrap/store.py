"""Local profile and character storage for the standalone bootstrap."""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

from .battle import Battle, TRAINING
from .missions import MissionRun
from .progression import (
    ATTRIBUTES, DIVISIONS, POINTS_PER_LEVEL, STUDIES, UPGRADE_COSTS,
    XP_THRESHOLDS, has_rank, level_for_xp,
)

DATA = Path(__file__).resolve().parents[1] / "data"
SCHEMA_VERSION = 1
ORIENTATION = "local_orientation"
READY = "local_ready"


class SaveError(ValueError):
    """The save or an input cannot be used by this bootstrap."""


@dataclass(frozen=True)
class Profile:
    profile_id: int
    display_name: str


@dataclass(frozen=True)
class Character:
    character_id: int
    name: str
    level: int
    xp: int
    rank_id: str
    tutorial_step: str | None
    free_attribute_points: int


CHARACTER_FIELDS = "character_id, name, level, xp, rank_id, tutorial_step, free_attribute_points"


def catalog_revision():
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("manifest_version") != 1:
        raise SaveError("Unsupported local catalog manifest.")
    revision = manifest.get("source_revision")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise SaveError("The local catalog manifest has an invalid source revision.")
    return revision


def validate_save(connection, revision):
    try:
        metadata = connection.execute(
            "SELECT schema_version, catalog_revision FROM save_metadata WHERE singleton = 1"
        ).fetchone()
    except sqlite3.Error as error:
        raise SaveError("Cannot read the save metadata. The existing file was preserved.") from error
    if metadata is None:
        raise SaveError("Save metadata is missing. The existing file was preserved.")
    version, saved_revision = metadata
    if version != SCHEMA_VERSION:
        raise SaveError(f"Save schema {version} is unsupported. Expected {SCHEMA_VERSION}.")
    if saved_revision != revision:
        raise SaveError("The save uses a different catalog revision. Migration is required.")


def initialize(connection, revision, schema):
    try:
        # executescript() commits any earlier transaction. Start this one within the script.
        with connection:
            connection.executescript("BEGIN IMMEDIATE;\n" + schema)
            connection.execute(
                "INSERT INTO save_metadata VALUES (1, ?, ?)", (SCHEMA_VERSION, revision)
            )
    except sqlite3.OperationalError as error:
        # Another first launch may have created the schema while this connection waited.
        try:
            validate_save(connection, revision)
        except SaveError:
            raise SaveError(f"Cannot initialize the save database: {error}") from error


def clean_name(name):
    name = name.strip()
    if not name or len(name) > 80 or any(ord(character) < 32 for character in name):
        raise SaveError("Enter a name between 1 and 80 characters.")
    return name


class SaveStore:
    def __init__(self, path: Path):
        revision = catalog_revision()
        path = path.resolve()
        uri = path.as_uri()
        try:
            populated = path.stat().st_size > 0
        except FileNotFoundError:
            populated = False
        if populated:
            with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as reader:
                validate_save(reader, revision)
        else:
            schema = (DATA / "save-v1.sql").read_text(encoding="utf-8")
            path.parent.mkdir(parents=True, exist_ok=True)

        mode = "rw" if populated else "rwc"
        self.connection = sqlite3.connect(uri + f"?mode={mode}", uri=True)
        try:
            self.connection.execute("PRAGMA foreign_keys = ON")
            if not populated:
                initialize(self.connection, revision, schema)
            validate_save(self.connection, revision)
            self.reconcile_training_clear()
        except Exception:
            self.connection.close()
            raise

    def close(self):
        self.connection.close()

    def profiles(self):
        rows = self.connection.execute(
            "SELECT profile_id, display_name FROM profiles ORDER BY profile_id"
        )
        return [Profile(*row) for row in rows]

    def create_profile(self, name):
        with self.connection:
            result = self.connection.execute(
                "INSERT INTO profiles (display_name) VALUES (?)", (clean_name(name),)
            )
        return result.lastrowid

    def characters(self, profile_id):
        rows = self.connection.execute(
            f"SELECT {CHARACTER_FIELDS} FROM characters WHERE profile_id = ? ORDER BY character_id",
            (profile_id,),
        )
        return [Character(*row) for row in rows]

    def character(self, profile_id, character_id):
        row = self.connection.execute(
            f"SELECT {CHARACTER_FIELDS} FROM characters WHERE profile_id = ? AND character_id = ?",
            (profile_id, character_id),
        ).fetchone()
        if row is None:
            raise SaveError("This character is no longer in the selected profile.")
        return Character(*row)

    def reconcile_training_clear(self):
        """Apply the level and points earned by a pre-progression Training Ring clear."""
        criteria = """WHERE level = 1 AND rank_id = 'trainee' AND xp >= ?
                      AND EXISTS (SELECT 1 FROM mission_progress AS progress
                          WHERE progress.character_id = characters.character_id
                            AND progress.mission_id = ? AND progress.completion_count > 0)"""
        parameters = (XP_THRESHOLDS[1], TRAINING.mission_id)
        if self.connection.execute(
            "SELECT 1 FROM characters " + criteria + " LIMIT 1", parameters
        ).fetchone():
            with self.connection:
                self.connection.execute(
                    "UPDATE characters SET level = 2, free_attribute_points = free_attribute_points + ? "
                    + criteria, (POINTS_PER_LEVEL, *parameters),
                )

    def create_character(self, profile_id, name):
        with self.connection:
            result = self.connection.execute(
                """INSERT INTO characters (profile_id, name, rank_id, tutorial_step)
                   SELECT profile_id, ?, 'trainee', ? FROM profiles WHERE profile_id = ?""",
                (clean_name(name), ORIENTATION, profile_id),
            )
            if result.rowcount != 1:
                raise SaveError("Select an existing profile.")
        return result.lastrowid

    def finish_orientation(self, profile_id, character_id):
        with self.connection:
            result = self.connection.execute(
                """UPDATE characters SET tutorial_step = ?
                   WHERE profile_id = ? AND character_id = ? AND tutorial_step = ?""",
                (READY, profile_id, character_id, ORIENTATION),
            )
            if result.rowcount != 1:
                raise SaveError("This character no longer has a pending orientation.")

    def battle_attributes(self, profile_id, character_id):
        rows = self.connection.execute(
            """SELECT attribute_id, points FROM character_attributes
               JOIN characters USING (character_id)
               WHERE profile_id = ? AND character_id = ?""",
            (profile_id, character_id),
        )
        return dict(rows)

    def division(self, character_id):
        row = self.connection.execute(
            """SELECT selection_id FROM character_specializations
               WHERE character_id = ? AND branch = 'division' ORDER BY selection_id LIMIT 1""",
            (character_id,),
        ).fetchone()
        return row[0] if row else None

    def study_levels(self, character_id):
        rows = self.connection.execute(
            "SELECT branch, skill_id, skill_level FROM character_advanced_skills WHERE character_id = ?",
            (character_id,),
        )
        return {
            identifier: level
            for branch, identifier, level in rows
            if identifier in STUDIES and branch == STUDIES[identifier].branch
        }

    def gold(self, character_id):
        row = self.connection.execute(
            "SELECT amount FROM character_currencies WHERE character_id = ? AND currency_id = 'gold'",
            (character_id,),
        ).fetchone()
        return row[0] if row else 0

    @staticmethod
    def check_encounter(character, encounter):
        if character.tutorial_step == ORIENTATION:
            raise SaveError("Finish orientation before starting an encounter.")
        if character.level < encounter.required_level or (
            encounter.required_rank is not None and character.rank_id != encounter.required_rank
        ):
            raise SaveError("This character does not meet the trial requirements.")

    def start_battle(self, profile_id, character_id, encounter, carry=None):
        with self.connection:
            self.connection.execute("BEGIN")
            character = self.character(profile_id, character_id)
            self.check_encounter(character, encounter)
            attributes = self.battle_attributes(profile_id, character_id)
            division = self.division(character_id)
            studies = self.study_levels(character_id)

        if division in DIVISIONS:
            attribute, bonus = DIVISIONS[division]
            attributes[attribute] = attributes.get(attribute, 0) + bonus
        for study_id, level in studies.items():
            attribute = STUDIES[study_id].attribute
            attributes[attribute] = attributes.get(attribute, 0) + level
        return Battle(character.name, character.level, attributes, encounter, carry)

    def mission_progress(self, character_id, identifier):
        return self.connection.execute(
            """SELECT completion_count, last_completed_utc FROM mission_progress
               WHERE character_id = ? AND mission_id = ?""",
            (character_id, identifier),
        ).fetchone()

    def mission_completed(self, character_id, identifier):
        row = self.mission_progress(character_id, identifier)
        return row is not None and row[0] > 0

    def mission_limit_reached(self, character_id, mission, now):
        row = self.mission_progress(character_id, mission.identifier)
        if not row or row[0] == 0:
            return False
        if not mission.daily or row[1] is None:
            return True
        return datetime.fromisoformat(row[1]).astimezone(timezone.utc).date() >= now.date()

    def mission_lock_reason(self, character, mission, now=None):
        if now is None:
            now = datetime.now(timezone.utc)
        if character.tutorial_step == ORIENTATION:
            return "Finish orientation."
        if character.level < mission.required_level:
            return f"Requires level {mission.required_level}."
        prerequisite = mission.prerequisite
        if prerequisite and not self.mission_completed(character.character_id, prerequisite.identifier):
            return f"Complete {prerequisite.title} first."
        if self.mission_limit_reached(character.character_id, mission, now):
            return "Daily clear recorded. Resets at 00:00 UTC." if mission.daily else "Story complete."
        return None

    def start_mission(self, profile_id, character_id, mission):
        character = self.character(profile_id, character_id)
        reason = self.mission_lock_reason(character, mission)
        if reason:
            raise SaveError(reason)
        solved = bool(mission.puzzle_flag and self.mission_completed(character_id, mission.puzzle_flag))
        return MissionRun(mission, character_id, solved)

    def align_beacon(self, profile_id, character_id, run):
        if run.character_id != character_id:
            raise SaveError("This mission belongs to another character.")
        run.check_puzzle()
        mission = run.mission
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            reason = self.mission_lock_reason(self.character(profile_id, character_id), mission)
            if reason:
                raise SaveError(reason)
            if not self.mission_completed(character_id, mission.puzzle_flag):
                self.record_mission_progress(character_id, mission.puzzle_flag, datetime.now(timezone.utc))
        run.puzzle_solved = True

    def record_mission_progress(self, character_id, identifier, now):
        self.connection.execute(
            """INSERT INTO mission_progress (character_id, mission_id, completion_count, last_completed_utc)
               VALUES (?, ?, 1, ?)
               ON CONFLICT (character_id, mission_id) DO UPDATE
                 SET completion_count = completion_count + 1, last_completed_utc = excluded.last_completed_utc""",
            (character_id, identifier, now.isoformat()),
        )

    def claim_mission(self, profile_id, character_id, run):
        if run.character_id != character_id:
            raise SaveError("This mission belongs to another character.")
        if not run.final_victory:
            raise SaveError("Clear every wave before claiming the mission reward.")
        mission = run.mission
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            now = datetime.now(timezone.utc)
            if self.mission_limit_reached(character_id, mission, now):
                return False
            reason = self.mission_lock_reason(character, mission, now)
            if reason:
                raise SaveError(reason)
            if mission.puzzle_flag and not self.mission_completed(character_id, mission.puzzle_flag):
                raise SaveError("Align the beacon before claiming the mission reward.")
            self.record_mission_progress(character_id, mission.identifier, now)
            self.grant_rewards(character, mission.xp, mission.gold)
        return True

    def spend_attribute(self, profile_id, character_id, attribute):
        if attribute not in ATTRIBUTES:
            raise SaveError("Unknown attribute.")
        with self.connection:
            spent = self.connection.execute(
                """UPDATE characters SET free_attribute_points = free_attribute_points - 1
                   WHERE character_id = ? AND profile_id = ? AND free_attribute_points >= 1""",
                (character_id, profile_id),
            )
            if spent.rowcount != 1:
                raise SaveError("No attribute point is available for this character.")
            self.connection.execute(
                """INSERT INTO character_attributes VALUES (?, ?, 1)
                   ON CONFLICT (character_id, attribute_id) DO UPDATE SET points = points + 1""",
                (character_id, attribute),
            )

    def choose_division(self, profile_id, character_id, division):
        if division not in DIVISIONS:
            raise SaveError("Unknown division.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if not has_rank(character.rank_id, "wayfarer"):
                raise SaveError("Reach Wayfarer to choose a division.")
            if self.division(character_id) is not None:
                raise SaveError("A division has already been selected.")
            self.connection.execute(
                "INSERT INTO character_specializations VALUES (?, 'division', ?)",
                (character_id, division),
            )

    def upgrade_study(self, profile_id, character_id, study_id):
        study = STUDIES.get(study_id)
        if study is None:
            raise SaveError("Unknown study.")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if not has_rank(character.rank_id, study.rank):
                raise SaveError(f"Reach {study.rank.title()} to unlock {study.title}.")
            level = self.study_levels(character_id).get(study_id, 0)
            if level >= len(UPGRADE_COSTS):
                raise SaveError(f"{study.title} is already at its highest level.")
            spent = self.connection.execute(
                """UPDATE character_currencies SET amount = amount - ?
                   WHERE character_id = ? AND currency_id = 'gold' AND amount >= ?""",
                (UPGRADE_COSTS[level], character_id, UPGRADE_COSTS[level]),
            )
            if spent.rowcount != 1:
                raise SaveError("There is insufficient gold for this upgrade.")
            self.connection.execute(
                """INSERT INTO character_advanced_skills VALUES (?, ?, ?, 1)
                   ON CONFLICT (character_id, branch, skill_id)
                   DO UPDATE SET skill_level = skill_level + 1""",
                (character_id, study.branch, study_id),
            )

    def claim_training_victory(self, profile_id, character_id):
        return self.claim_victory(profile_id, character_id, TRAINING)

    def claim_victory(self, profile_id, character_id, encounter):
        """Claim a first clear. Every write succeeds or rolls back together."""
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            character = self.character(profile_id, character_id)
            if self.connection.execute(
                """SELECT 1 FROM mission_progress
                   WHERE character_id = ? AND mission_id = ? AND completion_count > 0""",
                (character_id, encounter.mission_id),
            ).fetchone():
                return False
            self.check_encounter(character, encounter)
            self.connection.execute(
                """INSERT INTO mission_progress
                       (character_id, mission_id, completion_count, last_completed_utc)
                   VALUES (?, ?, 1, ?)
                   ON CONFLICT (character_id, mission_id) DO UPDATE
                     SET completion_count = 1, last_completed_utc = excluded.last_completed_utc
                   WHERE mission_progress.completion_count = 0""",
                (character_id, encounter.mission_id, datetime.now(timezone.utc).isoformat()),
            )
            self.grant_rewards(character, encounter.xp, encounter.gold, encounter.promoted_rank)
        return True

    def grant_rewards(self, character, xp_award, gold, promoted_rank=None):
        xp = character.xp + xp_award
        if xp > 2**63 - 1:
            raise SaveError("The experience award exceeds the save format's limit.")
        level = max(character.level, level_for_xp(xp))
        earned_points = (level - character.level) * POINTS_PER_LEVEL
        self.connection.execute(
            """UPDATE characters SET xp = ?, level = ?, rank_id = ?,
                   free_attribute_points = free_attribute_points + ? WHERE character_id = ?""",
            (xp, level, promoted_rank or character.rank_id, earned_points, character.character_id),
        )
        self.connection.execute(
            """INSERT INTO character_currencies (character_id, currency_id, amount)
               VALUES (?, 'gold', ?)
               ON CONFLICT (character_id, currency_id) DO UPDATE
                 SET amount = character_currencies.amount + excluded.amount""",
            (character.character_id, gold),
        )
