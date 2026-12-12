"""One-command launcher for the Hackathon Judge Virtual Rover Arena.

Seeds the demo farm (3 plots, simulated devices) and starts FastAPI on http://127.0.0.1:8000.
Open http://127.0.0.1:8000/demo/rover in any browser.
"""

import os
from pathlib import Path
import subprocess
import sys

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"


def main() -> None:
    py = str(BACKEND_DIR / ".venv" / "Scripts" / "python.exe")
    if not Path(py).exists():
        py = sys.executable

    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env.setdefault("DATABASE_URL", f"sqlite:///{(ROOT_DIR / 'judge_demo.db').as_posix()}")

    print("Seeding demo farm (3 plots, simulated devices, 7-day history)...")
    subprocess.run([py, str(BACKEND_DIR / "scripts" / "seed_demo.py")], env=env, check=True)

    print("\nStarting Virtual Rover Arena at: http://127.0.0.1:8000/demo/rover")
    print("Press Ctrl+C to stop.\n")
    subprocess.run(
        [py, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
        cwd=str(BACKEND_DIR),
        env=env,
        check=True,
    )


if __name__ == "__main__":
    main()
