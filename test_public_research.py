from copy import deepcopy
from contextlib import redirect_stdout
import hashlib
import io
from pathlib import Path
import json
import os
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import yaml

import research_config as config
from build_public import public_sources
from research_cli import main


def _text_sha256(value: str) -> str:
    return hashlib.sha256(value.strip().encode("utf-8")).hexdigest()


def _write_ref(root: Path, name: str, text: str) -> dict:
    path = root / name
    path.write_text(text, encoding="utf-8")
    return {
        "path": str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


class ResearchPublicTest(unittest.TestCase):
    def release_fixture(
        self,
        protocol,
        platform,
        url,
        identifiers=None,
        sync=None,
        sync_protocol=None,
    ):
        own = Path(__file__).resolve()
        ref = {"path": str(own), "sha256": hashlib.sha256(own.read_bytes()).hexdigest()}
        publication = {
            "platform": platform,
            "state": "published-and-publicly-byte-verified",
            "url": url,
            "public_sha256": ref["sha256"],
            "public_retrieval_authenticated": False,
            "receipt": ref,
            **(identifiers or {}),
        }
        data = {
            "project": "proof-engine-research",
            "status_vocabulary": {
                "preprint-unformalized": "public artifact without kernel closure"
            },
            "candidates": [{
                "id": "fixture-release",
                "slug": "fixture",
                "title": "Synthetic release fixture",
                "status": "preprint-unformalized",
                "investigated_at": "2000-01-01",
                "preparation_actor_ids": ["synthetic-preparation-actor"],
                "source": {"fixture": True},
                "admission": {
                    "protocol": "immediate-harvest-v1",
                    "decision": "paper-ready",
                    "checked_at": "2000-01-01",
                    "source_status": "bounded-no-solution-found",
                    "proof_status": "complete",
                    "paper_value": "Synthetic fixture only",
                    "confidence_basis": "Synthetic accepted confidence basis",
                    "falsification_test": "Synthetic accepted falsification test",
                    "source_audit": ref,
                    "problem_binding": ref,
                    "proof_artifact": ref,
                },
                "preformal_release": {
                    "protocol": protocol,
                    "decision": "GO",
                    "human_proof_complete": True,
                    "kernel_only": False,
                    "formalization_status": "not-started",
                    "promotion": "deferred",
                    "authorization": "Synthetic authority, not a real publication",
                    **{
                        field: ref
                        for field in (
                            "manuscript",
                            "pdf",
                            "metadata",
                            "review_ledger",
                            "comparison_audit",
                            "mechanism_assessment",
                        )
                    },
                    "publication": publication,
                },
                "prior_work_reassessment": {
                    "protocol": "residual-value-v1",
                    "decision": "retain-standalone",
                    "prior_baseline": "Synthetic prior-work baseline",
                    "counterfactual": "Synthetic retained-value counterfactual",
                    "publication_eligible": True,
                },
            }],
        }
        if sync is not None:
            data["candidates"][0]["post_deposit_sync"] = {"receipt": ref, **sync}
        if sync_protocol is not None:
            data["policy"] = {
                "first_stop_protocol": protocol,
                "post_deposit_sync_protocol": sync_protocol,
            }
        return data

    def _rounds(self, digest):
        ordinary = ("linear-reading", "evidence", "correctness", "exposition")
        rows = [dict(id=str(i), kind=kind, subject_sha256=digest, reviewer="fixture",
                     locator=f"section {i}", observation="Synthetic observation.", verdict="pass")
                for i, kind in enumerate(ordinary + ("challenge", "challenge"))]
        rows[-2].update(stance="correctness", new_material_findings=0)
        rows[-1].update(stance="reader", new_material_findings=0)
        return dict(protocol="manuscript-review-v1", subject_sha256=digest, rounds=rows)

    def test_rounds_reject_missing_or_repeated_checks(self):
        from validate_radar import check_manuscript_review
        h = "c" * 64
        valid = self._rounds(h)
        self.assertEqual(check_manuscript_review(valid, h), [])
        for delta in ({"stance": "correctness"}, {"stance": ["reader"]}, {"id": "1"},
                      {"new_material_findings": False}, {"new_material_findings": 1},
                      {"verdict": "revise"}, {"observation": " "}, {"subject_sha256": "a"*64}):
            trial = deepcopy(valid)
            trial["rounds"][-1].update(delta)
            self.assertTrue(check_manuscript_review(trial, h), delta)
        for subset in ([], valid["rounds"][:-1], valid["rounds"][1:]):
            self.assertTrue(check_manuscript_review({**valid, "rounds": subset}, h))
        self.assertTrue(check_manuscript_review(valid, "a"*64))

    def test_review_command_binds_real_bytes(self):
        with tempfile.TemporaryDirectory() as raw, redirect_stdout(io.StringIO()) as stdout:
            f = Path(raw)/"note.txt"
            r = Path(raw)/"review.json"
            f.write_bytes(b"first")
            r.write_text(json.dumps(self._rounds(hashlib.sha256(f.read_bytes()).hexdigest())))
            cmd = ["validate-review", str(f), str(r)]
            self.assertEqual(main(cmd), 0)
            self.assertFalse(json.loads(stdout.getvalue())["mathematical_truth_assessed"])
            f.write_bytes(b"second")
            self.assertEqual(main(cmd), 1)
            r.write_text("{")
            self.assertEqual(main(cmd), 2)

    def test_current_release_checks_the_attached_sequence(self):
        from validate_radar import validate, accepted_contract_sha256
        with tempfile.TemporaryDirectory() as raw, patch.dict(
                os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": ""}):
            root = Path(raw)
            data = self.release_fixture("public-artifact-v1", "Synthetic Repository",
                                        "https://repository.example/records/1")
            data["policy"] = dict(trust_contract=config.TRUST_CONTRACT,
                                  manuscript_review_contract="manuscript-review-v1")
            candidate = data["candidates"][0]
            stage = candidate["preformal_release"]
            ref = stage["manuscript"]
            review = dict(state="passed", verdict="pass", reviewer_separation="separate-context",
                          reviewer_id="reviewer", reviewer_role="independent test",
                          scope=dict(mathematical_argument=True, claim_scope=True, kernel_correctness=False),
                          reviewed_artifact=ref, reviewed_sha256=ref["sha256"],
                          report=_write_ref(root, "report.txt", "Independent test report."))
            candidate["independent_review"] = review

            def check(content):
                stage["review_ledger"] = _write_ref(root, "review.json", content)
                review["accepted_contract_sha256"] = accepted_contract_sha256(candidate)
                return validate(data, root)[0]

            self.assertTrue(check("unstructured note"))
            self.assertTrue(check('{"rounds": []}'))
            self.assertEqual(check(json.dumps(self._rounds(stage["pdf"]["sha256"]))), [])
            self.assertTrue(check(json.dumps(self._rounds("0"*64))))
            del data["policy"]["manuscript_review_contract"]
            self.assertTrue(check('{"rounds": []}'))
            self.assertEqual(check("historical unstructured note"), [])


    def test_empty_default_does_not_select_a_private_workspace(self):
        with patch.dict(os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG":"", "PROOF_ENGINE_RESEARCH_WORKSPACE":""}):
            self.assertEqual(config.load_profile(), {})
            with self.assertRaises(ValueError):config.workspace()

    def test_private_workspace_is_loaded_without_rewriting_records(self):
        with tempfile.TemporaryDirectory() as raw:
            root=Path(raw);workspace=root/"existing";workspace.mkdir()
            profile=root/"profile.json";profile.write_text(json.dumps({"schema_version":1,"workspace":str(workspace),"project_name":"custom-research"}))
            record=workspace/"candidates.yaml";record.write_text("project: custom-research\nstatus_vocabulary: {}\ncandidates: []\n")
            original=record.read_bytes()
            with patch.dict(os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG":str(profile)}):
                self.assertEqual(config.workspace(),workspace)
                self.assertEqual(main(["validate-radar"]),0)
            self.assertEqual(record.read_bytes(),original)

    def test_invalid_selected_profile_and_missing_required_hook_fail_closed(self):
        with tempfile.TemporaryDirectory() as raw:
            path=Path(raw)/"profile.json";path.write_text('{"schema_version":2}')
            with patch.dict(os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG":str(path)}):
                with self.assertRaises(ValueError):config.load_profile()
        with patch.dict(os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG":""}):
            with self.assertRaises(ValueError):config.run_hook("required")

    def test_independent_review_defaults_and_explicit_opt_out(self):
        self.assertEqual(config.independent_review_policy(), {"enabled": True})
        with self.assertRaisesRegex(ValueError, "reason is required"):
            config.independent_review_policy({
                "independent_review_policy": {"enabled": False}
            })
        selected = config.independent_review_policy({
            "independent_review_policy": {
                "enabled": False,
                "reason": "User explicitly accepts reduced review assurance",
            }
        })
        self.assertEqual(selected["enabled"], False)
        self.assertIn("reduced review assurance", selected["reason"])

    def test_current_trust_contract_requires_evidence_bound_review(self):
        from validate_radar import (
            accepted_contract_sha256,
            distinct_evidence_artifacts,
            trust_summary,
            validate,
        )
        with tempfile.TemporaryDirectory() as raw, patch.dict(
            os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": ""}
        ):
            root = Path(raw)
            data = self.release_fixture(
                "public-artifact-v1",
                "Synthetic Repository",
                "https://repository.example/records/1",
            )
            data["policy"] = {"trust_contract": config.TRUST_CONTRACT}
            self.assertTrue(validate(data, root)[0])
            ref = data["candidates"][0]["preformal_release"]["pdf"]
            report_ref = _write_ref(
                root, "independent-review.txt", "synthetic independent review"
            )
            data["candidates"][0]["independent_review"] = {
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
                    data["candidates"][0]
                ),
            }
            self.assertEqual(validate(data, root)[0], [])
            self.assertEqual(
                trust_summary(data, root=root)["review_assurance"],
                "declared-independent-review-recorded",
            )
            for field in ("paper_value", "confidence_basis", "falsification_test"):
                substantive_drift = deepcopy(data)
                substantive_drift["candidates"][0]["admission"][field] = (
                    f"Changed accepted {field}"
                )
                self.assertTrue(any(
                    "changed after review" in error
                    for error in validate(substantive_drift, root)[0]
                ), field)
            for field in ("title", "prior_work_reassessment"):
                substantive_drift = deepcopy(data)
                if field == "title":
                    substantive_drift["candidates"][0][field] = (
                        "Changed displayed research question"
                    )
                else:
                    substantive_drift["candidates"][0][field][
                        "counterfactual"
                    ] = "Changed retained-value judgment"
                self.assertTrue(any(
                    "changed after review" in error
                    for error in validate(substantive_drift, root)[0]
                ), field)
            publication_update = deepcopy(data)
            publication_update["candidates"][0]["preformal_release"][
                "publication"
            ]["url"] = (
                "https://repository.example/records/administrative-update"
            )
            self.assertEqual(
                accepted_contract_sha256(publication_update["candidates"][0]),
                accepted_contract_sha256(data["candidates"][0]),
            )
            publication_status_update = deepcopy(data)
            publication_status_update["candidates"][0]["status"] = "paper-ready"
            self.assertEqual(
                accepted_contract_sha256(
                    publication_status_update["candidates"][0]
                ),
                accepted_contract_sha256(data["candidates"][0]),
            )
            missing_actor = deepcopy(data)
            del missing_actor["candidates"][0]["preparation_actor_ids"]
            self.assertTrue(any(
                "requires unique preparation_actor_ids" in error
                for error in validate(missing_actor, root)[0]
            ))
            self_review = deepcopy(data)
            self_review["candidates"][0]["independent_review"][
                "reviewer_id"
            ] = "synthetic-preparation-actor"
            self.assertTrue(any(
                "must differ from every preparation actor" in error
                for error in validate(self_review, root)[0]
            ))
            self.assertEqual(
                trust_summary(self_review, root=root)["review_assurance"],
                "independent-review-required",
            )
            spaced_actor = deepcopy(data)
            spaced_actor["candidates"][0]["preparation_actor_ids"] = [
                " synthetic-preparation-actor"
            ]
            self.assertTrue(any(
                "no surrounding whitespace" in error
                for error in validate(spaced_actor, root)[0]
            ))
            spaced_reviewer = deepcopy(data)
            spaced_reviewer["candidates"][0]["independent_review"][
                "reviewer_id"
            ] = "synthetic-reviewer "
            self.assertTrue(any(
                "reviewer_id must be nonempty and whitespace-canonical" in error
                for error in validate(spaced_reviewer, root)[0]
            ))
            self.assertEqual(
                trust_summary(spaced_reviewer, root=root)["review_assurance"],
                "independent-review-required",
            )
            actor_drift = deepcopy(data)
            actor_drift["candidates"][0]["preparation_actor_ids"] = [
                "changed-preparation-actor"
            ]
            self.assertTrue(any(
                "changed after review" in error
                for error in validate(actor_drift, root)[0]
            ))
            bad = deepcopy(data)
            bad["candidates"][0]["independent_review"]["reviewed_sha256"] = "0" * 64
            self.assertTrue(validate(bad, root)[0])
            unrelated_path = root / "unrelated-review-target.txt"
            unrelated_path.write_text(
                "synthetic unrelated bytes", encoding="utf-8"
            )
            unrelated_ref = {
                "path": str(unrelated_path),
                "sha256": hashlib.sha256(
                    unrelated_path.read_bytes()
                ).hexdigest(),
            }
            unrelated = deepcopy(data)
            unrelated_review = unrelated["candidates"][0][
                "independent_review"
            ]
            unrelated_review["reviewed_artifact"] = unrelated_ref
            unrelated_review["reviewed_sha256"] = unrelated_ref["sha256"]
            self.assertTrue(any(
                "does not match the accepted-stage artifact" in error
                for error in validate(unrelated, root)[0]
            ))
            self.assertEqual(
                trust_summary(unrelated, root=root)["review_assurance"],
                "independent-review-required",
            )
            same_report = deepcopy(data)
            same_review = same_report["candidates"][0]["independent_review"]
            same_review["report"] = same_review["reviewed_artifact"]
            self.assertTrue(any(
                "report must be a distinct artifact" in error
                for error in validate(same_report, root)[0]
            ))
            self.assertEqual(
                trust_summary(same_report, root=root)["review_assurance"],
                "independent-review-required",
            )
            copied_path = root / "copied-reviewed-bytes.py"
            copied_path.write_bytes(Path(ref["path"]).read_bytes())
            copied_report = deepcopy(data)
            copied_report["candidates"][0]["independent_review"]["report"] = {
                "path": str(copied_path),
                "sha256": hashlib.sha256(copied_path.read_bytes()).hexdigest(),
            }
            self.assertTrue(any(
                "report must be a distinct artifact" in error
                for error in validate(copied_report, root)[0]
            ))
            self.assertEqual(
                trust_summary(copied_report, root=root)["review_assurance"],
                "independent-review-required",
            )
            identity_path = root / "identity-target.txt"
            identity_path.write_text("identity target", encoding="utf-8")
            alias_ref = {
                "path": f"{root}/./identity-target.txt",
                "sha256": "1" * 64,
            }
            self.assertFalse(distinct_evidence_artifacts(
                {
                    "path": str(identity_path),
                    "sha256": "0" * 64,
                },
                alias_ref,
                root,
            ))
            hardlink_path = root / "identity-hardlink.txt"
            try:
                os.link(identity_path, hardlink_path)
            except OSError:
                pass
            else:
                self.assertFalse(distinct_evidence_artifacts(
                    {
                        "path": str(identity_path),
                        "sha256": "0" * 64,
                    },
                    {
                        "path": str(hardlink_path),
                        "sha256": "1" * 64,
                    },
                    root,
                ))
            drifted = deepcopy(data)
            drifted["candidates"][0]["admission"]["proof_status"] = "incomplete"
            self.assertTrue(any(
                "changed after review" in error
                for error in validate(drifted, root)[0]
            ))

    def test_reviewed_incomplete_route_remains_open_planning(self):
        from validate_radar import accepted_contract_sha256, trust_summary, validate
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            own = Path(__file__).resolve()
            ref = {
                "path": str(own),
                "sha256": hashlib.sha256(own.read_bytes()).hexdigest(),
            }
            report_ref = _write_ref(
                root,
                "planning-review.txt",
                "synthetic independent planning review",
            )
            entry = {
                "id": "fixture-route",
                "slug": "fixture-route",
                "title": "Synthetic planning route",
                "status": "route-admitted",
                "investigated_at": "2000-01-01",
                "preparation_actor_ids": ["synthetic-route-preparer"],
                "source": {"fixture": True},
                "admission": {
                    "protocol": "route-confidence-v2",
                    "decision": "route-admitted",
                    "checked_at": "2000-01-01",
                    "source_status": "bounded-no-solution-found",
                    "proof_status": "incomplete",
                    "route_confidence": None,
                    "confidence_basis": "Synthetic mechanism assessment",
                    "paper_value": "Synthetic planning value only",
                    "falsification_test": "Synthetic first failed identity",
                    "unproved_obligations": ["Synthetic load-bearing lemma"],
                    "source_audit": ref,
                    "problem_binding": ref,
                    "route_assessment": ref,
                    "paper_project": ".",
                },
            }
            data = {
                "project": "proof-engine-research",
                "policy": {"trust_contract": config.TRUST_CONTRACT},
                "status_vocabulary": {
                    "route-admitted": "reviewed planning route, still OPEN"
                },
                "candidates": [entry],
            }
            entry["independent_review"] = {
                "state": "passed",
                "verdict": "pass",
                "reviewer_separation": "separate-context",
                "reviewer_id": "synthetic-reviewer",
                "reviewer_role": "independent planning reviewer",
                "scope": {
                    "mathematical_argument": True,
                    "claim_scope": True,
                    "kernel_correctness": False,
                },
                "reviewed_artifact": ref,
                "reviewed_sha256": ref["sha256"],
                "report": report_ref,
                "accepted_contract_sha256": accepted_contract_sha256(entry),
            }
            self.assertEqual(validate(data, root, profile_override={})[0], [])
            trust = trust_summary(data, profile_override={})
            self.assertEqual(trust["planning_routes_open"], 1)
            self.assertEqual(trust["reviewed_planning_routes"], 1)
            self.assertEqual(trust["accepted_conclusions"], 0)
            self.assertEqual(
                trust["conclusion_assurance"], "no-conclusion-claimed"
            )
            complete_route = deepcopy(data)
            complete_entry = complete_route["candidates"][0]
            complete_entry["admission"]["proof_status"] = "complete"
            complete_entry["admission"]["unproved_obligations"] = []
            complete_entry["independent_review"][
                "accepted_contract_sha256"
            ] = accepted_contract_sha256(complete_entry)
            self.assertEqual(
                validate(complete_route, root, profile_override={})[0], []
            )
            complete_trust = trust_summary(
                complete_route, profile_override={}
            )
            self.assertEqual(complete_trust["planning_routes_open"], 1)
            self.assertEqual(complete_trust["accepted_conclusions"], 0)

    def test_review_opt_out_and_legacy_are_distinct_assurance_states(self):
        from validate_radar import trust_summary, validate
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            current = self.release_fixture(
                "public-artifact-v1",
                "Synthetic Repository",
                "https://repository.example/records/1",
            )
            current["policy"] = {"trust_contract": config.TRUST_CONTRACT}
            opted_out = {
                "independent_review_policy": {
                    "enabled": False,
                    "reason": "Synthetic explicit user opt-out",
                }
            }
            self.assertEqual(
                validate(current, root, profile_override=opted_out)[0], []
            )
            self.assertEqual(
                trust_summary(current, profile_override=opted_out)[
                    "review_assurance"
                ],
                "degraded-independent-review-opted-out",
            )
            legacy = deepcopy(current)
            del legacy["policy"]
            self.assertEqual(validate(legacy, root, profile_override={})[0], [])
            self.assertEqual(
                trust_summary(legacy, profile_override={})["review_assurance"],
                "legacy-unassessed",
            )

    def test_rescue_contract_preserves_scope_and_validation(self):
        from validate_radar import (
            accepted_contract_sha256,
            rescue_record_errors,
            target_contract_sha256,
        )
        plan = config.rescue_plan(
            "mathematical-failure",
            candidate_id="synthetic-candidate",
            original_accepted_contract_sha256="1" * 64,
            target_contract_sha256="2" * 64,
            failing_check="synthetic-small-check",
            failed_input_sha256="3" * 64,
            error_sha256="4" * 64,
            output_sha256="5" * 64,
            repair_delta="Replace the first false synthetic step",
            repair_delta_sha256=_text_sha256(
                "Replace the first false synthetic step"
            ),
            repaired_input_sha256="7" * 64,
            next_smallest_check="synthetic-first-theorem",
            profile={},
        )
        self.assertEqual(plan["state"], "OPEN")
        self.assertTrue(plan["preserve_valid_results"])
        self.assertTrue(plan["return_to_original_task"])
        self.assertFalse(plan["goal_change_allowed"])
        self.assertFalse(plan["validation_disable_allowed"])
        with self.assertRaisesRegex(ValueError, "unchanged failed input"):
            config.rescue_plan(
                "mathematical-failure",
                candidate_id="synthetic-candidate",
                original_accepted_contract_sha256="1" * 64,
                target_contract_sha256="2" * 64,
                failing_check="synthetic-small-check",
                failed_input_sha256="3" * 64,
                error_sha256="4" * 64,
                output_sha256="5" * 64,
                repair_delta="No actual repair",
                repair_delta_sha256=_text_sha256("No actual repair"),
                repaired_input_sha256="3" * 64,
                next_smallest_check="synthetic-first-theorem",
                profile={},
            )
        with self.assertRaises(ValueError):
            config.rescue_policy({"rescue_policy": {"enabled": False}})
        with tempfile.TemporaryDirectory() as raw:
            entry = {
                "id": "synthetic-candidate",
                "status": "watch",
                "source": {"fixture": True},
            }
            bound = config.rescue_plan(
                "contract-error",
                candidate_id=entry["id"],
                original_accepted_contract_sha256=accepted_contract_sha256(entry),
                target_contract_sha256=target_contract_sha256(entry),
                failing_check="synthetic-contract-check",
                failed_input_sha256="3" * 64,
                error_sha256="4" * 64,
                output_sha256="5" * 64,
                repair_delta="Restore the synthetic contract field",
                repair_delta_sha256=_text_sha256(
                    "Restore the synthetic contract field"
                ),
                repaired_input_sha256="7" * 64,
                next_smallest_check="synthetic-contract-field",
                profile={},
            )
            entry["rescue_attempts"] = [bound]
            self.assertEqual(
                rescue_record_errors(entry, Path(raw), entry["id"], 3), []
            )
            early_delta = "Reasoned early replan without filler attempts"
            early_replan = config.rescue_plan(
                "contract-error",
                candidate_id=entry["id"],
                original_accepted_contract_sha256=(
                    accepted_contract_sha256(entry)
                ),
                target_contract_sha256=target_contract_sha256(entry),
                failing_check="synthetic-early-replanned-check",
                failed_input_sha256=bound["repaired_input_sha256"],
                error_sha256="a" * 64,
                output_sha256="b" * 64,
                repair_delta=early_delta,
                repair_delta_sha256=_text_sha256(early_delta),
                repaired_input_sha256="c" * 64,
                next_smallest_check="synthetic-early-replanned-next-check",
                rescue_cycle=2,
                attempt=1,
                previous_attempt_fingerprint=bound["attempt_fingerprint"],
                replan_reason=(
                    "A reasoned route change is warranted before the local bound"
                ),
                profile={},
            )
            early_entry = deepcopy(entry)
            early_entry["rescue_attempts"].append(early_replan)
            self.assertEqual(
                rescue_record_errors(
                    early_entry, Path(raw), entry["id"], 3
                ),
                [],
            )
            own = Path(__file__).resolve()
            receipt = {
                "path": str(own),
                "sha256": hashlib.sha256(own.read_bytes()).hexdigest(),
            }
            tamper_cases = (
                ("output_sha256", lambda value: value.__setitem__(
                    "output_sha256", "f" * 64
                )),
                ("original contract", lambda value: value.__setitem__(
                    "original_accepted_contract_sha256", "e" * 64
                )),
                ("target contract", lambda value: value.__setitem__(
                    "target_contract_sha256", "d" * 64
                )),
                ("preserved receipts", lambda value: value.__setitem__(
                    "preserved_receipts", [receipt]
                )),
                ("dependency drift", lambda value: value.__setitem__(
                    "source_dependency_drift", ["dependency bytes changed"]
                )),
            )
            for case, mutate in tamper_cases:
                tampered = deepcopy(entry)
                mutate(tampered["rescue_attempts"][0])
                self.assertTrue(
                    any(
                        "rescue attempt fingerprint is stale" in error
                        for error in rescue_record_errors(
                            tampered, Path(raw), entry["id"], 3
                        )
                    ),
                    case,
                )
            unsafe = deepcopy(entry)
            unsafe_attempt = unsafe["rescue_attempts"][0]
            unsafe_attempt["preserve_valid_results"] = False
            unsafe_attempt["return_to_original_task"] = False
            unsafe_attempt["goal_change_allowed"] = True
            unsafe_attempt["validation_disable_allowed"] = True
            unsafe_attempt["attempt_fingerprint"] = (
                config.rescue_attempt_fingerprint(unsafe_attempt)
            )
            unsafe_errors = rescue_record_errors(
                unsafe, Path(raw), entry["id"], 3
            )
            for field in (
                "preserve_valid_results",
                "return_to_original_task",
                "goal_change_allowed",
                "validation_disable_allowed",
            ):
                self.assertTrue(any(field in error for error in unsafe_errors))
            prior = bound
            for attempt, repaired in ((2, "8" * 64), (3, "9" * 64)):
                delta = f"Apply synthetic repair {attempt}"
                prior = config.rescue_plan(
                    "contract-error",
                    candidate_id=entry["id"],
                    original_accepted_contract_sha256=(
                        accepted_contract_sha256(entry)
                    ),
                    target_contract_sha256=target_contract_sha256(entry),
                    failing_check=prior["next_smallest_check"],
                    failed_input_sha256=prior["repaired_input_sha256"],
                    error_sha256=str(attempt) * 64,
                    output_sha256="5" * 64,
                    repair_delta=delta,
                    repair_delta_sha256=_text_sha256(delta),
                    repaired_input_sha256=repaired,
                    next_smallest_check=f"synthetic-contract-field-{attempt}",
                    attempt=attempt,
                    previous_attempt_fingerprint=prior["attempt_fingerprint"],
                    profile={},
                )
                entry["rescue_attempts"].append(prior)
            with self.assertRaisesRegex(
                ValueError, "exceeds the configured local rescue bound"
            ):
                config.rescue_plan(
                    "contract-error",
                    candidate_id=entry["id"],
                    original_accepted_contract_sha256=(
                        accepted_contract_sha256(entry)
                    ),
                    target_contract_sha256=target_contract_sha256(entry),
                    failing_check=prior["next_smallest_check"],
                    failed_input_sha256=prior["repaired_input_sha256"],
                    error_sha256="4" * 64,
                    output_sha256="5" * 64,
                    repair_delta="Forbidden filler attempt beyond the bound",
                    repair_delta_sha256=_text_sha256(
                        "Forbidden filler attempt beyond the bound"
                    ),
                    repaired_input_sha256="a" * 64,
                    next_smallest_check="synthetic-forbidden-fourth-attempt",
                    attempt=4,
                    previous_attempt_fingerprint=prior["attempt_fingerprint"],
                    profile={},
                )
            replan_delta = "Replan after the bounded local sequence"
            replanned = config.rescue_plan(
                "contract-error",
                candidate_id=entry["id"],
                original_accepted_contract_sha256=accepted_contract_sha256(entry),
                target_contract_sha256=target_contract_sha256(entry),
                failing_check="synthetic-replanned-check",
                failed_input_sha256=prior["repaired_input_sha256"],
                error_sha256="a" * 64,
                output_sha256="b" * 64,
                repair_delta=replan_delta,
                repair_delta_sha256=_text_sha256(replan_delta),
                repaired_input_sha256="c" * 64,
                next_smallest_check="synthetic-replanned-next-check",
                rescue_cycle=2,
                attempt=1,
                previous_attempt_fingerprint=prior["attempt_fingerprint"],
                replan_reason="The bounded local route needs a different small check",
                profile={},
            )
            entry["rescue_attempts"].append(replanned)
            self.assertEqual(
                rescue_record_errors(entry, Path(raw), entry["id"], 3), []
            )
            chained_tamper = deepcopy(entry)
            first = chained_tamper["rescue_attempts"][0]
            first["output_sha256"] = "f" * 64
            first["attempt_fingerprint"] = config.rescue_attempt_fingerprint(
                first
            )
            self.assertTrue(any(
                "previous attempt fingerprint mismatch" in error
                for error in rescue_record_errors(
                    chained_tamper, Path(raw), entry["id"], 3
                )
            ))
            forged = deepcopy(entry)
            forged["rescue_attempts"][-1]["previous_attempt_fingerprint"] = "0" * 64
            self.assertTrue(any(
                "previous attempt fingerprint mismatch" in error
                for error in rescue_record_errors(
                    forged, Path(raw), entry["id"], 3
                )
            ))

    def test_current_kernel_claim_requires_trusted_receipt_verifier(self):
        from validate_radar import (
            _canonical_sha256,
            accepted_contract_sha256,
            target_contract_sha256,
            theorem_map_contract,
            validate,
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            data = self.release_fixture(
                "public-artifact-v1",
                "Synthetic Repository",
                "https://repository.example/records/1",
            )
            data["policy"] = {"trust_contract": config.TRUST_CONTRACT}
            ref = data["candidates"][0]["preformal_release"]["pdf"]
            report_ref = _write_ref(
                root,
                "kernel-review.txt",
                "synthetic independent kernel-claim review",
            )
            data["candidates"][0]["closure"] = {
                "state": "closed-saturated",
                "target": "synthetic-root-target",
                "mathematics_saturated": True,
                "review_saturated": True,
                "kernel_only": True,
                "source_endpoint_bound": True,
                **{
                    field: ref
                    for field in (
                        "manuscript",
                        "kernel_receipt",
                        "mathematical_saturation",
                        "review_ledger",
                    )
                },
            }
            normalized_nodes = [{
                "id": "root",
                "status": "kernel-verified",
                "depends_on": [],
                "producer_receipt": {
                    "path": ref["path"],
                    "sha256": ref["sha256"],
                },
            }]
            theorem_map = {
                "schema_version": 1,
                "root_target": "synthetic-root-target",
                "root_node": "root",
                "target_contract_sha256": target_contract_sha256(
                    data["candidates"][0]
                ),
                "dependency_closure_sha256": _canonical_sha256(
                    normalized_nodes
                ),
                "nodes": normalized_nodes,
                "assembly": {
                    "state": "complete",
                    "mode": "mechanical",
                    "root_node": "root",
                    "endpoint": "synthetic-root-target",
                },
            }
            theorem_map_path = root / "theorem-map.yaml"
            theorem_map_path.write_text(
                yaml.safe_dump(theorem_map, sort_keys=False), encoding="utf-8"
            )
            theorem_map_ref = {
                "path": str(theorem_map_path),
                "sha256": hashlib.sha256(
                    theorem_map_path.read_bytes()
                ).hexdigest(),
            }
            data["candidates"][0]["closure"]["theorem_map"] = theorem_map_ref
            orphaned_map = deepcopy(theorem_map)
            orphaned_map["nodes"].append({
                "id": "orphan",
                "status": "kernel-verified",
                "depends_on": [],
                "producer_receipt": {
                    "path": ref["path"],
                    "sha256": ref["sha256"],
                },
            })
            orphaned_path = root / "orphaned-theorem-map.yaml"
            orphaned_path.write_text(
                yaml.safe_dump(orphaned_map, sort_keys=False), encoding="utf-8"
            )
            data["candidates"][0]["closure"]["theorem_map"] = {
                "path": str(orphaned_path),
                "sha256": hashlib.sha256(orphaned_path.read_bytes()).hexdigest(),
            }
            orphan_errors, _ = theorem_map_contract(
                data["candidates"][0], root, "fixture.theorem_map"
            )
            self.assertTrue(any(
                "outside the root dependency closure" in error
                for error in orphan_errors
            ))
            data["candidates"][0]["closure"]["theorem_map"] = theorem_map_ref
            data["candidates"][0]["independent_review"] = {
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
                    data["candidates"][0]
                ),
            }
            invalid_kernel = deepcopy(data)
            invalid_kernel["candidates"][0]["closure"]["state"] = "OPEN"
            self.assertTrue(any(
                "kernel_only requires an accepted closed-saturated conclusion"
                in error
                for error in validate(invalid_kernel, root, profile_override={})[0]
            ))
            (root / "candidates.yaml").write_text(
                yaml.safe_dump(data, sort_keys=False), encoding="utf-8"
            )
            with patch.dict(
                os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": ""}
            ):
                self.assertEqual(
                    main(["--workspace", str(root), "validate-radar"]), 1
                )
            hook = root / "receipt_hook.py"
            hook.write_text(
                "def verify(request):\n    return False\n", encoding="utf-8"
            )
            profile = root / "profile.json"
            profile.write_text(json.dumps({
                "schema_version": 1,
                "hooks": {
                    "kernel_receipt": {
                        "module": str(hook),
                        "function": "verify",
                    }
                },
            }), encoding="utf-8")
            with patch.dict(
                os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": str(profile)}
            ):
                self.assertEqual(
                    main(["--workspace", str(root), "validate-radar"]), 1
                )
            hook.write_text(
                "def verify(request):\n"
                "    return {\n"
                "        'schema_version': 1,\n"
                "        'verified': True,\n"
                "        'trust_contract': request['trust_contract'],\n"
                "        'ledger_path': request['ledger']['path'],\n"
                "        'ledger_sha256': request['ledger']['sha256'],\n"
                "        'policy_sha256': '0' * 64,\n"
                "        'candidate_id': request['candidate_id'],\n"
                "        'accepted_contract_sha256': request['accepted_contract_sha256'],\n"
                "        'receipt_sha256': request['kernel_receipt']['sha256'],\n"
                "        'theorem_map_sha256': request['theorem_map']['sha256'],\n"
                "        'target_contract_sha256': request['target_contract_sha256'],\n"
                "        'dependency_closure_sha256': request['dependency_closure_sha256'],\n"
                "        'assurance_mode': 'verification-only-signed-receipt',\n"
                "        'verifier_id': 'synthetic-test-trust-root',\n"
                "        'verified_at': '2000-01-01T00:00:00+00:00',\n"
                "    }\n",
                encoding="utf-8",
            )
            marker = root / "verifier-called.txt"
            skip_hook = root / "skip_receipt_hook.py"
            skip_hook.write_text(
                "from pathlib import Path\n"
                "def verify(request):\n"
                f"    Path({str(marker)!r}).write_text('called', encoding='utf-8')\n"
                "    raise AssertionError('verifier must be skipped after prior errors')\n",
                encoding="utf-8",
            )
            skip_profile = root / "skip-profile.json"
            skip_profile.write_text(json.dumps({
                "schema_version": 1,
                "hooks": {
                    "kernel_receipt": {
                        "module": str(skip_hook),
                        "function": "verify",
                    }
                },
            }), encoding="utf-8")
            prior_error = deepcopy(data)
            prior_error["candidates"][0]["admission"][
                "source_status"
            ] = "claim-pending"
            (root / "candidates.yaml").write_text(
                yaml.safe_dump(prior_error, sort_keys=False),
                encoding="utf-8",
            )
            output = io.StringIO()
            with patch.dict(
                os.environ,
                {"PROOF_ENGINE_RESEARCH_CONFIG": str(skip_profile)},
            ), redirect_stdout(output):
                self.assertEqual(
                    main(["--workspace", str(root), "validate-radar"]),
                    1,
                )
            cli_result = json.loads(output.getvalue().strip())
            self.assertFalse(cli_result["passed"])
            self.assertEqual(
                cli_result["trust"]["machine_conclusions_verified"],
                0,
            )
            self.assertFalse(marker.exists())
            (root / "candidates.yaml").write_text(
                yaml.safe_dump(data, sort_keys=False),
                encoding="utf-8",
            )
            with patch.dict(
                os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": str(profile)}
            ):
                self.assertEqual(
                    main(["--workspace", str(root), "validate-radar"]), 1
                )
            hook.write_text(
                "def verify(request):\n"
                "    return {\n"
                "        'schema_version': 1,\n"
                "        'verified': True,\n"
                "        'trust_contract': request['trust_contract'],\n"
                "        'ledger_path': request['ledger']['path'],\n"
                "        'ledger_sha256': request['ledger']['sha256'],\n"
                "        'policy_sha256': request['policy_sha256'],\n"
                "        'candidate_id': request['candidate_id'],\n"
                "        'accepted_contract_sha256': request['accepted_contract_sha256'],\n"
                "        'receipt_sha256': request['kernel_receipt']['sha256'],\n"
                "        'theorem_map_sha256': request['theorem_map']['sha256'],\n"
                "        'target_contract_sha256': request['target_contract_sha256'],\n"
                "        'dependency_closure_sha256': request['dependency_closure_sha256'],\n"
                "        'assurance_mode': 'verification-only-signed-receipt',\n"
                "        'verifier_id': 'synthetic-test-trust-root',\n"
                "        'verified_at': '2000-01-01T00:00:00+00:00',\n"
                "    }\n",
                encoding="utf-8",
            )
            with patch.dict(
                os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": str(profile)}
            ):
                self.assertEqual(
                    main(["--workspace", str(root), "validate-radar"]), 0
                )

    def test_public_distribution_never_selects_workspace_records_or_history(self):
        sources = public_sources()
        names = set(sources)
        root = Path(__file__).resolve().parent
        published = (root / "source_manifest.json").is_file()
        self.assertIn("LICENSE",names)
        self.assertIn("skills/proof-engine-research/SKILL.md",names)
        selected_pyproject = sources["pyproject.toml"]
        selected_readme = sources["README.md"]
        if published:
            self.assertEqual(selected_pyproject, root / "pyproject.toml")
            self.assertEqual(selected_readme, root / "README.md")
            manifest = json.loads(
                (root / "source_manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(
                hashlib.sha256(selected_pyproject.read_bytes()).hexdigest(),
                manifest["files"]["pyproject.toml"],
            )
            self.assertEqual(
                hashlib.sha256(selected_readme.read_bytes()).hexdigest(),
                manifest["files"]["README.md"],
            )
        else:
            self.assertEqual(selected_pyproject, root / "public-pyproject.toml")
            self.assertEqual(selected_readme, root / "PUBLIC_README.md")
        if published:
            for relative, expected in manifest["files"].items():
                with self.subTest(manifest_entry=relative):
                    payload = (root / relative).read_bytes()
                    self.assertEqual(hashlib.sha256(payload).hexdigest(), expected)
        selected_config = tomllib.loads(
            selected_pyproject.read_text(encoding="utf-8")
        )
        canonical_config = tomllib.loads(
            (root / "pyproject.toml").read_text(encoding="utf-8")
        )
        canonical_config["project"]["readme"] = "README.md"
        self.assertEqual(selected_config, canonical_config)
        self.assertFalse(any(name in names for name in ("candidates.yaml","programmes.yaml","EXTERNAL_INTAKE.json","README.md.bak")))
        self.assertFalse(any(name.startswith(".git/") for name in names))

    def test_generic_candidate_fixture_and_configured_confidence_policy(self):
        from validate_radar import validate
        with tempfile.TemporaryDirectory() as raw, patch.dict(os.environ,{"PROOF_ENGINE_RESEARCH_CONFIG":""}):
            data={"project":"proof-engine-research","status_vocabulary":{},"candidates":[]}
            self.assertEqual(validate(data,Path(raw))[0],[])
            data["project"]="wrong"
            self.assertTrue(validate(data,Path(raw))[0])

    def test_public_release_and_sync_defaults_are_provider_neutral(self):
        from validate_radar import validate
        with tempfile.TemporaryDirectory() as raw, patch.dict(
            os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": ""}
        ):
            release_contracts = config.preformal_release_contracts()
            release_contracts.clear()
            self.assertIn("public-artifact-v1", config.preformal_release_contracts())
            sync_contracts = config.post_deposit_sync_contracts()
            sync_contracts.clear()
            self.assertIn(
                "external-record-sync-v1", config.post_deposit_sync_contracts()
            )
            data = self.release_fixture(
                "public-artifact-v1",
                "Synthetic Repository",
                "https://repository.example/records/1",
                sync={
                    "protocol": "external-record-sync-v1",
                    "state": "complete",
                    "target": "synthetic-catalog-record",
                    "result": "synchronized",
                },
                sync_protocol="external-record-sync-v1",
            )
            self.assertEqual(validate(data, Path(raw))[0], [])
            publication = data["candidates"][0]["preformal_release"]["publication"]
            self.assertEqual(
                set(publication),
                {
                    "platform",
                    "state",
                    "url",
                    "public_sha256",
                    "public_retrieval_authenticated",
                    "receipt",
                },
            )
            for field, value in (
                ("platform", ""),
                ("url", "http://repository.example/records/1"),
                ("public_sha256", "0" * 64),
                ("public_retrieval_authenticated", True),
            ):
                bad = deepcopy(data)
                bad["candidates"][0]["preformal_release"]["publication"][field] = value
                with self.subTest(field=field):
                    self.assertTrue(validate(bad, Path(raw))[0])

    def test_custom_release_and_sync_contract_enforces_selected_boundaries(self):
        from validate_radar import validate
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            profile = root / "profile.private.json"
            profile.write_text(
                json.dumps({
                    "schema_version": 1,
                    "preformal_release_contracts": {
                        "repository-release-v1": {
                            "platform_pattern": "Example Repository",
                            "url_pattern": r"https://repository\.example/records/\d+",
                            "identifier_patterns": {
                                "record_id": r"record-\d+",
                            },
                        },
                    },
                    "post_deposit_sync_contracts": {
                        "catalog-sync-v1": {
                            "required_fields": ["catalog_entry"],
                            "completion_values": {
                                "catalog_state": "indexed",
                            },
                        },
                    },
                }),
                encoding="utf-8",
            )
            data = self.release_fixture(
                "repository-release-v1",
                "Example Repository",
                "https://repository.example/records/1",
                identifiers={"record_id": "record-1"},
                sync={
                    "protocol": "catalog-sync-v1",
                    "state": "complete",
                    "catalog_entry": "papers.synthetic",
                    "catalog_state": "indexed",
                },
                sync_protocol="catalog-sync-v1",
            )
            with patch.dict(
                os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": str(profile)}
            ):
                self.assertEqual(validate(data, root)[0], [])
                mutations = (
                    ("publication", "platform", "Other"),
                    ("publication", "url", "https://example.invalid/1"),
                    ("publication", "record_id", None),
                    ("sync", "catalog_entry", ""),
                    ("sync", "catalog_state", "pending"),
                )
                for section, field, value in mutations:
                    bad = deepcopy(data)
                    record = (
                        bad["candidates"][0]["preformal_release"]["publication"]
                        if section == "publication"
                        else bad["candidates"][0]["post_deposit_sync"]
                    )
                    record[field] = value
                    with self.subTest(section=section, field=field):
                        self.assertTrue(validate(bad, root)[0])

    def test_release_contract_can_omit_optional_identifiers(self):
        profile = {"preformal_release_contracts": {"repository-v1": {
            "platform_pattern": "Example Repository",
            "url_pattern": r"https://repository\.example/records/[0-9]+",
        }}}
        selected = config.preformal_release_contracts(profile)
        self.assertEqual(selected["repository-v1"]["identifier_patterns"], {})
        selected["repository-v1"]["identifier_patterns"]["added"] = "value"
        self.assertEqual(config.preformal_release_contracts(profile)["repository-v1"]["identifier_patterns"], {})

    def test_invalid_contract_configuration_fails_closed(self):
        cases = (
            {
                "preformal_release_contracts": {
                    "release-v1": {
                        "platform_pattern": "[",
                        "url_pattern": r"https://[^\s]+",
                        "identifier_patterns": {},
                    },
                },
            },
            {
                "preformal_release_contracts": {
                    "release-v1": {
                        "platform_pattern": ".*",
                        "url_pattern": r"https://[^\s]+",
                        "identifier_patterns": {},
                    },
                },
            },
            {
                "preformal_release_contracts": {
                    "release-v1": {
                        "platform_pattern": "Repository",
                        "url_pattern": r"https://[^\s]+",
                        "identifier_patterns": {},
                        "unknown": True,
                    },
                },
            },
            {
                "post_deposit_sync_contracts": {
                    "sync-v1": {
                        "required_fields": ["target", "target"],
                        "completion_values": {},
                    },
                },
            },
            {
                "post_deposit_sync_contracts": {
                    "sync-v1": {
                        "required_fields": ["receipt"],
                        "completion_values": {},
                    },
                },
            },
        )
        with tempfile.TemporaryDirectory() as raw:
            profile = Path(raw) / "profile.private.json"
            for index, extra in enumerate(cases):
                profile.write_text(
                    json.dumps({"schema_version": 1, **extra}), encoding="utf-8"
                )
                with self.subTest(case=index), patch.dict(
                    os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": str(profile)}
                ):
                    with self.assertRaises(ValueError):
                        config.load_profile()
            profile.write_text(
                '{"schema_version":1,"schema_version":1}', encoding="utf-8"
            )
            with patch.dict(
                os.environ, {"PROOF_ENGINE_RESEARCH_CONFIG": str(profile)}
            ):
                with self.assertRaises(ValueError):
                    config.load_profile()

    def test_private_instruction_file_is_rejected_by_package_boundary(self):
        with tempfile.TemporaryDirectory() as raw, patch.dict(os.environ,{"PROOF_ENGINE_RESEARCH_CONFIG":""}):
            root=Path(raw)
            for name,path in public_sources().items():
                relative={"README.md":"PUBLIC_README.md","pyproject.toml":"public-pyproject.toml"}.get(name,name)
                target=root/relative;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(path.read_bytes())
            (root/"skills/proof-engine-research/references/local.private.md").write_text("Private test fixture")
            with self.assertRaisesRegex(ValueError,"Private configuration path"):public_sources(root)

    def test_relative_profile_workspace_resolves_beside_profile(self):
        with tempfile.TemporaryDirectory() as raw:
            root=Path(raw);(root/"workspace").mkdir();profile=root/"profile.json"
            profile.write_text(json.dumps({"schema_version":1,"workspace":"workspace"}))
            with patch.dict(os.environ,{"PROOF_ENGINE_RESEARCH_CONFIG":str(profile),"PROOF_ENGINE_RESEARCH_WORKSPACE":""}):
                self.assertEqual(config.workspace(),root/"workspace")

    def test_packaged_empty_workspace_validates_without_personal_defaults(self):
        example=Path(__file__).resolve().parent/"skills/proof-engine-research/examples/workspace"
        with patch.dict(os.environ,{"PROOF_ENGINE_RESEARCH_CONFIG":"","PROOF_ENGINE_RESEARCH_WORKSPACE":""}):
            self.assertEqual(main(["--workspace",str(example),"validate-radar"]),0)
            self.assertEqual(main(["--workspace",str(example),"validate-programme"]),0)


if __name__ == "__main__":unittest.main()
