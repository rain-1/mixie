"""Re-elaborate and check the arithmetic lemmas in an isolated project."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

with tempfile.TemporaryDirectory(prefix="selfapply-bounds-") as tmp:
    project = Path(tmp)
    (project / "src").mkdir()
    shutil.copyfile(HERE / "Bounds.antt", project / "src/Lib.antt")
    (project / "antt-project.json").write_text('{"name":"GraphBounds","native-extensions":["nat"]}')
    cache = project / "cache"
    subprocess.run(["antt", "check", "src"], cwd=project, check=True,
                   env=dict(os.environ, ANTT_CACHE_DIR=str(cache)))
    subprocess.run(["antt-core", "--kernel", "both", "--allow-native-ext", "nat",
                    "-j", "3", cache], check=True)
