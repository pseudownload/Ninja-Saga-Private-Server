# Phase 0 client network map

Static observations from the pinned custom AIR `NinjaSage.swf`. Paths in this report are relative to JPEXS's `export/scripts/` folder. The offline disposition describes an implementation direction. This pass produced the map and left runtime validation open.

## Startup and sign-in

The symbol-class table binds root symbol `0` to `main`. `main.as` calls `AppManager.boot(this, stage)`. `Managers/AppManager.as` runs `InitTask → VersionCheckTask → StorageLoader → ColorCheckTask → ImageDownloadTask → StorageDeleteTask`, followed by `Managers.LoginManager` when the task sequence finishes.

| Decompiled location | Observed behavior | Offline disposition |
| --- | --- | --- |
| `id/ninjasage/tasks/core/VersionCheckTask.as` | First AMF request is `SystemLogin.checkVersion`. Success applies version-session fields, CDN, socket overrides and a storage cleanup value. | Replace with bundled build metadata. |
| `Managers/AmfManager.as` and `amf/amfConnect.as` | AMF wrapper uses `NetConnection` and `Responder` against the compiled `https://ninjasage.test/amf` gateway. | Remove the transport. Replace gameplay calls with local operations as mapped below. |
| `Storage/StorageLoader.as` | Requests 15 unversioned BINs at `https://ninjasage.test/game_data/`, zlib-decompresses them, parses JSON, and passes it to data constructors. On startup completion it makes an `Analytics.libraries` AMF call. | Load validated bundled data. Remove analytics. |
| `id/ninjasage/tasks/core/ImageDownloadTask.as` | Requests `EventsService.get` and loads images for returned event data. | Bundle selected event metadata and images with any local event content. |
| `id/ninjasage/tasks/core/StorageDeleteTask.as` | Resolves app-private storage and uses the startup response's cleanup value. | Remove server-directed cache cleanup. |
| `Managers/LoginManager.as` | `SystemLogin.loginUser` returns status, account ID, session and event metadata. `SystemLogin.registerUser` handles online registration. The manager writes username and password to a local `SharedObject`. | Replace with a local profile selector. Remove online registration and credential persistence. |
| `Panels/CharacterSelect.as` and `Panels/CharacterCreate.as` | `SystemLogin.getAllCharacters` supplies the character list and account metadata. `CharacterService.characterRegister` creates a character. `SystemLogin.getCharacterData` hydrates equipment sets, inventory, slots and character stats. Successful loading opens the Village and HUD. | Read and write local profile and character records. |

## Missions, combat and rewards

`id/ninjasage/features/MissionRoom.as` calls `CharacterService.getMissionRoomData` for mission availability and `BattleSystem.startMission` for mission entry. The start callback expects a ten-character response and stores it as the battle code. It instantiates `Combat.Battle`, passes the selected mission background to `Combat/BattleManager.as`, populates player and enemy teams and starts the battle. The local `Combat/` classes contain combatant models and battle logic, including agility, turn handling and status effects. This establishes client-side combat in the fork's build.

For ordinary mission completion, `Combat/Battle.as` calls `BattleSystem.finishMission`. Its success handler updates character XP and level and passes result data to `main.battleRewards()`. Replace mission availability, entry, completion and rewards with local functions and persistence. Detailed enemy and pet decision rules, exact formulas and historical SNS equivalence remain open.

## Asset resolution and online features

| Decompiled location | Observed behavior | Offline disposition |
| --- | --- | --- |
| `id/ninjasage/Util.as` and `id/ninjasage/StoreAsset.as` | `Util.url()` passes through HTTP URLs. For relative paths it checks the AIR application directory, then application storage. Missing files fall back to `Character.cdn` and `StoreAsset.download()`, which writes to storage with `FileStream`. | Resolve packaged assets explicitly and report missing files locally. Remove HTTP passthrough and CDN download. |
| `br/com/stimuli/loading/BulkLoader.as` | URL substitution can call `Util.url()`, which imports `flash.filesystem.File`. | Keep the AIR dependency for a stock baseline. Use the local resolver for offline asset lookup. |
| `main.as`, `Managers/OutfitManager.as` and `id/ninjasage/tasks/core/InitTask.as` | Load relative SWFs for missions, panels, enemies, NPCs, skills, pets and outfits, and relative MP3s for effects and music. Outfit paths can substitute character gender. | Bundle the verified files. See the [asset inventory](phase-0-inventory.md) for gaps. |
| `id/ninjasage/pvp/PvPSocket.as` | Socket.IO prefers `Character.pvp_socket` and has a compiled loopback fallback on port 3000 under `/pvp`. | Disable live PvP and its connection. |
| `Panels/WorldChat.as` and `id/ninjasage/features/RealtimeChat.as` | Chat uses `Character.chat_socket` or a compiled remote host, with global and clan namespaces. | Disable live chat and its connection. |
| `Managers/LoginManager.as` and `main.as` | Open browser destinations for online account help, links and updates. | Remove online navigation from the offline flow. |

The table covers traced startup and gameplay paths from the main SWF. Full call-site coverage still requires following dynamic AMF dispatch, inspecting externally loaded SWFs, and checking which feature paths execute at runtime.
