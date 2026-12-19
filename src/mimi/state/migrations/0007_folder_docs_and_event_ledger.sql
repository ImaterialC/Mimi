-- Milestone M2 Folder Docs & Event-Time Multi-Asset Ledger Schema (0007).
-- Additive only: preserves 0001-0006 untouched and enforces append-only immutability.

-- Expand append-only protection to ALL state_events and legacy_corpus_fingerprints rows.
CREATE TRIGGER IF NOT EXISTS protect_all_state_events_update BEFORE UPDATE ON state_events
BEGIN
    SELECT RAISE(ABORT, 'state_events is append-only');
END;
CREATE TRIGGER IF NOT EXISTS protect_all_state_events_delete BEFORE DELETE ON state_events
BEGIN
    SELECT RAISE(ABORT, 'state_events is append-only');
END;

CREATE TRIGGER IF NOT EXISTS protect_legacy_corpus_fingerprints_update
BEFORE UPDATE ON legacy_corpus_fingerprints
BEGIN
    SELECT RAISE(ABORT, 'legacy_corpus_fingerprints is append-only');
END;
CREATE TRIGGER IF NOT EXISTS protect_legacy_corpus_fingerprints_delete
BEFORE DELETE ON legacy_corpus_fingerprints
BEGIN
    SELECT RAISE(ABORT, 'legacy_corpus_fingerprints is append-only');
END;

CREATE TABLE IF NOT EXISTS ledger_corpus_observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL UNIQUE REFERENCES state_events(event_id),
    snapshot_id INTEGER REFERENCES master_snapshots(snapshot_id),
    tl_commit TEXT CHECK (
        tl_commit IS NULL
        OR (length(tl_commit) = 40 AND tl_commit NOT GLOB '*[^0-9a-f]*')
    ),
    corpus_sha256 TEXT NOT NULL CHECK (length(corpus_sha256) = 64),
    decoded_manifest_sha256 TEXT NOT NULL CHECK (length(decoded_manifest_sha256) = 64),
    scan_complete INTEGER NOT NULL CHECK (scan_complete IN (0, 1)),
    observed_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ledger_obs_event
    ON ledger_corpus_observations(event_id);

CREATE TRIGGER IF NOT EXISTS protect_ledger_obs_update
BEFORE UPDATE ON ledger_corpus_observations
BEGIN
    SELECT RAISE(ABORT, 'ledger_corpus_observations is append-only');
END;
CREATE TRIGGER IF NOT EXISTS protect_ledger_obs_delete
BEFORE DELETE ON ledger_corpus_observations
BEGIN
    SELECT RAISE(ABORT, 'ledger_corpus_observations is append-only');
END;

CREATE TABLE IF NOT EXISTS ledger_observation_files (
    obs_file_id INTEGER PRIMARY KEY AUTOINCREMENT,
    observation_id INTEGER NOT NULL REFERENCES ledger_corpus_observations(observation_id),
    path TEXT NOT NULL,
    member TEXT NOT NULL DEFAULT '',
    file_sha256 TEXT NOT NULL CHECK (length(file_sha256) = 64),
    decoded_sha256 TEXT NOT NULL CHECK (length(decoded_sha256) = 64),
    line_count INTEGER NOT NULL CHECK (line_count >= 0),
    fingerprint_id INTEGER REFERENCES legacy_corpus_fingerprints(fingerprint_id),
    UNIQUE (observation_id, path, member)
);

CREATE INDEX IF NOT EXISTS idx_ledger_obs_files_obs
    ON ledger_observation_files(observation_id);

CREATE TRIGGER IF NOT EXISTS protect_ledger_obs_files_update
BEFORE UPDATE ON ledger_observation_files
BEGIN
    SELECT RAISE(ABORT, 'ledger_observation_files is append-only');
END;
CREATE TRIGGER IF NOT EXISTS protect_ledger_obs_files_delete
BEFORE DELETE ON ledger_observation_files
BEGIN
    SELECT RAISE(ABORT, 'ledger_observation_files is append-only');
END;

CREATE TABLE IF NOT EXISTS ledger_asset_events (
    asset_event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL REFERENCES state_events(event_id),
    observation_id INTEGER REFERENCES ledger_corpus_observations(observation_id),
    asset_id TEXT NOT NULL,
    asset_kind TEXT NOT NULL CHECK (asset_kind IN ('text', 'texture')),
    event_kind TEXT NOT NULL CHECK (
        event_kind IN (
            'OBSERVED',
            'CONTENT_EDIT',
            'PATH_MOVE',
            'LINE_SHIFT',
            'STATUS_UPDATE',
            'REVIEW',
            'APPROVAL',
            'TEXTURE_IMPORT',
            'RECONCILED',
            'REMOVED'
        )
    ),
    presence_state TEXT NOT NULL DEFAULT 'PRESENT' CHECK (
        presence_state IN ('PRESENT', 'REMOVED')
    ),
    category TEXT NOT NULL,
    category_tier TEXT NOT NULL,
    unit_id INTEGER,
    display_label_policy TEXT,
    folder_path TEXT,
    file_path TEXT,
    mapping_status TEXT NOT NULL CHECK (
        mapping_status IN (
            'EXACT_UNIQUE',
            'EXACT_SHARED',
            'CANDIDATE_AMBIGUOUS',
            'UNRESOLVED',
            'OUT_OF_PROFILE'
        )
    ),
    migration_status TEXT NOT NULL CHECK (
        migration_status IN (
            'LEGACY_ANCHORED',
            'HOLD',
            'ELIGIBLE',
            'STAGED',
            'PARITY_VERIFIED',
            'MERGED',
            'DEPLOYED_VERIFIED',
            'RECONCILED',
            'ROLLED_BACK'
        )
    ),
    quality_status TEXT NOT NULL CHECK (
        quality_status IN (
            'UNAUDITED',
            'NEEDS_REVIEW',
            'MECHANIC_AUDIT_REQUIRED',
            'PASS',
            'FLAGGED'
        )
    ),
    runtime_status TEXT NOT NULL CHECK (
        runtime_status IN (
            'NOT_TESTED',
            'OFFLINE_PARITY_PASS',
            'IN_GAME_PASS',
            'FAIL',
            'INDETERMINATE'
        )
    ),
    provenance_status TEXT NOT NULL CHECK (
        provenance_status IN (
            'UNVERIFIED_LEGACY',
            'OBSERVED_PROVIDER_UNAUTHENTICATED',
            'GIT_COMMIT_ATTRIBUTED',
            'HUMAN_ATTESTED',
            'AUTHENTICATED_OFFICIAL'
        )
    ),
    original_author TEXT NOT NULL DEFAULT 'unknown' CHECK (length(trim(original_author)) > 0),
    original_translated_at TEXT,
    first_seen_in_repo_commit TEXT CHECK (
        first_seen_in_repo_commit IS NULL
        OR (
            length(first_seen_in_repo_commit) = 40
            AND first_seen_in_repo_commit NOT GLOB '*[^0-9a-f]*'
        )
    ),
    first_seen_at TEXT,
    observed_import_at TEXT,
    last_content_change_commit TEXT CHECK (
        last_content_change_commit IS NULL
        OR (
            length(last_content_change_commit) = 40
            AND last_content_change_commit NOT GLOB '*[^0-9a-f]*'
        )
    ),
    last_content_editor TEXT,
    last_content_changed_at TEXT,
    last_path_move_commit TEXT CHECK (
        last_path_move_commit IS NULL
        OR (
            length(last_path_move_commit) = 40
            AND last_path_move_commit NOT GLOB '*[^0-9a-f]*'
        )
    ),
    last_path_moved_at TEXT,
    mimi_reviewed_by TEXT,
    mimi_reviewed_at TEXT,
    mimi_approved_by TEXT,
    mimi_approved_at TEXT,
    content_sha256 TEXT CHECK (content_sha256 IS NULL OR length(content_sha256) = 64),
    kind_payload_json TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(kind_payload_json)),
    CHECK (
        (
            asset_kind = 'text'
            AND (asset_id LIKE 'text:entry:%' OR asset_id LIKE 'text:tl:%')
        )
        OR (
            asset_kind = 'texture'
            AND asset_id LIKE 'texture:%'
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_ledger_asset_events_asset_event
    ON ledger_asset_events(asset_id, event_id, asset_event_id);
CREATE INDEX IF NOT EXISTS idx_ledger_asset_events_event
    ON ledger_asset_events(event_id);
CREATE INDEX IF NOT EXISTS idx_ledger_asset_events_kind_event
    ON ledger_asset_events(asset_kind, event_id);

CREATE TRIGGER IF NOT EXISTS protect_ledger_asset_events_update
BEFORE UPDATE ON ledger_asset_events
BEGIN
    SELECT RAISE(ABORT, 'ledger_asset_events is append-only');
END;
CREATE TRIGGER IF NOT EXISTS protect_ledger_asset_events_delete
BEFORE DELETE ON ledger_asset_events
BEGIN
    SELECT RAISE(ABORT, 'ledger_asset_events is append-only');
END;

CREATE TABLE IF NOT EXISTS ledger_asset_bindings (
    asset_event_id INTEGER NOT NULL REFERENCES ledger_asset_events(asset_event_id),
    entry_id TEXT NOT NULL REFERENCES entries(entry_id),
    source_version_id INTEGER NOT NULL,
    binding_role TEXT NOT NULL CHECK (
        binding_role IN (
            'DB_ENTRY',
            'EXACT_UNIQUE',
            'EXACT_SHARED',
            'CANDIDATE_AMBIGUOUS',
            'REGEX_FALLBACK',
            'SPLITTER_CANDIDATE'
        )
    ),
    PRIMARY KEY (asset_event_id, entry_id, source_version_id, binding_role),
    FOREIGN KEY (source_version_id, entry_id)
        REFERENCES source_versions(source_version_id, entry_id)
);

CREATE INDEX IF NOT EXISTS idx_ledger_asset_bindings_entry
    ON ledger_asset_bindings(entry_id, source_version_id);

CREATE TRIGGER IF NOT EXISTS protect_ledger_asset_bindings_update
BEFORE UPDATE ON ledger_asset_bindings
BEGIN
    SELECT RAISE(ABORT, 'ledger_asset_bindings is append-only');
END;
CREATE TRIGGER IF NOT EXISTS protect_ledger_asset_bindings_delete
BEFORE DELETE ON ledger_asset_bindings
BEGIN
    SELECT RAISE(ABORT, 'ledger_asset_bindings is append-only');
END;

CREATE TABLE IF NOT EXISTS ledger_asset_occurrences (
    occurrence_id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_event_id INTEGER NOT NULL REFERENCES ledger_asset_events(asset_event_id),
    path TEXT NOT NULL,
    member TEXT NOT NULL DEFAULT '',
    line INTEGER CHECK (line IS NULL OR line > 0),
    key_sha256 TEXT CHECK (key_sha256 IS NULL OR length(key_sha256) = 64),
    value_sha256 TEXT CHECK (value_sha256 IS NULL OR length(value_sha256) = 64),
    fingerprint_id INTEGER REFERENCES legacy_corpus_fingerprints(fingerprint_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_ledger_asset_occurrences_key
    ON ledger_asset_occurrences(
        asset_event_id,
        path,
        member,
        COALESCE(line, 0),
        COALESCE(key_sha256, '')
    );

CREATE INDEX IF NOT EXISTS idx_ledger_asset_occurrences_event
    ON ledger_asset_occurrences(asset_event_id);

CREATE TRIGGER IF NOT EXISTS protect_ledger_asset_occurrences_update
BEFORE UPDATE ON ledger_asset_occurrences
BEGIN
    SELECT RAISE(ABORT, 'ledger_asset_occurrences is append-only');
END;
CREATE TRIGGER IF NOT EXISTS protect_ledger_asset_occurrences_delete
BEFORE DELETE ON ledger_asset_occurrences
BEGIN
    SELECT RAISE(ABORT, 'ledger_asset_occurrences is append-only');
END;
