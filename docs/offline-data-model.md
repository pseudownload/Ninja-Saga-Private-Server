# Offline data contract

This pass defines the inputs for a local bootstrap and save flow. It uses the unversioned game data read by the fork's `StorageLoader.assetPath()`, pinned at [commit `ecf9012d885d1c89fd5f42791eed4f37f90f2edd`](https://github.com/samiralhaydari/Ninja-Saga-Private-Server-Experiment/tree/ecf9012d885d1c89fd5f42791eed4f37f90f2edd). The catalogs represent the custom AIR build. Historical SNS rules and which private-server content to expose remain decisions for the gameplay phases.

## Static definitions and assets

[Version 1 of the manifest](../data/manifest.json) contains SHA-256 hashes for all 7,509 packaged client files, keyed by path relative to `asset_root`. Each of the 15 catalogs records its BIN source and hash, extracted JSON path and hash, ID field, row count, unique IDs and any duplicate counts. IDs are case-sensitive strings scoped to a catalog. The JSON files are generated separately from the tracked manifest and belong with the read-only game content at packaging time.

From the repository root, use Python 3.10 or later and a clean checkout with Git line-ending conversion disabled:

```bash
python3 -B tools/build_offline_data.py ../offline-data-review
cmp data/manifest.json ../offline-data-review/manifest.json
```

Choose a new destination. The tool checks the pinned bytes of the client package, all 15 BINs and their JSON siblings against the Phase 0 inventory. It verifies SWF signatures, extracts the BINs using zlib, validates catalog structure, and records unresolved references. It keeps all 11,140 records in source order. The unversioned `talents.json` differs from `talents.bin`. The BIN supplies the extracted data because it is the file the client loads.

The client indexes most catalogs by `id` and skill effects by `skill_id`. For a read compatible with the observed ActionScript maps, process rows in source order so the last occurrence takes precedence on duplicate keys. The manifest records five duplicate keys across NPCs, skill effects and weapon effects. Talent and Senjutsu levels use `skill_id:level` in the source. Asset lookup uses the base skill ID, and the save stores the base ID and level as separate fields.

## Reference checks

| Check | Result |
| --- | --- |
| Enemy, NPC, pet and ordinary skill IDs → SWFs | 18 missing paths across enemies, pets and skills |
| Item IDs → SWFs | 133 missing paths across equipment and materials |
| Mission backgrounds → SWFs | One missing path, `mission/mission_276.swf`, used by `msn_114` |
| Talent and Senjutsu base skills → SWFs | All resolve |
| Mission enemies and material rewards → definitions | All resolve |
| Academy, skill scrolls, shops, pet listings, encyclopedia pets and recruits → definitions | All resolve. Shop hair and clothing placeholders were expanded to both gender variants. Shop skill entries were checked against the skill catalog. |
| Skill, accessory, back-item and weapon effects → definitions | 37 exact ID gaps |

The manifest lists each missing SWF and each unresolved definition reference with its source. Resolve the relevant references before enabling dependent content. Preserve source IDs through any later corrections. These checks cover explicit mappings in the extractor. Event-specific payloads, embedded symbol and animation-frame dependencies, dynamic paths and secondary SWFs still require feature-level verification.

## Save database v1

[The SQLite schema](../data/save-v1.sql) defines a database for the next bootstrap phase. Keep one database for local profiles and their characters under `File.applicationStorageDirectory`. On a fresh file, execute statements individually through `flash.data.SQLConnection` inside a transaction started by the connection API. Insert the metadata row with schema version 1 and the installed catalog revision in that transaction. AIR documents transaction methods and omits SQL `PRAGMA` support. [ActionScript 3.0 Developer’s Guide](https://help.adobe.com/en_US/as3/dev/as3_devguide.pdf)

| State | Representation |
| --- | --- |
| Profiles and characters | Local IDs and names. Characters store level, XP, rank ID, appearance, tutorial step and free attribute points. Appearance is a JSON object validated at the application boundary. |
| Elements and attributes | Selected element IDs and allocated attribute points are independent. Eligibility and point budgets belong to the gameplay rules. |
| Wallet, inventory and equipment | Currency balances and item quantities are integer values. Equipment references an entry owned by the character. Core currency IDs are `gold`, `tp` and `ss`. Materials are inventory items and SP is a combat resource. |
| Skills | Ordinary skill ownership and slots 1–8 are represented explicitly. Specialization choices and ranked advanced techniques track talent, Senjutsu and division progress. |
| Pets | A character can own multiple pet instances. One active-pet row may reference a pet owned by that character. |
| Missions and local settings | Mission IDs, completion counts and optional UTC completion timestamps. Profile-specific setting values are encoded as JSON. |
| Save metadata | `save_metadata` stores one row with the schema version and the manifest's catalog revision. |

All persistent content IDs refer to the installed catalog or to a documented local rule set. Validate them on gameplay writes, including slot compatibility, branch or rank gates and valid appearance IDs. AIR parses foreign-key definitions without enforcing them, so the save adapter must check parent ownership and perform explicit dependent deletes. Use a single transaction for those checks and changes, including character creation with starter items and mission completion with rewards. The schema's foreign keys also support validation with desktop SQLite. [ActionScript 3.0 Developer’s Guide](https://help.adobe.com/en_US/as3/dev/as3_devguide.pdf)

## Versioning and migration

Use `save_metadata.schema_version` for the save schema and `manifest_version` for the manifest format. The saved `catalog_revision` identifies the exact baseline content independently of either format version.

Open an existing save by reading its metadata before running schema statements. Apply each migration once, in order and in a transaction. Update `schema_version` in the same transaction after the migration statements succeed. Before migrating an existing file, check for orphaned rows using the schema's declared relationships and back up the database with all connections closed. If schema metadata is missing, unreadable, or newer than the installed client, report the mismatch and preserve the file.

When changing the catalog revision, check saved IDs against the new catalogs and apply explicit ID migrations where available. Preserve unresolved saved records for recovery and report the affected features. Update `catalog_revision` only after validation and any ID migrations have succeeded. The current tree defines v1 initialization. Windows AIR execution and the local profile flow remain open.
