"""Mission Room and scene controls."""

import sqlite3
import tkinter as tk
from tkinter import ttk

from .battle_window import BattleWindow
from .missions import MISSIONS, SYMBOLS, MissionError
from .store import SaveError


class MissionRoom(tk.Toplevel):
    def __init__(self, parent, store, profile_id, character_id, on_close):
        super().__init__(parent)
        self.store = store
        self.profile_id = profile_id
        self.character_id = character_id
        self.on_close = on_close
        self.title("Mission Room")
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        self.catalog = tk.Listbox(body, height=len(MISSIONS), exportselection=False)
        self.catalog.pack(fill="x")
        for mission in MISSIONS:
            self.catalog.insert(tk.END, f"{mission.category} · {mission.title}")
        self.catalog.selection_set(0)
        self.catalog.bind("<<ListboxSelect>>", lambda _event: self.refresh())
        self.briefing = ttk.Label(body, wraplength=440, justify="left")
        self.briefing.pack(anchor="w", pady=(10, 0))
        self.status = ttk.Label(body, wraplength=440)
        self.status.pack(anchor="w", pady=(6, 12))
        controls = ttk.Frame(body)
        controls.pack(fill="x")
        self.start_button = ttk.Button(controls, text="Start mission", command=self.start)
        self.start_button.pack(side="left")
        ttk.Button(controls, text="Close", command=self.close).pack(side="right")
        self.minsize(480, 240)
        self.refresh()
        self.grab_set()

    @property
    def selected(self):
        indexes = self.catalog.curselection()
        return MISSIONS[indexes[0]] if indexes else None

    def refresh(self):
        try:
            character = self.store.character(self.profile_id, self.character_id)
            mission = self.selected
            reason = self.store.mission_lock_reason(character, mission) if mission else "Select a mission."
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
            self.start_button.configure(state="disabled")
            return
        self.briefing.configure(text=mission.briefing if mission else "")
        self.status.configure(text=reason or f"Reward · {mission.xp} XP and {mission.gold} gold.")
        self.start_button.configure(state="disabled" if reason else "normal")

    def start(self):
        mission = self.selected
        if mission is None:
            return
        try:
            run = self.store.start_mission(self.profile_id, self.character_id, mission)
        except (SaveError, sqlite3.Error) as error:
            self.refresh()
            self.status.configure(text=str(error))
        else:
            MissionScene(self, run)

    def close(self):
        self.destroy()
        self.on_close()


TILE_SIZE = 42
TILE_LOOK = {
    "#": ("#263343", ""),
    ".": ("#e8edf2", ""),
    "S": ("#cae6df", ""),
    "P": ("#f5d997", "Dial"),
    "G": ("#dcb6a8", "Gate"),
    "E": ("#c9daf1", "Fight"),
}
DIRECTIONS = {"Up": (0, -1), "Left": (-1, 0), "Down": (0, 1), "Right": (1, 0)}


class MissionScene(tk.Toplevel):
    def __init__(self, room, run):
        super().__init__(room)
        self.room = room
        self.store = room.store
        self.run = run
        self.title(run.mission.title)
        self.transient(room)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=run.mission.briefing, wraplength=420, justify="left").pack(anchor="w")
        rows = run.mission.scene
        self.map = tk.Canvas(
            body, width=len(rows[0]) * TILE_SIZE, height=len(rows) * TILE_SIZE,
            highlightthickness=0, takefocus=True,
        )
        self.map.pack(pady=10)
        movement = ttk.Frame(body)
        movement.pack()
        for direction, (dx, dy) in DIRECTIONS.items():
            ttk.Button(movement, text=direction, width=7, command=lambda x=dx, y=dy: self.move(x, y)).pack(
                side="left", padx=2
            )
            self.bind(f"<{direction}>", lambda _event, x=dx, y=dy: self.move(x, y))

        self.puzzle = ttk.Frame(body)
        self.dial_buttons = []
        for index in range(len(run.dials)):
            button = ttk.Button(self.puzzle, command=lambda i=index: self.turn_dial(i))
            button.pack(side="left", padx=(0, 4))
            self.dial_buttons.append(button)
        self.align_button = ttk.Button(self.puzzle, text="Align", command=self.align)
        self.align_button.pack(side="left")

        self.status = ttk.Label(body, wraplength=420)
        self.status.pack(anchor="w", pady=(8, 0))
        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(8, 0))
        self.fight_button = ttk.Button(controls, text="Fight", command=self.fight)
        self.fight_button.pack(side="left")
        ttk.Button(controls, text="Return to Mission Room", command=self.close).pack(side="right")

        self.minsize(450, 460)
        self.refresh()
        self.grab_set()
        self.map.focus_set()

    def refresh(self):
        run = self.run
        self.map.delete("all")
        for y, row in enumerate(run.mission.scene):
            for x, tile in enumerate(row):
                color, name = TILE_LOOK[tile]
                left, top = x * TILE_SIZE, y * TILE_SIZE
                self.map.create_rectangle(
                    left, top, left + TILE_SIZE, top + TILE_SIZE, fill=color, outline="#ffffff"
                )
                if (x, y) == (run.x, run.y):
                    name = "You"
                elif tile == "G" and run.puzzle_solved:
                    name = "Open"
                elif tile == "E" and run.finished:
                    name = "Clear"
                if name:
                    self.map.create_text(left + TILE_SIZE // 2, top + TILE_SIZE // 2, text=name)
        if run.tile == "P" and not run.puzzle_solved:
            self.puzzle.pack(before=self.status, pady=(8, 0))
            for button, value in zip(self.dial_buttons, run.dials):
                button.configure(text=SYMBOLS[value])
        else:
            self.puzzle.pack_forget()
        wave = run.next_wave
        self.fight_button.configure(state="normal" if wave else "disabled")
        if run.finished:
            message = "Mission complete. Return to the Mission Room."
        elif wave:
            message = f"Wave {run.wave_index + 1} of {len(run.mission.waves)} · {wave.enemy}"
        elif run.mission.puzzle_flag and not run.puzzle_solved:
            message = "Reach the dials to open the gate."
        else:
            message = "Reach the encounter tile."
        self.status.configure(text=message)

    def move(self, dx, dy):
        self.run.move(dx, dy)
        self.refresh()

    def turn_dial(self, index):
        self.run.turn_dial(index)
        self.refresh()

    def align(self):
        try:
            self.store.align_beacon(self.room.profile_id, self.room.character_id, self.run)
        except (MissionError, SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
        else:
            self.refresh()
            self.status.configure(text="Beacon aligned. The gate is open.")

    def fight(self):
        run, room = self.run, self.room
        wave = run.next_wave
        if wave is None:
            return
        try:
            run.battle = self.store.start_battle(room.profile_id, room.character_id, wave, run.carry)
        except (SaveError, sqlite3.Error) as error:
            self.status.configure(text=str(error))
            return

        def resolve():
            awarded = self.store.claim_mission(room.profile_id, room.character_id, run) if (
                run.final_victory
            ) else False
            run.resolve_wave()
            return awarded

        def victory_text(awarded):
            if not run.finished:
                return "Wave cleared. Continue from the encounter tile."
            if not awarded:
                return "Mission complete. This clear was already recorded."
            return f"Mission complete. Saved {run.mission.xp} XP and {run.mission.gold} gold."

        def return_to_scene():
            if run.battle is not None:
                self.close()
                room.status.configure(text="Attempt ended. Start the mission again to retry.")
            else:
                self.grab_set()
                self.refresh()

        BattleWindow(self, run.battle, resolve, return_to_scene, victory_text=victory_text)

    def close(self):
        self.destroy()
        self.room.grab_set()
        self.room.refresh()
