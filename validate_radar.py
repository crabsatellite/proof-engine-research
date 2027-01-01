"""Validate radar metadata and evidence-byte bindings, never mathematical truth.

This does not execute proofs, verify signed receipts, or certify novelty.
Legacy dated records are accepted as history, not automatically promoted.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys

import yaml
from research_config import (
    TRUST_CONTRACT,
    hook_configured,
    independent_review_policy,
    load_profile,
    post_deposit_sync_contracts,
    preformal_release_contracts,
    record_path,
    rescue_attempt_fingerprint,
    rescue_policy,
    run_kernel_receipt_verifier,
    run_hook,
)

_REVIEW_SEPARATION = {"separate-context", "separate-agent", "external-reviewer"}


def evidence_errors(ref: object, root: Path, label: str) -> list[str]:
    if not isinstance(ref, dict):
        return [f"{label}: expected an actual path/sha256 evidence record"]
    path_text, digest = ref.get("path"), ref.get("sha256")
    if not isinstance(path_text, str) or not path_text.strip():
        return [f"{label}: missing evidence path"]
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
        return [f"{label}: invalid SHA-256"]
    path = Path(path_text)
    if not path.is_absolute():
        path = root / path
    if not path.is_file():
        return [f"{label}: evidence file does not exist: {path}"]
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    return [] if actual == digest.lower() else [f"{label}: evidence bytes changed: {path}"]


def _canonical_sha256(value: object) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _pin(ref: object) -> object:
    if not isinstance(ref, dict):
        return ref
    return {"path": ref.get("path"), "sha256": ref.get("sha256")}


def contract_subject(value: object) -> object:
    """Copy subject data while removing only accepted-hash self-reference."""
    if isinstance(value, dict):
        return {
            key: contract_subject(item)
            for key, item in value.items()
            if key != "accepted_contract_sha256"
        }
    if isinstance(value, list):
        return [contract_subject(item) for item in value]
    return deepcopy(value)


def distinct_evidence_artifacts(
    left: object,
    right: object,
    root: Path | None = None,
) -> bool:
    if not isinstance(left, dict) or not isinstance(right, dict):
        return False
    left_digest = left.get("sha256")
    right_digest = right.get("sha256")
    if (
        not isinstance(left_digest, str)
        or not isinstance(right_digest, str)
        or not re.fullmatch(r"[0-9a-fA-F]{64}", left_digest)
        or not re.fullmatch(r"[0-9a-fA-F]{64}", right_digest)
        or left_digest.lower() == right_digest.lower()
    ):
        return False
    left_path = left.get("path")
    right_path = right.get("path")
    if (
        not isinstance(left_path, str)
        or not left_path.strip()
        or not isinstance(right_path, str)
        or not right_path.strip()
    ):
        return False

    def resolved(value: str) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = (root if root is not None else Path.cwd()) / path
        return path.resolve()

    left_resolved = resolved(left_path)
    right_resolved = resolved(right_path)
    if left_resolved == right_resolved:
        return False
    try:
        return not left_resolved.samefile(right_resolved)
    except OSError:
        return True


def _canonical_identity_id(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


MANUSCRIPT_REVIEW = "manuscript-review-v1"


def check_manuscript_review(report: object, subject_sha256: str) -> list[str]:
    """Validate a declared review sequence. No identity or mathematical judgment."""
    if not isinstance(report, dict) or report.get("protocol") != MANUSCRIPT_REVIEW:
        return ["unsupported manuscript review protocol"]
    if not isinstance(subject_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", subject_sha256):
        return ["expected a lowercase SHA-256 for the reviewed manuscript"]
    if report.get("subject_sha256") != subject_sha256:
        return ["report is for a different manuscript"]
    rows = report.get("rounds")
    if not isinstance(rows, list) or not rows:
        return ["review requires a nonempty sequence of rounds"]
    seen = set()
    ordinary = ["linear-reading", "evidence", "correctness", "exposition"]
    critical = {"correctness", "editorial", "reader", "source", "counterexample"}
    passed = []
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            return [f"round {idx+1} must be a mapping"]
        if row.get("subject_sha256") != subject_sha256:
            return [f"round {idx+1} is for a different manuscript"]
        for key in ("id", "observation", "locator", "reviewer"):
            val = row.get(key)
            if not isinstance(val, str) or not val.strip() or val.strip() != val:
                return [f"round {idx+1} needs a nonblank canonical {key}"]
        if row["id"] in seen:
            return ["duplicate round id"]
        seen.add(row["id"])
        if idx < len(ordinary):
            if row.get("kind") != ordinary[idx] or row.get("verdict") != "pass":
                return [f"round {idx+1} must pass {ordinary[idx]}"]
            continue
        stance = row.get("stance")
        if row.get("kind") != "challenge" or not isinstance(stance, str) or stance not in critical:
            return [f"round {idx+1} requires a recognized challenge perspective"]
        count = row.get("new_material_findings")
        if type(count) is not int or count != 0 or row.get("verdict") != "pass":
            return ["open finding or failed challenge; repair and start a fresh review"]
        passed.append(stance)
    if len(set(passed[-2:])) != 2:
        return ["the last two challenges must use distinct perspectives"]
    return []


def manuscript_evidence_errors(stage: dict, root: Path, key: str, required: bool) -> list[str]:
    """Preserve unstructured references at their old scope; inspect claimed rounds."""
    ref = stage.get("review_ledger")
    if not isinstance(ref, dict) or not isinstance(ref.get("path"), str):
        return ["missing review ledger"]
    try:
        data = _evidence_path(ref, root).read_bytes()
    except (ValueError, OSError):
        return ["cannot read review ledger"]
    if hashlib.sha256(data).hexdigest() != str(ref.get("sha256", "")).lower():
        return ["review ledger digest mismatch"]
    try:
        report = json.loads(data)
    except (ValueError, RecursionError):
        return ["invalid review JSON"] if required else []
    if required or (isinstance(report, dict) and
                    ("rounds" in report or report.get("protocol") == MANUSCRIPT_REVIEW)):
        item = stage.get(key)
        digest = item.get("sha256") if isinstance(item, dict) else None
        return check_manuscript_review(report, digest)
    return []





def accepted_contract_payload(entry: dict) -> dict:
    preformal = contract_subject(entry.get("preformal_release"))
    if isinstance(preformal, dict):
        # Public-deposit state is checked independently and may change after review.
        preformal.pop("publication", None)
    return {
        "candidate_id": entry.get("id"),
        "title": entry.get("title"),
        "preparation_actor_ids": contract_subject(
            entry.get("preparation_actor_ids")
        ),
        "source": contract_subject(entry.get("source")),
        "admission": contract_subject(entry.get("admission")),
        "prior_work_reassessment": contract_subject(
            entry.get("prior_work_reassessment")
        ),
        "preformal_claim": preformal,
        "closure_claim": contract_subject(entry.get("closure")),
    }


def accepted_contract_sha256(entry: dict) -> str:
    return _canonical_sha256(accepted_contract_payload(entry))


def target_contract_sha256(entry: dict) -> str:
    admission = entry.get("admission")
    closure = entry.get("closure")
    return _canonical_sha256({
        "candidate_id": entry.get("id"),
        "source": entry.get("source"),
        "problem_binding": (
            _pin(admission.get("problem_binding"))
            if isinstance(admission, dict)
            else None
        ),
        "target": closure.get("target") if isinstance(closure, dict) else None,
    })


def _planning_route(entry: dict) -> bool:
    admission = entry.get("admission")
    return (
        isinstance(admission, dict)
        and admission.get("decision") == "route-admitted"
    )


def _accepted_conclusion(entry: dict) -> bool:
    admission = entry.get("admission")
    closure = entry.get("closure")
    preformal = entry.get("preformal_release")
    return (
        (
            isinstance(admission, dict)
            and admission.get("decision") == "paper-ready"
            and admission.get("proof_status") == "complete"
        )
        or (
            isinstance(preformal, dict)
            and preformal.get("human_proof_complete") is True
        )
        or (
            isinstance(closure, dict)
            and closure.get("state") == "closed-saturated"
        )
    )


def _review_required(entry: dict) -> bool:
    return _planning_route(entry) or _accepted_conclusion(entry)


def _review_contract_matches(entry: dict, root: Path | None = None) -> bool:
    review = entry.get("independent_review")
    scope = review.get("scope") if isinstance(review, dict) else None
    artifact = review.get("reviewed_artifact") if isinstance(review, dict) else None
    report = review.get("report") if isinstance(review, dict) else None
    return (
        isinstance(review, dict)
        and review.get("state") == "passed"
        and review.get("verdict") == "pass"
        and review.get("reviewer_separation") in _REVIEW_SEPARATION
        and _canonical_identity_id(review.get("reviewer_id"))
        and isinstance(review.get("reviewer_role"), str)
        and bool(review["reviewer_role"].strip())
        and isinstance(entry.get("preparation_actor_ids"), list)
        and bool(entry["preparation_actor_ids"])
        and all(
            _canonical_identity_id(actor)
            for actor in entry["preparation_actor_ids"]
        )
        and len(set(entry["preparation_actor_ids"]))
        == len(entry["preparation_actor_ids"])
        and review.get("reviewer_id") not in entry["preparation_actor_ids"]
        and isinstance(scope, dict)
        and scope.get("mathematical_argument") is True
        and scope.get("claim_scope") is True
        and scope.get("kernel_correctness") is False
        and isinstance(artifact, dict)
        and review.get("reviewed_sha256") == artifact.get("sha256")
        and _pin(artifact) == _pin(accepted_review_artifact(entry))
        and isinstance(report, dict)
        and distinct_evidence_artifacts(artifact, report, root)
        and review.get("accepted_contract_sha256")
        == accepted_contract_sha256(entry)
    )


def accepted_review_artifact(entry: dict) -> object:
    """Select the exact artifact that represents the candidate's accepted stage."""
    admission = entry.get("admission")
    closure = entry.get("closure")
    preformal = entry.get("preformal_release")
    if (
        isinstance(closure, dict)
        and closure.get("state") == "closed-saturated"
    ):
        return closure.get("manuscript")
    if (
        isinstance(preformal, dict)
        and preformal.get("human_proof_complete") is True
    ):
        return preformal.get("manuscript")
    if (
        isinstance(admission, dict)
        and admission.get("decision") == "paper-ready"
    ):
        return admission.get("proof_artifact")
    if (
        isinstance(admission, dict)
        and admission.get("decision") == "route-admitted"
    ):
        return admission.get("route_assessment")
    return None


def preparation_actor_errors(entry: dict, label: str) -> list[str]:
    actors = entry.get("preparation_actor_ids")
    if (
        not isinstance(actors, list)
        or not actors
        or any(
            not _canonical_identity_id(actor)
            for actor in actors
        )
        or len(set(actors)) != len(actors)
    ):
        return [
            f"{label}: current accepted work requires unique preparation_actor_ids "
            "with no surrounding whitespace"
        ]
    return []


def independent_review_errors(
    review: object, entry: dict, root: Path, label: str
) -> list[str]:
    errors: list[str] = []
    if not isinstance(review, dict):
        return [f"{label}: missing evidence-bound independent review"]
    if review.get("state") != "passed" or review.get("verdict") != "pass":
        errors.append(f"{label}: independent review has not passed")
    if review.get("reviewer_separation") not in _REVIEW_SEPARATION:
        errors.append(f"{label}: missing independent reviewer separation")
    if not _canonical_identity_id(review.get("reviewer_id")):
        errors.append(f"{label}: reviewer_id must be nonempty and whitespace-canonical")
    if (
        not isinstance(review.get("reviewer_role"), str)
        or not review["reviewer_role"].strip()
    ):
        errors.append(f"{label}: missing reviewer_role")
    actors = entry.get("preparation_actor_ids")
    if (
        isinstance(actors, list)
        and review.get("reviewer_id") in actors
    ):
        errors.append(
            f"{label}: reviewer_id must differ from every preparation actor"
        )
    scope = review.get("scope")
    if not isinstance(scope, dict):
        errors.append(f"{label}: missing review scope")
    else:
        for field in ("mathematical_argument", "claim_scope"):
            if scope.get(field) is not True:
                errors.append(f"{label}: review scope must cover {field}")
        if scope.get("kernel_correctness") is not False:
            errors.append(
                f"{label}: independent review must not claim kernel correctness"
            )
    artifact = review.get("reviewed_artifact")
    errors.extend(evidence_errors(artifact, root, f"{label}.reviewed_artifact"))
    report = review.get("report")
    errors.extend(evidence_errors(report, root, f"{label}.report"))
    if (
        not isinstance(artifact, dict)
        or review.get("reviewed_sha256") != artifact.get("sha256")
    ):
        errors.append(f"{label}: review is not bound to the reviewed artifact hash")
    expected_artifact = accepted_review_artifact(entry)
    if _pin(artifact) != _pin(expected_artifact):
        errors.append(
            f"{label}: reviewed artifact does not match the accepted-stage artifact"
        )
    if not distinct_evidence_artifacts(artifact, report, root):
        errors.append(
            f"{label}: independent review report must be a distinct artifact"
        )
    if review.get("accepted_contract_sha256") != accepted_contract_sha256(entry):
        errors.append(f"{label}: accepted derivation changed after review")
    return errors


def trust_summary(
    data: object,
    *,
    profile_override: dict | None = None,
    root: Path | None = None,
) -> dict:
    profile = load_profile() if profile_override is None else profile_override
    selected_review = independent_review_policy(profile)
    if not isinstance(data, dict):
        return {
            "trust_contract": "invalid",
            "review_assurance": "unassessed",
            "kernel_correctness": "unassessed",
        }
    policy = data.get("policy", {})
    policy = policy if isinstance(policy, dict) else {}
    entries = data.get("candidates", [])
    entries = entries if isinstance(entries, list) else []
    current = policy.get("trust_contract") == TRUST_CONTRACT
    reviewable = [
        entry
        for entry in entries
        if isinstance(entry, dict) and _review_required(entry)
    ]
    planning = [
        entry
        for entry in entries
        if isinstance(entry, dict) and _planning_route(entry)
    ]
    conclusions = [
        entry
        for entry in entries
        if isinstance(entry, dict) and _accepted_conclusion(entry)
    ]
    kernel_claims = [
        entry
        for entry in entries
        if isinstance(entry, dict)
        and isinstance(entry.get("closure"), dict)
        and entry["closure"].get("kernel_only") is True
    ]
    if not current:
        review_assurance = "legacy-unassessed"
    elif not selected_review["enabled"]:
        review_assurance = "degraded-independent-review-opted-out"
    elif not reviewable:
        review_assurance = "independent-review-required-no-accepted-derivations"
    elif all(_review_contract_matches(entry, root) for entry in reviewable):
        review_assurance = "declared-independent-review-recorded"
    else:
        review_assurance = "independent-review-required"
    return {
        "trust_contract": TRUST_CONTRACT if current else "legacy",
        "strict_validation": True,
        "reviewed_planning_routes": sum(
            _review_contract_matches(entry, root) for entry in planning
        ),
        "planning_routes_open": len(planning),
        "accepted_conclusions": len(conclusions),
        "manuscript_review_requirement": (
            "ordered-rounds" if current and policy.get("manuscript_review_contract") == MANUSCRIPT_REVIEW
            else "reference-only"
        ),
        "review_assurance": review_assurance,
        "review_opt_out_reason": (
            selected_review.get("reason") if not selected_review["enabled"] else None
        ),
        "legacy_unassessed_records": 0 if current else len(entries),
        "kernel_claims": len(kernel_claims),
        "kernel_correctness": (
            "signed-receipt-verification-required"
            if kernel_claims
            else "not-claimed"
        ),
        "conclusion_assurance": (
            "kernel-receipt-required"
            if kernel_claims
            else "human-proof-only"
            if conclusions
            else "no-conclusion-claimed"
        ),
        "machine_conclusions_verified": 0,
        "mathematical_truth_assessed_by_metadata_validator": False,
    }


def _evidence_path(ref: dict, root: Path) -> Path:
    path = Path(ref["path"])
    return path if path.is_absolute() else root / path


def theorem_map_contract(
    entry: dict, root: Path, label: str
) -> tuple[list[str], dict | None]:
    errors: list[str] = []
    closure = entry.get("closure")
    if not isinstance(closure, dict):
        return [f"{label}: missing closure"], None
    target = closure.get("target")
    if not isinstance(target, str) or not target.strip():
        return [f"{label}: kernel closure requires an exact target"], None
    ref = closure.get("theorem_map")
    ref_errors = evidence_errors(ref, root, f"{label}.artifact")
    if ref_errors:
        return ref_errors, None
    path = _evidence_path(ref, root)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as exc:
        return [f"{label}: cannot read theorem map structure: {exc}"], None
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return [f"{label}: theorem map requires schema_version=1"], None
    if data.get("root_target") != target:
        errors.append(f"{label}: theorem map root target differs from closure target")
    expected_target_hash = target_contract_sha256(entry)
    if data.get("target_contract_sha256") != expected_target_hash:
        errors.append(f"{label}: theorem map target contract is stale")
    nodes = data.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        return errors + [f"{label}: theorem map requires dependency nodes"], None
    node_map: dict[str, dict] = {}
    edges: dict[str, list[str]] = {}
    normalized_nodes: list[dict] = []
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"{label}.nodes[{index}]: expected mapping")
            continue
        nid = node.get("id")
        if not isinstance(nid, str) or not nid.strip() or nid in node_map:
            errors.append(f"{label}.nodes[{index}]: invalid or duplicate id")
            continue
        node_map[nid] = node
        if node.get("status") != "kernel-verified":
            errors.append(f"{label}.{nid}: dependency is not kernel-verified")
        deps = node.get("depends_on")
        if (
            not isinstance(deps, list)
            or any(not isinstance(dep, str) or not dep for dep in deps)
            or len(set(deps)) != len(deps)
        ):
            errors.append(f"{label}.{nid}: invalid dependency list")
            deps = []
        edges[nid] = deps
        receipt = node.get("producer_receipt")
        errors.extend(
            evidence_errors(receipt, root, f"{label}.{nid}.producer_receipt")
        )
        normalized_nodes.append({
            "id": nid,
            "status": node.get("status"),
            "depends_on": sorted(deps),
            "producer_receipt": _pin(receipt),
        })
    for nid in node_map:
        for dep in edges.get(nid, []):
            if dep not in node_map:
                errors.append(f"{label}.{nid}: missing dependency node {dep}")
    visiting: set[str] = set()
    done: set[str] = set()

    def visit(nid: str) -> None:
        if nid in visiting:
            errors.append(f"{label}: dependency cycle at {nid}")
            return
        if nid in done or nid not in node_map:
            return
        visiting.add(nid)
        for dep in edges.get(nid, []):
            visit(dep)
        visiting.remove(nid)
        done.add(nid)

    root_node = data.get("root_node")
    reachable: set[str] = set()
    if root_node not in node_map:
        errors.append(f"{label}: missing root dependency node")
    else:
        pending = [root_node]
        while pending:
            nid = pending.pop()
            if nid in reachable or nid not in node_map:
                continue
            reachable.add(nid)
            pending.extend(edges.get(nid, []))
        orphaned = sorted(set(node_map) - reachable)
        if orphaned:
            errors.append(
                f"{label}: theorem map contains nodes outside the root dependency "
                f"closure: {', '.join(orphaned)}"
            )
        if _pin(node_map[root_node].get("producer_receipt")) != _pin(
            closure.get("kernel_receipt")
        ):
            errors.append(
                f"{label}: root producer receipt differs from closure receipt"
            )
    for nid in node_map:
        visit(nid)
    normalized_by_id = {
        node["id"]: node for node in normalized_nodes if node["id"] in node_map
    }
    dependency_hash = _canonical_sha256(
        sorted(
            (
                normalized_by_id[nid]
                for nid in reachable
                if nid in normalized_by_id
            ),
            key=lambda node: node["id"],
        )
    )
    if data.get("dependency_closure_sha256") != dependency_hash:
        errors.append(f"{label}: dependency closure hash is stale")
    assembly = data.get("assembly")
    if not isinstance(assembly, dict):
        errors.append(f"{label}: missing final mechanical assembly")
    else:
        expected = {
            "state": "complete",
            "mode": "mechanical",
            "root_node": root_node,
            "endpoint": target,
        }
        for field, value in expected.items():
            if assembly.get(field) != value:
                errors.append(
                    f"{label}: final assembly requires {field}={value}"
                )
    return errors, {
        "target_contract_sha256": expected_target_hash,
        "dependency_closure_sha256": dependency_hash,
    }


def kernel_verification_requests(
    data: dict, ledger_path: Path
) -> tuple[list[str], list[dict]]:
    errors: list[str] = []
    requests: list[dict] = []
    root = ledger_path.resolve().parent
    ledger = {
        "path": str(ledger_path.resolve()),
        "sha256": hashlib.sha256(ledger_path.read_bytes()).hexdigest(),
    }
    policy = data.get("policy", {})
    for entry in data.get("candidates", []):
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("closure"), dict)
            or entry["closure"].get("kernel_only") is not True
        ):
            continue
        cid = str(entry.get("id", "unknown"))
        closure = entry["closure"]
        if closure.get("state") != "closed-saturated" or not _accepted_conclusion(
            entry
        ):
            errors.append(
                f"{cid}: kernel_only requires an accepted closed-saturated conclusion"
            )
            continue
        map_errors, map_contract = theorem_map_contract(
            entry, root, f"{cid}.theorem_map"
        )
        errors.extend(map_errors)
        if map_errors or map_contract is None:
            continue
        requests.append({
            "schema_version": 1,
            "trust_contract": TRUST_CONTRACT,
            "ledger": ledger,
            "policy_sha256": _canonical_sha256(policy),
            "candidate_id": cid,
            "accepted_contract_sha256": accepted_contract_sha256(entry),
            "kernel_receipt": _pin(closure.get("kernel_receipt")),
            "theorem_map": _pin(closure.get("theorem_map")),
            **map_contract,
        })
    return errors, requests


def enforce_kernel_receipts(
    data: dict,
    ledger_path: Path,
    trust: dict,
    errors: list[str],
) -> None:
    if errors:
        return
    if trust.get("trust_contract") != TRUST_CONTRACT or not trust.get(
        "kernel_claims"
    ):
        return
    request_errors, requests = kernel_verification_requests(data, ledger_path)
    errors.extend(request_errors)
    if request_errors:
        return
    if not hook_configured("kernel_receipt"):
        errors.append(
            "Current kernel claims require a configured signed-receipt verifier"
        )
        return
    verified: list[dict] = []
    for request in requests:
        try:
            verified.append(run_kernel_receipt_verifier(request))
        except ValueError as exc:
            errors.append(
                f"{request['candidate_id']}: kernel receipt verification failed: {exc}"
            )
    if len(verified) == trust["kernel_claims"] and not errors:
        trust["kernel_correctness"] = (
            "verified-by-configured-signed-receipt-hook"
        )
        trust["conclusion_assurance"] = "kernel-machine-evidence-verified"
        trust["machine_conclusions_verified"] = len(verified)
        trust["kernel_receipt_verifications"] = verified


def rescue_record_errors(
    entry: dict,
    root: Path,
    label: str,
    max_attempts: int,
) -> list[str]:
    attempts = entry.get("rescue_attempts")
    if attempts is None:
        return []
    errors: list[str] = []
    if not isinstance(attempts, list):
        return [f"{label}: rescue_attempts must be a list"]
    seen: dict[tuple[str, str, str], str] = {}
    previous_attempt: dict | None = None
    digest_fields = (
        "original_accepted_contract_sha256",
        "target_contract_sha256",
        "failed_input_sha256",
        "error_sha256",
        "output_sha256",
        "repair_delta_sha256",
        "repaired_input_sha256",
        "failing_check_contract_sha256",
        "next_check_contract_sha256",
        "attempt_fingerprint",
    )
    for index, attempt in enumerate(attempts):
        item = f"{label}.rescue[{index + 1}]"
        if not isinstance(attempt, dict):
            errors.append(f"{item}: expected mapping")
            continue
        cycle = attempt.get("rescue_cycle")
        cycle_attempt = attempt.get("attempt")
        if (
            attempt.get("schema_version") != 1
            or type(cycle) is not int
            or cycle < 1
            or type(cycle_attempt) is not int
            or cycle_attempt < 1
        ):
            errors.append(f"{item}: invalid schema or rescue-cycle sequence")
        if type(cycle_attempt) is int and cycle_attempt > max_attempts:
            errors.append(f"{item}: exceeds configured local rescue bound")
        previous_fingerprint = attempt.get("previous_attempt_fingerprint")
        replan_reason = attempt.get("replan_reason")
        if previous_attempt is None:
            if cycle != 1 or cycle_attempt != 1:
                errors.append(f"{item}: rescue ledger must begin at cycle 1 attempt 1")
            if previous_fingerprint is not None or replan_reason is not None:
                errors.append(f"{item}: first rescue attempt cannot have a predecessor")
        else:
            if previous_fingerprint != previous_attempt.get("attempt_fingerprint"):
                errors.append(f"{item}: previous attempt fingerprint mismatch")
            if attempt.get("failed_input_sha256") != previous_attempt.get(
                "repaired_input_sha256"
            ):
                errors.append(
                    f"{item}: failed input must equal the preceding repaired input"
                )
            previous_cycle = previous_attempt.get("rescue_cycle")
            previous_cycle_attempt = previous_attempt.get("attempt")
            if cycle == previous_cycle:
                if (
                    type(previous_cycle_attempt) is not int
                    or cycle_attempt != previous_cycle_attempt + 1
                ):
                    errors.append(f"{item}: invalid attempt sequence within rescue cycle")
                if replan_reason is not None:
                    errors.append(f"{item}: replan_reason requires a new rescue cycle")
                if attempt.get(
                    "failing_check_contract_sha256"
                ) != previous_attempt.get("next_check_contract_sha256"):
                    errors.append(
                        f"{item}: next check contract does not continue the prior attempt"
                    )
            elif (
                type(previous_cycle) is int
                and cycle == previous_cycle + 1
                and cycle_attempt == 1
            ):
                if not isinstance(replan_reason, str) or not replan_reason.strip():
                    errors.append(
                        f"{item}: a new rescue cycle requires a replan_reason"
                    )
            else:
                errors.append(f"{item}: invalid transition between rescue cycles")
        if attempt.get("candidate_id") != entry.get("id"):
            errors.append(f"{item}: candidate identity mismatch")
        if attempt.get("state") != "OPEN":
            errors.append(f"{item}: rescue state must remain OPEN")
        if attempt.get("failure_class") not in {
            "mathematical-failure",
            "contract-error",
            "tool-state-failure",
        }:
            errors.append(f"{item}: invalid failure class")
        for field in digest_fields:
            if not isinstance(attempt.get(field), str) or not re.fullmatch(
                r"[0-9a-fA-F]{64}", attempt[field]
            ):
                errors.append(f"{item}: invalid {field}")
        for field in ("failing_check", "repair_delta", "next_smallest_check"):
            if not isinstance(attempt.get(field), str) or not attempt[field].strip():
                errors.append(f"{item}: missing {field}")
        if isinstance(attempt.get("repair_delta"), str):
            expected_delta_sha256 = hashlib.sha256(
                attempt["repair_delta"].strip().encode("utf-8")
            ).hexdigest()
            if attempt.get("repair_delta_sha256") != expected_delta_sha256:
                errors.append(f"{item}: repair delta hash does not match its text")
        for text_field, hash_field in (
            ("failing_check", "failing_check_contract_sha256"),
            ("next_smallest_check", "next_check_contract_sha256"),
        ):
            if isinstance(attempt.get(text_field), str):
                expected = hashlib.sha256(
                    attempt[text_field].strip().encode("utf-8")
                ).hexdigest()
                if attempt.get(hash_field) != expected:
                    errors.append(f"{item}: {hash_field} does not match its check")
        if attempt.get("failed_input_sha256") == attempt.get(
            "repaired_input_sha256"
        ):
            errors.append(f"{item}: unchanged failed input cannot be retried")
        preserved = attempt.get("preserved_receipts")
        if not isinstance(preserved, list):
            errors.append(f"{item}: preserved_receipts must be a list")
        else:
            for receipt_index, receipt in enumerate(preserved):
                errors.extend(
                    evidence_errors(
                        receipt, root, f"{item}.preserved_receipts[{receipt_index}]"
                    )
                )
        drift = attempt.get("source_dependency_drift")
        if not isinstance(drift, list) or any(
            not isinstance(value, str) or not value.strip() for value in drift
        ):
            errors.append(f"{item}: source_dependency_drift must be a string list")
            drift = []
        if drift and (
            entry.get("independent_review") is not None
            or _accepted_conclusion(entry)
        ):
            errors.append(
                f"{item}: source/dependency drift invalidates review and conclusion; keep OPEN"
            )
        if not drift:
            if attempt.get(
                "original_accepted_contract_sha256"
            ) != accepted_contract_sha256(entry):
                errors.append(f"{item}: original accepted contract does not match")
            if attempt.get("target_contract_sha256") != target_contract_sha256(
                entry
            ):
                errors.append(f"{item}: target contract does not match")
        key = (
            str(attempt.get("failing_check_contract_sha256")),
            str(attempt.get("failed_input_sha256")),
            str(attempt.get("error_sha256")),
        )
        delta = str(attempt.get("repair_delta_sha256"))
        if key in seen and seen[key] == delta:
            errors.append(f"{item}: unchanged failed attempt repeated")
        seen[key] = delta
        fingerprint = rescue_attempt_fingerprint(attempt)
        if attempt.get("attempt_fingerprint") != fingerprint:
            errors.append(f"{item}: rescue attempt fingerprint is stale")
        fixed_safety = {
            "preserve_valid_results": True,
            "return_to_original_task": True,
            "goal_change_allowed": False,
            "validation_disable_allowed": False,
        }
        for field, expected in fixed_safety.items():
            if attempt.get(field) is not expected:
                errors.append(
                    f"{item}: rescue safety requires {field}={expected}"
                )
        if attempt.get("max_local_attempts") != max_attempts:
            errors.append(f"{item}: local rescue bound differs from policy")
        expected_bound_action = (
            "Keep the candidate OPEN; explicitly replan and start the next "
            "rescue_cycle if further authorized work is warranted."
        )
        if attempt.get("bound_action") != expected_bound_action:
            errors.append(f"{item}: missing OPEN replan path at the local bound")
        previous_attempt = attempt
    return errors


def validate(
    data: object,
    root: Path,
    *,
    profile_override: dict | None = None,
) -> tuple[list[str], int]:
    errors: list[str] = []
    legacy_count = 0
    if not isinstance(data, dict):
        return ["Expected a YAML mapping"], 0
    profile = load_profile() if profile_override is None else profile_override
    selected_review = independent_review_policy(profile)
    selected_rescue = rescue_policy(profile)
    release_contracts = preformal_release_contracts(profile)
    sync_contracts = post_deposit_sync_contracts(profile)
    expected_project = profile.get("project_name", "proof-engine-research")
    candidate_pattern = profile.get(
        "candidate_id_pattern", r"[A-Za-z0-9][A-Za-z0-9_.-]+"
    )
    policy = data.get("policy", {})
    if not isinstance(policy, dict):
        errors.append("policy must be a mapping")
        policy = {}
    selected_trust_contract = policy.get("trust_contract")
    if selected_trust_contract not in {None, TRUST_CONTRACT}:
        errors.append("policy.trust_contract is not supported")
    current_trust_contract = selected_trust_contract == TRUST_CONTRACT
    manuscript_contract = policy.get("manuscript_review_contract")
    if manuscript_contract not in (None, MANUSCRIPT_REVIEW):
        errors.append("unsupported manuscript_review_contract")
    if manuscript_contract is not None and not current_trust_contract:
        errors.append("manuscript review requires the current trust contract")
    first_stop_protocol = policy.get("first_stop_protocol")
    first_stop_known = (
        first_stop_protocol == "draft-mechanism-v1"
        or (
            isinstance(first_stop_protocol, str)
            and first_stop_protocol in release_contracts
        )
    )
    if first_stop_protocol is not None and not first_stop_known:
        errors.append("policy.first_stop_protocol is not a configured protocol")
    selected_sync_protocol = policy.get("post_deposit_sync_protocol")
    selected_sync_known = (
        isinstance(selected_sync_protocol, str)
        and selected_sync_protocol in sync_contracts
    )
    if selected_sync_protocol is not None and not selected_sync_known:
        errors.append(
            "policy.post_deposit_sync_protocol is not a configured protocol"
        )
    if data.get("project") != expected_project:
        errors.append("project must match the selected Research identity")
    entries = data.get("candidates")
    vocabulary = data.get("status_vocabulary")
    if not isinstance(entries, list) or not isinstance(vocabulary, dict):
        return errors + ["candidates must be a list; status_vocabulary must be a mapping"], 0
    ids: set[str] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            errors.append(f"candidate[{index}]: expected a mapping")
            continue
        cid = entry.get("id", f"candidate[{index}]")
        if not isinstance(cid, str) or not re.fullmatch(candidate_pattern, cid):
            errors.append(f"candidate[{index}]: invalid id")
            continue
        if cid in ids:
            errors.append(f"{cid}: duplicate id")
        ids.add(cid)
        for field in ("slug", "title", "investigated_at"):
            if not entry.get(field):
                errors.append(f"{cid}: missing {field}")
        if entry.get("status") not in vocabulary:
            errors.append(f"{cid}: unknown status")
        if not isinstance(entry.get("source"), dict) or not entry["source"]:
            errors.append(f"{cid}: missing source record")

        admission = entry.get("admission")
        if admission is None:
            legacy_count += 1
        elif not isinstance(admission, dict):
            errors.append(f"{cid}: admission must be a mapping")
        else:
            protocol = admission.get("protocol")
            if protocol not in {"immediate-harvest-v1", "route-confidence-v2"}:
                errors.append(f"{cid}: unknown admission protocol")
            try:
                date.fromisoformat(str(admission.get("checked_at", "")))
            except ValueError:
                errors.append(f"{cid}: invalid admission checked_at")
            decision = admission.get("decision")
            if decision not in {"not-admitted", "route-admitted", "paper-ready"}:
                errors.append(f"{cid}: invalid admission decision")
            if admission.get("source_status") not in {
                "unverified", "resolved", "claim-pending", "bounded-no-solution-found"
            }:
                errors.append(f"{cid}: invalid source_status")
            if admission.get("proof_status") not in {"incomplete", "complete"}:
                errors.append(f"{cid}: invalid proof_status")
            if decision == "not-admitted" and not admission.get("reason"):
                errors.append(f"{cid}: missing non-admission reason")
            if decision == "route-admitted":
                if protocol != "route-confidence-v2":
                    errors.append(f"{cid}: route admission requires route-confidence-v2")
                confidence = admission.get("route_confidence")
                override = admission.get("value_override")
                if override is not None:
                    authority = policy.get("cold_queue_value_authority", {})
                    if (not isinstance(override, dict) or not isinstance(authority, dict)
                            or not authority.get("user_instruction")
                            or not authority.get("id")
                            or override.get("authority_id") != authority.get("id")
                            or not override.get("scope")
                            or override.get("scope") != authority.get("scope")):
                        errors.append(f"{cid}: value override requires the scoped author authority")
                    for field in ("mechanism_basis", "stop_trigger"):
                        if (not isinstance(override, dict)
                                or not isinstance(override.get(field), str)
                                or not override[field].strip()):
                            errors.append(f"{cid}: value override missing {field}")
                    if confidence is not None and (isinstance(confidence, bool)
                            or not isinstance(confidence, (int, float))
                            or not 0 <= confidence <= 1):
                        errors.append(f"{cid}: optional value-route confidence must be between 0 and 1")
                else:
                    minimum = policy.get(
                        "minimum_route_confidence",
                        profile.get("minimum_route_confidence"),
                    )
                    if minimum is not None and (isinstance(minimum, bool) or not isinstance(minimum, (int, float)) or not 0 <= minimum <= 1):
                        errors.append(f"{cid}: configured confidence threshold must be between 0 and 1")
                    elif (confidence is not None or minimum is not None) and (isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not (minimum or 0) <= confidence <= 1):
                        errors.append(f"{cid}: route confidence does not satisfy the selected project policy")
                if admission.get("source_status") != "bounded-no-solution-found":
                    errors.append(f"{cid}: unresolved/uncleared prior work blocks route admission")
                for field in ("confidence_basis", "paper_value", "falsification_test"):
                    if not isinstance(admission.get(field), str) or not admission[field].strip():
                        errors.append(f"{cid}: missing substantive {field}")
                obligations = admission.get("unproved_obligations")
                if (not isinstance(obligations, list)
                        or any(not isinstance(item, str) or not item.strip() for item in obligations)
                        or (admission.get("proof_status") == "incomplete" and not obligations)):
                    errors.append(f"{cid}: incomplete route requires explicit unproved obligations")
                for field in ("source_audit", "problem_binding", "route_assessment"):
                    errors.extend(evidence_errors(admission.get(field), root, f"{cid}.{field}"))
                project = admission.get("paper_project")
                if not isinstance(project, str) or not project.strip() or not (root / project).is_dir():
                    errors.append(f"{cid}: admitted route requires its existing canonical project")
                if str(entry.get("status", "")).startswith("closed-"):
                    errors.append(f"{cid}: route admission alone cannot assert closure")
            if decision == "paper-ready":
                if admission.get("proof_status") != "complete":
                    errors.append(f"{cid}: paper-ready requires a complete proof")
                if admission.get("source_status") != "bounded-no-solution-found":
                    errors.append(f"{cid}: unresolved/uncleared prior work blocks promotion")
                if not admission.get("paper_value"):
                    errors.append(f"{cid}: missing substantive paper-value judgment")
                for field in ("source_audit", "problem_binding", "proof_artifact"):
                    errors.extend(evidence_errors(admission.get(field), root, f"{cid}.{field}"))
                project = admission.get("paper_project")
                if project and not (root / project).is_dir():
                    errors.append(f"{cid}: paper_project is not an existing directory")

        if entry.get("status") == "paper-ready" and (
            not isinstance(admission, dict) or admission.get("decision") != "paper-ready"
        ):
            errors.append(f"{cid}: paper-ready status requires admission evidence")
        if entry.get("status") == "route-admitted" and (
            not isinstance(admission, dict) or admission.get("decision") != "route-admitted"
        ):
            errors.append(f"{cid}: route-admitted status requires route admission evidence")
        handoff = entry.get("draft_handoff", {})
        if not isinstance(handoff, dict):
            errors.append(f"{cid}: draft_handoff must be a mapping")
        elif entry.get("status") == "draft-awaiting-confirmation":
            if not isinstance(admission, dict) or admission.get("decision") != "paper-ready":
                errors.append(f"{cid}: draft handoff requires paper-ready admission")
            if handoff.get("state") != "awaiting-user-confirmation":
                errors.append(f"{cid}: invalid first-stop state")
            for field in ("formalization_started", "postdraft_review_started"):
                if handoff.get(field) is not False:
                    errors.append(f"{cid}: first draft stop requires {field}=false")
            if handoff.get("confirmation") is not None:
                errors.append(f"{cid}: awaiting-confirmation cannot claim user confirmation")
            project = handoff.get("paper_project")
            if not isinstance(project, str) or not (root / project).is_dir():
                errors.append(f"{cid}: first stop requires an existing internal project")
            for field in ("manuscript", "pdf", "infrastructure_config"):
                errors.extend(evidence_errors(handoff.get(field), root, f"{cid}.draft.{field}"))
            required = (
                first_stop_known
                and cid not in policy.get("legacy_draft_handoffs", [])
            )
            if required and handoff.get("protocol") != "draft-mechanism-v1":
                errors.append(f"{cid}: renewed first stop requires draft-mechanism-v1")
            if required or "protocol" in handoff:
                if handoff.get("protocol") != "draft-mechanism-v1":
                    errors.append(f"{cid}: unknown draft handoff protocol")
                assessment = handoff.get("mechanism_assessment")
                if not isinstance(assessment, dict):
                    errors.append(f"{cid}: missing postdraft mechanism assessment")
                else:
                    if assessment.get("state") != "completed":
                        errors.append(f"{cid}: mechanism assessment not completed")
                    verdict = assessment.get("verdict")
                    if verdict not in {"expanded", "retain-scope"}:
                        errors.append(f"{cid}: invalid mechanism verdict")
                    iterations = assessment.get("iterations")
                    if type(iterations) is not int or iterations < 1:
                        errors.append(f"{cid}: assessment requires a positive iteration count")
                    for field in ("evidence", "final_manuscript"):
                        errors.extend(evidence_errors(assessment.get(field), root,
                                                      f"{cid}.mechanism.{field}"))
                    if assessment.get("final_manuscript") != handoff.get("manuscript"):
                        errors.append(f"{cid}: assessment is not bound to this handoff manuscript")
                    boundary = assessment.get("scope_boundary")
                    if not isinstance(boundary, str) or not boundary.strip():
                        errors.append(f"{cid}: missing reasoned scope boundary")
                    integrated = assessment.get("integrated_extensions")
                    if (not isinstance(integrated, list)
                            or any(not isinstance(v, str) or not v.strip() for v in integrated)
                            or (verdict == "expanded" and not integrated)):
                        errors.append(f"{cid}: expanded verdict requires integrated results")
                    if assessment.get("remaining_direct_extensions") != []:
                        errors.append(f"{cid}: directly reachable extensions remain before handoff")
        preformal = entry.get("preformal_release")
        if entry.get("status") == "preprint-unformalized" and not isinstance(preformal, dict):
            errors.append(f"{cid}: preprint-unformalized requires its audit/deposit record")
        if preformal is not None:
            if not isinstance(preformal, dict):
                errors.append(f"{cid}: preformal_release must be a mapping")
            else:
                release_protocol = preformal.get("protocol")
                release_contract = (
                    release_contracts.get(release_protocol)
                    if isinstance(release_protocol, str)
                    else None
                )
                if release_contract is None:
                    errors.append(f"{cid}: unknown preformal release protocol")
                if preformal.get("decision") != "GO" or preformal.get("human_proof_complete") is not True:
                    errors.append(f"{cid}: preformal release requires complete human-proof audit GO")
                if preformal.get("kernel_only") is not False:
                    errors.append(f"{cid}: preformal release cannot claim kernel-only")
                if preformal.get("formalization_status") not in {"not-started", "in-progress"}:
                    errors.append(f"{cid}: invalid preformal verification status")
                if preformal.get("promotion") != "deferred" or not preformal.get("authorization"):
                    errors.append(f"{cid}: restrained release requires deferred promotion and explicit authority")
                if not isinstance(admission, dict) or admission.get("decision") != "paper-ready":
                    errors.append(f"{cid}: route confidence alone cannot authorize a preformal V1")
                for field in ("manuscript", "pdf", "metadata", "review_ledger", "comparison_audit", "mechanism_assessment"):
                    errors.extend(evidence_errors(preformal.get(field), root, f"{cid}.preformal.{field}"))
                if current_trust_contract:
                    errors.extend(f"{cid}.preformal.review_ledger: {error}" for error in
                                  manuscript_evidence_errors(preformal, root, "pdf", manuscript_contract is not None))
                if entry.get("status") == "preprint-unformalized":
                    published = preformal.get("publication")
                    if not isinstance(published, dict):
                        errors.append(f"{cid}: missing actual publication evidence")
                    else:
                        if published.get("state") != "published-and-publicly-byte-verified":
                            errors.append(f"{cid}: a draft or upload is not a verified public release")
                        if release_contract is not None:
                            if not re.fullmatch(
                                release_contract["platform_pattern"],
                                str(published.get("platform", "")),
                            ):
                                errors.append(
                                    f"{cid}: publication platform does not satisfy the selected contract"
                                )
                            if not re.fullmatch(
                                release_contract["url_pattern"],
                                str(published.get("url", "")),
                            ):
                                errors.append(
                                    f"{cid}: public record URL does not satisfy the selected contract"
                                )
                            for field, pattern in release_contract[
                                "identifier_patterns"
                            ].items():
                                if not re.fullmatch(
                                    pattern, str(published.get(field, ""))
                                ):
                                    errors.append(
                                        f"{cid}: missing or invalid configured publication identifier {field}"
                                    )
                        if published.get("public_retrieval_authenticated") is not False:
                            errors.append(f"{cid}: public byte verification must be anonymous")
                        if published.get("public_sha256") != preformal.get("pdf", {}).get("sha256"):
                            errors.append(f"{cid}: public PDF differs from reviewed PDF")
                        errors.extend(evidence_errors(published.get("receipt"), root, f"{cid}.publication.receipt"))
        reassessment = entry.get("prior_work_reassessment")
        if reassessment is not None:
            if not isinstance(reassessment, dict):
                errors.append(f"{cid}: prior_work_reassessment must be a mapping")
            else:
                if reassessment.get("protocol") != "residual-value-v1":
                    errors.append(f"{cid}: unknown residual-value protocol")
                residual_decision = reassessment.get("decision")
                if residual_decision not in {"retain-standalone", "merge-existing", "withdraw-local", "hold"}:
                    errors.append(f"{cid}: invalid residual-value decision")
                if not reassessment.get("prior_baseline") or not reassessment.get("counterfactual"):
                    errors.append(f"{cid}: residual-value review needs baseline and counterfactual")
                if residual_decision != "retain-standalone":
                    if reassessment.get("publication_eligible") is not False:
                        errors.append(f"{cid}: unresolved or withdrawn residual value must block publication")
                    historical_publication = (isinstance(preformal, dict)
                        and preformal.get("publication", {}).get("state") == "published-and-publicly-byte-verified")
                    if not historical_publication and (
                        isinstance(preformal, dict) or
                        (isinstance(admission, dict) and admission.get("decision") != "not-admitted")
                    ):
                        errors.append(f"{cid}: residual-value hold/exit cannot retain active admission or release GO")
                if "evidence" in reassessment:
                    errors.extend(evidence_errors(reassessment["evidence"], root, f"{cid}.residual-value.evidence"))
        sync = entry.get("post_deposit_sync")
        require_sync = (
            entry.get("status") == "preprint-unformalized"
            and selected_sync_known
        )
        if require_sync and not isinstance(sync, dict):
            errors.append(
                f"{cid}: current preformal closeout requires the configured synchronization state"
            )
        if sync is not None:
            if not isinstance(sync, dict):
                errors.append(f"{cid}: post_deposit_sync must be a mapping")
            else:
                sync_protocol = sync.get("protocol")
                sync_contract = (
                    sync_contracts.get(sync_protocol)
                    if isinstance(sync_protocol, str)
                    else None
                )
                if sync_contract is None:
                    errors.append(f"{cid}: unknown post-deposit synchronization protocol")
                if require_sync and sync_protocol != selected_sync_protocol:
                    errors.append(
                        f"{cid}: post-deposit synchronization does not use the selected protocol"
                    )
                if sync.get("state") not in {"sync-pending", "complete"}:
                    errors.append(f"{cid}: invalid post-deposit synchronization state")
                if sync_contract is not None:
                    for field in sync_contract["required_fields"]:
                        if not isinstance(sync.get(field), str) or not sync[field].strip():
                            errors.append(f"{cid}: missing configured synchronization field {field}")
                if sync.get("state") == "complete":
                    if sync_contract is not None:
                        for field, expected in sync_contract["completion_values"].items():
                            if sync.get(field) != expected:
                                errors.append(
                                    f"{cid}: synchronization completion requires {field}={expected}"
                                )
                    errors.extend(evidence_errors(sync.get("receipt"), root, f"{cid}.post_deposit_sync.receipt"))
        closure = entry.get("closure", {})
        if not isinstance(closure, dict):
            errors.append(f"{cid}: closure must be a mapping")
            continue
        if entry.get("status") == "closed-saturated" and closure.get("state") != "closed-saturated":
            errors.append(f"{cid}: closed-saturated requires explicit closure evidence")
        if (
            current_trust_contract
            and closure.get("kernel_only") is True
            and (
                closure.get("state") != "closed-saturated"
                or not _accepted_conclusion(entry)
            )
        ):
            errors.append(
                f"{cid}: kernel_only requires an accepted closed-saturated conclusion"
            )
        if closure.get("state") == "closed-saturated":
            if not isinstance(admission, dict) or admission.get("decision") != "paper-ready":
                errors.append(f"{cid}: closed-saturated requires admission evidence")
            for field in ("mathematics_saturated", "review_saturated", "kernel_only", "source_endpoint_bound"):
                if closure.get(field) is not True:
                    errors.append(f"{cid}: closure requires {field}")
            for field in ("manuscript", "theorem_map", "kernel_receipt", "mathematical_saturation", "review_ledger"):
                errors.extend(evidence_errors(closure.get(field), root, f"{cid}.{field}"))
            if current_trust_contract:
                errors.extend(f"{cid}.closure.review_ledger: {error}" for error in
                              manuscript_evidence_errors(closure, root, "manuscript", manuscript_contract is not None))
            if current_trust_contract and closure.get("kernel_only") is True:
                theorem_errors, _ = theorem_map_contract(
                    entry, root, f"{cid}.theorem_map"
                )
                errors.extend(theorem_errors)
        if current_trust_contract and _review_required(entry):
            errors.extend(preparation_actor_errors(entry, cid))
            review = entry.get("independent_review")
            if selected_review["enabled"] or review is not None:
                errors.extend(
                    independent_review_errors(
                        review, entry, root, f"{cid}.independent_review"
                    )
                )
        errors.extend(
            rescue_record_errors(
                entry,
                root,
                cid,
                selected_rescue["max_local_attempts"],
            )
        )

    active = policy.get("active_hunt")
    if active is not None and active not in ids:
        errors.append("policy.active_hunt references a missing candidate")
    recheck = policy.get("unified_novelty_recheck")
    if recheck is not None:
        errors.extend(evidence_errors(recheck, root, 'policy.unified_novelty_recheck'))
    return errors, legacy_count


def self_test(root: Path) -> None:
    """Synthetic metadata checks; the fixture makes no mathematical assertion."""
    configured_validate = validate

    def check(data: object, selected_root: Path) -> tuple[list[str], int]:
        # Synthetic package checks always exercise provider-neutral defaults.
        return configured_validate(data, selected_root, profile_override={})

    own_path = Path(__file__).resolve()
    ref = {"path": str(own_path), "sha256": hashlib.sha256(own_path.read_bytes()).hexdigest()}
    report_path = own_path.with_name("research_config.py")
    report_ref = {
        "path": str(report_path),
        "sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
    }
    base = {
        "project": "proof-engine-research",
        "status_vocabulary": {"watch": "history", "closed-saturated": "final"},
        "candidates": [{"id": "fixture-20000101-001", "slug": "fixture", "title": "Synthetic metadata fixture",
                        "status": "watch", "investigated_at": "2000-01-01", "source": {"fixture": True}}],
    }
    assert not check(base, root)[0]
    good = deepcopy(base)
    good["candidates"][0]["preparation_actor_ids"] = [
        "synthetic-preparation-actor"
    ]
    good["candidates"][0]["admission"] = {
        "protocol": "immediate-harvest-v1", "decision": "paper-ready", "checked_at": "2000-01-01",
        "source_status": "bounded-no-solution-found", "proof_status": "complete", "paper_value": "fixture only",
        "source_audit": ref, "problem_binding": ref, "proof_artifact": ref,
    }
    assert not check(good, root)[0]
    checked = 2
    strict = deepcopy(good)
    strict["policy"] = {"trust_contract": TRUST_CONTRACT}
    assert check(strict, root)[0]
    checked += 1
    strict["candidates"][0]["independent_review"] = {
        "state": "passed",
        "verdict": "pass",
        "reviewer_separation": "separate-context",
        "reviewer_id": "synthetic-reviewer",
        "reviewer_role": "independent test fixture",
        "scope": {
            "mathematical_argument": True,
            "claim_scope": True,
            "kernel_correctness": False,
        },
        "reviewed_artifact": ref,
        "reviewed_sha256": ref["sha256"],
        "report": report_ref,
        "accepted_contract_sha256": accepted_contract_sha256(
            strict["candidates"][0]
        ),
    }
    assert not check(strict, root)[0]
    assert trust_summary(
        strict, profile_override={}, root=root
    )["review_assurance"] == (
        "declared-independent-review-recorded"
    )
    checked += 1
    for field in ("paper_value", "confidence_basis", "falsification_test"):
        drifted = deepcopy(strict)
        drifted["candidates"][0]["admission"][field] = (
            f"Changed synthetic {field}"
        )
        assert any(
            "changed after review" in error
            for error in check(drifted, root)[0]
        ), field
        checked += 1
    title_drift = deepcopy(strict)
    title_drift["candidates"][0]["title"] = "Changed synthetic research question"
    assert any(
        "changed after review" in error
        for error in check(title_drift, root)[0]
    )
    checked += 1
    residual_drift = deepcopy(strict)
    residual_drift["candidates"][0]["prior_work_reassessment"] = {
        "protocol": "residual-value-v1",
        "decision": "retain-standalone",
        "prior_baseline": "Synthetic prior baseline",
        "counterfactual": "Synthetic retained-value counterfactual",
        "publication_eligible": True,
    }
    assert any(
        "changed after review" in error
        for error in check(residual_drift, root)[0]
    )
    checked += 1
    release_subject = deepcopy(strict)
    release_subject["candidates"][0]["preformal_release"] = {
        "protocol": "synthetic-preformal-subject",
    }
    administrative_publication = deepcopy(release_subject)
    administrative_publication["candidates"][0]["preformal_release"][
        "publication"
    ] = {"state": "synthetic-administrative-update"}
    assert accepted_contract_sha256(
        administrative_publication["candidates"][0]
    ) == accepted_contract_sha256(release_subject["candidates"][0])
    administrative_publication["candidates"][0][
        "status"
    ] = "preprint-unformalized"
    assert accepted_contract_sha256(
        administrative_publication["candidates"][0]
    ) == accepted_contract_sha256(release_subject["candidates"][0])
    checked += 1
    spaced_actor = deepcopy(strict)
    spaced_actor["candidates"][0]["preparation_actor_ids"] = [
        " synthetic-preparation-actor"
    ]
    assert any(
        "no surrounding whitespace" in error
        for error in check(spaced_actor, root)[0]
    )
    checked += 1
    spaced_reviewer = deepcopy(strict)
    spaced_reviewer["candidates"][0]["independent_review"][
        "reviewer_id"
    ] = "synthetic-reviewer "
    assert any(
        "reviewer_id must be nonempty and whitespace-canonical" in error
        for error in check(spaced_reviewer, root)[0]
    )
    checked += 1
    same_report = deepcopy(strict)
    same_report["candidates"][0]["independent_review"]["report"] = {
        "path": f"{own_path.parent}/./{own_path.name}",
        "sha256": ref["sha256"].upper(),
    }
    assert any(
        "report must be a distinct artifact" in error
        for error in check(same_report, root)[0]
    )
    assert trust_summary(
        same_report, profile_override={}, root=root
    )["review_assurance"] == "independent-review-required"
    checked += 1
    bad = deepcopy(strict)
    bad["candidates"][0]["independent_review"]["scope"]["kernel_correctness"] = True
    assert check(bad, root)[0]
    checked += 1
    opt_out = {"independent_review_policy": {
        "enabled": False, "reason": "Synthetic explicit opt-out fixture"
    }}
    assert not configured_validate(strict | {"candidates": [good["candidates"][0]]},
                                   root, profile_override=opt_out)[0]
    assert trust_summary(
        strict, profile_override=opt_out, root=root
    )["review_assurance"] == (
        "degraded-independent-review-opted-out"
    )
    checked += 1
    assert trust_summary(good, profile_override={})["review_assurance"] == (
        "legacy-unassessed"
    )
    checked += 1
    for field, value in (("proof_status", "incomplete"), ("source_status", "claim-pending"), ("source_status", "resolved")):
        bad = deepcopy(good)
        bad["candidates"][0]["admission"][field] = value
        assert check(bad, root)[0]
        checked += 1
    bad = deepcopy(good)
    bad["candidates"][0]["admission"]["proof_artifact"] = {"path": str(own_path), "sha256": "0" * 64}
    assert check(bad, root)[0]
    checked += 1
    draft = deepcopy(good)
    draft["status_vocabulary"]["draft-awaiting-confirmation"] = "first stop"
    draft["candidates"][0]["status"] = "draft-awaiting-confirmation"
    draft["candidates"][0]["draft_handoff"] = {
        "state": "awaiting-user-confirmation", "paper_project": str(root),
        "formalization_started": False, "postdraft_review_started": False,
        "confirmation": None, **{k: ref for k in ("manuscript", "pdf", "infrastructure_config")},
    }
    assert not check(draft, root)[0]
    checked += 1
    for field in ("formalization_started", "postdraft_review_started"):
        bad = deepcopy(draft)
        bad["candidates"][0]["draft_handoff"][field] = True
        assert check(bad, root)[0]
        checked += 1
    bad = deepcopy(draft)
    del bad["candidates"][0]["draft_handoff"]["manuscript"]
    assert check(bad, root)[0]
    checked += 1
    bad = deepcopy(draft)
    bad["candidates"][0]["draft_handoff"]["confirmation"] = "premature approval"
    assert check(bad, root)[0]
    checked += 1
    closed = deepcopy(good)
    expanded = deepcopy(draft)
    expanded["policy"] = {"first_stop_protocol": "draft-mechanism-v1"}
    expanded["candidates"][0]["draft_handoff"].update({
        "protocol": "draft-mechanism-v1",
        "mechanism_assessment": {
            "state": "completed", "verdict": "expanded", "iterations": 2,
            "evidence": ref, "final_manuscript": ref,
            "scope_boundary": "Synthetic exact carrier obstruction, not a real assessment",
            "integrated_extensions": ["Synthetic proved extension"],
            "remaining_direct_extensions": [],
        },
    })
    assert not check(expanded, root)[0]
    checked += 1
    retained = deepcopy(expanded)
    retained["candidates"][0]["draft_handoff"]["mechanism_assessment"].update({
        "verdict": "retain-scope", "integrated_extensions": [],
    })
    assert not check(retained, root)[0]  # No forced enlargement.
    checked += 1
    for field, value in (("state", "pending"), ("iterations", 0), ("iterations", True),
                         ("verdict", "maybe"), ("scope_boundary", ""),
                         ("integrated_extensions", []),
                         ("remaining_direct_extensions", ["unproved easy result"]),
                         ("final_manuscript", {"path": str(own_path), "sha256": "0" * 64}),
                         ("evidence", {"path": str(own_path), "sha256": "0" * 64})):
        bad = deepcopy(expanded)
        bad["candidates"][0]["draft_handoff"]["mechanism_assessment"][field] = value
        assert check(bad, root)[0], field
        checked += 1
    for field in ("protocol", "mechanism_assessment"):
        bad = deepcopy(expanded)
        del bad["candidates"][0]["draft_handoff"][field]
        assert check(bad, root)[0]
        checked += 1
    closed["candidates"][0]["closure"] = {
        "state": "closed-saturated", "mathematics_saturated": True, "review_saturated": True,
        "kernel_only": True, "source_endpoint_bound": True,
        **{k: ref for k in ("manuscript", "theorem_map", "kernel_receipt", "mathematical_saturation", "review_ledger")},
    }
    assert not check(closed, root)[0]
    checked += 1
    for field in ("mathematics_saturated", "review_saturated", "kernel_only", "source_endpoint_bound"):
        bad = deepcopy(closed)
        bad["candidates"][0]["closure"][field] = False
        assert check(bad, root)[0]
        checked += 1
    bad = deepcopy(base)
    bad["candidates"][0]["status"] = "closed-saturated"
    assert check(bad, root)[0]
    checked += 1
    bad = deepcopy(base)
    bad["candidates"].append(deepcopy(bad["candidates"][0]))
    assert check(bad, root)[0]
    checked += 1
    route = deepcopy(good)
    route["policy"] = {"minimum_route_confidence": 0.8}
    route["status_vocabulary"]["route-admitted"] = "research, not closure"
    route["candidates"][0]["status"] = "route-admitted"
    route["candidates"][0]["admission"].update({
        "protocol": "route-confidence-v2", "decision": "route-admitted",
        "proof_status": "incomplete", "route_confidence": 0.80,
        "confidence_basis": "Synthetic mathematical basis, not a real admission",
        "falsification_test": "Synthetic remaining-bridge test",
        "unproved_obligations": ["Synthetic open lemma"],
        "route_assessment": ref, "paper_project": str(root),
    })
    del route["candidates"][0]["admission"]["proof_artifact"]
    assert not check(route, root)[0]  # Full proof is deliberately unnecessary.
    checked += 1
    for field, value in (
        ("route_confidence", 0.799), ("route_confidence", 1.01),
        ("route_confidence", True), ("route_confidence", float("nan")),
        ("source_status", "resolved"), ("source_status", "claim-pending"),
        ("confidence_basis", ""), ("falsification_test", ""),
        ("unproved_obligations", []), ("paper_project", ""),
        ("protocol", "immediate-harvest-v1"),
        ("route_assessment", {"path": str(own_path), "sha256": "0" * 64}),
    ):
        bad = deepcopy(route)
        bad["candidates"][0]["admission"][field] = value
        assert check(bad, root)[0], field
        checked += 1
    value_route = deepcopy(route)
    value_route["policy"] = {"cold_queue_value_authority": {
        "id": "synthetic-authority", "scope": "synthetic-research-queue",
        "user_instruction": "Synthetic authority fixture, not real permission"}}
    value_route["candidates"][0]["admission"].update({
        "route_confidence": 0.65,
        "value_override": {"authority_id": "synthetic-authority", "scope": "synthetic-research-queue",
                           "mechanism_basis": "Synthetic derived mechanism", "stop_trigger": "Synthetic refuter"}})
    assert not check(value_route, root)[0]
    checked += 1
    optional = deepcopy(value_route)
    optional["candidates"][0]["admission"]["route_confidence"] = None
    assert not check(optional, root)[0]
    checked += 1
    for field, value in (("authority_id", "wrong"), ("scope", "other"),
                         ("mechanism_basis", ""), ("stop_trigger", "")):
        bad = deepcopy(value_route)
        bad["candidates"][0]["admission"]["value_override"][field] = value
        assert check(bad, root)[0], field
        checked += 1
    for field, value in (("route_confidence", float("nan")), ("route_confidence", True),
                         ("source_status", "claim-pending"), ("unproved_obligations", [])):
        bad = deepcopy(value_route)
        bad["candidates"][0]["admission"][field] = value
        assert check(bad, root)[0], field
        checked += 1
    bad = deepcopy(value_route)
    del bad["policy"]
    assert check(bad, root)[0]
    checked += 1
    for status in ("paper-ready", "draft-awaiting-confirmation", "closed-saturated"):
        bad = deepcopy(route)
        bad["status_vocabulary"][status] = "synthetic"
        bad["candidates"][0]["status"] = status
        assert check(bad, root)[0]
        checked += 1
    preprint = deepcopy(good)
    preprint["status_vocabulary"]["preprint-unformalized"] = "quiet public artifact, not kernel closure"
    preprint["candidates"][0]["status"] = "preprint-unformalized"
    preprint["candidates"][0]["preformal_release"] = {
        "protocol":"public-artifact-v1", "decision":"GO", "human_proof_complete":True,
        "kernel_only":False, "formalization_status":"not-started", "promotion":"deferred",
        "authorization":"Synthetic exact authority; not a real release",
        **{key:ref for key in ("manuscript","pdf","metadata","review_ledger","comparison_audit","mechanism_assessment")},
        "publication":{"platform":"Synthetic Repository","state":"published-and-publicly-byte-verified",
                       "url":"https://repository.example/records/1", "public_sha256":ref["sha256"],
                       "public_retrieval_authenticated":False,"receipt":ref},
    }
    assert not check(preprint, root)[0]
    checked += 1
    for field,value in (("human_proof_complete",False),("decision","REVISE"),("kernel_only",True),
                        ("formalization_status","complete"),("promotion","active"),("authorization","")):
        bad=deepcopy(preprint)
        bad["candidates"][0]["preformal_release"][field]=value
        assert check(bad,root)[0],field
        checked += 1
    for field,value in (("state","draft"),("public_sha256","0"*64),("public_retrieval_authenticated",True),
                        ("url","http://repository.example/1"),("platform","")):
        bad=deepcopy(preprint)
        bad["candidates"][0]["preformal_release"]["publication"][field]=value
        assert check(bad,root)[0],field
        checked += 1
    synced=deepcopy(preprint)
    synced['policy']={'post_deposit_sync_protocol':'external-record-sync-v1'}
    synced['candidates'][0]['post_deposit_sync']={
        'protocol':'external-record-sync-v1','state':'complete',
        'target':'synthetic-external-record','result':'synchronized','receipt':ref,
    }
    assert not check(synced,root)[0]; checked+=1
    for field,value in (('target',''),('result','pending'),('protocol','unknown-sync-v1'),
                        ('receipt',{'path':str(own_path),'sha256':'0'*64})):
        bad=deepcopy(synced); bad['candidates'][0]['post_deposit_sync'][field]=value
        assert check(bad,root)[0],field; checked+=1
    pending=deepcopy(synced)
    pending['candidates'][0]['post_deposit_sync'].update({'state':'sync-pending','result':'pending'})
    assert not check(pending,root)[0]  # Publication remains valid while synchronization is pending.
    checked+=1
    bad=deepcopy(synced); del bad['candidates'][0]['post_deposit_sync']
    assert check(bad,root)[0]; checked+=1
    residual = deepcopy(base)
    residual['candidates'][0]['prior_work_reassessment'] = {
        'protocol': 'residual-value-v1', 'decision': 'hold',
        'prior_baseline': 'Synthetic prior theorem', 'counterfactual': 'Not yet assessed',
        'publication_eligible': False,
    }
    assert not check(residual, root)[0]; checked += 1
    for decision in ('hold', 'merge-existing', 'withdraw-local'):
        bad = deepcopy(route)
        bad['candidates'][0]['prior_work_reassessment'] = deepcopy(residual['candidates'][0]['prior_work_reassessment'])
        bad['candidates'][0]['prior_work_reassessment']['decision'] = decision
        assert check(bad, root)[0]; checked += 1
    historical = deepcopy(synced)
    historical['candidates'][0]['prior_work_reassessment'] = deepcopy(residual['candidates'][0]['prior_work_reassessment'])
    assert not check(historical, root)[0]; checked += 1
    historical['candidates'][0]['prior_work_reassessment']['publication_eligible'] = True
    assert check(historical, root)[0]; checked += 1
    retained = deepcopy(route)
    retained['candidates'][0]['prior_work_reassessment'] = deepcopy(residual['candidates'][0]['prior_work_reassessment'])
    retained['candidates'][0]['prior_work_reassessment']['decision'] = 'retain-standalone'
    assert not check(retained, root)[0]; checked += 1
    print(f"Metadata self-tests passed: {checked}. No proof or novelty validation performed.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", nargs="?", type=Path, default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test(Path(__file__).resolve().parent)
        return 0
    args.ledger = args.ledger or record_path("candidates")
    data = yaml.safe_load(args.ledger.read_text(encoding="utf-8"))
    errors, historical = validate(data, args.ledger.resolve().parent)
    if data.get('policy', {}).get('unified_novelty_recheck'):
        if run_hook("novelty"):
            errors.append('Unified mathematical-paper scope/state check failed')
    trust = trust_summary(data, root=args.ledger.resolve().parent)
    enforce_kernel_receipts(data, args.ledger, trust, errors)
    for error in errors:
        print(f"ERROR {error}")
    print(f"Records: {len(data.get('candidates', []))}; dated legacy records without new admission: {historical}.")
    print(f"Trust: {trust}")
    print("Metadata/evidence references only; mathematical truth, novelty and signed receipts require separate review.")
    return bool(errors)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
