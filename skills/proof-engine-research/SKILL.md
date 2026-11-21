---
name: proof-engine-research
description: Develop a source-bound mathematical question or theory programme into an accurately scoped paper project, using evidence checks and reusable research components. Use for research and question development; outcome teaching and external publication use separate workflows.
---

# Proof Engine Research

Manage a research investigation and its paper handoff. Proof Engine Infrastructure
can manage proof dependencies when useful. Paper Infrastructure can prepare and
review the paper; Understanding can teach the result later. Do not infer that a
component ran merely because it is mentioned.

## Configure and resume

Use `scripts/research.py profile --topic research` to locate optional local
instructions. Read relevant disclosure/reuse/intake instructions when that stage
needs them. Default configuration contains no personal identity, workspace,
publication policy or fixed numerical success threshold. Strict validation,
independent review and fail-closed rescue are shared defaults.
Current user instructions take precedence over stored private instructions.
When existing records select release or synchronization protocols, use the
profile's declarative contracts; do not infer a provider or catalog from examples.

Resolve the existing canonical workspace, question identity, project, source
versions, records and applicable authority. Resume the same investigation and
preserve its evidence. Read actual records through the selected workspace; never
export a personal profile, research ledger or unrelated working tree.

## Choose the research mode

Read [the research workflow](references/workflow.md).

- Problem research starts from a precise source-bound question, current prior-work
  comparison and concrete route or refutation test.
- Theory-programme exploration starts from an original target, substantive proof
  sketch, load-bearing mechanisms and separately valuable result packages.

Use applicable project policy for admission. A confidence score is optional and
cannot replace derivation, source checks or proof. Avoid substituting an easier
object or conditional claim for the requested conclusion.

Research 2.0 may independently find a public question: inspect reputable public
problem sources, compare exact statements and later literature, judge standalone
value, and require a concrete solvability mechanism or decisive refutation test.
Proof Engine 1.0 is an optional component, not a prerequisite for discovery.

## Develop and hand off

Check external sources and any configured internal mathematical corpus. Compare
exact statements, assumptions, quantifiers, ranges and methods. Reuse a valid
component only at its proved scope; preserve credit and unresolved dependencies.

Do substantive mathematics before creating another project. Record the strongest
actual result, proof, counterexample or obstruction. Admit a route only with
concrete mechanisms and reviewed evidence. The programme validator checks structure,
not mathematical feasibility. Use existing project directories and honor any
directory-creation authorization in the current session.

For current records, set `policy.trust_contract: research-trust-v1`. Independent
review is required by default. It must run in a genuinely separate reviewer
context and produce a report bound to the exact reviewed artifact hash; setting a
configuration field is not a review. Bind the report to the normalized
accepted-contract hash so any displayed-question, source/problem, complete
admission, prior-work value, proof or closure change invalidates it. Publication
status, deposit, handoff and synchronization administration is checked separately. Every
`route-admitted` result is reviewed planning and remains
OPEN, even if its local proof status is complete; `paper-ready` is the admission
decision for an accepted conclusion. Current accepted work must declare stable
whitespace-canonical `preparation_actor_ids`; the whitespace-canonical independent
`reviewer_id` must not name any of those
actors. A separate context may use its own distinct declared id. A user may explicitly opt
out only through
`independent_review_policy.enabled=false` with a nonempty `reason`. Then preserve
that reason, report `degraded-independent-review-opted-out`, and never call the
result independently reviewed. Same-actor substantive baseline work is then
permitted under the ordinary admission/evidence constraints, while any supplied
`independent_review` record is still validated. Records without the trust contract are legacy
history and remain `legacy-unassessed`, not newly certified.
For theory programmes, apply the same contract to `sketch-go` and
`programme-admitted`: bind the reviewer actor/separation, normalized accepted
programme contract, including the complete admission mapping and substantive
sketch review, exact sketch and a distinct declared review-report artifact.
Exclude only the final `admission.sketch_review` pin from the subject hash and
require the independent-review record to match it exactly. Equal
report bytes or aliased underlying files are not distinct.
The reviewer must differ from every declared preparation actor. Changes to the
source, admission, sketch, actor list, theorem nodes or paper packages make the
programme review stale.

Write a complete, linearly readable paper at the result's actual scope: motivating
problem, object construction, definitions, precise theorem, proof architecture,
full argument, sources, contribution and remaining boundary. Preserve partial
results and failed routes accurately. Independent publication value is a separate
judgment, not a count of files or drafts.

Human proof, formal correspondence, kernel closure, manuscript readiness and
publication are separate states. Formalize only within the actual task authority,
preserving the literal paper objects and consuming all bridges. Verify or reuse
signed receipts at exact inputs before expensive runs. Confidence, prose, JSON,
compilation and an ordinary zero exit code are not theorem evidence. A kernel
claim requires the complete composable dependency path and a valid signed receipt
checked in verification-only mode by the configured trusted verifier. Validate the
theorem map's exact root, require every supplied node to be reachable from it,
check every dependency edge and producer receipt, and verify the final mechanical
assembly before sending one request per accepted closed-saturated kernel claim.
Bind the result to the trust contract, ledger and policy as well as the claim. A
boolean hook or process exit code is insufficient. Otherwise record the strongest
actual state as OPEN, partial, human-proof-only or unformalized.

Use `scripts/research.py --workspace <workspace> validate-radar` or
`validate-programme` for structural/evidence checks. Run self-test for synthetic
boundary checks. A required local state hook must pass; do not weaken a contract
or relabel evidence to obtain GO.

When work fails, run the rescue loop:

1. Classify `mathematical-failure`, `contract-error` or `tool-state-failure`.
2. Save valid derivations, counterexamples, artifacts and receipts at their exact
   scope; mark the failed boundary OPEN.
3. Record the candidate and original target/accepted-contract hashes, failing
   command/check, failed-input and error/output hashes, preserved receipts and
   source/dependency drift.
4. Repair only the first false mathematical step, violated contract or broken
   local tool state. Bind the repair delta and changed input, then rerun the
   smallest affected check. Chain the next attempt to the preceding fingerprint,
   repaired input and next-check contract. Reject an unchanged repeated attempt.
5. Stay within the configured per-cycle local attempt bound. A reasoned replan may
   start a new cycle early; do not fill unused attempts administratively. At the
   bound, keep the candidate OPEN, and any further attempt must start the next
   cycle with an explicit replan reason.
   Return to the original question and validation contract. Never change the
   target, drop dependencies or disable review/verification to manufacture GO.

Use `scripts/research.py policy` to inspect the active defaults and
`scripts/research.py rescue --help` for the bound machine recovery record.

## Close the authorized step

Update the configured records with actual result, scope, evidence and next action.
The workflow does not prescribe a personal website, DOI provider, remote,
platform, fee policy or automatic publication. Follow the user's actual authority
for any later public action. Kernel-only closure does not establish novelty or
reader understanding, and a paper-ready record is not a public release receipt.
