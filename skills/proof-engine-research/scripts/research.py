"""Run the generic Research CLI through an explicit or configured runtime."""
from pathlib import Path
import json
import os
import sys

args = list(sys.argv[1:])
candidates = []
if "--runtime" in args:
    i = args.index("--runtime")
    if i + 1 >= len(args):
        raise SystemExit("--runtime requires a directory")
    candidates.append(Path(args[i + 1]).expanduser())
    del args[i:i + 2]
elif os.environ.get("PROOF_ENGINE_RESEARCH_RUNTIME"):
    candidates.append(Path(os.environ["PROOF_ENGINE_RESEARCH_RUNTIME"]).expanduser())
else:
    candidates.append(Path(__file__).resolve().parents[3])
    value = os.environ.get("PROOF_ENGINE_RESEARCH_CONFIG")
    profile = Path(value).expanduser() if value else Path.home()/".config/proof-engine/research.private.json"
    if value != "" and (value is not None or profile.is_file()):
        try:
            data = json.loads(profile.read_text(encoding="utf-8-sig"))
            if data.get("schema_version") != 1:
                raise ValueError("Unsupported profile")
            if data.get("runtime"):
                candidates.append(Path(data["runtime"]).expanduser())
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            raise SystemExit("Cannot read selected Research runtime configuration") from exc
for path in candidates:
    if (path/"research_cli.py").is_file():
        sys.path.insert(0, str(path.resolve()))
        break
else:
    try:
        import research_cli
    except ImportError as exc:
        raise SystemExit("Select the installed Research runtime with --runtime") from exc
from research_cli import main
if __name__ == "__main__":
    raise SystemExit(main(args))
