CREATE TABLE save_metadata (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    schema_version INTEGER NOT NULL
        CHECK (typeof(schema_version) = 'integer' AND schema_version >= 1),
    catalog_revision TEXT NOT NULL CHECK (length(catalog_revision) > 0)
);

CREATE TABLE profiles (
    profile_id INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0)
);

CREATE TABLE characters (
    character_id INTEGER PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES profiles(profile_id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    level INTEGER NOT NULL DEFAULT 1 CHECK (typeof(level) = 'integer' AND level >= 1),
    xp INTEGER NOT NULL DEFAULT 0 CHECK (typeof(xp) = 'integer' AND xp >= 0),
    rank_id TEXT NOT NULL CHECK (length(rank_id) > 0),
    appearance_json TEXT NOT NULL DEFAULT '{}',
    tutorial_step TEXT,
    free_attribute_points INTEGER NOT NULL DEFAULT 0
        CHECK (typeof(free_attribute_points) = 'integer' AND free_attribute_points >= 0)
);

CREATE INDEX characters_by_profile ON characters(profile_id);

CREATE TABLE character_elements (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    element_id TEXT NOT NULL CHECK (length(element_id) > 0),
    PRIMARY KEY (character_id, element_id)
);

CREATE TABLE character_attributes (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    attribute_id TEXT NOT NULL CHECK (length(attribute_id) > 0),
    points INTEGER NOT NULL CHECK (typeof(points) = 'integer' AND points >= 0),
    PRIMARY KEY (character_id, attribute_id)
);

CREATE TABLE character_currencies (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    currency_id TEXT NOT NULL CHECK (length(currency_id) > 0),
    amount INTEGER NOT NULL CHECK (typeof(amount) = 'integer' AND amount >= 0),
    PRIMARY KEY (character_id, currency_id)
);

CREATE TABLE character_items (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    item_id TEXT NOT NULL CHECK (length(item_id) > 0),
    quantity INTEGER NOT NULL CHECK (typeof(quantity) = 'integer' AND quantity > 0),
    PRIMARY KEY (character_id, item_id)
);

CREATE TABLE character_equipment (
    character_id INTEGER NOT NULL,
    slot_id TEXT NOT NULL CHECK (length(slot_id) > 0),
    item_id TEXT NOT NULL,
    PRIMARY KEY (character_id, slot_id),
    FOREIGN KEY (character_id, item_id) REFERENCES character_items(character_id, item_id)
        ON DELETE CASCADE
);

CREATE TABLE character_skills (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    skill_id TEXT NOT NULL CHECK (length(skill_id) > 0),
    PRIMARY KEY (character_id, skill_id)
);

CREATE TABLE character_skill_slots (
    character_id INTEGER NOT NULL,
    slot INTEGER NOT NULL CHECK (typeof(slot) = 'integer' AND slot BETWEEN 1 AND 8),
    skill_id TEXT NOT NULL,
    PRIMARY KEY (character_id, slot),
    UNIQUE (character_id, skill_id),
    FOREIGN KEY (character_id, skill_id) REFERENCES character_skills(character_id, skill_id)
        ON DELETE CASCADE
);

CREATE TABLE character_specializations (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    branch TEXT NOT NULL CHECK (branch IN ('extreme_talent', 'secret_talent', 'senjutsu', 'division')),
    selection_id TEXT NOT NULL CHECK (length(selection_id) > 0),
    PRIMARY KEY (character_id, branch, selection_id)
);

CREATE TABLE character_advanced_skills (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    branch TEXT NOT NULL CHECK (branch IN ('talent', 'senjutsu', 'division')),
    skill_id TEXT NOT NULL CHECK (length(skill_id) > 0),
    skill_level INTEGER NOT NULL CHECK (typeof(skill_level) = 'integer' AND skill_level >= 1),
    PRIMARY KEY (character_id, branch, skill_id)
);

CREATE TABLE character_pets (
    pet_instance_id INTEGER PRIMARY KEY,
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    pet_id TEXT NOT NULL CHECK (length(pet_id) > 0),
    nickname TEXT,
    level INTEGER NOT NULL DEFAULT 1 CHECK (typeof(level) = 'integer' AND level >= 1),
    xp INTEGER NOT NULL DEFAULT 0 CHECK (typeof(xp) = 'integer' AND xp >= 0),
    UNIQUE (character_id, pet_instance_id)
);

CREATE TABLE character_active_pets (
    character_id INTEGER PRIMARY KEY,
    pet_instance_id INTEGER NOT NULL,
    FOREIGN KEY (character_id, pet_instance_id)
        REFERENCES character_pets(character_id, pet_instance_id) ON DELETE CASCADE
);

CREATE TABLE mission_progress (
    character_id INTEGER NOT NULL REFERENCES characters(character_id) ON DELETE CASCADE,
    mission_id TEXT NOT NULL CHECK (length(mission_id) > 0),
    completion_count INTEGER NOT NULL DEFAULT 0
        CHECK (typeof(completion_count) = 'integer' AND completion_count >= 0),
    last_completed_utc TEXT,
    PRIMARY KEY (character_id, mission_id)
);

CREATE TABLE profile_settings (
    profile_id INTEGER NOT NULL REFERENCES profiles(profile_id) ON DELETE CASCADE,
    key TEXT NOT NULL CHECK (length(key) > 0),
    value_json TEXT NOT NULL,
    PRIMARY KEY (profile_id, key)
);
