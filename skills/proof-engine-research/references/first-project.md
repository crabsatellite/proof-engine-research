# Your first Proof Engine project

Use this route when someone new to Proof Engine asks you to guide a first mathematical investigation from a question or topic through a reusable result. Continue in the user's language. A request for only one component can start with that component's README.

If the user brings existing work, use [the entry-point guide](entry-points.md).
Continue where the evidence and their goal warrant, with only the installation
and explanation they need.

## Introduce the work and ask before installing

Read the four linked READMEs and check which sources are already available locally. Use the following division of work to explain the process briefly, then ask whether you may install the tools and skills in an isolated project environment. The default destination is the user's chosen project under `.proof-engine-tools` and `.agents/skills`. Describe the destination and the tools to install. All four tools are public. Keep private project data, signing keys and individual reader records out of public exports. Explicit authorization for that same setup is enough. Save package names, CLI commands and internal evidence formats for setup or troubleshooting.

| Component | Role in this route |
| --- | --- |
| [Research](https://github.com/crabsatellite/proof-engine-research) | Research starts from your question, a new proposal or a public problem, develops evidence, and produces a draft and matching Lean proof. |
| [Infrastructure](https://github.com/crabsatellite/proof-engine-infrastructure) | Optional runtime for tracking claims and proof dependencies. The first-project setup makes it available without requiring every investigation to use it. |
| [Understanding](https://github.com/crabsatellite/proof-engine-understanding) | Skill and runtime for learning the verified result through teaching and independent practice. |
| [Showcase](https://github.com/crabsatellite/proof-engine-showcase) | Skill and runtime for building a self-contained explanation that a new reader can use and that a future researcher can trace back to the proof. |

For example, “I’ll help you choose a question, investigate it, and prepare a paper and a computer-checked proof. We’ll then check together that the proof answers the question we meant, work through what it teaches us, and make an explanation someone else can use. May I set up the tools in this project?”

After permission, perform the setup in [the installation section](#install-the-first-project-tools). Report which entry points are ready, which tools can wait for the selected question, and any concrete access or environment blocker. If the user declines installation, you can still discuss the workflow or scout public questions without changing the project. Ask whether the user is ready to start the first question, or proceed if they already asked to begin after setup. If they have not given a background, establish one with a brief concrete prompt, such as whether they are comfortable with counting, simple divisibility, or algebra. Begin with what they know.

## Choose an honest first question

Choose the route that fits the reader.

- **Their own question.** Keep their target and start with it. A specific claim can also go directly to Infrastructure.
- **A topic.** Propose a precise question, explain its motivation and check prior work. Treat novelty as a separate claim.
- **A public problem.** Search current sources and follow up on later solutions and corrections.

For the public problem route, [Erdős Problems](https://www.erdosproblems.com/) and [Formal Conjectures](https://github.com/google-deepmind/formal-conjectures) can suggest candidates. Check the original wording, current status and relevant literature before calling a question open. A catalogue label is a lead for that inquiry.

When the user wants to choose a question, offer a few candidates in plain language, or report honestly if you found fewer suitable candidates. For each, identify the source, what is known, what background it requires, and the first real proof or refutation step you can try. Recommend the most approachable candidate with a concrete tractable route. Invite the user to choose, or follow their instruction to choose for them. The accessibility of the statement and the difficulty of the proof can differ. A solved practice problem is a valid learning route if clearly identified. Keep it distinct from a research claim.

Work the agreed problem. At meaningful changes, report the exact progress and next step. Keep partial proofs and counterexamples at their actual scope. If a route stalls, explain the first mathematical obstruction. Ask before switching to a substantially different problem or claiming a narrower one as the answer.

Use [the adaptive-participation guide](adaptive-participation.md) throughout.
Adjust the explanation when the person's reasoning shows a missing
prerequisite. Choose a learning result they can actually inspect. When a
verified result remains too hard, preserve it, keep mastery pending, and offer
a smaller supported result or a packet for another human to help with.

## Let the user learn while the AI works

Offer one optional, short activity tied to the selected question. For divisibility, use a few small numbers and ask what repeats. For an inequality, show one case where an assumption matters. When drafting or formalizing, introduce [Lean](https://lean-lang.org/) as software that checks a precise statement against a mathematical proof. A reader who wants hands-on practice can try the [Natural Number Game from Learn Lean](https://lean-lang.org/learn/). Give an example and time to think before showing an answer. Leave a simple way to return to the same question or skip the activity. The AI remains responsible for the actual research, manuscript and verification work.

If the host permits independent reviewers or parallel agents, use one for source checking or a small learning resource and another for checking the draft-to-Lean claims or independently replaying the prescribed proof. Give each a specific version, scope and check. Use the project's approved verification procedure and existing valid receipts. Record what was actually performed. A delegated model is an AI reviewer. The user's learning activity is optional and supplies no proof or review evidence by itself.

## Hand the verified draft to a real person

Write the draft and finish its matching Lean proof. Before the human review starts, check the actual kernel at the named endpoints using the project's pinned Lean and dependencies, or verify the receipt of that same check when it is current. The accepted derivations must close over their mathematical dependencies with only the declared foundational axioms. [Lean's validation guide](https://lean-lang.org/doc/reference/latest/ValidatingProofs/) explains proof validation and axiom inspection.

Tell the user what the accepted kernel check establishes. “Lean checked that these exact statements follow from their definitions, assumptions, and allowed axioms in the pinned version.” Explain that deciding whether the paper and original question say the very same thing, and assessing novelty or credit, require separate work. A receipt identifies the checked inputs and result. AI statement comparison and replay can prepare the review.

Prepare a side-by-side list of **every in-scope mathematical endpoint**, including the main results and any additional claim advertised as verified. Check the abstract, statements, and conclusion against the theorem map for omitted claims. Give each paper location, precise plain-language statement, and the Lean file and declaration. Make definitions, domains, quantifiers and assumptions visible. Include one small example showing where a hidden assumption could change the claim. The user can review with guidance or have an authorized human reviewer do so. Give the person access to the exact draft, code and definitions. Keep their own per-endpoint judgment or reason, with the reviewed version and the actual reviewer. A general approval or an AI-generated answer is insufficient. Keep uncertainty and disagreements visible, and return mismatches to Research for repair and re-verification. While a human check is pending, report “machine-checked draft, human correspondence pending.” The human can learn about endpoint matching before this review is complete.

For formal Understanding from this route, use the [human endpoint review contract](https://github.com/crabsatellite/proof-engine-understanding/blob/main/skills/proof-engine-understanding/references/outcome.md#first-project-human-endpoint-review). Set its first-project entry policy, bind the actual review to the verified manuscript, Lean sources and receipt, and invoke `session init --require-human-endpoint-review`. Explain that this phase is about being able to say why the result works, use it independently and identify its limits. Teach first, then ask for the person's own explanation, fresh application and boundary judgment. Rework the lesson where they stall. The session remains incomplete while a required answer or verification is open. Keep the person's endpoint judgments separate from their own later understanding. Before an author takes responsibility for a final version, have them check that version, understand its result and scope, and explicitly accept that responsibility.

## Make the result useful to the next person

After understanding is demonstrated, ask whom the user wants to reach. Build an example-first page with [Showcase's first-project handoff](https://github.com/crabsatellite/proof-engine-showcase#first-project-handoff) and bind the exhibit to the current Understanding completion receipt. Let a new reader try it, improve the actual point where they get stuck, and have a different fresh reader try the revised page. Identify simulated readers as simulated. Preserve a handoff with the exact claim and assumptions, the draft and Lean versions, the explanation, a reusable lemma or idea, and any open continuation. A material change to the claim, manuscript or proof reopens the affected review and teaching evidence. Use the user's authorization for any publication, hosting, or sharing.

## Install the first-project tools

In one approved workspace, reuse or obtain the four checked-out sources listed above. Read each README and select compatible revisions. Keep the checked-out sources separate from the user's research files. Python 3.11 or newer is required. Run the following with explicit paths. It installs the four Python packages into one project environment, registers the needed project-local Skill folders, and probes the installed entry points.

```sh
python "<research>/skills/proof-engine-research/scripts/setup_first_project.py" --workspace "<project>" --research "<research>" --infrastructure "<infrastructure>" --understanding "<understanding>" --showcase "<showcase>"
```

Use the environment interpreter reported by the script for subsequent commands. The project Skills are under `.agents/skills`. Invoke them by name or read their installed `SKILL.md` and references directly if the host does not immediately rediscover project skills. External publication workflows begin only in an authorized task for that purpose. Install Lean and its dependencies when the selected proof route requires them, following the project's pinned toolchain. Set up the project’s trusted verification runner separately. For formal Understanding, supply the existing signed receipt and a trusted key as described in the [outcome requirements](https://github.com/crabsatellite/proof-engine-understanding/blob/main/skills/proof-engine-understanding/references/outcome.md). A missing proof or verifier blocks formal entry. Scope the work and state it before substituting evidence.
