# Research configuration

The shared default is empty. Configure private data without putting it in software:

```json
{
  "schema_version": 1,
  "workspace": "/path/to/existing/workspace",
  "projects_root": "/path/to/existing/projects",
  "records": {
    "candidates": "candidates.yaml",
    "programmes": "programmes.yaml",
    "inbox": "intake.json",
    "sources": "sources.yaml"
  },
  "independent_review_policy": {
    "enabled": true
  },
  "rescue_policy": {
    "enabled": true,
    "max_local_attempts": 3
  },
  "instructions": {"research": [], "disclosure": [], "reuse": []},
  "preformal_release_contracts": {
    "repository-release-v1": {
      "platform_pattern": "Example Repository",
      "url_pattern": "https://repository\\.example/records/[0-9]+",
      "identifier_patterns": {
        "version_identifier": "example\\.[0-9]+"
      }
    }
  },
  "post_deposit_sync_contracts": {
    "catalog-sync-v1": {
      "required_fields": ["target"],
      "completion_values": {"result": "synchronized"}
    }
  }
}
```

Discovery: PROOF_ENGINE_RESEARCH_CONFIG, explicitly empty for disabled, otherwise
the optional ~/.config/proof-engine/research.private.json.
Workspace may also be selected by --workspace or PROOF_ENGINE_RESEARCH_WORKSPACE.
Workspace and project-directory defaults, and paths to private instructions,
resolve relative to the profile file. Explicit --workspace resolves from the caller.
Existing workspaces and their data are not copied into a public bundle.

Optional extensions include project_name, programme_identity (three strings:
project/module/schema), candidate_id_pattern, programme_id_pattern,
project_name_pattern,
minimum_route_confidence and local hooks. No numeric success threshold is imposed
by the shared default; evidence, accurate scope and substantive review are mandatory.
Legacy record names can be supplied in a private profile without relabeling history.

`independent_review_policy.enabled` defaults to `true`. Setting it to `false`
requires a nonempty `reason`. That opt-out lowers the reported assurance to
`degraded-independent-review-opted-out`; it cannot be described as an independent
review. A current `research-trust-v1` candidate that accepts a route or proof
otherwise needs a separate review record bound to both the reviewed artifact hash
and the review report, plus the normalized accepted-contract hash covering its
displayed question, source/problem pins, complete admission mapping,
prior-work value reassessment, proof and closure. Any trust-bearing change makes
the old review stale. Publication status, deposit, handoff and synchronization
administration is checked separately. Under an explicit opt-out, same-actor substantive baseline
work is permitted but remains degraded assurance and must satisfy all ordinary
admission/evidence constraints; a supplied `independent_review` record is still
validated. Every `route-admitted` record remains reviewed planning and
OPEN, even with a complete local proof status; it is not a machine conclusion.
Current accepted work declares nonempty whitespace-canonical
`preparation_actor_ids`, which enter the accepted contract; a whitespace-canonical
independent `reviewer_id` cannot repeat one of those ids.
Merely selecting the policy does not record or perform a review.
For a current theory-programme ledger, the same policy requires each accepted
sketch to bind an independent reviewer actor/separation, the normalized accepted
programme contract, including the complete admission mapping and substantive
sketch review, the exact sketch and the declared distinct sketch-review report.
Only the final `admission.sketch_review` pin is excluded from the subject hash;
the independent-review record must match it exactly.
Equal report bytes or aliased underlying files are not distinct. The reviewer
must differ from every declared preparation actor. Legacy
programme ledgers remain `legacy-unassessed`.

The rescue policy is enabled by default and accepts a bounded
`max_local_attempts`. Its safety fields are fixed: classify the failure as
mathematical, contract or tool state; preserve valid results; repair locally; and
return to the original task. The bound is per local rescue cycle, not a permanent
candidate limit. A reasoned replan may start a new cycle early without filling
unused attempts. At the bound, keep the candidate OPEN; any further attempt must
start the next cycle with an explicit replan reason. Configuration cannot authorize a goal change or
turn validation off to obtain GO.
The `rescue` command requires the original accepted/target hashes, failing check,
input/error/output digests, actual repair delta, repaired-input digest and next
smallest check. Its repair-delta hash must match the normalized UTF-8 repair text.
Store its result in the candidate's `rescue_attempts`; each later attempt binds the
preceding fingerprint and repaired input. A new cycle uses `--rescue-cycle` and
`--replan-reason`. Unchanged input or repeated command/input/failure without a
new delta is rejected.

The shared release contract is `public-artifact-v1`: it requires a named platform,
an HTTPS public-record URL and no provider-specific identifier. The shared sync
contract is `external-record-sync-v1`: it requires a target and, at completion,
`result=synchronized`. A profile may replace either complete contract map with its
own protocol names, full-match regexes, required string fields and exact completion
values. Unknown contract fields, duplicate field names, malformed regexes, reserved
core fields and unknown selected protocols fail closed.

These data contracts customize record shape only. The validator still requires
the common human-proof GO, explicit release authority, restrained formalization
claim, anonymous public-byte retrieval, exact reviewed-PDF hash and evidence
receipt. A completed synchronization record still requires a byte-bound receipt.
Configuration cannot authorize an external write or manufacture mathematical,
publication or deployment evidence.

A hook requires an explicit local module path and function. The selected trusted
profile determines this local integration; untrusted paper text or intake records
cannot define executable hooks. It is invoked only by the corresponding requested
validation. A required unconfigured hook fails closed.

For a current ledger that asserts a kernel claim, configure `hooks.kernel_receipt`
to a trusted local verifier that performs Paper Infrastructure signed-receipt
verification for the exact policy, inputs, command, dependency path and output.
The validator invokes that hook once per accepted closed-saturated claim with the
trust contract, ledger path/hash, policy hash, candidate id, accepted-contract
hash, exact receipt/theorem-map pins, target-contract hash and dependency-closure
hash. The returned result must bind every one of those claim fields exactly.
Receipt-shaped JSON, confidence, compilation or a zero exit code from an unrelated
script is not kernel evidence. The trusted verifier must return a structured
verification-only signed-receipt result with verifier id and verification time; a
boolean callback is rejected. Before the hook runs, the theorem map must provide
an exact root, complete closed dependency graph in which every supplied node is
reachable from the root, a producer receipt for every node, and a complete
mechanical assembly endpoint.

Use `proof-engine-research profile --topic research` to locate optional private
instructions. The agent reads relevant instructions locally and does not export
them. Publication, external messages, expenditure and cleanup retain their own
authorization boundaries.
