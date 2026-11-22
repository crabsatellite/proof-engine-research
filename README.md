# Proof Engine Research

Start with a mathematical question, a topic, or an unfinished investigation. [Proof Engine Research](skills/proof-engine-research/SKILL.md) helps an assistant locate the actual problem, check whether it is already known, and develop the strongest result its evidence supports. Software 1.0.1 implements Research 2.0.

## New to Proof Engine

Use [the first-project guide](skills/proof-engine-research/references/first-project.md) to start from your present math background. The AI explains the five components and asks before setting up the project. Then it helps you choose a question, develops and verifies the result, and guides you through a human review, learning the result, and passing it on.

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

## Move the work forward

1. **Question.** Fix the exact problem, review prior work, and identify a concrete route or test.
2. **Evidence.** Develop the argument, preserve useful partial results, and track which assumptions and obligations are still open. Use [Infrastructure](https://github.com/crabsatellite/proof-engine-infrastructure) when its dependency graph helps. Other approaches can provide the same traceable evidence.
3. **Draft and proof.** The AI writes the paper at the proved scope and verifies the exact claims against Lean before closing Research or handing off to formal [Understanding 3.0](https://github.com/crabsatellite/proof-engine-understanding). [Paper Infrastructure](https://github.com/crabsatellite/paper-infrastructure-public) provides manuscript review and verification-receipt tooling. You can ask for an ordinary walkthrough at any stage.
4. **Reuse.** Hand off the exact statement, assumptions, source versions, draft and verified proof together. [Showcase](https://github.com/crabsatellite/proof-engine-showcase) can make a bounded result accessible to readers.

## Setup for the assistant

Start from an accessible checkout or a supplied distribution. Each linked private repository requires its own granted access. For a fresh setup, create an environment with `python -m venv .venv` and use its Python and CLI executables.

Use Python 3.11 or newer. In an isolated Python environment, run from this checkout:

```sh
python -m pip install .
python -m research_cli version
python -c "import os, runpy; os.environ['PROOF_ENGINE_RESEARCH_CONFIG']=''; runpy.run_module('research_cli', run_name='__main__')" --workspace skills/proof-engine-research/examples/workspace validate-radar
```

The last command ignores personal configuration for this synthetic check. Use a separate authorized project directory for the user's records.

Load the entire [`skills/proof-engine-research` folder](skills/proof-engine-research), including scripts and references. In Codex, copy that folder to `.agents/skills/` in the target project or to `~/.agents/skills/` for user-wide use, then invoke `$proof-engine-research`. If it already exists, compare the versions before updating it. Other assistants can read [SKILL.md](skills/proof-engine-research/SKILL.md) and its named references directly. Use the installed environment's Python for its scripts. [Codex skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

For the runtime, evidence states and verification details, use the [technical reference](skills/proof-engine-research/references/runtime-contracts.md). [Optional local configuration](PERSONAL_CONFIGURATION.md)
