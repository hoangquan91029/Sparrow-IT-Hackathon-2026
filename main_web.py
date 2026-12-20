"""Start the local Sparrow web interface."""

import os
import runpy
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    environment = root / ".tools" / "venv"
    python = environment / "bin" / "python"
    if python.is_file() and Path(sys.prefix).resolve() != environment.resolve():
        os.execv(python, [str(python), str(root / "main_web.py"), *sys.argv[1:]])
    sys.path.insert(0, str(root))
    runpy.run_path(str(root / "web-demo" / "live_server.py"), run_name="__main__")


if __name__ == "__main__":
    main()
