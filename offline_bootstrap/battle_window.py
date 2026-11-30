"""Tk battle controls and result display."""

import sqlite3
import tkinter as tk
from tkinter import ttk

from .battle import Action, BattleError, Outcome
from .store import SaveError


class BattleWindow(tk.Toplevel):
    def __init__(self, parent, battle, save_win, on_close, *, victory_text=None):
        super().__init__(parent)
        self.battle = battle
        self.save_win = save_win
        self.on_close = on_close
        self.victory_text = victory_text
        self.log_offset = 0
        self.title(battle.encounter.title)
        self.transient(parent.winfo_toplevel())
        self.minsize(580, 425)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _event: self.close())

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(2, weight=1)
        self.player_label = ttk.Label(body, wraplength=530)
        self.player_label.grid(row=0, column=0, sticky="w")
        self.enemy_label = ttk.Label(body, wraplength=530)
        self.enemy_label.grid(row=1, column=0, sticky="w", pady=(4, 12))

        history = ttk.Frame(body)
        history.grid(row=2, column=0, sticky="nsew")
        history.rowconfigure(0, weight=1)
        history.columnconfigure(0, weight=1)
        self.log = tk.Text(history, height=10, width=58, wrap="word", state="disabled")
        self.log.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(history, orient="vertical", command=self.log.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log.configure(yscrollcommand=scrollbar.set)

        controls = ttk.Frame(body)
        controls.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.buttons = {}
        for index, action in enumerate(Action):
            button = ttk.Button(controls, text=action.value, command=lambda action=action: self.act(action))
            button.grid(row=index // 3, column=index % 3, sticky="ew", padx=(0, 4), pady=(0, 4))
            controls.columnconfigure(index % 3, weight=1)
            self.buttons[action] = button

        self.result = ttk.Label(body, text="Your turn.", wraplength=530)
        self.result.grid(row=4, column=0, sticky="w", pady=(8, 0))
        result_controls = ttk.Frame(body)
        result_controls.grid(row=5, column=0, sticky="w", pady=(4, 0))
        self.retry = ttk.Button(result_controls, text="Retry save", command=self.save_result)
        self.back = ttk.Button(result_controls, text="Close", command=self.close)
        self.back.pack(side="left")
        self.refresh()
        self.grab_set()
        self.buttons[Action.ATTACK].focus_set()

    @staticmethod
    def describe(actor):
        statuses = []
        if actor.guarding:
            statuses.append("ready to dodge")
        if actor.pulse_turns:
            statuses.append(f"lingering pulse ×{actor.pulse_turns}")
        line = f"{actor.name} · HP {actor.hp}/{actor.stats.hp} · CP {actor.cp}/{actor.stats.cp}"
        return f"{line} · {', '.join(statuses)}" if statuses else line

    def refresh(self):
        self.player_label.configure(text=self.describe(self.battle.player))
        self.enemy_label.configure(text=self.describe(self.battle.enemy))
        self.log.configure(state="normal")
        for line in self.battle.log[self.log_offset:]:
            self.log.insert(tk.END, line + "\n")
        self.log_offset = len(self.battle.log)
        self.log.configure(state="disabled")
        self.log.see(tk.END)
        for action, button in self.buttons.items():
            button.configure(state="normal" if self.battle.can_use(action) else "disabled")

    def act(self, action):
        try:
            self.battle.act(action)
        except BattleError as error:
            self.result.configure(text=str(error))
            return
        self.refresh()
        outcome = self.battle.outcome
        if outcome is Outcome.WON:
            self.save_result()
        elif outcome:
            self.result.configure(text=f"{outcome.value}.")
            self.back.focus_set()

    def save_result(self):
        try:
            first_clear = self.save_win()
        except (SaveError, sqlite3.Error) as error:
            self.result.configure(text=f"Victory. Could not save rewards: {error}")
            self.retry.pack(side="left", before=self.back, padx=(0, 4))
            self.retry.focus_set()
        else:
            encounter = self.battle.encounter
            if self.victory_text is not None:
                text = self.victory_text(first_clear)
            elif not first_clear:
                text = "Victory. First-clear rewards were already claimed."
            else:
                text = f"Victory. Saved {encounter.xp} XP and {encounter.gold} gold."
                if encounter.promoted_rank:
                    text += f" Promoted to {encounter.promoted_rank.title()}."
            self.result.configure(text=text)
            self.retry.pack_forget()
            self.back.focus_set()

    def close(self):
        self.destroy()
        self.on_close()
