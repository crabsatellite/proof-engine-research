# Proof Engine Research

**You are here · Research 2.0**

Propose a new question, find an open problem or work on one you bring.

**Research 2.0** · [Infrastructure 1.0](https://github.com/crabsatellite/proof-engine-infrastructure) · [Understanding 3.0](https://github.com/crabsatellite/proof-engine-understanding) · [Showcase 4.0](https://github.com/crabsatellite/proof-engine-showcase)

[Start here](#new-to-proof-engine) · [First project](https://github.com/crabsatellite/proof-engine-research/blob/main/skills/proof-engine-research/references/first-project.md) · [Resume existing work](https://github.com/crabsatellite/proof-engine-research/blob/main/skills/proof-engine-research/references/entry-points.md)

## How the tools fit together

Bring your own question, ask Research to propose one from a topic, or ask it to find an open problem in public sources. Check the original wording and recent work before treating a problem as open. With a question in hand, you can work on a solution or take a specific claim straight to Infrastructure.

```mermaid
flowchart TD
    T(["I have a topic"]) --> R["Research 2.0<br/>Propose a new question"]
    Q(["I have a question"]) --> W["Work on the question"]
    O(["I want an open problem"]) --> R2["Research 2.0<br/>Search public problems"]
    R --> W
    R2 --> W
    W --> D["Research 2.0<br/>Develop a solution"]
    W --> I["Infrastructure 1.0<br/>Check a claim or proof"]
    D -. "Optional" .-> I
    D --> E["Result and evidence"]
    E --> P["Review the manuscript and challenge its claims"]
    P -->|"Repair a gap"| D
    P -->|"Complete written argument"| V["Reviewed preprint"]
    P -->|"Verify exact statements"| K["Matching Lean proof and receipt"]
    I --> E
    B(["I already have a result"]) --> E
    K -->|"Verified draft and proof"| U["Understanding 3.0<br/>Explain and apply it"]
    E -->|"Result with a source"| S["Showcase 4.0<br/>Teach a new reader"]
    U -->|"Proof gap"| D
    U -->|"Try again"| U
    U --> S
    S --> A(["A reader tries the idea"])
    A -->|"Revise"| S
    A -->|"New question"| W
    A -->|"New topic"| R
    classDef here fill:#115e59,stroke:#2dd4bf,stroke-width:3px,color:#ffffff
    class R,R2,D here
```

Each Research box represents a different use of the same tool. The highlighted boxes show where this repository fits.

Software version 1.2.0 · [Research Skill](skills/proof-engine-research/SKILL.md)

## New to Proof Engine

Use [the first-project guide](skills/proof-engine-research/references/first-project.md) to start from your present math background. The AI explains the four components and asks before setting up the project. Then it helps you choose a question, develops and verifies the result, and guides you through a human review, learning the result, and passing it on.

Already working on a problem, draft, or proof? Use [the entry-point guide](skills/proof-engine-research/references/entry-points.md). The AI checks what you have, starts at the first unfinished step needed for your goal, and installs only the tools that step needs.

You can start without mathematics or engineering experience. The AI adjusts
to what you show in the conversation. If a verified result is still too hard
to follow, it can help you learn a smaller result or prepare the full result
for someone to work through with you. [How the AI adapts](skills/proof-engine-research/references/adaptive-participation.md)

## Start with what you have

Give the AI a question or source link. A prior-work search reports what sources and statements it checked, the search date, and what is still uncertain. If you only have a topic, ask it to find researchable questions and explain why one is worth trying. If you have an existing project, give it access to that directory.

After first-project installation is authorized, the AI sets up the tools, checks the original problem and prior work, develops and checks candidate arguments, keeps evidence, and drafts the result or records the open gap. You supply your goal and constraints, choose among genuinely different mathematical targets, and authorize changes in scope or external release. Routine verification, file setup, and records are the AI's work. The AI can start with the question and a bounded literature search before it creates any persistent records. When useful evidence needs saving, it can initialize neutral record templates in an authorized project directory.

**A finished research result includes two deliverables.** The AI writes a readable manuscript draft and creates or reuses a corresponding Lean Kernel-Only proof. It verifies the proof, the draft-to-Lean correspondence, and the current signed receipt. This is part of finishing a full Research task. A request limited to topic scouting, prior work, or another interim step ends at that step. If a full task cannot yet produce both deliverables, the AI reports what is supported and the exact gap.

For the first-project route, a real person checks each in-scope endpoint against the exact draft and Lean code before formal Understanding. Until then report the machine-checked result and the pending human review separately.

Explain the question, strongest result and its limitations first. Use what the user has shown they understand, and introduce any unfamiliar concept when the work first depends on it. Expand mathematics when it changes a decision, explains an inference, or the user asks. Show commands, schemas and the internal Skill workflow when the user wants to operate, reproduce or audit it.

## What can I do with a proof?

| Goal | Evidence to bring or produce |
| --- | --- |
| Preserve a result | Exact statement, argument, boundaries and missing steps. A partial result can have a complete proof. |
| Review a preprint | Read the full draft, compare prior work, test the mathematics, and challenge the same version from different perspectives. Publication needs authorization. |
| Check a formal result | Compare the original question, paper and Lean endpoint. Expose any remaining assumptions. For full Research completion verify kernel closure and the signed receipt. |

[Try a real mathematical example](skills/proof-engine-research/references/manuscript-review.md) from [What a Proof Lets a Paper Say](https://doi.org/10.5281/zenodo.25868672). Two lists have identical measured sums but require different decisions. The worked example separates the mathematical challenge from a check that a reviewed file stayed unchanged.

```sh
python skills/proof-engine-research/examples/replay_claims.py
```

For a different starting point, [follow a tiling proof through five recorded checks](https://github.com/crabsatellite/proof-engine-infrastructure/blob/v2.6.2/docs/benzel.md) in Infrastructure.

## Move the work forward

1. **Question.** Fix the exact problem, review prior work, and identify a concrete route or test.
2. **Evidence.** Develop the argument, preserve useful partial results, and track which assumptions and obligations are still open. Use [Infrastructure](https://github.com/crabsatellite/proof-engine-infrastructure) when its dependency graph helps. Other approaches can provide the same traceable evidence.
3. **Draft and proof.** The AI writes the paper at the proved scope and verifies the exact claims against Lean before closing Research or handing off to formal [Understanding 3.0](https://github.com/crabsatellite/proof-engine-understanding). Compare the draft with the exact Lean declarations and verify the signed receipt using the project’s trusted verifier. You can ask for an ordinary walkthrough at any stage.
4. **Reuse.** Hand off the exact statement, assumptions, source versions, draft and verified proof together. [Showcase](https://github.com/crabsatellite/proof-engine-showcase) can make a bounded result accessible to readers.

## Setup for the assistant

Clone [this repository](https://github.com/crabsatellite/proof-engine-research) or download its source. From the repository root, create a project environment with `python -m venv .venv` and use its Python and CLI executables.

Use Python 3.11 or newer. In an isolated Python environment, run from this checkout:

```sh
python -m pip install .
python -m research_cli version
python -c "import os, runpy; os.environ['PROOF_ENGINE_RESEARCH_CONFIG']=''; runpy.run_module('research_cli', run_name='__main__')" --workspace skills/proof-engine-research/examples/workspace validate-radar
```

The last command ignores personal configuration for this synthetic check. Use a separate authorized project directory for the user's records.

Load the entire [`skills/proof-engine-research` folder](skills/proof-engine-research), including scripts and references. In Codex, copy that folder to `.agents/skills/` in the target project or to `~/.agents/skills/` for user-wide use, then invoke `$proof-engine-research`. If it already exists, compare the versions before updating it. Other assistants can read [SKILL.md](skills/proof-engine-research/SKILL.md) and its named references directly. Use the installed environment's Python for its scripts. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

For the runtime, evidence states and verification details, use the [technical reference](skills/proof-engine-research/references/runtime-contracts.md). [Optional local configuration](PERSONAL_CONFIGURATION.md)

For a ledger that claims a kernel-verified result, [configure the local receipt verifier](PERSONAL_CONFIGURATION.md) before validation. The example workspace has no accepted claims. Its checks exercise the record format.

## Research and citation

For the research method and its mathematical cases, see [Proof Engine 2.0](https://doi.org/10.5281/zenodo.25831982). The paper describes the investigations at the time they took place. Cite the software separately when reporting a new run.

[The Proof Engine Programme](https://doi.org/10.2139/ssrn.7433118) describes the research goals. [Explore all four tools](https://crabresearch.com/research/proof-engine) to choose a starting point.

For this software, cite [Proof Engine Research v1.2.0](https://github.com/crabsatellite/proof-engine-research/releases/tag/v1.2.0). The number 2.0 identifies this activity within Proof Engine. The tag identifies the source code.
