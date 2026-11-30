"""Run the standalone desktop profile selector."""

import argparse
from contextlib import closing, suppress
import os
from pathlib import Path
import sqlite3
import sys
import tkinter as tk
from tkinter import ttk

from .battle import TRAINING
from .battle_window import BattleWindow
from .mission_window import MissionRoom
from .progression_window import ProgressionWindow
from .store import ORIENTATION, READY, SaveError, SaveStore


def default_save_path():
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "Offline Character Workspace" / "save.sqlite3"


class BootstrapWindow(ttk.Frame):
    def __init__(self, root, store):
        super().__init__(root, padding=20)
        self.store = store
        self.pack(fill="both", expand=True)
        self.rowconfigure(0, weight=1)
        self.columnconfigure((0, 1), weight=1, uniform="lists")

        self.profile_list, self.profile_entry, self.profile_button = self.make_list(
            "Profiles", 0, "New profile", self.add_profile
        )
        self.character_list, self.character_entry, self.character_button = self.make_list(
            "Characters", 1, "New character", self.add_character
        )
        self.profile_list.bind("<<ListboxSelect>>", self.on_profile_selected)
        self.character_list.bind("<<ListboxSelect>>", self.on_character_selected)

        details = ttk.LabelFrame(self, text="Selected character", padding=12)
        details.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        details.columnconfigure(0, weight=1)
        self.summary = ttk.Label(details, text="Select a character to open its save.", wraplength=510)
        self.summary.grid(row=0, column=0, sticky="w")
        actions = ttk.Frame(details)
        actions.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.orientation_button = ttk.Button(
            actions, text="Finish orientation", command=self.finish_orientation
        )
        self.orientation_button.pack(side="left", padx=(0, 6))
        self.training_button = ttk.Button(actions, text="Training Ring", command=self.open_training)
        self.training_button.pack(side="left", padx=(0, 6))
        self.progression_button = ttk.Button(actions, text="Progression", command=self.open_progression)
        self.progression_button.pack(side="left", padx=(0, 6))
        self.mission_button = ttk.Button(actions, text="Mission Room", command=self.open_missions)
        self.mission_button.pack(side="left")

        self.status = ttk.Label(self, wraplength=510)
        self.status.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.refresh_profiles()
        if not self.profile_rows:
            self.profile_entry.focus_set()

    def make_list(self, title, column, action, callback):
        panel = ttk.LabelFrame(self, text=title, padding=12)
        panel.grid(row=0, column=column, sticky="nsew", padx=(0, 6) if column == 0 else (6, 0))
        panel.rowconfigure(0, weight=1)
        panel.columnconfigure(0, weight=1)
        listing = tk.Listbox(panel, exportselection=False, height=8, activestyle="none")
        listing.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(panel, orient="vertical", command=listing.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        listing.configure(yscrollcommand=scrollbar.set)
        ttk.Label(panel, text="Name").grid(row=1, column=0, sticky="w", pady=(10, 2))
        entry = ttk.Entry(panel)
        entry.grid(row=2, column=0, columnspan=2, sticky="ew")
        entry.bind("<Return>", lambda _event: callback())
        button = ttk.Button(panel, text=action, command=callback)
        button.grid(row=3, column=0, sticky="w", pady=(8, 0))
        return listing, entry, button

    @staticmethod
    def selected(listing, rows):
        selection = listing.curselection()
        return rows[selection[0]] if selection else None

    @staticmethod
    def fill_list(listing, labels, selected):
        listing.delete(0, tk.END)
        for label in labels:
            listing.insert(tk.END, label)
        if selected is not None:
            listing.selection_set(selected)
            listing.see(selected)

    def refresh_profiles(self, selected_id=None):
        self.profile_rows = self.store.profiles()
        index = next(
            (i for i, row in enumerate(self.profile_rows) if row.profile_id == selected_id),
            0 if self.profile_rows else None,
        )
        self.fill_list(self.profile_list, (row.display_name for row in self.profile_rows), index)
        self.refresh_characters()

    def refresh_characters(self, selected_id=None):
        profile = self.selected(self.profile_list, self.profile_rows)
        self.character_rows = self.store.characters(profile.profile_id) if profile else []
        index = next(
            (i for i, row in enumerate(self.character_rows) if row.character_id == selected_id),
            0 if self.character_rows else None,
        )
        self.fill_list(self.character_list, (row.name for row in self.character_rows), index)
        for control in (self.character_entry, self.character_button):
            control.configure(state="normal" if profile else "disabled")
        self.on_character_selected()

    def on_profile_selected(self, _event=None):
        self.run_action(self.refresh_characters)

    def on_character_selected(self, _event=None):
        character = self.selected(self.character_list, self.character_rows)
        text = "Select a character to open its save."
        pending = character is not None and character.tutorial_step == ORIENTATION
        if character:
            rank = character.rank_id.replace("_", " ").capitalize()
            text = f"{character.name} · {rank} · Level {character.level} · {character.xp} XP"
            if pending:
                text += "\nOrientation · Your character is saved on this device."
            elif character.tutorial_step == READY:
                text += "\nOrientation complete."
        self.summary.configure(text=text)
        self.orientation_button.configure(state="normal" if pending else "disabled")
        self.training_button.configure(state="normal" if character and not pending else "disabled")
        self.progression_button.configure(state="normal" if character and not pending else "disabled")
        self.mission_button.configure(state="normal" if character and not pending else "disabled")

    def run_action(self, action, success=""):
        try:
            action()
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
        else:
            self.status.configure(text=success)

    def add_profile(self):
        def create():
            profile_id = self.store.create_profile(self.profile_entry.get())
            self.profile_entry.delete(0, tk.END)
            self.refresh_profiles(profile_id)
            self.character_entry.focus_set()

        self.run_action(create, "Profile saved.")

    def add_character(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        if profile is None:
            return

        def create():
            character_id = self.store.create_character(profile.profile_id, self.character_entry.get())
            self.character_entry.delete(0, tk.END)
            self.refresh_characters(character_id)

        self.run_action(create, "Character saved.")

    def finish_orientation(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None:
            return

        def finish():
            self.store.finish_orientation(profile.profile_id, character.character_id)
            self.refresh_characters(character.character_id)

        self.run_action(finish, "Orientation progress saved.")

    def open_training(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def launch():
            battle = self.store.start_battle(profile.profile_id, character.character_id, TRAINING)

            def save_win():
                return self.store.claim_training_victory(profile.profile_id, character.character_id)

            def refresh():
                self.run_action(lambda: self.refresh_characters(character.character_id))

            BattleWindow(self, battle, save_win, refresh)

        self.run_action(launch)

    def open_progression(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def refresh():
            self.run_action(lambda: self.refresh_characters(character.character_id))

        self.run_action(lambda: ProgressionWindow(
            self, self.store, profile.profile_id, character.character_id, refresh
        ))

    def open_missions(self):
        profile = self.selected(self.profile_list, self.profile_rows)
        character = self.selected(self.character_list, self.character_rows)
        if profile is None or character is None or character.tutorial_step == ORIENTATION:
            return

        def refresh():
            self.run_action(lambda: self.refresh_characters(character.character_id))

        self.run_action(lambda: MissionRoom(
            self, self.store, profile.profile_id, character.character_id, refresh
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, default=default_save_path(), help="Local SQLite save path")
    arguments = parser.parse_args()
    try:
        root = tk.Tk()
        root.withdraw()
        root.title("Offline Character Workspace")
        root.minsize(620, 450)
        try:
            with closing(SaveStore(arguments.save)) as store:
                BootstrapWindow(root, store)
                root.deiconify()
                root.mainloop()
        finally:
            with suppress(tk.TclError):
                root.destroy()
    except (OSError, ValueError, sqlite3.Error, tk.TclError) as error:
        print(f"Offline bootstrap: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
