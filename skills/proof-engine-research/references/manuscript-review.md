# From a result to a reviewed paper

Start from the original question. Write the strongest statement actually supported. Before polishing it, compare prior results at that scope. Test whether a hypothesis is unused, the converse works or an equality case explains the mechanism. Reorganize around a stronger result when the argument justifies it. Keep the part of the original question that remains open visible.

## Test a use of the claim

Read the abstract without the proof. What information does it give a reader? What answer does it invite, and when can the reader stop? Search for two admissible inputs that agree on every stated observation but demand different answers.

In [What a Proof Lets a Paper Say](https://doi.org/10.5281/zenodo.25868672), two lists give the same sum and sum of squares. One list lies on the unit circle and the other does not. Both obey the stated symmetry. A bound survives, while a general decision needs more information. In a second example, 1212 breaks a recursive instruction but the count survives. Repair the affected sentence or proof step, then check every use of it.

From the repository root run the finite checks and a deliberate change of wording.

```sh
python skills/proof-engine-research/examples/replay_claims.py
python -m research_cli validate-review skills/proof-engine-research/examples/claim.md skills/proof-engine-research/examples/review.json
```

The first script derives the five small counts and checks an algebraic pair. The last line of its review demonstration rejects a changed note because the bytes changed. Deciding why the changed claim is false requires the mathematical example. The supplied report is synthetic.

## Read, test and repair

1. Read the entire rendered article in order. Record the earliest point at which a term, number or argument is needed but unavailable.
2. Verify the source question, prior work and attribution using exact locations. For a partial result, state the narrower conclusion and the outstanding question separately.
3. Attack the load-bearing steps. Try boundary values, small exhaustions, alternate computations or counterexamples where appropriate. Distinguish diagnostics from proof. Check the assumptions that each downstream argument uses.
4. Check exposition and the meaning of the abstract, theorem, examples and conclusion together. Compare every language edition and supplement.
5. Challenge the finished version from different perspectives. After a substantive finding, preserve the old review, fix the work, read again from the beginning and retry the failed challenge. Require two consecutive different perspectives with no new material issue on exactly the same version. A perspective is a question, not a claim of independence.

## Record format

For new candidate ledgers set both `policy.trust_contract: research-trust-v1` and `policy.manuscript_review_contract: manuscript-review-v1`. The default example includes both. Attach a path and SHA-256 of the JSON report as the stage's `review_ledger`. The subject is the exact PDF for a preformal release or the exact manuscript for final closure. Use separate records if those files differ. A report has:

- `protocol` equal to `manuscript-review-v1`, a lowercase `subject_sha256`, and an ordered `rounds` list.
- Each entry has a unique `id`, the same `subject_sha256`, a `reviewer`, a `locator`, an `observation`, and a `verdict` of `pass`. Retain failed attempts separately.
- The first four kinds are `linear-reading`, `evidence`, `correctness`, and `exposition`. Each remaining kind is `challenge`, with integer `new_material_findings` equal to zero and one `stance` of `correctness`, `editorial`, `reader`, `source`, or `counterexample`. The last two must differ.

See the [complete example](../examples/review.json). A successful validation establishes the declared structure and file binding. It does not authenticate a person, certify the proof, demonstrate reviewer independence or authorize release. The independent research review and a signed verification receipt have separate requirements. Historical ledgers lacking the new policy have a reference-only minimum. The validator also inspects explicitly supplied round sequences on current trust records.

## Choose the evidence for the next use

A written proof may reach a reviewed preprint before a full formal proof. If a calculation is essential to a claim, supply reproducible evidence at that point. For formal work compare the exact question, displayed result and Lean declaration including the proof route, hypotheses, quantifiers and normalization. Track each external input and how it is used. Full Research completion and formal Understanding require their own matching kernel evidence. After authorized publication, compare the actual download against the reviewed file and keep a correction route.
