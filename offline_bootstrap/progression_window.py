"""Local attribute, rank and specialization controls."""

import sqlite3
import tkinter as tk
from tkinter import ttk

from .battle_window import BattleWindow
from .progression import ATTRIBUTES, DIVISIONS, STUDIES, TRIALS, UPGRADE_COSTS, XP_THRESHOLDS, has_rank
from .store import SaveError


class ProgressionWindow(tk.Toplevel):
    def __init__(self, parent, store, profile_id, character_id, on_close):
        super().__init__(parent)
        self.store = store
        self.profile_id = profile_id
        self.character_id = character_id
        self.on_close = on_close
        self.title("Character Progression")
        self.transient(parent.winfo_toplevel())
        self.minsize(570, 470)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        self.summary = ttk.Label(body, wraplength=525)
        self.summary.pack(anchor="w")

        attributes = ttk.LabelFrame(body, text="Attributes", padding=10)
        attributes.pack(fill="x", pady=(10, 0))
        self.attribute_buttons = {}
        for attribute in ATTRIBUTES:
            button = ttk.Button(
                attributes, command=lambda attribute=attribute: self.perform(store.spend_attribute, attribute)
            )
            button.pack(side="left", fill="x", expand=True, padx=(0, 4))
            self.attribute_buttons[attribute] = button

        rank = ttk.LabelFrame(body, text="Rank trial", padding=10)
        rank.pack(fill="x", pady=(10, 0))
        self.trial_status = ttk.Label(rank)
        self.trial_status.pack(side="left")
        self.trial_button = ttk.Button(rank, text="Begin trial", command=self.start_trial)
        self.trial_button.pack(side="right")

        division = ttk.LabelFrame(body, text="Division", padding=10)
        division.pack(fill="x", pady=(10, 0))
        self.division_status = ttk.Label(division)
        self.division_status.pack(anchor="w", pady=(0, 4))
        self.division_buttons = {}
        for name, (attribute, bonus) in DIVISIONS.items():
            button = ttk.Button(
                division, text=f"{name.title()} · +{bonus} {attribute}",
                command=lambda name=name: self.perform(store.choose_division, name),
            )
            button.pack(side="left", padx=(0, 4))
            self.division_buttons[name] = button

        studies = ttk.LabelFrame(body, text="Advanced studies", padding=10)
        studies.pack(fill="x", pady=(10, 0))
        self.study_buttons = {}
        for identifier in STUDIES:
            button = ttk.Button(
                studies, command=lambda identifier=identifier: self.perform(store.upgrade_study, identifier)
            )
            button.pack(side="left", fill="x", expand=True, padx=(0, 4))
            self.study_buttons[identifier] = button

        self.status = ttk.Label(body, wraplength=525)
        self.status.pack(anchor="w", pady=(8, 0))
        ttk.Button(body, text="Close", command=self.close).pack(anchor="e")
        self.refresh()
        self.grab_set()

    def refresh(self):
        character = self.store.character(self.profile_id, self.character_id)
        attributes = self.store.battle_attributes(self.profile_id, self.character_id)
        gold = self.store.gold(self.character_id)
        xp_target = f"{character.xp} / {XP_THRESHOLDS[character.level]} XP" if (
            character.level < len(XP_THRESHOLDS)
        ) else f"{character.xp} XP"
        points = character.free_attribute_points
        point_label = "point" if points == 1 else "points"
        self.summary.configure(text=(
            f"{character.name} · {character.rank_id.replace('_', ' ').title()} · "
            f"Level {character.level} · {xp_target}\n"
            f"{points} unspent {point_label} · {gold} gold"
        ))

        for name, button in self.attribute_buttons.items():
            button.configure(
                text=f"{name.title()} {attributes.get(name, 0)} · +1",
                state="normal" if character.free_attribute_points else "disabled",
            )

        self.trial = TRIALS.get(character.rank_id)
        if self.trial:
            trial_text = f"{self.trial.title} · Requires level {self.trial.required_level}"
        elif character.rank_id == "luminary":
            trial_text = "All rank trials completed."
        else:
            trial_text = "No rank trial for this character."
        self.trial_status.configure(text=trial_text)
        can_start = self.trial and character.level >= self.trial.required_level
        self.trial_button.configure(state="normal" if can_start else "disabled")

        division = self.store.division(self.character_id)
        can_choose = has_rank(character.rank_id, "wayfarer") and division is None
        division_text = f"Selected: {division.title()}" if division else "Unlocks at Wayfarer."
        if can_choose:
            division_text = "Choose a permanent division."
        self.division_status.configure(text=division_text)
        for button in self.division_buttons.values():
            button.configure(state="normal" if can_choose else "disabled")

        levels = self.store.study_levels(self.character_id)
        for identifier, button in self.study_buttons.items():
            study = STUDIES[identifier]
            level = levels.get(identifier, 0)
            unlocked = has_rank(character.rank_id, study.rank)
            cost = UPGRADE_COSTS[level] if level < len(UPGRADE_COSTS) else None
            if not unlocked:
                detail = study.rank.title()
            elif cost is None:
                detail = f"Level {level} · Max"
            elif level == 0:
                detail = f"Unlock for {cost} gold"
            else:
                detail = f"Level {level} · Upgrade for {cost} gold"
            button.configure(
                text=f"{study.title} · {detail}",
                state="normal" if unlocked and cost is not None and gold >= cost else "disabled",
            )

    def perform(self, action, argument):
        try:
            action(self.profile_id, self.character_id, argument)
            self.refresh()
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
        else:
            self.status.configure(text="Progress saved.")

    def start_trial(self):
        encounter = self.trial
        if encounter is None:
            return
        try:
            battle = self.store.start_battle(self.profile_id, self.character_id, encounter)
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
            return

        def save_win():
            return self.store.claim_victory(self.profile_id, self.character_id, encounter)

        def refresh():
            self.grab_set()
            self.refresh()

        BattleWindow(self, battle, save_win, refresh)

    def close(self):
        self.destroy()
        self.on_close()
