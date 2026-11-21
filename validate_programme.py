"""Check Research theory-programme sketch records and evidence bindings.

This read-only check neither creates projects nor proves mathematics, novelty,
review quality, or completeness. Confidence-based route admission remains separate.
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

from validate_radar import (
    contract_subject,
    distinct_evidence_artifacts,
    evidence_errors,
)
from research_config import (
    TRUST_CONTRACT,
    independent_review_policy,
    load_profile,
    programme_id_pattern,
    programme_identity,
    projects_root,
    record_path,
)


PROTOCOL = "programme-sketch-v3"
NODE_FIELDS = (
    "statement", "proof_method", "construction", "key_relation", "justification",
    "quantitative_control", "falsification_test", "sketch_section",
)
PAPER_FIELDS = (
    "question", "main_statement", "novelty", "proof_route",
    "independent_value", "contribution_to_programme",
)
REVIEW_FIELDS = (
    "scope", "substance", "dependency_compatibility", "paper_decomposition", "linear_readability",
)
_REVIEW_SEPARATION = {"separate-context", "separate-agent", "external-reviewer"}


def _pin(value: object) -> object:
    if not isinstance(value, dict):
        return value
    return {"path": value.get("path"), "sha256": value.get("sha256")}


def _canonical_sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        ).encode("utf-8")
    ).hexdigest()


def accepted_programme_contract_payload(entry: dict) -> dict:
    admission = contract_subject(entry.get("admission"))
    if isinstance(admission, dict):
        # The final independent-report pin is bound by exact record comparison.
        admission.pop("sketch_review", None)
    return {
        field: contract_subject(entry.get(field))
        for field in (
            "id",
            "title",
            "slug",
            "investigated_at",
            "status",
            "preparation_actor_ids",
            "source",
            "objective",
            "new_mechanism",
            "beyond_incremental",
            "first_test",
            "intended_project",
            "target_nodes",
            "nodes",
            "paper_packages",
        )
    } | {
        "admission": admission
    }


def accepted_programme_contract_sha256(entry: dict) -> str:
    return _canonical_sha256(accepted_programme_contract_payload(entry))


def _review_required(entry: dict) -> bool:
    admission = entry.get("admission")
    return (
        isinstance(admission, dict)
        and admission.get("decision") == "sketch-go"
    ) or entry.get("status") in {"sketch-go", "programme-admitted"}


def _canonical_identity_id(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _review_contract_matches(entry: dict, root: Path | None = None) -> bool:
    admission = entry.get("admission")
    review = entry.get("independent_review")
    return (
        isinstance(admission, dict)
        and isinstance(review, dict)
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
        and _pin(review.get("reviewed_artifact")) == _pin(admission.get("sketch"))
        and review.get("reviewed_sha256")
        == (
            review.get("reviewed_artifact", {}).get("sha256")
            if isinstance(review.get("reviewed_artifact"), dict)
            else None
        )
        and _pin(review.get("report")) == _pin(admission.get("sketch_review"))
        and distinct_evidence_artifacts(
            review.get("reviewed_artifact"),
            review.get("report"),
            root,
        )
        and review.get("accepted_contract_sha256")
        == accepted_programme_contract_sha256(entry)
    )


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


def independent_programme_review_errors(
    review: object, entry: dict, root: Path, label: str
) -> list[str]:
    errors: list[str] = []
    admission = entry.get("admission")
    admission = admission if isinstance(admission, dict) else {}
    if not isinstance(review, dict):
        return [f"{label}: missing evidence-bound independent programme review"]
    if review.get("state") != "passed" or review.get("verdict") != "pass":
        errors.append(f"{label}: independent programme review has not passed")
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
    if isinstance(actors, list) and review.get("reviewer_id") in actors:
        errors.append(
            f"{label}: reviewer_id must differ from every preparation actor"
        )
    artifact = review.get("reviewed_artifact")
    report = review.get("report")
    errors.extend(evidence_errors(artifact, root, f"{label}.reviewed_artifact"))
    errors.extend(evidence_errors(report, root, f"{label}.report"))
    if _pin(artifact) != _pin(admission.get("sketch")):
        errors.append(f"{label}: reviewed artifact is not the accepted sketch")
    if (
        not isinstance(artifact, dict)
        or review.get("reviewed_sha256") != artifact.get("sha256")
    ):
        errors.append(f"{label}: review is not bound to the sketch hash")
    if _pin(report) != _pin(admission.get("sketch_review")):
        errors.append(f"{label}: review report is not the declared sketch-review artifact")
    if not distinct_evidence_artifacts(artifact, report, root):
        errors.append(f"{label}: independent report must be distinct from the sketch")
    if review.get(
        "accepted_contract_sha256"
    ) != accepted_programme_contract_sha256(entry):
        errors.append(f"{label}: accepted programme contract changed after review")
    return errors


def trust_summary(
    data: object,
    *,
    profile_override: dict | None = None,
    root: Path | None = None,
) -> dict:
    profile = load_profile() if profile_override is None else profile_override
    selected = independent_review_policy(profile)
    if not isinstance(data, dict):
        return {
            "trust_contract": "invalid",
            "review_assurance": "unassessed",
            "kernel_correctness": "not-assessed",
        }
    policy = data.get("policy")
    policy = policy if isinstance(policy, dict) else {}
    entries = data.get("programmes")
    entries = entries if isinstance(entries, list) else []
    current = policy.get("trust_contract") == TRUST_CONTRACT
    accepted = [
        entry
        for entry in entries
        if isinstance(entry, dict) and _review_required(entry)
    ]
    if not current:
        assurance = "legacy-unassessed"
    elif not selected["enabled"]:
        assurance = "degraded-independent-review-opted-out"
    elif not accepted:
        assurance = "independent-review-required-no-accepted-programmes"
    elif all(_review_contract_matches(entry, root) for entry in accepted):
        assurance = "declared-independent-review-recorded"
    else:
        assurance = "independent-review-required"
    return {
        "trust_contract": TRUST_CONTRACT if current else "legacy",
        "accepted_programmes": len(accepted),
        "reviewed_programmes": sum(
            _review_contract_matches(entry, root) for entry in accepted
        ),
        "review_assurance": assurance,
        "review_opt_out_reason": (
            selected.get("reason") if not selected["enabled"] else None
        ),
        "legacy_unassessed_records": 0 if current else len(entries),
        "kernel_correctness": "not-assessed",
    }


def text_fields(record: dict, fields: tuple[str, ...], label: str, errors: list[str]) -> None:
    for field in fields:
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{label}: missing substantive {field}")


def dated(record: dict, field: str, label: str, errors: list[str]) -> None:
    try:
        date.fromisoformat(str(record.get(field, "")))
    except ValueError:
        errors.append(f"{label}: invalid {field}")


def id_list(value: object, label: str, errors: list[str], *, nonempty: bool = False) -> list[str]:
    if (not isinstance(value, list) or (nonempty and not value)
            or any(not isinstance(v, str) or not v.strip() for v in value)):
        errors.append(f"{label}: expected {'nonempty ' if nonempty else ''}id list")
        return []
    if len(set(value)) != len(value):
        errors.append(f"{label}: duplicate references")
    return value


def graph(records: object, fields: tuple[str, ...], label: str,
          errors: list[str]) -> tuple[dict[str, dict], dict[str, list[str]]]:
    nodes: dict[str, dict] = {}
    edges: dict[str, list[str]] = {}
    if not isinstance(records, list) or not records:
        errors.append(f"{label}: missing records")
        return nodes, edges
    for record in records:
        if not isinstance(record, dict):
            errors.append(f"{label}: expected mapping")
            continue
        rid = record.get("id")
        if not isinstance(rid, str) or not rid.strip() or rid in nodes:
            errors.append(f"{label}: invalid or duplicate id")
            continue
        nodes[rid] = record
        text_fields(record, fields, f"{label}.{rid}", errors)
        edges[rid] = id_list(record.get("depends_on"), f"{label}.{rid}.depends_on", errors)
    for rid, deps in edges.items():
        for dep in deps:
            if dep not in nodes:
                errors.append(f"{label}.{rid}: dangling dependency {dep}")
    visiting: set[str] = set()
    done: set[str] = set()

    def visit(rid: str) -> None:
        if rid in visiting:
            errors.append(f"{label}: dependency cycle at {rid}")
            return
        if rid in done or rid not in nodes:
            return
        visiting.add(rid)
        for dep in edges[rid]:
            visit(dep)
        visiting.remove(rid)
        done.add(rid)

    for rid in nodes:
        visit(rid)
    return nodes, edges


def ancestors(targets: list[str], edges: dict[str, list[str]]) -> set[str]:
    seen: set[str] = set()
    todo = list(targets)
    while todo:
        rid = todo.pop()
        if rid not in seen:
            seen.add(rid)
            todo.extend(edges.get(rid, []))
    return seen


def validate(
    data: object,
    root: Path,
    *,
    profile_override: dict | None = None,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["Expected YAML mapping"]
    profile = load_profile() if profile_override is None else profile_override
    if (data.get("project"), data.get("module"), str(data.get("schema_version"))) != (
            *programme_identity(profile),):
        errors.append("Programme ledger identity differs from its selected configuration")
    policy = data.get("policy", {})
    if not isinstance(policy, dict):
        return errors + ["policy must be a mapping"]
    selected_trust_contract = policy.get("trust_contract")
    if selected_trust_contract not in {None, TRUST_CONTRACT}:
        errors.append("policy.trust_contract is not supported")
    current_trust_contract = selected_trust_contract == TRUST_CONTRACT
    selected_review = independent_review_policy(profile)
    if policy.get("protocol") != PROTOCOL or policy.get("admission_gate") != "substantive-proof-sketch":
        errors.append("Theory exploration requires the substantive sketch admission protocol")
    if "minimum_route_confidence" in policy:
        errors.append("Theory exploration has no numeric confidence admission threshold")
    entries = data.get("programmes")
    if not isinstance(entries, list):
        return errors + ["programmes must be a list"]
    ids: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            errors.append("programme must be a mapping")
            continue
        pid = entry.get("id")
        selected_id_pattern = programme_id_pattern(profile)
        legacy_id = (
            not current_trust_contract
            and isinstance(pid, str)
            and re.fullmatch(r"PE3-\d{8}-\d{3}", pid)
        )
        if (
            not isinstance(pid, str)
            or (
                not re.fullmatch(selected_id_pattern, pid)
                and not legacy_id
            )
            or pid in ids
        ):
            errors.append("invalid or duplicate programme id")
            continue
        ids.add(pid)
        text_fields(entry, ("title", "slug"), pid, errors)
        dated(entry, "investigated_at", pid, errors)
        status = entry.get("status")
        if status not in {"exploring", "sketch-no-go", "sketch-go", "programme-admitted", "paused"}:
            errors.append(f"{pid}: unknown admission-stage status (this check cannot certify completion)")
        admission = entry.get("admission", {})
        if not isinstance(admission, dict):
            errors.append(f"{pid}: admission must be a mapping")
            continue
        if admission.get("protocol") != PROTOCOL:
            errors.append(
                f"{pid}: confidence-route admission cannot qualify a theory programme"
            )
        if "route_confidence" in admission:
            errors.append(f"{pid}: confidence is not a programme admission field")
        dated(admission, "checked_at", pid, errors)
        text_fields(admission, ("reason",), pid, errors)
        decision = admission.get("decision")
        if decision not in {"exploring", "sketch-no-go", "sketch-go"}:
            errors.append(f"{pid}: unknown sketch decision")
        if status in {"sketch-go", "programme-admitted"} and decision != "sketch-go":
            errors.append(f"{pid}: project eligibility requires sketch-go")
        if status in {"exploring", "sketch-no-go"} and decision != status:
            errors.append(f"{pid}: state disagrees with sketch decision")
        if decision != "sketch-go":
            project_text = entry.get("intended_project")
            if project_text is not None and not isinstance(project_text, str):
                errors.append(f"{pid}: intended_project must be a path string")
            if isinstance(project_text, str) and project_text and (root / project_text).exists():
                # A pre-existing project may be paused, but cannot be newly admitted by a failed sketch.
                if status != "paused":
                    errors.append(f"{pid}: existing project with unqualified sketch must retain paused provenance")
            continue
        text_fields(entry, ("objective", "new_mechanism", "beyond_incremental", "first_test"), pid, errors)
        if admission.get("source_status") != "bounded-no-equivalent-result-found":
            errors.append(f"{pid}: uncleared or unverified novelty boundary")
        for field in ("sketch", "source_audit", "sketch_review"):
            errors.extend(evidence_errors(admission.get(field), root, f"{pid}.{field}"))
        sketch = admission.get("sketch", {})
        if (not isinstance(sketch, dict) or not sketch.get("sha256")
                or admission.get("reviewed_sketch_sha256") != sketch.get("sha256")):
            errors.append(f"{pid}: review is not bound to the current sketch hash")
        review = admission.get("review", {})
        if not isinstance(review, dict):
            errors.append(f"{pid}: missing actual sketch review")
        else:
            if review.get("verdict") != "pass":
                errors.append(f"{pid}: sketch review did not pass")
            text_fields(review, REVIEW_FIELDS, f"{pid}.review", errors)
        if current_trust_contract and _review_required(entry):
            actor_errors = preparation_actor_errors(entry, pid)
            errors.extend(actor_errors)
            independent_review = entry.get("independent_review")
            if selected_review["enabled"] or independent_review is not None:
                errors.extend(
                    independent_programme_review_errors(
                        independent_review,
                        entry,
                        root,
                        f"{pid}.independent_review",
                    )
                )
        nodes, edges = graph(entry.get("nodes"), NODE_FIELDS, f"{pid}.nodes", errors)
        targets = id_list(entry.get("target_nodes"), f"{pid}.target_nodes", errors, nonempty=True)
        required = ancestors(targets, edges)
        for target in targets:
            if target not in nodes:
                errors.append(f"{pid}: missing target node {target}")
        for nid, node in nodes.items():
            if node.get("status") not in {"known", "proved", "route-specified", "frontier"}:
                errors.append(f"{pid}.{nid}: invalid mathematical status")
            if node.get("status") == "known":
                text_fields(node, ("citation",), f"{pid}.{nid}", errors)
            if nid in required and node.get("status") == "frontier":
                errors.append(f"{pid}.{nid}: unknown load-bearing mechanism blocks sketch admission")
        papers, paper_edges = graph(entry.get("paper_packages"), PAPER_FIELDS, f"{pid}.papers", errors)
        if len(papers) < 2:
            errors.append(f"{pid}: requires multiple substantive paper-level packages")
        owners: dict[str, set[str]] = {nid: set() for nid in nodes}
        for paper_id, paper in papers.items():
            nids = id_list(paper.get("node_ids"), f"{pid}.{paper_id}.node_ids", errors, nonempty=True)
            for nid in nids:
                if nid not in nodes:
                    errors.append(f"{pid}.{paper_id}: unknown theorem node {nid}")
                else:
                    owners[nid].add(paper_id)
            if not any(n in nodes and nodes[n].get("status") in {"proved", "route-specified"}
                       and n in required for n in nids):
                errors.append(f"{pid}.{paper_id}: no new routed contribution to an original target")
        for nid in required & nodes.keys():
            if nodes[nid].get("status") != "known" and not owners[nid]:
                errors.append(f"{pid}.{nid}: load-bearing new mathematics has no paper owner")
        for paper_id in papers:
            if not any(owners[nid] == {paper_id} and nid in required
                       and nodes[nid].get("status") in {"proved", "route-specified"}
                       for nid in nodes):
                errors.append(f"{pid}.{paper_id}: no distinct new contribution owned by this paper")
        for paper_id, paper in papers.items():
            permitted = ancestors([paper_id], paper_edges)
            for nid in paper.get("node_ids", []) if isinstance(paper.get("node_ids"), list) else []:
                if not isinstance(nid, str):
                    continue
                for dep in ancestors([nid], edges) & nodes.keys():
                    if nodes[dep].get("status") != "known" and not (owners[dep] & permitted):
                        errors.append(f"{pid}.{paper_id}: undeclared cross-paper producer {dep}")
        project_text = entry.get("intended_project")
        if not isinstance(project_text, str) or not project_text.strip():
            errors.append(f"{pid}: missing canonical intended_project")
        else:
            project = (root / project_text).resolve()
            if (project.parent != projects_root(root, profile)
                    or not re.fullmatch(profile.get("project_name_pattern", r"[A-Za-z0-9][A-Za-z0-9_.-]*"), project.name)):
                errors.append(f"{pid}: project must be a direct canonical projects/<topic>-internal directory")
            if status == "programme-admitted" and not project.is_dir():
                errors.append(f"{pid}: admitted programme directory is missing")
    active = policy.get("active_programme")
    if active is not None and (not isinstance(active, str) or active not in ids):
        errors.append("active_programme references a missing record")
    return errors


def self_test(root: Path) -> None:
    """In-memory boundary tests; fixture text makes no mathematical claim."""
    path = Path(__file__).resolve()
    ref = {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    report_path = Path(__file__).resolve().with_name("validate_radar.py")
    report_ref = {
        "path": str(report_path),
        "sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
    }
    base = {
        "project": programme_identity()[0], "module": programme_identity()[1], "schema_version": programme_identity()[2],
        "policy": {
            "protocol": PROTOCOL,
            "admission_gate": "substantive-proof-sketch",
            "trust_contract": TRUST_CONTRACT,
        },
        "programmes": [],
    }
    assert not validate(base, root)
    entry = {
        "id": "RESEARCH-20000101-001", "slug": "synthetic", "title": "Synthetic metadata fixture",
        "investigated_at": "2000-01-01", "status": "sketch-go",
        "preparation_actor_ids": ["synthetic-preparation-actor"],
        **{field: "Synthetic field, not reviewed mathematics" for field in
           ("objective", "new_mechanism", "beyond_incremental", "first_test")},
        "intended_project": str(projects_root(root) / "research-programme-validation-fixture-internal"), "target_nodes": ["T2"],
        "admission": {"protocol": PROTOCOL, "decision": "sketch-go", "checked_at": "2000-01-01",
            "reason": "Synthetic admission-boundary fixture only",
            "source_status": "bounded-no-equivalent-result-found",
            "sketch": ref, "source_audit": ref, "sketch_review": report_ref,
            "reviewed_sketch_sha256": ref["sha256"],
            "review": {"verdict": "pass", **{f: "Synthetic review field" for f in REVIEW_FIELDS}}},
        "nodes": [{"id": nid, "status": "route-specified", "depends_on": deps,
                   **{f: "Synthetic concrete-content field" for f in NODE_FIELDS}}
                  for nid, deps in (("T1", []), ("T2", ["T1"]))],
        "paper_packages": [{"id": pid, "node_ids": [nid], "depends_on": deps,
                            **{f: "Synthetic package field" for f in PAPER_FIELDS}}
                           for pid, nid, deps in (("P1", "T1", []), ("P2", "T2", ["P1"]))],
    }
    entry["independent_review"] = {
        "state": "passed",
        "verdict": "pass",
        "reviewer_separation": "separate-context",
        "reviewer_id": "synthetic-programme-reviewer",
        "reviewer_role": "independent synthetic fixture",
        "reviewed_artifact": ref,
        "reviewed_sha256": ref["sha256"],
        "report": report_ref,
        "accepted_contract_sha256": accepted_programme_contract_sha256(entry),
    }
    base["programmes"] = [entry]
    assert not validate(base, root)  # No confidence and no existing project needed for sketch-go.
    assert trust_summary(base, root=root)["review_assurance"] == (
        "declared-independent-review-recorded"
    )
    cases = [
        (("admission", "protocol"), "route-confidence-v2"),
        (("admission", "route_confidence"), 0.99),
        (("admission", "source_status"), "claim-pending"),
        (("admission", "reviewed_sketch_sha256"), "0" * 64),
        (("admission", "sketch"), {"path": str(path), "sha256": "0" * 64}),
        (("admission", "review", "verdict"), "fail"),
        (("admission", "review", "substance"), "Changed substantive review"),
        (("admission", "sketch_review"), ref),
        (("source",), {"source_id": "changed-source"}),
        (("admission", "reason"), "Changed accepted admission reason"),
        (("admission", "sketch"), report_ref),
        (("nodes", 0, "proof_method"), "Changed accepted node method"),
        (("paper_packages", 0, "question"), "Changed accepted paper question"),
        (("preparation_actor_ids",), None),
        (("preparation_actor_ids",), ["changed-preparation-actor"]),
        (("preparation_actor_ids",), [" synthetic-preparation-actor"]),
        (("independent_review", "reviewer_id"), "synthetic-preparation-actor"),
        (("independent_review", "reviewer_id"), "synthetic-programme-reviewer "),
        (("independent_review", "reviewer_separation"), "same-context"),
        (("independent_review", "accepted_contract_sha256"), "0" * 64),
        (("independent_review", "reviewed_artifact"), report_ref),
        (("independent_review", "report"), ref),
        (("nodes", 0, "status"), "frontier"),
        (("nodes", 0, "key_relation"), ""),
        (("nodes", 0, "depends_on"), ["T2"]),
        (("nodes", 1, "depends_on"), ["unbound"]),
        (("paper_packages", 0, "depends_on"), ["P2"]),
        (("paper_packages", 1, "depends_on"), []),
        (("paper_packages", 0, "node_ids"), []),
        (("paper_packages", 0, "node_ids"), ["T1", "T2"]),
        (("paper_packages",), [entry["paper_packages"][1]]),
        (("target_nodes",), ["missing"]),
        (("intended_project",), "../../outside-internal"),
        (("status",), "programme-complete"),
        (("status",), "programme-admitted"),
    ]
    for keys, value in cases:
        bad = deepcopy(base)
        cursor = bad["programmes"][0]
        for key in keys[:-1]:
            cursor = cursor[key]
        cursor[keys[-1]] = value
        assert validate(bad, root), keys
        if keys == ("admission", "review", "substance"):
            assert accepted_programme_contract_sha256(
                bad["programmes"][0]
            ) != accepted_programme_contract_sha256(base["programmes"][0])
    aliased_report = deepcopy(base)
    alias_ref = {
        "path": f"{path.parent}/./{path.name}",
        "sha256": ref["sha256"].upper(),
    }
    aliased_entry = aliased_report["programmes"][0]
    aliased_entry["admission"]["sketch_review"] = alias_ref
    aliased_entry["independent_review"]["report"] = alias_ref
    assert accepted_programme_contract_sha256(
        aliased_entry
    ) == accepted_programme_contract_sha256(base["programmes"][0])
    aliased_entry["independent_review"][
        "accepted_contract_sha256"
    ] = accepted_programme_contract_sha256(aliased_entry)
    assert any(
        "independent report must be distinct from the sketch" in error
        for error in validate(aliased_report, root)
    )
    assert trust_summary(
        aliased_report, root=root
    )["review_assurance"] == "independent-review-required"
    bad = deepcopy(base)
    bad["policy"]["minimum_route_confidence"] = 0.80
    assert validate(bad, root)
    malformed = deepcopy(base)
    malformed["policy"]["active_programme"] = []
    assert validate(malformed, root)
    exploring = deepcopy(base)
    exploring["programmes"][0] = {
        k: v for k, v in entry.items() if k in {"id", "title", "slug", "investigated_at"}}
    exploring["programmes"][0].update({"status": "exploring", "admission": {
        "protocol": PROTOCOL, "decision": "exploring", "checked_at": "2000-01-01", "reason": "Exploring"}})
    assert not validate(exploring, root)
    opted_out = deepcopy(base)
    del opted_out["programmes"][0]["independent_review"]
    optout_profile = {
        "independent_review_policy": {
            "enabled": False,
            "reason": "Synthetic explicit opt-out fixture",
        }
    }
    assert not validate(opted_out, root, profile_override=optout_profile)
    assert trust_summary(
        opted_out, profile_override=optout_profile
    )["review_assurance"] == "degraded-independent-review-opted-out"
    legacy = deepcopy(base)
    del legacy["policy"]["trust_contract"]
    del legacy["programmes"][0]["independent_review"]
    del legacy["programmes"][0]["preparation_actor_ids"]
    legacy["programmes"][0]["id"] = "PE3-20000101-001"
    assert not validate(legacy, root)
    assert trust_summary(legacy)["review_assurance"] == "legacy-unassessed"
    print(f"Research metadata self-tests passed: {len(cases) + 10}; no project created, no proof run.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", nargs="?", type=Path, default=None)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test(Path(__file__).resolve().parent)
        return 0
    args.ledger = args.ledger or record_path("programmes")
    root = args.ledger.resolve().parent
    data = yaml.safe_load(args.ledger.read_text(encoding="utf-8"))
    errors = validate(data, root)
    for error in errors:
        print(f"ERROR {error}")
    print(f"Research programme admission metadata: {'FAIL' if errors else 'PASS'}")
    print("Structure/evidence bindings only; semantic review and mathematical completion are separate.")
    return bool(errors)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
