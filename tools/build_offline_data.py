#!/usr/bin/env python3
"""Extract the pinned game catalogs and generate their offline asset manifest."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import tempfile
import zlib

from phase0_inventory import CLIENT, SERVER

ROOT = Path(__file__).resolve().parent.parent
REVISION = "ecf9012d885d1c89fd5f42791eed4f37f90f2edd"
SOURCE = SERVER + "public/game_data/"
CATALOGS = (
    "accessory-effect", "animation", "arena-effect", "back_item-effect", "enemy",
    "gamedata", "library", "mission", "npc", "pet", "senjutsu", "skill-effect",
    "skills", "talents", "weapon-effect",
)
ASSET_FOLDERS = {"enemy": "enemy", "npc": "npcs", "pet": "pets", "skills": "skills"}
ITEM_FOLDERS = {
    "item": "consumables", "material": "materials", "essential": "essentials", "skill": "skills",
}
EFFECT_TARGETS = {
    "skill-effect": "skills",
    "accessory-effect": "library",
    "back_item-effect": "library",
    "weapon-effect": "library",
}


def digest(contents):
    return hashlib.sha256(contents).hexdigest()


def encode_json(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n").encode()


def read_inventory():
    with (ROOT / "docs/phase-0-asset-manifest.tsv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file, delimiter="\t"))
    if {row["commit"] for row in rows} != {REVISION}:
        raise ValueError("Asset inventory has an unexpected source revision")
    return {row["path"]: row for row in rows}


def verify_file(path, entry):
    contents = (ROOT / path).read_bytes()
    if len(contents) != int(entry["bytes"]) or digest(contents) != entry["sha256"]:
        raise ValueError(f"File differs from the pinned inventory: {path}")
    return contents


def read_catalog(name, inventory):
    source_path = SOURCE + name + ".bin"
    compressed = verify_file(source_path, inventory[source_path])
    inflater = zlib.decompressobj()
    decoded = inflater.decompress(compressed)
    if not inflater.eof or inflater.unused_data:
        raise ValueError(f"Invalid or trailing compressed data in {source_path}")
    rows = json.loads(decoded)
    if not isinstance(rows, list):
        raise ValueError(f"Expected a list in {source_path}")
    id_field = "skill_id" if name == "skill-effect" else "id"
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get(id_field), str) or not row[id_field]:
            raise ValueError(f"Expected a nonempty {id_field} in {source_path} row {index}")
    return rows, id_field, source_path


def asset_path(folder, identifier):
    if not identifier or any(character in identifier for character in ("/", "\\", ":")):
        raise ValueError(f"Invalid SWF identifier: {identifier!r}")
    return f"{folder}/{identifier}.swf"


def check_references(tables, index, assets):
    missing_assets = set()
    missing_ids = set()

    def check_asset(catalog, identifier, path):
        if path not in assets:
            missing_assets.add((catalog, identifier, path))

    def check_id(source, target, identifier):
        if not isinstance(identifier, str) or not identifier:
            raise ValueError(f"{source} contains an invalid reference to {target}: {identifier!r}")
        if identifier not in index[target]:
            missing_ids.add((source, target, identifier))

    for catalog, folder in ASSET_FOLDERS.items():
        for identifier in index[catalog]:
            check_asset(catalog, identifier, asset_path(folder, identifier))

    for identifier in index["library"]:
        prefix = identifier.partition("_")[0]
        check_asset("library", identifier, asset_path(ITEM_FOLDERS.get(prefix, "items"), identifier))

    for catalog in ("senjutsu", "talents"):
        for identifier in index[catalog]:
            skill, separator, level = identifier.partition(":")
            if not separator or not level.isascii() or not level.isdecimal() or int(level) < 1:
                raise ValueError(f"Invalid {catalog} level key: {identifier!r}")
            check_asset(catalog, skill, asset_path("skills", skill))

    for row in tables["mission"]:
        source = "mission/" + row["id"]
        if not isinstance(row["enemies"], list) or not isinstance(row["rewards"], dict):
            raise ValueError(f"Invalid mission record: {source}")
        if row["bg"] != "":
            check_asset("mission", row["id"], asset_path("mission", row["bg"]))
        for enemy in row["enemies"]:
            check_id(source + "/enemies", "enemy", enemy)
        for material in row["rewards"].get("materials", []):
            check_id(source + "/rewards/materials", "library", material)

    for source, target in EFFECT_TARGETS.items():
        for identifier in index[source]:
            check_id(source, target, identifier)

    game_data = {row["id"]: row["data"] for row in tables["gamedata"]}
    for section in ("academy", "sow"):
        for group, identifiers in game_data[section].items():
            for identifier in identifiers:
                check_id(f"gamedata/{section}/{group}", "skills", identifier)
    for group, categories in game_data["shop"].items():
        for category, identifiers in categories.items():
            source = f"gamedata/shop/{group}/{category}"
            target = "skills" if category == "skills" else "library"
            for identifier in identifiers:
                if category in ("hairs", "sets") and "%s" in identifier:
                    for gender in ("0", "1"):
                        check_id(source, target, identifier.replace("%s", gender, 1))
                else:
                    check_id(source, target, identifier)
    for section in ("pet_shop", "tailed_beast"):
        for entry in game_data[section]["pets"]:
            check_id(f"gamedata/{section}/pets", "pet", entry["id"])
    for identifier in game_data["encyclopedia"]["pets"]:
        check_id("gamedata/encyclopedia/pets", "pet", identifier)
    for group in game_data["recruit"]["npcs"]:
        for entry in group["detail"]:
            check_id("gamedata/recruit/npcs", "npc", entry["id"])

    return {
        "missing_assets": [
            {"catalog": catalog, "id": identifier, "path": path}
            for catalog, identifier, path in sorted(missing_assets)
        ],
        "missing_ids": [
            {"source": source, "target": target, "id": identifier}
            for source, target, identifier in sorted(missing_ids)
        ],
    }


def build(destination):
    inventory = read_inventory()
    assets = {}
    for path, entry in inventory.items():
        if entry["scope"] != "client":
            continue
        contents = verify_file(path, entry)
        if entry["extension"] == ".swf" and contents[:3] not in (b"FWS", b"CWS", b"ZWS"):
            raise ValueError(f"Invalid SWF signature: {path}")
        assets[path.removeprefix(CLIENT)] = entry["sha256"]
    if not assets:
        raise ValueError("The pinned inventory contains no client assets")

    tables = {}
    index = {}
    catalogs = {}
    definitions = destination / "definitions"
    definitions.mkdir()
    for name in CATALOGS:
        rows, id_field, source_path = read_catalog(name, inventory)
        tables[name] = rows
        identifiers = Counter(row[id_field] for row in rows)
        index[name] = identifiers
        filename = f"{name}.json"
        contents = encode_json(rows)
        (definitions / filename).write_bytes(contents)
        sibling = source_path.removesuffix(".bin") + ".json"
        sibling_rows = json.loads(verify_file(sibling, inventory[sibling]))
        catalogs[name] = {
            "source": source_path,
            "source_sha256": inventory[source_path]["sha256"],
            "source_json_matches": rows == sibling_rows,
            "definition": f"definitions/{filename}",
            "sha256": digest(contents),
            "id_field": id_field,
            "rows": len(rows),
            "ids": sorted(identifiers),
            "duplicate_ids": {key: count for key, count in identifiers.items() if count > 1},
        }

    findings = check_references(tables, index, assets)
    manifest = {
        "manifest_version": 1,
        "source_revision": REVISION,
        "asset_root": CLIENT.rstrip("/"),
        "assets": assets,
        "catalogs": catalogs,
        "findings": findings,
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Extracted {len(catalogs)} catalogs and verified {len(assets)} client files")
    for key, values in findings.items():
        print(f"{key}: {len(values)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the manifest and definitions")
    args = parser.parse_args()
    output = args.output.absolute()
    if output.exists() or output.is_symlink():
        parser.error("Output directory already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "data"
        staging.mkdir()
        build(staging)
        staging.rename(output)


if __name__ == "__main__":
    main()
