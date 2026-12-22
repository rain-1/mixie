"""Generate the actual six functions and prove equality to the Words compiler."""
from pathlib import Path
import os
import shutil
import sys
import tempfile

from project import MIR

sys.path.insert(0, str(MIR / "mvp"))
import backend
import bootstrap
import correspondence
from compile import certificate

PACKED = MIR / "native/packed"


def evaluator(folder):
    with tempfile.TemporaryDirectory() as work:
        program, lib = bootstrap.module(Path(work), MIR / "mvp/mixie.word", True)
        table = backend.decode(bootstrap.normal(lib, "bodies", os.environ))
        source = bootstrap.IMPORTS + lib.read_text()
    source += certificate(program, table) + bootstrap.REFINEMENT
    (folder / "src/Evaluator.antt").write_text(source)
    shutil.copy(PACKED / "Whole.antt", folder / "src")
    (folder / "src/Lib.antt").write_text("pub mod Evaluator\npub mod Whole\n")
    return program, table


def correspondence_proof(folder, program, table):
    entries = "".join(correspondence.entry(i, n, body)
                      for i, ((n, _), body) in enumerate(zip(program, table, strict=True)))
    source = """mod Certificate (loc : Mixer.StageAddress.Location) where
use Mixer.StageMachine as B
use Mixer.StageCode as C
use Mixer.StageRulesAt loc as R
use Mixer.StageScalar as U
use Mixer.StageLinkAt loc as L
from Mixer.Words use make
from RattleLanguage.Syntax use Function, add, assign, binary, bit_and, call, cond, constant,
    copy, deref, eq, function, further, int, le, load, local_types, lt, mul, ne, operand,
    return, seq, shr, skip, store, sub, u64, wrapping
from native.Bool use eqb, leb, ltb
from RattleLanguage.Value use bool
from std.Option use some
from std.Path use ap, refl, ◌∙◌
from std.Bool use cond as choose
from std.List use List, [], ◌∷◌, ◌++◌
use Build.Evaluator as E
from Build.Whole use main

abbrev pub output : List Function
output = E.output ++ [ main ]
""" + entries + """
pub linked : L.All output E.table
linked = L.bundle output E.table E.matches run-main run-static run-evaluate run-hits run-apply run-alloc
"""
    (folder / "src/Certificate.antt").write_text(source)
