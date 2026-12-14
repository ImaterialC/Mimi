"""Profile selection and the release boundary for standalone bootstrap inputs."""

from mimi.exit_codes import SchemaDriftError
from mimi.masterio.schema_probe import _load_packaged_profile_spec, load_profile_spec


def adapter_spec(profile, path=None, quarantine_dir=None):
    if profile == "master-v1":
        pinned = _load_packaged_profile_spec("adapters_master_v1.json")
        if path is None or load_profile_spec(path, quarantine_dir=quarantine_dir) == pinned:
            return pinned
    elif profile == "derived-v1":
        spec = load_profile_spec(path, quarantine_dir=quarantine_dir)
        if spec["profile_id"] != "master-v1":
            return spec
    raise SchemaDriftError(
        "Profile does not match selected adapter.", error_code="PROFILE_MISMATCH"
    )


def verify_release(spec, digest):
    if spec["profile_id"] == "master-v1" and (
        spec.get("release") != "10071800" or digest != spec["db_sha256"]
    ):
        raise SchemaDriftError(
            "Expected pinned standalone master-v1 release 10071800.",
            error_code="UNSUPPORTED_MASTER_RELEASE",
        )
