import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
venv_python = root / "venv" / "bin" / "python"
if venv_python.exists() and Path(sys.prefix).resolve() != (root / "venv").resolve():
    os.execv(venv_python, [str(venv_python), str(root / "review.py"), *sys.argv[1:]])

sys.path.insert(0, str(root / "src"))
from llm_toolkit.review import main

main()
