# Proof Engine Research

Proof Engine Research manages source-bound mathematical investigations and their
paper-project lifecycle. This is the Research capability of Proof Engine 2.0.
Its software version is 1.0.1.
It includes ordinary problem research and multi-result theory-programme exploration.

The package supplies a portable Skill, evidence/structure validators and an
offline source-snapshot intake adapter. An agent performs the mathematical work.
The validators do not prove theorems, certify novelty or replace substantive review.

## Start

After cloning this repository, install the public runtime from its canonical root:

```text
python -m pip install .
```

The root package metadata reads `PUBLIC_README.md`; the private workspace
`README.md` is not package documentation. The curated source bundle and wheel use
the same modules and expose:

```text
proof-engine-research version
proof-engine-research policy
proof-engine-research --workspace <workspace> validate-radar
proof-engine-research --workspace <workspace> validate-programme
proof-engine-research rescue --help
proof-engine-research self-test
```

The public source bundle includes an empty synthetic workspace at
`skills/proof-engine-research/examples/workspace` and the
standalone `proof-engine-research` Skill. Install the Skill into your agent's
usual skill directory. Use an existing canonical project when continuing work.
Examples select the neutral record identity; disable a local personal profile
with an explicitly empty configuration value when checking these examples.
The example workspace is a schema fixture, not a completed investigation. A new
user may create a separate workspace, copy the four example record templates,
replace the synthetic identity and content with their own evidence, and select it
with `--workspace` or a private profile. Package tests never create or promote a
research workspace.

Problem discovery is part of Research 2.0 itself: an agent may inspect public
problem sources, compare prior work, and select a worthwhile question with a
concrete solvability or refutation test. Proof Engine 1.0 may be used when useful
but is not a required discovery dependency.

Proof Engine Infrastructure is an optional proof-dependency component. Paper
Infrastructure supplies paper review/formal correspondence when used. Understanding
handles the later reader-learning loop. These capabilities have distinct evidence
and completion boundaries. Required integrations must be installed and verified;
an optional capability is never silently treated as present.

## Private configuration

The optional PROOF_ENGINE_RESEARCH_CONFIG selects a JSON file. An empty value
disables personal configuration. If unset, the loader checks
~/.config/proof-engine/research.private.json. No profile ships.
A profile can point to a private workspace, project directory, record paths,
instruction files, confidence policy, release/synchronization data contracts and
local state hooks.
Explicit --workspace overrides the workspace default. Public CLI operations need
an explicit workspace or configured one; they do not write into the software tree.

Strict validation, independent review and the rescue loop are enabled by default.
An accepted route or proof in a current `research-trust-v1` ledger needs a review
record bound to the reviewed artifact, report and normalized accepted-contract
hash. The mathematical subject includes the displayed question, complete
admission mapping and prior-work value reassessment, so changes to paper value,
confidence basis, falsification test or any other substantive field invalidate
the old review, as do source/problem, proof or closure changes. Later
publication status, `publication`, `draft_handoff` and `post_deposit_sync`
administration remains outside that mathematical subject and is checked by its
own gates.
Current accepted work also declares stable whitespace-canonical
`preparation_actor_ids`; the whitespace-canonical independent `reviewer_id`
cannot be one of those actors. This is a declared separation check, not remote
identity authentication.
The honest positive label is
`declared-independent-review-recorded`; the public validator does not authenticate
a remote reviewer identity. A user may explicitly disable independent review with
`independent_review_policy.enabled=false`, but must record a nonempty `reason`;
validation then reports
`degraded-independent-review-opted-out` and must not describe the work as
independently reviewed. The substantive baseline may then be prepared or reviewed
by the same declared actor, but it still must satisfy the ordinary admission and
evidence constraints. Any supplied `independent_review` record is still checked
as such. Ledgers predating the trust contract remain readable as
`legacy-unassessed`; they are not silently promoted.

The same default covers theory-programme `sketch-go` and
`programme-admitted` records. Their independent review binds the normalized
programme contract, exact sketch, a distinct declared review-report artifact and
the reviewer actor/separation fields. The subject includes the complete admission
mapping and substantive sketch review, excluding only the final
`admission.sketch_review` report pin that the independent-review record binds by
exact comparison. The reviewer must also differ from every declared
preparation actor. Equal report bytes, path aliases, symlinks and hardlinks do not
count as distinct artifacts. Source, admission, sketch, theorem-node or
paper-package changes make that review stale. Public defaults use a neutral stable
programme-ID pattern; a private profile may select `programme_id_pattern` for an
existing ledger. Historical ledgers without the trust contract remain readable as
legacy records.

The rescue loop classifies mathematical failure, contract error and tool-state
failure. Its machine record binds the candidate, original accepted/target
contracts, failing check, failed input, error/output hashes, repair delta, repaired
input and next smallest check. The repair-delta digest is derived from its
normalized UTF-8 text. Later attempts chain the preceding fingerprint and repaired
input, and continue the prior next-check contract. A reasoned replan may start a
new cycle before every local attempt is used; unused attempts need not be filled
administratively. At the local bound, any further work must start the next cycle
with an explicit replan reason. The candidate remains OPEN throughout.
Source/dependency drift keeps downstream review and kernel claims
OPEN. Rescue never changes the target or disables validation to obtain GO.

Private records remain in their canonical workspace and are loaded by path.
Personal instructions cannot grant publication permission or turn a partial proof
into a completed one. See [configuration](PERSONAL_CONFIGURATION.md).

The public validator supplies provider-neutral `public-artifact-v1` and
`external-record-sync-v1` contracts. A private profile can replace those maps for
an existing repository, identifier scheme or catalog without embedding that local
workflow in the package. Contracts are declarative regex/field/value data. Common
proof, authority, public-byte, hash and receipt checks remain fixed in code.

Confidence, a JSON record, a successful script exit and a structural validator do
not prove a theorem. Human proof, review assurance and kernel correctness are
reported separately. A current kernel claim requires a complete composable
dependency path and an exact signed receipt verified by a configured trusted
Paper Infrastructure hook; this metadata CLI never turns a receipt reference
or boolean hook result into a proof by itself. The hook must return a structured
verification-only result for each candidate, exactly bound to the trust contract,
ledger path and hash, policy hash, accepted-contract hash, target, theorem-map and
receipt pins. Before invoking the hook, the validator checks the theorem map's
root, requires every supplied node to be reachable from that root, and verifies
all dependency nodes/edges, producer receipts and the final mechanical assembly.
Multiple kernel claims are verified separately. A `kernel_only` claim is valid
only for an accepted `closed-saturated` conclusion.
Unformalized or incomplete work remains explicitly OPEN or human-proof-only at
its actual scope.

## Distribution

Use `python build_public.py` in the maintained source workspace. Its explicit
allowlist creates an installable source ZIP and wheel. The workspace may contain
private research alongside the software; neither the workspace nor its Git history
is a publication artifact. Do not distribute an unfiltered repository archive.

The package and generic templates use MIT. Real papers, third-party snapshots,
private records and their licenses remain separate. This preparation does not
publish anything and does not claim autonomous research effectiveness.
