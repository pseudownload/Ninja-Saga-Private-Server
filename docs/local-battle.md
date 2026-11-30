# Training Ring

Finish orientation, select a character, and choose **Training Ring**. The battle window displays both combatants' current and maximum HP and CP, applied effects, and the action log. The ring is an original encounter with the Glass Sentinel. Every attempt starts with fresh combat resources.

| Action | Effect |
| --- | --- |
| Attack | Deal direct damage equal to power. |
| Dodge | Avoid the next direct hit before your next turn. |
| Charge | Restore up to 6 CP. |
| Pulse | Spend 7 CP to deal power plus 4 direct damage. A successful hit applies 3 damage at the start of each of the target's next two turns. Applying Pulse again refreshes its duration. |
| Mend | Spend 5 CP to restore up to 12 HP. |
| Run | End the attempt with a retreat. |

Turn intervals are `ceil(100 / agility)`. The lower scheduled time acts first, with the player acting first on a tie. A combatant's active Dodge expires at the start of its next turn. Lingering Pulse resolves before that turn's action. The Sentinel dodges every third turn, uses Pulse when it has enough CP, charges at 2 CP or lower, and attacks otherwise. The player starts at level 1 with 40 HP, 14 CP, 7 power, and 10 agility before attribute bonuses. The engine reads saved `vitality`, `focus`, `power`, and `agility` points and applies them locally. These are prototype balance rules.

Defeating the Sentinel grants **20 XP and 10 gold** on the first clear per character, unlocking level 2 for a new character. Mission completion and rewards commit in one SQLite transaction. A failed commit exposes **Retry save**. Replay victories preserve the first-clear award. Defeat, retreat and closing an in-progress battle leave the save as it was. XP thresholds and further encounters are listed in the [progression rules](local-progression.md).

A Linux GUI run with Internet sockets blocked verified retreat, victory, failed reward persistence and retry, then reopening the save and replaying the encounter. Engine checks covered turn order, Dodge, Pulse, Mend, CP limits and all terminal outcomes. Storage checks covered profile ownership, rollback, and simultaneous first-clear claims. Windows execution remains unverified.
