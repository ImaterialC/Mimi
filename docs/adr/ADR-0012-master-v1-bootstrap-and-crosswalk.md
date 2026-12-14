# ADR-0012: Master-v1 Bootstrap and Crosswalk

- Status: Accepted by Architecture Recovery ratification, 2026-12-14
- Supersedes: ADR-0004
- Amends: ADR-0003
- Decision records: DR-01, DR-02

## Context
`derived-v1` remains useful, but the `10071800` census identified a verified shared-profile crosswalk and mechanics absent from the derived representation. Evidence covers one release pair only.

## Decision
Preserve `derived-v1` and adopt version-pinned `master-v1` bootstrap for database version `10071800`. The canonical composite primary-key orders are `room_unit_comments` -> `(unit_id, trigger, voice_id, time)` and `room_item_detail` -> `(room_item_id, level)`. The crosswalk records composite primary-key ordinal differences in those tables and exposes four physical Japanese source projections: `unit_data.unit_name_jp`, `unit_profile.unit_name_jp`, `skill_data.name_jp`, and `skill_data.description_jp`. A producer-published standalone snapshot is required. Consumers retain `readonly.py` sidecar refusal and open with `?mode=ro&immutable=1` plus `PRAGMA query_only = ON`.

Contract C1 requires versioned capability and mechanics evidence for `action_value_4..7`, additional skill/action slots, and `unit_skill_data_rf` level windows alongside `context_sha256`. Missing fields must distinguish `NOT_OBSERVED_IN_D` from `DELETED_IN_SOURCE`. Cross-version identity claims remain gated on a second release pair under DR-01 and DR-02. Under DR-02, `Datamine/<Category>/<ApprovedSlug>_<ID>.txt` is a read-only target preview only for verified single-owner entries. The approved slug may preserve community spelling such as `Kyaru`, which is never a database identity. Mixed, shared, rule-bearing, conflicting, and unlinked files remain `LEGACY_ANCHORED`.

Contract C2 requires audited snapshot activation and restore. Restore must not salt or otherwise change `run_hash` to evade idempotency. Provider labels derived from observed but unauthenticated fields use `OBSERVED_PROVIDER_UNAUTHENTICATED`.

## Consequences
The crosswalk is pinned to the observed version and shared profile. It does not establish cross-version stability or authenticate provider labels. Database inputs remain strictly read-only.
