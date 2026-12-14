"""Persist provider observations and compare matched source identities."""

import json


def publish_evidence(conn, bundle, sid, baseline):
    provider = "UNKNOWN"
    locale = None
    inventory = dict(bundle.inventory)
    if bundle.profile_id == "master-v1":
        provider = "Robo Ninon"
        locale = "en"
        inventory["release"] = "10071800"
    elif (
        bundle.master_db_sha256
        == "5cbca3615a9be857b37b37be6c427c3e1a19023ff98cb491c688d8e957c2536c"
    ):
        provider = "Kyouka CDB"
        locale = "ja"
        inventory["release"] = "10071800"
    conn.execute(
        "UPDATE master_snapshots SET provider=?,claimed_locale=?,"
        "capability_inventory_json=? WHERE snapshot_id=?",
        (provider, locale, json.dumps(inventory, sort_keys=True), sid),
    )
    conn.executemany(
        """
        INSERT INTO source_bindings(snapshot_id,rule_version,native_table,native_pk_json,
        native_field,entry_id,binding_status,observed_display,display_status,mechanics_json,
        mechanics_sha256,mechanics_status) VALUES(?,'crosswalk-v1',?,?,?,?,?,?,?,?,?,?)""",
        ((sid, *row) for row in bundle.bindings),
    )
    counts = {
        "matched": 0,
        "context_changed": 0,
        "silent_mechanics_loss": 0,
        "not_observed_in_d": 0,
    }
    if baseline is None:
        return counts
    for changed, status, previous in conn.execute(
        """
        SELECT a.context_sha256!=b.context_sha256,n.mechanics_status,p.mechanics_json
        FROM snapshot_entries a JOIN snapshot_entries b USING(entry_id)
        LEFT JOIN source_bindings p ON p.entry_id=a.entry_id AND p.snapshot_id=a.snapshot_id
        JOIN source_bindings n ON n.entry_id=b.entry_id AND n.snapshot_id=b.snapshot_id
        WHERE a.snapshot_id=? AND b.snapshot_id=?""",
        (baseline, sid),
    ):
        counts["matched"] += 1
        counts["context_changed"] += changed
        if status == "NOT_OBSERVED_IN_D":
            counts["not_observed_in_d"] += 1
            if not changed and previous:
                action = json.loads(previous).get("action", {})
                if any(
                    action.get(f"action_value_{i}") not in (None, 0)
                    and f"action_value_{i}" not in inventory["action_fields"]
                    for i in range(4, 8)
                ):
                    counts["silent_mechanics_loss"] += 1
    return counts
