# Start or resume from the work you have

Proof Engine is a set of interoperable research and learning tools. The
[first-project guide](first-project.md) offers a guided route through the full
process. Use the entry point that fits the current task and existing evidence.
Install or load the tools that entry point needs.

| What the user brings and wants | Where to start |
| --- | --- |
| A specific question | Work on it directly in Research or take a precise claim to [Infrastructure](https://github.com/crabsatellite/proof-engine-infrastructure) to track its proof. |
| A topic and a desire to pose a new question | Research proposes a precise question and checks for equivalent formulations, prior results and a feasible first step. |
| A request to find an open problem | Research searches public problem lists, follows sources and checks for later solutions. Report the search date and remaining uncertainty. |
| A partial proof, counterexample, previous notes, or an interrupted Research project | Research locates the last supported conclusion and continues from the first unresolved obligation. Use [Infrastructure](https://github.com/crabsatellite/proof-engine-infrastructure) if an existing proof graph or a difficult dependency chain needs attention. |
| A paper or draft that needs audit, revision, or a matching Lean proof | Review the draft against its sources and proof. Use Research to resolve mathematical gaps and formalize the exact claims when required. |
| Lean source and verification evidence, with a draft still missing | Prepare the readable draft from the precise theorem, proof and original problem. Match definitions, assumptions, and scope before handing the result to Understanding. |
| A paper and current, matching Lean Kernel-Only evidence, to learn or teach back | Enter [Understanding](https://github.com/crabsatellite/proof-engine-understanding) when its entry checks pass. For an existing session, resume at its first real knowledge or evidence gap. |
| A bounded result and source, to make an audience-facing explanation | Enter [Showcase](https://github.com/crabsatellite/proof-engine-showcase) directly. When continuing a first-project handoff, use its current Understanding completion record with the exhibit. |

## How the assistant decides where to resume

1. Establish the desired outcome and locate the canonical files. Read the
   question, draft, Lean sources, receipts and earlier review or session records
   that are actually available.
2. Identify the strongest supported result and the first missing prerequisite
   for this request. Check the exact statement, artifact versions and scope.
   Reuse current, applicable evidence. When something has changed, track which
   conclusions, reviews or lessons are affected and recheck those.
3. Use the smallest suitable workflow and keep any recorded entry policy. A
   midway install leaves existing proof, manuscript and learning records
   available for inspection and reuse. The assistant prepares missing records
   from the source material. Ask only for missing access, a decision that
   changes the work, or the user's own judgment or independent answer.

For example, if a proved lemma is enough for the next step, continue from that
lemma. If a paper is fixed but the matching Lean file is absent, begin with the
paper and identify the formalization gap. A preliminary explanation can help
while the proof is prepared. The formal Understanding gate still requires the
manuscript and verified Lean proof.

## Explain from demonstrated knowledge

Use the vocabulary, reasoning and prior answers the user has demonstrated.
Math background can differ from familiarity with a particular result, a Lean
workflow, or a publication standard. When a prerequisite matters and their
knowledge is unclear, ask one focused question or show a small example before
relying on the prerequisite. Introduce unfamiliar terms at their first use.

Follow [the adaptive-participation guide](adaptive-participation.md) if the
user's replies show a gap, or when deciding which result they can meaningfully
inspect. It covers a change of explanation, smaller learning targets,
counterexamples, and a handoff to another human.

State the main result, evidence boundary and next decision first. Expand the
mathematics when it helps follow an inference or interpret a claim. Open tool
commands and records when they help resolve a blocker or the user asks to
reproduce the work. If the user can already handle the prerequisite, proceed at
that level. An explanation and an independent assessment remain separate steps
when an Understanding workflow calls for both.
