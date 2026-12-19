"""DR-09 zero-JP / zero-dialogue hygiene guards for public docs and ledger exports."""

from __future__ import annotations

import re
from typing import Any

from mimi.exit_codes import WorkflowValidationError

RAW_JP_PATTERN = re.compile(
    r"[\u3000-\u30ff\u31f0-\u33ff\u3400-\u4dbf\u4e00-\u9fff"
    r"\uf900-\ufaff\uff01-\uff9f\U0001aff0-\U0001b16f"
    r"\U0001f200-\U0001f2ff\U00020000-\U0002fa1f\U00030000-\U000323af]"
)

_UNICODE_ESCAPE_RE = re.compile(r"\\u([0-9a-fA-F]{4})|\\U([0-9a-fA-F]{8})")

FORBIDDEN_DIALOGUE_KEYS = frozenset(
    {
        "raw_text",
        "key_text",
        "decoded_key",
        "decoded_value",
        "target_text",
        "translation",
        "dialogue",
        "en_text",
        "unit_name_jp",
        "observed_display",
    }
)


def _is_forbidden_codepoint(cp: int) -> bool:
    if cp < 0 or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
        return False
    return RAW_JP_PATTERN.match(chr(cp)) is not None


def assert_no_forbidden_jp_text(text: str, *, context: str) -> None:
    """Reject raw JP/CJK codepoints and \\uXXXX/\\UXXXXXXXX escapes decoding to them."""
    raw_match = RAW_JP_PATTERN.search(text)
    if raw_match is not None:
        cp = ord(raw_match.group(0))
        raise WorkflowValidationError(
            f"DR-09 violation: forbidden Japanese/CJK codepoint U+{cp:04X} in {context}.",
            error_code="DR09_FORBIDDEN_PAYLOAD",
            detail={"context": context, "codepoint": f"U+{cp:04X}", "kind": "raw"},
        )
    for esc_match in _UNICODE_ESCAPE_RE.finditer(text):
        hex_digits = esc_match.group(1) or esc_match.group(2)
        cp = int(hex_digits, 16)
        if _is_forbidden_codepoint(cp):
            raise WorkflowValidationError(
                f"DR-09 violation: forbidden escaped JP/CJK codepoint U+{cp:04X} in {context}.",
                error_code="DR09_FORBIDDEN_PAYLOAD",
                detail={"context": context, "codepoint": f"U+{cp:04X}", "kind": "escaped"},
            )


def _walk_payload(value: Any, *, path: str) -> None:
    if isinstance(value, str):
        assert_no_forbidden_jp_text(value, context=path)
    elif isinstance(value, dict):
        for key, item in value.items():
            key_str = str(key)
            if key_str in FORBIDDEN_DIALOGUE_KEYS:
                raise WorkflowValidationError(
                    f"DR-09 violation: forbidden dialogue field `{key_str}` at {path}.",
                    error_code="DR09_FORBIDDEN_PAYLOAD",
                    detail={"context": path, "forbidden_key": key_str},
                )
            assert_no_forbidden_jp_text(key_str, context=f"{path}.<key>")
            _walk_payload(item, path=f"{path}.{key_str}")
    elif isinstance(value, list):
        for idx, item in enumerate(value):
            _walk_payload(item, path=f"{path}[{idx}]")


def assert_no_forbidden_jp_or_dialogue(
    payload: Any,
    *,
    serialized_json: str | None = None,
    context: str = "ledger",
) -> None:
    """Enforce DR-09 over both the in-memory object tree and optional serialized JSON."""
    _walk_payload(payload, path=f"$.{context}")
    if serialized_json is not None:
        assert_no_forbidden_jp_text(serialized_json, context=f"{context}.serialized")
