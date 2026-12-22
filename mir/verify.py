"""Check the MIR project and all its dependencies in an isolated cache."""
import os
import subprocess
import sys
import tempfile


def main():
    with tempfile.TemporaryDirectory() as cache:
        os.environ["ANTT_CACHE_DIR"] = cache
        subprocess.run(["antt", "check", "src"], check=True)
        subprocess.run(
            ["antt-core", "--kernel", "both", "--allow-native-ext", "nat,char,string",
             "-j", "3", cache], check=True
        )
        subprocess.run([sys.executable, "-B", "test.py"], check=True)
        subprocess.run([sys.executable, "-B", "test_recursive.py"], check=True)
        subprocess.run([sys.executable, "-B", "test_arena.py"], check=True)
        subprocess.run([sys.executable, "-B", "test_dependent.py"], check=True)
        subprocess.run([sys.executable, "-B", "test_packed.py"], check=True)
        subprocess.run([sys.executable, "-B", "test_runtime.py"], check=True)
        subprocess.run([sys.executable, "-B", "test_globals.py"], check=True)
        subprocess.run([sys.executable, "-B", "test_vectors.py"], check=True)


if __name__ == "__main__":
    main()
