"""Local profile and character storage for the standalone bootstrap."""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

from .battle import MISSION_ID, REWARD_GOLD, REWARD_XP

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
            """SELECT character_id, name, level, xp, rank_id, tutorial_step
               FROM characters WHERE profile_id = ? ORDER BY character_id""",
            (profile_id,),
        )
        return [Character(*row) for row in rows]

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

    def claim_training_victory(self, profile_id, character_id):
        """Claim a first clear. Every write succeeds or rolls back together."""
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            owner = self.connection.execute(
                "SELECT 1 FROM characters WHERE profile_id = ? AND character_id = ?",
                (profile_id, character_id),
            ).fetchone()
            if owner is None:
                raise SaveError("This character is no longer in the selected profile.")

            completion = self.connection.execute(
                """INSERT INTO mission_progress
                       (character_id, mission_id, completion_count, last_completed_utc)
                   VALUES (?, ?, 1, ?)
                   ON CONFLICT (character_id, mission_id) DO UPDATE
                     SET completion_count = 1, last_completed_utc = excluded.last_completed_utc
                   WHERE mission_progress.completion_count = 0""",
                (character_id, MISSION_ID, datetime.now(timezone.utc).isoformat()),
            )
            if completion.rowcount == 0:
                return False

            self.connection.execute(
                "UPDATE characters SET xp = xp + ? WHERE character_id = ?",
                (REWARD_XP, character_id),
            )
            self.connection.execute(
                """INSERT INTO character_currencies (character_id, currency_id, amount)
                   VALUES (?, 'gold', ?)
                   ON CONFLICT (character_id, currency_id) DO UPDATE
                     SET amount = character_currencies.amount + excluded.amount""",
                (character_id, REWARD_GOLD),
            )
        return True
