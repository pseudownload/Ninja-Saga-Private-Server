# Local character progression

The standalone prototype uses an original five-level progression curve, four rank trials and two advanced studies. Open **Progression** after orientation to see your current rank, XP, unspent points, and available upgrades.

| Level | Cumulative XP | Trial unlocked | Rank earned on victory |
| ---: | ---: | --- | --- |
| 1 | 0 | Training Ring | Trainee is the starting rank |
| 2 | 20 | Lantern Trial | Wayfarer |
| 3 | 50 | Cinder Trial | Vanguard |
| 4 | 95 | Echo Trial | Warden |
| 5 | 155 | Dawn Trial | Luminary |

Every level gained awards two attribute points. Spend each point on Power, Vitality, Focus, or Agility. Each allocation changes the corresponding stat in the next battle. An earlier v1 save with a recorded Training Ring win, Trainee rank, level 1 and at least 20 XP receives level 2 and its two points on opening. Existing XP and gold are preserved.

Each rank trial requires the previous rank and the level shown above. Its first victory saves promotion, completion and rewards in a single transaction. The Lantern, Cinder, Echo and Dawn trials respectively grant 30, 45, 60 and 70 XP, plus 15, 20, 25 and 30 gold. Failed attempts can be retried.

At Wayfarer, make one permanent division selection. **Bulwark** adds two effective Vitality points, and **Swiftstep** adds two effective Agility points. **Forcework** unlocks at Vanguard and adds one effective Power point per study level. **Clarity** unlocks at Warden and adds one effective Focus point per study level. Each study costs 6 gold to unlock, then 10 and 14 gold for its two upgrades. These bonuses apply when you enter combat and do not consume attribute points.

On Linux, two GUI launches with Internet sockets blocked verified a fresh character's path through all four trials, attribute spending, division selection, study upgrades, and persistence across relaunch. Separate SQLite checks covered the prior v1 save, repeated reward claims, trial requirements, and simultaneous spending of the same point. Windows and stock AIR execution remain unverified.
