"""Install the five source components into an authorized project environment."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import venv


PACKAGES = {
    "research": "proof-engine-research",
    "infrastructure": "proof-engine-infrastructure",
    "paper": "paper-infrastructure",
    "understanding": "proof-engine-understanding",
    "showcase": "proof-engine-showcase",
}

SKILLS = {
    "research": ("skills/proof-engine-research",),
    "paper": (
        "skills/paper-round-workflow",
        "skills/paper-revision-response-workflow",
        "skills/paper-final-submission-workflow",
        "skills/ssrn-zenodo-deposit-workflow",
    ),
    "understanding": ("skills/proof-engine-understanding",),
    "showcase": ("src/proof_engine_showcase/proof-engine-showcase",),
}


def _files(folder: Path) -> dict[Path, bytes]:
    return {
        path.relative_to(folder): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"
    }


def _run(*args: str | Path, stdout=None, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(
        list(map(str, args)), check=True, text=True, stdout=stdout, stdin=subprocess.DEVNULL, env=env
    )


def install(workspace: Path, checkouts: dict[str, Path]) -> None:
    if not workspace.is_dir():
        raise ValueError("Select an existing, authorized project directory")
    skills_root = workspace / ".agents/skills"
    tools_root = workspace / ".proof-engine-tools"
    environment = tools_root / "venv"
    for path in (skills_root.parent, skills_root, tools_root, environment):
        if path.is_symlink() or not path.resolve().is_relative_to(workspace):
            raise ValueError(f"Project installation path escapes the workspace: {path}")
    skills = []
    for name, repo in checkouts.items():
        project = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        if project["name"] != PACKAGES[name]:
            raise ValueError(f"Expected source for {PACKAGES[name]}, got {project['name']}")
        for path in SKILLS.get(name, ()):
            source = repo / path
            if not (source / "SKILL.md").is_file():
                raise ValueError(f"Missing skill folder in {name}: {path}")
            target = skills_root / source.name
            if target.is_symlink() or not target.resolve().is_relative_to(workspace):
                raise ValueError(f"Skill destination escapes the workspace: {target}")
            if target.exists():
                if not target.is_dir() or _files(target) != _files(source):
                    raise ValueError(f"Different project skill already exists: {target}")
            else:
                skills.append((source, target))

    marker = tools_root / ".first-project-environment"
    if tools_root.exists() and (marker.is_symlink() or not marker.is_file()):
        raise ValueError(f"Existing tool directory belongs to another setup: {tools_root}")
    tools_root.mkdir(exist_ok=True)
    marker.touch(exist_ok=True)
    if not (environment / "pyvenv.cfg").is_file():
        venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")

    _run(python, "-m", "pip", "install", "--disable-pip-version-check", *checkouts.values())
    _run(python, "-m", "pip", "check")
    probe_env = {
        key: value for key, value in os.environ.items()
        if key != "PYTHONPATH" and not key.startswith(("PROOF_ENGINE_", "PAPER_INFRASTRUCTURE_"))
    }
    probe_env.update(dict.fromkeys((
        "PROOF_ENGINE_CONFIG", "PROOF_ENGINE_RESEARCH_CONFIG",
        "PROOF_ENGINE_UNDERSTANDING_CONFIG", "PAPER_INFRASTRUCTURE_CONFIG",
    ), ""))
    _run(python, "-m", "research_cli", "version", env=probe_env)
    _run(python, "-m", "proof_engine", "version", env=probe_env)
    _run(python, "-m", "paper_infrastructure.cli", "--help", stdout=subprocess.DEVNULL, env=probe_env)
    help_text = _run(
        python, "-m", "proof_engine_understanding", "init", "--help", stdout=subprocess.PIPE, env=probe_env
    ).stdout
    if "--require-human-endpoint-review" not in help_text:
        raise ValueError("Use an Understanding checkout that supports first-project human review")
    _run(python, "-m", "proof_engine_showcase.cli", "--version", env=probe_env)

    skills_root.mkdir(parents=True, exist_ok=True)
    for source, target in skills:
        with tempfile.TemporaryDirectory(dir=skills_root, prefix=".proof-engine-copy-") as temporary:
            prepared = Path(temporary) / source.name
            shutil.copytree(source, prepared, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            if target.exists():
                if not target.is_dir() or _files(target) != _files(source):
                    raise ValueError(f"Different project skill already exists: {target}")
            else:
                prepared.rename(target)
    print(f"First-project Python: {python}")
    print(f"Project skills: {skills_root}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    for name in PACKAGES:
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    try:
        install(args.workspace.resolve(), {name: getattr(args, name).resolve() for name in PACKAGES})
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Setup incomplete: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
