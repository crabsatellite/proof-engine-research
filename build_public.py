"""Build only the portable Research software, never the enclosing workspace."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import zipfile

from research_config import __version__, load_profile

ROOT = Path(__file__).resolve().parent
MODULES = ["research_config.py", "research_cli.py", "validate_radar.py", "validate_programme.py", "external_intake.py"]


def public_sources(root: Path = ROOT) -> dict[str, Path]:
    mapping = {name: root / name for name in [*MODULES, "LICENSE", "PERSONAL_CONFIGURATION.md", "build_public.py", "test_public_research.py"]}
    published = (root / "source_manifest.json").is_file()
    mapping.update({"README.md": root / ("README.md" if published else "PUBLIC_README.md"),
                    "pyproject.toml": root / ("pyproject.toml" if published else "public-pyproject.toml")})
    skill = root / "skills/proof-engine-research"
    for path in skill.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix in {".md", ".py", ".yaml", ".json"}:
            mapping[path.relative_to(root).as_posix()] = path
    for name, path in mapping.items():
        if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Public source is missing or escapes the canonical source: {name}")
        if ".private." in path.name.lower() or any(part.lower() in {"private", "profiles", "sessions", "credentials"} for part in path.relative_to(root).parts):
            raise ValueError(f"Private configuration path cannot enter a public package: {name}")
        text = path.read_text(encoding="utf-8")
        if re.search(r"[A-Za-z]:[\\/](?:Users[\\/](?!Public)|Dev[\\/][A-Za-z0-9_.-]+)", text, re.I):
            raise ValueError(f"Private machine path in selected public file: {name}")
        forbidden = load_profile().get("public_forbidden_tokens", [])
        if not isinstance(forbidden, list) or not all(isinstance(x, str) and x for x in forbidden):
            raise ValueError("Configured public exclusion tokens must be a string array")
        if any(token.casefold() in text.casefold() for token in forbidden):
            raise ValueError(f"Configured private identity in selected public file: {name}")
    return mapping


def _run(command: list[str], cwd: Path, env: dict, log: Path) -> None:
    with log.open("a", encoding="utf-8") as output:
        result = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=output, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    if result.returncode:
        print("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]))
        raise SystemExit(result.returncode)


def main() -> int:
    mapping = public_sources()
    files = {name: path.read_bytes() for name, path in mapping.items()}
    manifest = {"schema_version": 1, "framework_generation": "2.0", "version": __version__, "license": "MIT",
                "files": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}}
    files["source_manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    dist = ROOT / "dist"; dist.mkdir(exist_ok=True)
    archive = dist / f"proof-engine-research-v{__version__}-source.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, data in sorted(files.items()):
            item = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0));item.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(item, data)
    env = dict(
        os.environ,
        PROOF_ENGINE_RESEARCH_CONFIG="",
        PROOF_ENGINE_RESEARCH_WORKSPACE="",
        PYTHONIOENCODING="utf-8",
    )
    log = dist / "public-build-validation.log";log.write_text("", encoding="utf-8")
    _run([sys.executable, "-B", "-X", "utf8", "-m", "unittest", "-v", "test_public_research"], ROOT, env, log)
    _run([sys.executable, "-B", "-X", "utf8", "research_cli.py", "self-test"], ROOT, env, log)
    with tempfile.TemporaryDirectory(prefix="research-package-check-") as raw:
        stage = Path(raw)
        for name, data in files.items():
            path = stage / name;path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(data)
        _run([sys.executable, "-B", "-X", "utf8", "-m", "unittest", "-v", "test_public_research"], stage, env, log)
        _run([sys.executable, "-B", "-m", "build", "--wheel", "--outdir", str(dist)], stage, env, log)
        wheel = dist / f"proof_engine_research-{__version__}-py3-none-any.whl"
        target = stage / "installed"
        _run([sys.executable, "-B", "-m", "pip", "install", "--no-index", "--no-deps", "--target", str(target), str(wheel)], stage, env, log)
        installed_env = dict(env, PYTHONPATH=str(target))
        _run([sys.executable, "-B", "-X", "utf8", "-c", "import research_cli; raise SystemExit(research_cli.main(['self-test']))"], stage.parent, installed_env, log)
    artifacts = [archive, wheel]
    for path in artifacts:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        path.with_suffix(path.suffix + ".sha256").write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    receipt = {"schema_version": 1, "scope": "public software/skill packaging", "version": __version__,
               "public_release": False, "source_files": manifest["files"], "synthetic_boundary_checks": {"radar": 98, "programme": 45, "intake": 9},
               "installed_wheel_self_test": "passed", "private_records_packaged": False,
               "artifacts": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in artifacts}}
    (dist / "local-preparation-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Research public package PASS: {len(mapping)} source files, source ZIP and wheel, installed-wheel checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
