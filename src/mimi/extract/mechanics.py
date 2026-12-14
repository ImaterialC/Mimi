"""Versioned evidence, separate from the stable legacy context digest."""

import hashlib
import json
import re
from collections import defaultdict

from mimi.extract.relations import (
    _UNIT_SKILL_COL_PATTERNS,
    _list_columns,
    _matches_any,
    _to_positive_int,
)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def _rows(conn, table, columns):
    if columns:
        names = ",".join('"' + c.replace('"', '""') + '"' for c in columns)
        for row in conn.execute(f'SELECT {names} FROM "{table}" ORDER BY 1'):
            yield dict(zip(columns, row, strict=True))


class Mechanics:
    """Preserve missing columns, SQL nulls, literal zeros and broken links separately."""

    def __init__(self, conn, profile):
        def names(table):
            return sorted(_list_columns(conn, table))

        slots = [
            c
            for c in names("unit_skill_data")
            if _matches_any(c, _UNIT_SKILL_COL_PATTERNS)
            or re.fullmatch(r"sp_skill_revolution_\d+", c)
        ]
        actions = [c for c in names("skill_data") if re.fullmatch(r"(depend_)?action_\d+", c)]
        values = [
            c
            for c in names("skill_action")
            if c.startswith(("target_", "action_value_", "action_detail_"))
            or c in ("action_type", "class_id")
        ]
        windows = [
            c
            for c in ("skill_id", "rf_skill_id", "min_lv", "max_lv")
            if c in names("unit_skill_data_rf")
        ]
        self.inventory = {
            "version": 1,
            "skill_slots": slots,
            "action_slots": actions,
            "action_fields": values,
            "rf_fields": windows,
            "complete_fields": [],
        }
        self.status = "OBSERVED"
        if not all(f"action_value_{i}" in values for i in range(1, 8)):
            self.status = "NOT_OBSERVED_IN_D" if profile == "derived-v1" else "INCOMPLETE"
        elif (
            not slots
            or not actions
            or len(windows) != 4
            or not {
                "target_area",
                "target_count",
                "target_type",
                "target_range",
                "target_number",
                "target_assignment",
                "action_type",
                "action_detail_1",
                "action_detail_2",
                "action_detail_3",
            }.issubset(values)
        ):
            self.status = "INCOMPLETE"
        self.actions = {}
        if "action_id" in names("skill_action"):
            for row in _rows(conn, "skill_action", ["action_id", *values]):
                self.actions[row["action_id"]] = row
        owners = defaultdict(list)
        if slots:
            for row in _rows(conn, "unit_skill_data", ["unit_id", *slots]):
                uid = _to_positive_int(row["unit_id"])
                if uid is None:
                    continue
                for slot in slots:
                    skill_id = _to_positive_int(row[slot])
                    if skill_id is not None:
                        owners[skill_id].append((uid, slot))
        rf = defaultdict(list)
        for row in _rows(conn, "unit_skill_data_rf", windows):
            for key in {"skill_id", "rf_skill_id"} & row.keys():
                rf[row[key]].append(row)
        self.skills = {}
        self.incomplete_skills = set()
        self.parents = defaultdict(list)
        if "skill_id" in names("skill_data"):
            for row in _rows(conn, "skill_data", ["skill_id", *actions]):
                sid = row.pop("skill_id")
                refs = sorted({v for v in row.values() if isinstance(v, int) and v > 0})
                evidence = {
                    "slots": row,
                    "owners": owners[sid],
                    "rf": sorted(rf[sid], key=canonical),
                    "missing_refs": [v for v in refs if v not in self.actions],
                    "actions": {v: digest(self.actions[v]) for v in refs if v in self.actions},
                }
                self.skills[sid] = evidence
                if (
                    evidence["missing_refs"]
                    or None in row.values()
                    or any(None in window.values() for window in evidence["rf"])
                    or any(None in self.actions[aid].values() for aid in evidence["actions"])
                ):
                    self.incomplete_skills.add(sid)
                skill_digest = digest(evidence)
                for aid in refs:
                    self.parents[aid].append((sid, skill_digest))

    def observe(self, table, row):
        if table == "skill_action":
            aid = row["action_id"]
            incomplete = None in self.actions[aid].values() or any(
                sid in self.incomplete_skills for sid, _ in self.parents[aid]
            )
            data = {
                "action": self.actions[aid],
                "parents": self.parents[aid],
                "missing_refs": sorted(
                    {
                        ref
                        for sid, _ in self.parents[aid]
                        for ref in self.skills[sid]["missing_refs"]
                    }
                ),
            }
        elif table == "skill_data":
            data = self.skills[row["skill_id"]]
            incomplete = row["skill_id"] in self.incomplete_skills
        else:
            return None, None, None
        status = self.status
        if status == "OBSERVED" and incomplete:
            status = "INCOMPLETE"
        payload = {"version": 1, **data}
        return canonical(payload), digest(payload), status
