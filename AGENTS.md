# Using this repository

When someone asks how to start or resume, choose an [entry point](skills/proof-engine-research/references/entry-points.md) based on their goal, existing work and evidence. For a guided first investigation, use [the first-project guide](skills/proof-engine-research/references/first-project.md). Read the linked READMEs before explaining the roles. Present the plan and ask before installing the first-project tools. Use the user's prior authorization when it already covers this exact setup.

For a request to use Proof Engine, start with [the README](README.md). Select
the smallest workflow that fits the user's input and goal. Install and check its
own runtime in a local project environment. If the README names a Skill, load
that complete folder with its scripts and references.

Do setup and bookkeeping for the user. Ask when you need a missing source, an
audience or learning decision that changes the work, an independent answer, or
authorization to change scope or act externally. Report the result and its
evidence in plain language. Expand the mathematics or workflow when it helps
the user understand the next step, decide, reproduce, or audit.

For a fresh local install, create an isolated environment with
`python -m venv .venv` in the intended project or checkout. Activate it with
`.\.venv\Scripts\Activate.ps1` in PowerShell or
`source .venv/bin/activate` in a POSIX shell. Where activation is unavailable,
use the environment's Python and its sibling CLI executables directly. Install
and run with the same interpreter. Leave existing user-level skills and
environments in place unless the task calls for updating them.
