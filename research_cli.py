"""Portable research coordination; no bundled personal workspace or publication."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

import yaml

import research_config as config


def _receipt_pin(value: str) -> dict:
    try:
        path, digest = value.rsplit("=", 1)
        if not path.strip():
            raise ValueError("missing path")
        return {
            "path": path.strip(),
            "sha256": config._sha256(digest, "receipt SHA-256"),
        }
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "receipt pins use PATH=SHA256"
        ) from exc


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version")
    profile = sub.add_parser("profile")
    profile.add_argument("--topic")
    sub.add_parser("policy")
    rescue = sub.add_parser("rescue")
    rescue.add_argument(
        "failure_class",
        choices=tuple(config.DEFAULT_RESCUE_POLICY["failure_classes"]),
    )
    rescue.add_argument("--candidate-id", required=True)
    rescue.add_argument("--original-contract-sha256", required=True)
    rescue.add_argument("--target-contract-sha256", required=True)
    rescue.add_argument("--failing-check", required=True)
    rescue.add_argument("--failed-input-sha256", required=True)
    rescue.add_argument("--error-sha256", required=True)
    rescue.add_argument("--output-sha256", required=True)
    rescue.add_argument("--repair-delta", required=True)
    rescue.add_argument("--repair-delta-sha256", required=True)
    rescue.add_argument("--repaired-input-sha256", required=True)
    rescue.add_argument("--next-smallest-check", required=True)
    rescue.add_argument("--rescue-cycle", type=int, default=1)
    rescue.add_argument("--attempt", type=int, default=1)
    rescue.add_argument("--previous-attempt-fingerprint")
    rescue.add_argument("--replan-reason")
    rescue.add_argument(
        "--preserved-receipt", action="append", type=_receipt_pin, default=[]
    )
    rescue.add_argument(
        "--source-dependency-drift", action="append", default=[]
    )
    review = sub.add_parser("validate-review", help="Check declared rounds on exact file bytes")
    review.add_argument("manuscript", type=Path)
    review.add_argument("report", type=Path)
    sub.add_parser("validate-radar")
    sub.add_parser("validate-programme")
    sub.add_parser("self-test")
    intake = sub.add_parser("intake")
    intake.add_argument("action", choices=("import-openconjecture", "shortlist"))
    intake.add_argument("--query", default=".")
    intake.add_argument("--limit", type=int, default=15)
    args = parser.parse_args(argv)
    try:
        if args.command == "validate-review":
            import hashlib
            from validate_radar import check_manuscript_review
            with args.manuscript.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            errors = check_manuscript_review(json.loads(args.report.read_bytes()), digest)
            print(json.dumps({"passed": not errors, "errors": errors, "subject_sha256": digest,
                              "scope": "declared-review-structure", "mathematical_truth_assessed": False,
                              "reviewer_identity_authenticated": False}))
            return int(bool(errors))
        if args.command == "version":
            print(config.__version__)
            return 0
        if args.command == "profile":
            if args.topic:
                for path in config.instruction_paths(args.topic):
                    print(path)
            else:
                settings = config.load_profile()
                print(json.dumps({"configured": bool(settings), "sections": sorted(settings)}))
            return 0
        if args.command == "policy":
            print(json.dumps({
                "version": config.__version__,
                "trust_contract": config.TRUST_CONTRACT,
                "strict_validation": True,
                "independent_review_policy": config.independent_review_policy(),
                "rescue_policy": config.rescue_policy(),
                "kernel_claim_policy": (
                    "signed receipt verification through a configured trusted hook"
                ),
            }, ensure_ascii=False))
            return 0
        if args.command == "rescue":
            print(json.dumps(
                config.rescue_plan(
                    args.failure_class,
                    candidate_id=args.candidate_id,
                    original_accepted_contract_sha256=(
                        args.original_contract_sha256
                    ),
                    target_contract_sha256=args.target_contract_sha256,
                    failing_check=args.failing_check,
                    failed_input_sha256=args.failed_input_sha256,
                    error_sha256=args.error_sha256,
                    output_sha256=args.output_sha256,
                    repair_delta=args.repair_delta,
                    repair_delta_sha256=args.repair_delta_sha256,
                    repaired_input_sha256=args.repaired_input_sha256,
                    next_smallest_check=args.next_smallest_check,
                    rescue_cycle=args.rescue_cycle,
                    attempt=args.attempt,
                    previous_attempt_fingerprint=(
                        args.previous_attempt_fingerprint
                    ),
                    replan_reason=args.replan_reason,
                    preserved_receipts=args.preserved_receipt,
                    source_dependency_drift=args.source_dependency_drift,
                ),
                ensure_ascii=False,
            ))
            return 0
        if args.command == "self-test":
            import unittest
            import external_intake
            import validate_radar
            import validate_programme
            root = Path(__file__).resolve().parent
            validate_radar.self_test(root)
            validate_programme.self_test(root)
            result = unittest.TextTestRunner(stream=sys.stdout).run(unittest.defaultTestLoader.loadTestsFromTestCase(external_intake.IntakeTests))
            return int(not result.wasSuccessful())
        root = config.workspace(args.workspace)
        if args.command == "intake":
            import external_intake
            external_intake.configure_workspace(root)
            if args.action == "shortlist":
                external_intake.shortlist(args.query, args.limit)
            else:
                external_intake.import_snapshot()
            return 0
        path = config.record_path("candidates" if args.command == "validate-radar" else "programmes", root)
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if args.command == "validate-radar":
            from validate_radar import (
                enforce_kernel_receipts,
                trust_summary,
                validate,
            )
            errors, legacy = validate(data, path.parent)
            if isinstance(data, dict) and data.get("policy", {}).get("unified_novelty_recheck"):
                if config.run_hook("novelty"):
                    errors.append("Configured novelty/state preflight failed")
            trust = trust_summary(data, root=path.parent)
            enforce_kernel_receipts(data, path, trust, errors)
        else:
            from validate_programme import trust_summary, validate
            errors = validate(data, path.parent)
            trust = trust_summary(data, root=path.parent)
        print(json.dumps({
            "passed": not errors,
            "errors": errors,
            "strict_validation": True,
            "trust": trust,
            "mathematical_truth_assessed": False,
        }, ensure_ascii=False))
        return int(bool(errors))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"passed": False, "error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
