-- Legacy evidence remains unknown. Only migration bootstrap uses chronological selection.
ALTER TABLE master_snapshots ADD COLUMN provider TEXT NOT NULL DEFAULT 'UNKNOWN';
ALTER TABLE master_snapshots ADD COLUMN claimed_locale TEXT;
ALTER TABLE master_snapshots ADD COLUMN verification_tri_state TEXT NOT NULL DEFAULT 'UNKNOWN'
    CHECK (verification_tri_state IN ('UNKNOWN','VERIFIED','FAILED'));
ALTER TABLE master_snapshots ADD COLUMN capability_inventory_json TEXT NOT NULL DEFAULT '{}'
    CHECK (json_valid(capability_inventory_json));
ALTER TABLE entry_work ADD COLUMN reviewed_mechanics_sha256 TEXT;
ALTER TABLE units ADD COLUMN slug_curated INTEGER NOT NULL DEFAULT 1 CHECK(slug_curated IN (0,1));
ALTER TABLE batches ADD COLUMN snapshot_generation INTEGER NOT NULL DEFAULT 0;

CREATE TABLE active_snapshot (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    snapshot_id INTEGER REFERENCES master_snapshots(snapshot_id),
    generation INTEGER NOT NULL CHECK(generation>=0),
    activated_at TEXT,
    event_id INTEGER REFERENCES state_events(event_id)
);
INSERT INTO active_snapshot(singleton,snapshot_id,generation)
SELECT 1,MAX(snapshot_id),CASE WHEN COUNT(*)>0 THEN 1 ELSE 0 END
FROM master_snapshots WHERE status='COMPLETE';

CREATE TRIGGER active_snapshot_complete BEFORE UPDATE ON active_snapshot
WHEN NEW.generation<=OLD.generation OR NOT EXISTS (
    SELECT 1 FROM master_snapshots WHERE snapshot_id=NEW.snapshot_id AND status='COMPLETE'
)
BEGIN
    SELECT RAISE(ABORT,'activation requires COMPLETE and a newer generation');
END;

CREATE VIEW v_current_snapshot AS
SELECT ms.*,a.generation FROM active_snapshot a
JOIN master_snapshots ms ON ms.snapshot_id=a.snapshot_id AND ms.status='COMPLETE';

CREATE TRIGGER protect_activation_update BEFORE UPDATE ON state_events
WHEN OLD.entity_type='active_snapshot'
BEGIN
    SELECT RAISE(ABORT,'immutable activation');
END;
CREATE TRIGGER protect_activation_delete BEFORE DELETE ON state_events
WHEN OLD.entity_type='active_snapshot'
BEGIN
    SELECT RAISE(ABORT,'immutable activation');
END;

CREATE TABLE source_bindings (
    snapshot_id INTEGER NOT NULL REFERENCES master_snapshots(snapshot_id),
    native_table TEXT NOT NULL,
    native_pk_json TEXT NOT NULL CHECK(json_valid(native_pk_json)),
    native_field TEXT NOT NULL,
    entry_id TEXT,
    rule_version TEXT NOT NULL,
    binding_status TEXT NOT NULL CHECK(binding_status IN ('EXACT_TYPED_PK_FIELD','MISSING_JP')),
    observed_display TEXT,
    display_status TEXT CHECK(display_status='OBSERVED_PROVIDER_UNAUTHENTICATED'),
    mechanics_json TEXT CHECK(json_valid(mechanics_json) OR mechanics_json IS NULL),
    mechanics_sha256 TEXT,
    mechanics_status TEXT CHECK(mechanics_status IN
        ('OBSERVED','NOT_OBSERVED_IN_D','INCOMPLETE','UNKNOWN')),
    PRIMARY KEY(snapshot_id,native_table,native_pk_json,native_field),
    UNIQUE(snapshot_id,entry_id),
    FOREIGN KEY(snapshot_id,entry_id) REFERENCES snapshot_entries(snapshot_id,entry_id),
    CHECK ((entry_id IS NULL)=(binding_status='MISSING_JP')),
    CHECK ((observed_display IS NULL)=(display_status IS NULL)),
    CHECK (mechanics_status IS NOT 'OBSERVED' OR
        (mechanics_json IS NOT NULL AND mechanics_sha256 IS NOT NULL AND length(mechanics_sha256)=64))
);

CREATE TABLE legacy_corpus_fingerprints (
    fingerprint_id INTEGER PRIMARY KEY,
    corpus_sha256 TEXT NOT NULL,
    path TEXT NOT NULL,
    member TEXT NOT NULL DEFAULT '',
    layer TEXT NOT NULL CHECK(layer IN ('GIT_BLOB','CHECKOUT','DECODED')),
    sha256 TEXT NOT NULL CHECK(length(sha256)=64),
    observed_at TEXT NOT NULL,
    UNIQUE(corpus_sha256,path,member,layer)
);
CREATE TABLE legacy_decisions (
    decision_id INTEGER PRIMARY KEY,
    fingerprint_id INTEGER NOT NULL REFERENCES legacy_corpus_fingerprints,
    line INTEGER NOT NULL CHECK(line>0),
    entry_id TEXT REFERENCES entries(entry_id),
    mapping_status TEXT NOT NULL CHECK(mapping_status IN
        ('EXACT_UNIQUE','EXACT_SHARED','CANDIDATE_AMBIGUOUS','UNRESOLVED','OUT_OF_PROFILE')),
    migration_status TEXT NOT NULL CHECK(migration_status IN
        ('LEGACY_ANCHORED','HOLD','ELIGIBLE','STAGED','PARITY_VERIFIED','MERGED',
         'DEPLOYED_VERIFIED','RECONCILED','ROLLED_BACK')),
    quality_status TEXT NOT NULL CHECK(quality_status IN
        ('UNAUDITED','NEEDS_REVIEW','MECHANIC_AUDIT_REQUIRED','PASS','FLAGGED')),
    runtime_status TEXT NOT NULL CHECK(runtime_status IN
        ('NOT_TESTED','OFFLINE_PARITY_PASS','IN_GAME_PASS','FAIL','INDETERMINATE')),
    provenance_status TEXT NOT NULL CHECK(provenance_status IN
        ('UNVERIFIED_LEGACY','OBSERVED_PROVIDER_UNAUTHENTICATED','GIT_COMMIT_ATTRIBUTED',
         'HUMAN_ATTESTED','AUTHENTICATED_OFFICIAL')),
    event_id INTEGER NOT NULL REFERENCES state_events(event_id)
);
CREATE TRIGGER legacy_decision_update BEFORE UPDATE ON legacy_decisions
BEGIN
    SELECT RAISE(ABORT,'append-only decisions');
END;
CREATE TRIGGER legacy_decision_delete BEFORE DELETE ON legacy_decisions
BEGIN
    SELECT RAISE(ABORT,'append-only decisions');
END;
DROP VIEW v_compiled;
CREATE VIEW v_compiled AS
WITH current_snapshot AS (
    SELECT snapshot_id FROM v_current_snapshot
), current_ok_compile AS (
    SELECT MAX(cr.compile_id) AS compile_id
    FROM compile_runs AS cr
    JOIN current_snapshot AS cs ON cs.snapshot_id = cr.snapshot_id
    WHERE cr.status = 'OK'
)
SELECT ci.compile_id, ci.entry_id, ci.source_version_id, ci.revision_id,
       ci.context_sha256, ci.output_path, ci.key_text, ci.en_text,
       ci.emitted_en_sha256
FROM current_ok_compile AS coc
JOIN compile_items AS ci ON ci.compile_id = coc.compile_id
JOIN current_snapshot AS cs
JOIN snapshot_entries AS se
  ON se.snapshot_id = cs.snapshot_id AND se.entry_id = ci.entry_id
 AND se.source_version_id = ci.source_version_id
JOIN entries AS e ON e.entry_id = ci.entry_id
JOIN entry_work AS ew
  ON ew.entry_id = ci.entry_id AND ew.source_version_id = ci.source_version_id
JOIN revisions AS r
  ON r.revision_id = ci.revision_id
 AND r.entry_id = ci.entry_id
 AND r.source_version_id = ci.source_version_id
WHERE e.presence = 'ACTIVE'
  AND e.compile_policy != 'EXCLUDE'
  AND ew.workflow_state = 'APPROVED'
  AND ew.source_version_id = se.source_version_id
  AND ew.reviewed_context_sha256 = se.context_sha256
  AND ew.selected_revision_id = ci.revision_id
  AND ci.context_sha256 = se.context_sha256
  AND r.validator_verdict = 'PASS'
  AND (e.source_table NOT IN ('skill_data','skill_action') OR EXISTS (
      SELECT 1 FROM source_bindings b
      WHERE b.snapshot_id=se.snapshot_id AND b.entry_id=se.entry_id
        AND b.mechanics_status='OBSERVED' AND b.binding_status='EXACT_TYPED_PK_FIELD'
        AND b.mechanics_sha256=ew.reviewed_mechanics_sha256
  ));
