"""Portable Research configuration; no personal values or research data ship."""
from __future__ import annotations

import importlib.util
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re

__version__ = "1.0.1"
ENVIRONMENT_VARIABLE = "PROOF_ENGINE_RESEARCH_CONFIG"
TRUST_CONTRACT = "research-trust-v1"
_PROTOCOL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
_FIELD_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_PUBLICATION_CORE_FIELDS = {
    "platform", "state", "url", "public_sha256",
    "public_retrieval_authenticated", "receipt",
}
_SYNC_CORE_FIELDS = {"protocol", "state", "receipt"}

DEFAULT_PREFORMAL_RELEASE_CONTRACTS = {
    "public-artifact-v1": {
        "platform_pattern": r"\S(?:.*\S)?",
        "url_pattern": r"https://[^\s]+",
        "identifier_patterns": {},
    },
}
DEFAULT_POST_DEPOSIT_SYNC_CONTRACTS = {
    "external-record-sync-v1": {
        "required_fields": ["target"],
        "completion_values": {"result": "synchronized"},
    },
}
DEFAULT_INDEPENDENT_REVIEW_POLICY = {"enabled": True}
DEFAULT_RESCUE_POLICY = {
    "enabled": True,
    "max_local_attempts": 3,
    "failure_classes": [
        "mathematical-failure",
        "contract-error",
        "tool-state-failure",
    ],
    "preserve_valid_results": True,
    "return_to_original_task": True,
    "allow_goal_change": False,
    "allow_validation_disable": False,
}


def _without_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    value: dict = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"Duplicate Research profile key: {key}")
        value[key] = item
    return value


def _validate_regex(value: object, label: str) -> None:
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise ValueError(f"{label} must be a nonempty bounded regex")
    try:
        compiled = re.compile(value)
    except re.error as exc:
        raise ValueError(f"{label} must be a valid regex") from exc
    if compiled.fullmatch("") is not None:
        raise ValueError(f"{label} cannot accept an empty value")


def _validate_protocol_map(value: object, label: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"Research profile {label} must be an object")
    for protocol, contract in value.items():
        if not isinstance(protocol, str) or not _PROTOCOL_NAME.fullmatch(protocol):
            raise ValueError(f"Research profile {label} has an invalid protocol name")
        if not isinstance(contract, dict):
            raise ValueError(f"Research profile {label}.{protocol} must be an object")
    return value


def _validate_preformal_release_contracts(value: object) -> dict:
    contracts = _validate_protocol_map(value, "preformal_release_contracts")
    allowed = {"platform_pattern", "url_pattern", "identifier_patterns"}
    for protocol, contract in contracts.items():
        unknown = set(contract) - allowed
        if unknown:
            raise ValueError(
                f"Research profile preformal_release_contracts.{protocol} has unknown fields"
            )
        _validate_regex(
            contract.get("platform_pattern"),
            f"preformal_release_contracts.{protocol}.platform_pattern",
        )
        _validate_regex(
            contract.get("url_pattern"),
            f"preformal_release_contracts.{protocol}.url_pattern",
        )
        identifiers = contract.get("identifier_patterns", {})
        if not isinstance(identifiers, dict):
            raise ValueError(
                f"preformal_release_contracts.{protocol}.identifier_patterns must be an object"
            )
        for field, pattern in identifiers.items():
            if (
                not isinstance(field, str)
                or not _FIELD_NAME.fullmatch(field)
                or field in _PUBLICATION_CORE_FIELDS
            ):
                raise ValueError(
                    f"preformal_release_contracts.{protocol} has an invalid identifier field"
                )
            _validate_regex(
                pattern,
                f"preformal_release_contracts.{protocol}.identifier_patterns.{field}",
            )
    return contracts


def _validate_post_deposit_sync_contracts(value: object) -> dict:
    contracts = _validate_protocol_map(value, "post_deposit_sync_contracts")
    allowed = {"required_fields", "completion_values"}
    for protocol, contract in contracts.items():
        unknown = set(contract) - allowed
        if unknown:
            raise ValueError(
                f"Research profile post_deposit_sync_contracts.{protocol} has unknown fields"
            )
        fields = contract.get("required_fields")
        if (
            not isinstance(fields, list)
            or any(
                not isinstance(field, str)
                or not _FIELD_NAME.fullmatch(field)
                or field in _SYNC_CORE_FIELDS
                for field in fields
            )
            or len(set(fields)) != len(fields)
        ):
            raise ValueError(
                f"post_deposit_sync_contracts.{protocol}.required_fields must be unique field names"
            )
        completion = contract.get("completion_values")
        if (
            not isinstance(completion, dict)
            or any(
                not isinstance(field, str)
                or not _FIELD_NAME.fullmatch(field)
                or field in _SYNC_CORE_FIELDS
                or not isinstance(expected, str)
                or not expected.strip()
                for field, expected in completion.items()
            )
        ):
            raise ValueError(
                f"post_deposit_sync_contracts.{protocol}.completion_values must map fields to nonempty strings"
            )
    return contracts


def _validate_independent_review_policy(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("independent_review_policy must be an object")
    unknown = set(value) - {"enabled", "reason"}
    if unknown:
        raise ValueError("independent_review_policy has unknown fields")
    enabled = value.get("enabled", True)
    if not isinstance(enabled, bool):
        raise ValueError("independent_review_policy.enabled must be boolean")
    reason = value.get("reason")
    if not enabled and (not isinstance(reason, str) or not reason.strip()):
        raise ValueError(
            "independent_review_policy.reason is required when review is disabled"
        )
    if reason is not None and (not isinstance(reason, str) or not reason.strip()):
        raise ValueError("independent_review_policy.reason must be a nonempty string")
    return {"enabled": enabled, **({"reason": reason.strip()} if reason else {})}


def _validate_rescue_policy(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("rescue_policy must be an object")
    unknown = set(value) - set(DEFAULT_RESCUE_POLICY)
    if unknown:
        raise ValueError("rescue_policy has unknown fields")
    if value.get("enabled", True) is not True:
        raise ValueError("The fail-closed rescue loop cannot be disabled by configuration")
    for field in (
        "failure_classes",
        "preserve_valid_results",
        "return_to_original_task",
        "allow_goal_change",
        "allow_validation_disable",
    ):
        if field in value and value[field] != DEFAULT_RESCUE_POLICY[field]:
            raise ValueError(f"rescue_policy.{field} is a fixed safety contract")
    attempts = value.get(
        "max_local_attempts", DEFAULT_RESCUE_POLICY["max_local_attempts"]
    )
    if type(attempts) is not int or not 1 <= attempts <= 20:
        raise ValueError("rescue_policy.max_local_attempts must be between 1 and 20")
    return {**DEFAULT_RESCUE_POLICY, "max_local_attempts": attempts}


def profile_path() -> Path | None:
    value = os.environ.get(ENVIRONMENT_VARIABLE)
    if value is not None:
        return Path(value).expanduser().resolve() if value.strip() else None
    path = Path.home() / ".config/proof-engine/research.private.json"
    return path if path.is_file() else None


def load_profile() -> dict:
    path = profile_path()
    if path is None:
        return {}
    try:
        value = json.loads(
            path.read_text(encoding="utf-8-sig"),
            object_pairs_hook=_without_duplicate_keys,
        )
    except (OSError, ValueError) as exc:
        raise ValueError("Cannot read the selected Research profile") from exc
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise ValueError("Research profile requires schema_version=1")
    for key in ("records", "instructions", "hooks", "local_tools"):
        if key in value and not isinstance(value[key], dict):
            raise ValueError(f"Research profile {key} must be an object")
    for key in ("workspace", "projects_root", "project_name", "runtime"):
        if key in value and (not isinstance(value[key], str) or not value[key].strip()):
            raise ValueError(f"Research profile {key} must be a nonempty string")
    threshold = value.get("minimum_route_confidence")
    if threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1):
        raise ValueError("Research confidence threshold must be numeric and between 0 and 1")
    for key in (
        "candidate_id_pattern",
        "programme_id_pattern",
        "project_name_pattern",
    ):
        if key in value:
            _validate_regex(value[key], f"Research profile {key}")
    _validate_preformal_release_contracts(
        value.get("preformal_release_contracts", DEFAULT_PREFORMAL_RELEASE_CONTRACTS)
    )
    _validate_post_deposit_sync_contracts(
        value.get("post_deposit_sync_contracts", DEFAULT_POST_DEPOSIT_SYNC_CONTRACTS)
    )
    _validate_independent_review_policy(
        value.get("independent_review_policy", DEFAULT_INDEPENDENT_REVIEW_POLICY)
    )
    _validate_rescue_policy(value.get("rescue_policy", DEFAULT_RESCUE_POLICY))
    return value


def preformal_release_contracts(profile: dict | None = None) -> dict:
    profile = load_profile() if profile is None else profile
    contracts = _validate_preformal_release_contracts(
        profile.get("preformal_release_contracts", DEFAULT_PREFORMAL_RELEASE_CONTRACTS)
    )
    return {
        protocol: {
            "platform_pattern": contract["platform_pattern"],
            "url_pattern": contract["url_pattern"],
            "identifier_patterns": dict(contract.get("identifier_patterns", {})),
        }
        for protocol, contract in contracts.items()
    }


def post_deposit_sync_contracts(profile: dict | None = None) -> dict:
    profile = load_profile() if profile is None else profile
    contracts = _validate_post_deposit_sync_contracts(
        profile.get("post_deposit_sync_contracts", DEFAULT_POST_DEPOSIT_SYNC_CONTRACTS)
    )
    return {
        protocol: {
            "required_fields": list(contract["required_fields"]),
            "completion_values": dict(contract["completion_values"]),
        }
        for protocol, contract in contracts.items()
    }


def independent_review_policy(profile: dict | None = None) -> dict:
    profile = load_profile() if profile is None else profile
    return dict(
        _validate_independent_review_policy(
            profile.get(
                "independent_review_policy", DEFAULT_INDEPENDENT_REVIEW_POLICY
            )
        )
    )


def rescue_policy(profile: dict | None = None) -> dict:
    profile = load_profile() if profile is None else profile
    policy = _validate_rescue_policy(
        profile.get("rescue_policy", DEFAULT_RESCUE_POLICY)
    )
    return {
        **policy,
        "failure_classes": list(policy["failure_classes"]),
    }


def _sha256(value: object, label: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", value):
        raise ValueError(f"{label} must be a SHA-256 digest")
    return value.lower()


def rescue_attempt_fingerprint_payload(record: dict) -> dict:
    """Return the normalized, complete trust-bearing rescue-attempt payload."""

    def text(field: str) -> object:
        value = record.get(field)
        return value.strip() if isinstance(value, str) else value

    def digest(field: str) -> object:
        value = record.get(field)
        return value.lower() if isinstance(value, str) else value

    preserved = record.get("preserved_receipts")
    if isinstance(preserved, list):
        normalized_preserved: object = []
        for receipt in preserved:
            if isinstance(receipt, dict):
                path = receipt.get("path")
                sha256 = receipt.get("sha256")
                normalized_preserved.append({
                    "path": path.strip() if isinstance(path, str) else path,
                    "sha256": (
                        sha256.lower() if isinstance(sha256, str) else sha256
                    ),
                })
            else:
                normalized_preserved.append(receipt)
        normalized_preserved = sorted(
            normalized_preserved,
            key=lambda value: json.dumps(
                value, sort_keys=True, ensure_ascii=False, default=str
            ),
        )
    else:
        normalized_preserved = preserved
    drift = record.get("source_dependency_drift")
    if isinstance(drift, list):
        normalized_drift: object = sorted(
            value.strip() if isinstance(value, str) else value
            for value in drift
        )
    else:
        normalized_drift = drift
    return {
        "schema_version": record.get("schema_version"),
        "rescue_cycle": record.get("rescue_cycle"),
        "attempt": record.get("attempt"),
        "candidate_id": text("candidate_id"),
        "failure_class": text("failure_class"),
        "state": text("state"),
        "original_accepted_contract_sha256": digest(
            "original_accepted_contract_sha256"
        ),
        "target_contract_sha256": digest("target_contract_sha256"),
        "failing_check": text("failing_check"),
        "failing_check_contract_sha256": digest(
            "failing_check_contract_sha256"
        ),
        "failed_input_sha256": digest("failed_input_sha256"),
        "error_sha256": digest("error_sha256"),
        "output_sha256": digest("output_sha256"),
        "repair_delta": text("repair_delta"),
        "repair_delta_sha256": digest("repair_delta_sha256"),
        "repaired_input_sha256": digest("repaired_input_sha256"),
        "next_smallest_check": text("next_smallest_check"),
        "next_check_contract_sha256": digest("next_check_contract_sha256"),
        "previous_attempt_fingerprint": digest(
            "previous_attempt_fingerprint"
        ),
        "replan_reason": text("replan_reason"),
        "preserved_receipts": normalized_preserved,
        "source_dependency_drift": normalized_drift,
        "preserve_valid_results": record.get("preserve_valid_results"),
        "local_action": text("local_action"),
        "return_to_original_task": record.get("return_to_original_task"),
        "goal_change_allowed": record.get("goal_change_allowed"),
        "validation_disable_allowed": record.get(
            "validation_disable_allowed"
        ),
        "max_local_attempts": record.get("max_local_attempts"),
        "bound_action": text("bound_action"),
    }


def rescue_attempt_fingerprint(record: dict) -> str:
    payload = rescue_attempt_fingerprint_payload(record)
    return hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        ).encode("utf-8")
    ).hexdigest()


def rescue_plan(
    failure_class: str,
    *,
    candidate_id: str,
    original_accepted_contract_sha256: str,
    target_contract_sha256: str,
    failing_check: str,
    failed_input_sha256: str,
    error_sha256: str,
    output_sha256: str,
    repair_delta: str,
    repair_delta_sha256: str,
    repaired_input_sha256: str,
    next_smallest_check: str,
    rescue_cycle: int = 1,
    attempt: int = 1,
    previous_attempt_fingerprint: str | None = None,
    replan_reason: str | None = None,
    preserved_receipts: list[dict] | None = None,
    source_dependency_drift: list[str] | None = None,
    profile: dict | None = None,
) -> dict:
    policy = rescue_policy(profile)
    if failure_class not in policy["failure_classes"]:
        raise ValueError("Unknown rescue failure class")
    texts = {
        "candidate_id": candidate_id,
        "failing_check": failing_check,
        "repair_delta": repair_delta,
        "next_smallest_check": next_smallest_check,
    }
    for label, value in texts.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{label} must be a nonempty string")
    if type(rescue_cycle) is not int or rescue_cycle < 1:
        raise ValueError("rescue_cycle must be a positive integer")
    if type(attempt) is not int or not 1 <= attempt <= policy["max_local_attempts"]:
        raise ValueError("attempt exceeds the configured local rescue bound")
    normalized_failing_check = failing_check.strip()
    normalized_repair_delta = repair_delta.strip()
    normalized_next_check = next_smallest_check.strip()
    expected_delta_sha256 = hashlib.sha256(
        normalized_repair_delta.encode("utf-8")
    ).hexdigest()
    digests = {
        "original_accepted_contract_sha256": _sha256(
            original_accepted_contract_sha256,
            "original_accepted_contract_sha256",
        ),
        "target_contract_sha256": _sha256(
            target_contract_sha256, "target_contract_sha256"
        ),
        "failed_input_sha256": _sha256(
            failed_input_sha256, "failed_input_sha256"
        ),
        "error_sha256": _sha256(error_sha256, "error_sha256"),
        "output_sha256": _sha256(output_sha256, "output_sha256"),
        "repair_delta_sha256": _sha256(
            repair_delta_sha256, "repair_delta_sha256"
        ),
        "repaired_input_sha256": _sha256(
            repaired_input_sha256, "repaired_input_sha256"
        ),
    }
    if digests["repair_delta_sha256"] != expected_delta_sha256:
        raise ValueError(
            "repair_delta_sha256 must hash the normalized UTF-8 repair_delta"
        )
    if digests["repaired_input_sha256"] == digests["failed_input_sha256"]:
        raise ValueError("Rescue refuses an unchanged failed input")
    first_attempt = rescue_cycle == 1 and attempt == 1
    if first_attempt:
        if previous_attempt_fingerprint is not None or replan_reason is not None:
            raise ValueError("The first rescue attempt cannot have a predecessor")
        previous = None
    else:
        if previous_attempt_fingerprint is None:
            raise ValueError(
                "A later rescue attempt requires previous_attempt_fingerprint"
            )
        previous = _sha256(
            previous_attempt_fingerprint, "previous_attempt_fingerprint"
        )
    if attempt == 1 and rescue_cycle > 1:
        if not isinstance(replan_reason, str) or not replan_reason.strip():
            raise ValueError(
                "A new rescue cycle requires a nonempty replan_reason"
            )
        normalized_replan_reason = replan_reason.strip()
    else:
        if replan_reason is not None:
            raise ValueError(
                "replan_reason is allowed only on the first attempt of a new cycle"
            )
        normalized_replan_reason = None
    preserved_receipts = [] if preserved_receipts is None else preserved_receipts
    if not isinstance(preserved_receipts, list):
        raise ValueError("preserved_receipts must be a list")
    normalized_receipts: list[dict] = []
    for receipt in preserved_receipts:
        if (
            not isinstance(receipt, dict)
            or not isinstance(receipt.get("path"), str)
            or not receipt["path"].strip()
        ):
            raise ValueError("Each preserved receipt requires a path")
        normalized_receipts.append({
            "path": receipt["path"].strip(),
            "sha256": _sha256(
                receipt.get("sha256"), "preserved receipt SHA-256"
            ),
        })
    source_dependency_drift = (
        [] if source_dependency_drift is None else source_dependency_drift
    )
    if not isinstance(source_dependency_drift, list) or any(
        not isinstance(value, str) or not value.strip()
        for value in source_dependency_drift
    ):
        raise ValueError("source_dependency_drift must be a string list")
    local_action = {
        "mathematical-failure": (
            "Record the failed derivation or counterexample at its exact scope, "
            "preserve valid lemmas, and repair only the first false or missing step."
        ),
        "contract-error": (
            "Preserve valid artifacts, restore the stated object and evidence "
            "contract, then rerun the smallest affected check."
        ),
        "tool-state-failure": (
            "Preserve completed outputs and receipts, repair the local tool state, "
            "then resume from the last verified boundary."
        ),
    }[failure_class]
    record = {
        "schema_version": 1,
        "rescue_cycle": rescue_cycle,
        "attempt": attempt,
        "candidate_id": candidate_id.strip(),
        "failure_class": failure_class,
        "state": "OPEN",
        **digests,
        "failing_check": normalized_failing_check,
        "failing_check_contract_sha256": hashlib.sha256(
            normalized_failing_check.encode("utf-8")
        ).hexdigest(),
        "repair_delta": normalized_repair_delta,
        "next_smallest_check": normalized_next_check,
        "next_check_contract_sha256": hashlib.sha256(
            normalized_next_check.encode("utf-8")
        ).hexdigest(),
        "previous_attempt_fingerprint": previous,
        "replan_reason": normalized_replan_reason,
        "preserved_receipts": normalized_receipts,
        "source_dependency_drift": [
            value.strip() for value in source_dependency_drift
        ],
        "preserve_valid_results": True,
        "local_action": local_action,
        "return_to_original_task": True,
        "goal_change_allowed": False,
        "validation_disable_allowed": False,
        "max_local_attempts": policy["max_local_attempts"],
        "bound_action": (
            "Keep the candidate OPEN; explicitly replan and start the next "
            "rescue_cycle if further authorized work is warranted."
        ),
    }
    fingerprint = rescue_attempt_fingerprint(record)
    if previous is not None and previous == fingerprint:
        raise ValueError("Rescue refuses an unchanged repeated attempt")
    record["attempt_fingerprint"] = fingerprint
    return record


def workspace(explicit: str | Path | None = None) -> Path:
    value = explicit or os.environ.get("PROOF_ENGINE_RESEARCH_WORKSPACE") or load_profile().get("workspace")
    if not value:
        raise ValueError("Select a Research workspace explicitly or through a local profile")
    path = Path(value).expanduser()
    if not path.is_absolute() and explicit is None and not os.environ.get("PROOF_ENGINE_RESEARCH_WORKSPACE"):
        profile = profile_path()
        if profile is not None: path = profile.parent / path
    path = path.resolve()
    if not path.is_dir():
        raise ValueError("The configured Research workspace does not exist")
    return path


def record_path(name: str, root: Path | None = None) -> Path:
    root = root or workspace()
    defaults = {"candidates": "candidates.yaml", "programmes": "programmes.yaml",
                "inbox": "intake.json", "sources": "sources.yaml"}
    value = load_profile().get("records", {}).get(name, defaults.get(name))
    if not isinstance(value, str) or not value:
        raise ValueError("Missing or invalid Research record path")
    return (root / value).resolve()


def project_name() -> str:
    return str(load_profile().get("project_name", "proof-engine-research"))


def programme_identity(profile: dict | None = None) -> tuple[str, str, str]:
    profile = load_profile() if profile is None else profile
    value = profile.get(
        "programme_identity",
        ["proof-engine-research", "theory-programme", "1.0"],
    )
    if not isinstance(value, list) or len(value) != 3 or not all(isinstance(x, str) and x for x in value):
        raise ValueError("programme_identity must contain project, module and schema strings")
    return tuple(value)


def programme_id_pattern(profile: dict | None = None) -> str:
    profile = load_profile() if profile is None else profile
    return str(
        profile.get(
            "programme_id_pattern",
            r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+){2,}",
        )
    )


def projects_root(root: Path, profile: dict | None = None) -> Path:
    profile = load_profile() if profile is None else profile
    path = Path(profile.get("projects_root", str(root / "projects"))).expanduser()
    profile = profile_path()
    if not path.is_absolute() and profile is not None: path = profile.parent / path
    return path.resolve()


def instruction_paths(topic: str) -> list[Path]:
    path = profile_path()
    values = load_profile().get("instructions", {}).get(topic, [])
    if not isinstance(values, list) or not all(isinstance(x, str) and x for x in values):
        raise ValueError("Research instruction paths must be a string array")
    paths = [(path.parent / value).resolve() for value in values] if path else []
    if any(not p.is_file() for p in paths):
        raise ValueError("A configured private Research instruction is missing")
    return paths


def _hook_callback(name: str):
    hook = load_profile().get("hooks", {}).get(name)
    if hook is None:
        raise ValueError(f"Required project hook is not configured: {name}")
    if not isinstance(hook, dict) or not all(isinstance(hook.get(x), str) and hook[x] for x in ("module", "function")):
        raise ValueError("A local hook requires an explicit module path and function")
    path = Path(hook["module"]).expanduser().resolve()
    if not path.is_file():
        raise ValueError("Configured local hook module is missing")
    spec = importlib.util.spec_from_file_location("research_local_hook", path)
    if spec is None or spec.loader is None:
        raise ValueError("Cannot load the configured local hook")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    callback = getattr(module, hook["function"], None)
    if not callable(callback):
        raise ValueError("Configured local hook function is missing")
    return callback


def run_hook(name: str) -> int:
    callback = _hook_callback(name)
    return int(bool(callback()))


def hook_configured(name: str) -> bool:
    return name in load_profile().get("hooks", {})


def run_kernel_receipt_verifier(request: dict) -> dict:
    if not isinstance(request, dict):
        raise ValueError("Kernel receipt verifier requires a structured claim request")
    try:
        result = _hook_callback("kernel_receipt")(request)
    except TypeError as exc:
        raise ValueError(
            "Kernel receipt verifier must accept one structured claim request"
        ) from exc
    if not isinstance(result, dict):
        raise ValueError(
            "Kernel receipt verifier must return a structured verification result"
        )
    if result.get("schema_version") != 1 or result.get("verified") is not True:
        raise ValueError("Kernel receipt verifier did not verify the exact dependency contract")
    if result.get("assurance_mode") != "verification-only-signed-receipt":
        raise ValueError("Kernel receipt verifier must run in verification-only mode")
    exact = {
        "trust_contract": request.get("trust_contract"),
        "ledger_path": request.get("ledger", {}).get("path"),
        "ledger_sha256": request.get("ledger", {}).get("sha256"),
        "policy_sha256": request.get("policy_sha256"),
        "candidate_id": request.get("candidate_id"),
        "accepted_contract_sha256": request.get("accepted_contract_sha256"),
        "receipt_sha256": request.get("kernel_receipt", {}).get("sha256"),
        "theorem_map_sha256": request.get("theorem_map", {}).get("sha256"),
        "target_contract_sha256": request.get("target_contract_sha256"),
        "dependency_closure_sha256": request.get("dependency_closure_sha256"),
    }
    for field, expected in exact.items():
        if result.get(field) != expected:
            raise ValueError(f"Kernel receipt verifier result does not bind {field}")
    if not isinstance(result.get("verifier_id"), str) or not result["verifier_id"].strip():
        raise ValueError("Kernel receipt verifier did not identify the verifier")
    try:
        datetime.fromisoformat(str(result.get("verified_at", "")).replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Kernel receipt verifier returned an invalid verified_at") from exc
    return {
        "schema_version": 1,
        "verified": True,
        **exact,
        "assurance_mode": "verification-only-signed-receipt",
        "verifier_id": result["verifier_id"],
        "verified_at": result["verified_at"],
    }
