"""Cross-process tests of incremental object publication."""

import hashlib
import multiprocessing
import os
from pathlib import Path
import signal
import tempfile
import unittest
from unittest.mock import patch

from modular.incremental import cas


CONTEXT = multiprocessing.get_context("spawn")
TIMEOUT = 15


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _publish(store, cache, manifest, barrier, paused):
    original_replace = Path.replace
    first = True

    def replace(source, target):
        nonlocal first
        if not first:
            return original_replace(source, target)
        first = False
        if barrier is not None:
            barrier.wait(TIMEOUT)
        result = original_replace(source, target)
        if paused is not None:
            paused.set()
            signal.pause()
        return result

    with patch.object(Path, "replace", replace):
        cas.publish(store, cache, manifest)


class PublicationRaceTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="incremental-race-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        fixture = os.environ.get("OANTT_RACE_FIXTURES")
        samples = {}
        if fixture is not None:
            for path in sorted(Path(fixture).rglob("*.oantt")):
                data = path.read_bytes()
                if len(data) > 1:
                    samples[_digest(data)] = data
                if len(samples) == 4:
                    break
            self.assertEqual(len(samples), 4, f"need four distinct objects in {fixture}")
        else:
            samples = {index: bytes([index]) * 4096 for index in range(1, 5)}
        self.objects = dict(zip(("a.oantt", "b.oantt", "c.oantt", "d.oantt"), samples.values()))
        self.manifest = {name: _digest(data) for name, data in self.objects.items()}

    def cache(self, label, names):
        path = self.root / label
        path.mkdir()
        for name in names:
            (path / name).write_bytes(self.objects[name])
        return path, {name: self.manifest[name] for name in names}

    def start_worker(self, store, cache, manifest, *, barrier=None, paused=None):
        worker = CONTEXT.Process(target=_publish, args=(store, cache, manifest, barrier, paused))
        worker.start()
        self.addCleanup(self.stop_worker, worker)
        return worker

    @staticmethod
    def stop_worker(worker):
        if worker.is_alive():
            worker.kill()
        worker.join(TIMEOUT)
        worker.close()

    def test_overlapping_publishers_repair_conflict_and_restore_independent_hits(self):
        for round_number in range(3):
            with self.subTest(round=round_number):
                store = self.root / f"store-{round_number}"
                store.mkdir()
                cas.blob(store, self.manifest["a.oantt"]).write_bytes(self.objects["a.oantt"][:1])
                barrier = CONTEXT.Barrier(6)
                workers = []
                for index in range(6):
                    names = ("a.oantt", ("b.oantt", "c.oantt", "d.oantt")[index % 3])
                    cache, manifest = self.cache(f"worker-{round_number}-{index}", names)
                    workers.append(self.start_worker(store, cache, manifest, barrier=barrier))
                for worker in workers:
                    worker.join(TIMEOUT)
                    self.assertEqual(worker.exitcode, 0)
                self.assertEqual({path.name for path in store.iterdir()}, set(self.manifest.values()))
                restored = self.root / f"restored-{round_number}"
                self.assertEqual(cas.restore(store, restored, self.manifest), sorted(self.manifest))
                for name, data in self.objects.items():
                    self.assertEqual((restored / name).read_bytes(), data)
                    (restored / name).write_bytes(b"edited")
                    self.assertEqual(cas.blob(store, self.manifest[name]).read_bytes(), data)

    def test_kill_between_installs_never_restores_staged_or_corrupt_bytes(self):
        names = ("a.oantt", "b.oantt")
        cache, manifest = self.cache("publisher", names)
        store = self.root / "store"
        store.mkdir()
        cas.blob(store, manifest["b.oantt"]).write_bytes(self.objects["b.oantt"][:1])
        paused = CONTEXT.Event()
        worker = self.start_worker(store, cache, manifest, paused=paused)
        self.assertTrue(paused.wait(TIMEOUT), "publisher did not reach the first install")
        worker.kill()
        worker.join(TIMEOUT)
        self.assertEqual(worker.exitcode, -signal.SIGKILL)

        partial = self.root / "partial"
        self.assertEqual(cas.restore(store, partial, manifest), ["a.oantt"])
        self.assertEqual({path.name for path in partial.iterdir()}, {"a.oantt"})
        self.assertEqual((partial / "a.oantt").read_bytes(), self.objects["a.oantt"])

        cas.publish(store, cache, manifest)
        repaired = self.root / "repaired"
        self.assertEqual(cas.restore(store, repaired, manifest), sorted(manifest))
        for name in names:
            self.assertEqual((repaired / name).read_bytes(), self.objects[name])


if __name__ == "__main__":
    unittest.main()
