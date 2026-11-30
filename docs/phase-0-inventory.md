# Phase 0 — Asset inventory and client decompilation

The baseline is the [fork at commit `ecf9012d885d1c89fd5f42791eed4f37f90f2edd`](https://github.com/samiralhaydari/Ninja-Saga-Private-Server-Experiment/tree/ecf9012d885d1c89fd5f42791eed4f37f90f2edd), Git tree `0dba23caa1af25e6efc4dc5769dfae9cc98f5293`. The user requested inventory and decompilation together. Section 14 of the supplied specification lists them as two phases, while section 17 combines them in its implementation order. This pass covers both as static analysis of the fork's custom AIR build. The original browser client remains a separate historical evidence question.

## Frozen baseline

| Scope | Files | Contents |
| --- | ---: | --- |
| Custom AIR package | 7,509 | 7,464 SWFs, four MP3s, 25 PNGs, metadata and captive Windows runtime |
| `public/game_data/` | 180 | 90 JSON and 90 BIN files across the root, version 56 and backups |
| `bindata/` | 2 | Skill and skill-effect BINs |
| `public/static/lib/` | 2 | Library and game-data BINs |
| **Total inventoried** | **7,693** | **505,253,233 bytes** |

[Asset manifest](phase-0-asset-manifest.tsv) records each tracked path, size, SHA-256 and Git blob ID from the committed bytes. All 7,693 entries were independently verified against the local snapshot at `work/ninja-saga-pristine-ecf9012.tar.gz`. Git export attributes omit six vendored PvP dependency changelogs from the archive. The pinned commit retains all tracked files.

The configured private game-data directory contributed zero tracked files. The Git tree has no standalone `.as`, `.fla`, `.mxml`, `.abc`, `.swc` or `.air` files.

| File | SHA-256 |
| --- | --- |
| `NinjaSage.swf` | `cff6e62d30a96bc4c122c72aace70cf4cbbaddb91a4d430ac41d0335a660e0cc` |
| Pristine Git archive | `fc072479c5c426fc3d3ce71df46496bc748f7db819d577459a90d1f90a6f3956` |
| Asset manifest | `4eff5d515558e0ae4f0b78d1d73f73f7a9ab10cd092a722860b92c2fd13fccf4` |

## Data and asset gaps

The decompiled `StorageLoader.assetPath()` selects the **unversioned** `public/game_data/` BIN set on the paired server. All 15 unversioned and all 15 version-56 BINs inflate as zlib and parse as JSON. Fourteen unversioned BIN payloads match their parsed JSON siblings. `talents.bin` and `talents.json` differ despite both containing 870 records. All 15 version-56 pairs match. The unversioned `library.json` is populated and agrees with its sibling BIN at 5,564 entries, correcting the earlier empty-file observation in the specification. The separate library under `public/static/lib/` decodes to 5,376 entries.

These results compare IDs and exact-case paths from the unversioned BIN payloads against the packaged files, using the path patterns in the decompiled client. A package gap is a candidate for the stock client's storage/CDN fallback. Whether it affects reachable play depends on the selected content and any available cache.

| Reference | Result |
| --- | --- |
| `pets/{id}.swf` | 141 of 145 IDs resolve. Missing `pet_griffin`, `pet_liondance`, `pet_littlejyubi`, `pet_redhare`. Griffin has `na: true` and zero attacks. The other three have attack definitions. |
| `enemy/{id}.swf` | 364 of 371 resolve. Missing `ene_318`, `ene_520`, `ene_521`, `ene_522`, `ene_523`, `ene_524`, `ene_525`. |
| `npcs/{id}.swf` | All 17 unique IDs resolve. `npc_101` occurs twice in the 18 data rows. |
| `skills/{id}.swf` | 1,155 of 1,162 resolve. Missing `skill_2137`, `skill_626`, `skill_628`, `skill_634`, `skill_636`, `skill_640`, `skill_9008`. The version-56 BIN has six gaps and omits `skill_9008`. |
| `mission/{bg}.swf` | 31 of 32 distinct nonempty backgrounds resolve across 89 mission rows. `msn_114` references missing `mission_276.swf`. |
| Literal SWF and MP3 paths | Of 13 direct literals under `swfpanels/`, `sounds/`, `mission/`, `pets/`, `enemy/`, `npcs/`, `skills/` and `essentials/`, three are absent. They are `swfpanels/ChristmasDialogue.swf`, `swfpanels/ValentineKekkaiGame.swf` and `swfpanels/pvp_panel.swf`. |
| Audio files | `sounds/battle.mp3`, `sounds/bgm.mp3`, `sounds/click.mp3` and `sounds/xmas.mp3` are present. |

Dynamic references assembled in ActionScript, variant identifiers such as gender-substituted outfits, and dependencies inside secondary SWFs require additional cross-checks.

## AIR launch baseline

The package descriptor declares AIR 51.1, application ID `id.ninjasage`, app version `0.55` with label `0.55.1`, and fullscreen 1280×720 landscape startup content `NinjaSage.swf`. The bundled 32-bit Windows `Adobe AIR.dll` reports file version `51.1.3.10`. The 32-bit Windows GUI launcher is `NSCUSTOM.exe`. The optional builder's expected source filename is `Ninja Sage.exe`, so use the committed launcher for the baseline.

Windows launch remains unverified. This run had a Linux host and no Windows/AIR execution target. An isolated Windows test should extract the pristine archive, launch `NSCUSTOM.exe` beside its captive runtime and descriptor with the network disconnected, and record the first visible screen and any startup error. The decompiled startup path predicts a version-check connection attempt before login. See the [client network map](client-network-map.md) for that path.

## Reproduce the static analysis

From the repository root in a Bash shell with Python 3, Git, Java and [JPEXS FFDec 26.6.0](https://github.com/jindrapetrik/jpexs-decompiler/releases/tag/version26.6.0), set `FFDEC_JAR` to the absolute path of `ffdec.jar` in the extracted official release. The release ZIP verified against SHA-256 `91ca988d223ba111e0c73b70b2c4929e1d042083cae9c5be13bf605c5f5c2615`.

```bash
set -e
revision=ecf9012d885d1c89fd5f42791eed4f37f90f2edd
mkdir -p ../phase-0-repro
python3 tools/phase0_inventory.py "$revision" > ../phase-0-repro/asset-manifest.tsv
cmp docs/phase-0-asset-manifest.tsv ../phase-0-repro/asset-manifest.tsv
git archive --format=tar.gz --output=../phase-0-repro/ninja-saga-pristine.tar.gz "$revision"
git show "$revision:Custom Client/NS Custom Client V1/NinjaSage.swf" > ../phase-0-repro/NinjaSage.swf
(
  cd ../phase-0-repro
  java -Djava.awt.headless=true -Xmx2g -jar "$FFDEC_JAR" -config parallelSpeedUp=0 \
    -export script,symbolClass export NinjaSage.swf > ffdec.log 2>&1
)
```

FFDec returned success and exported 796 ActionScript files and one symbol-class CSV from the main SWF. A second run produced an identical manifest and export. The export and tool log are local analysis files under `work/decompile/`. Buildability, secondary SWFs and the Windows launch remain unverified.
