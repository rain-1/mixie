"""Replay the RIV-60 comparison of the Frog proof, oracle and arena source."""

import json
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter

root = Path(__file__).resolve().parents[2]
spec = root / 'mir/sol/frog-spec'
oracle = runpy.run_path(str(root / 'mir/sol/frog-oracle/check.py'))
fixture = json.loads((root / 'mir/sol/frog-oracle/fixture.json').read_text())
cases = [('empty', []), ('singleton', [9]), ('two-step-witness', [0, 1, 0]),
         ('proof-tie', [7, 7, 7])]
cases += [(case['name'], case['heights'])
          for case in fixture['examples'] + fixture['u64_examples']]
begin = perf_counter()
with TemporaryDirectory(prefix='frog-review-') as directory:
    work = Path(directory).resolve()
    src = work / 'src'
    src.mkdir()
    config = json.loads((spec / 'antt-project.json').read_text())
    config.update(name='ReviewCrossCheck', mounts={
        **{name: str((spec / mount).resolve()) for name, mount in config['mounts'].items()},
        'FrogSpec': str(spec),
    })
    (work / 'antt-project.json').write_text(json.dumps(config))
    body = 'from FrogSpec.Energy use energy\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n'

    literals = ['[ ' + ', '.join(map(str, heights)) + ' ]' if heights else '[]'
                for _, heights in cases]
    values = ', '.join(f'energy {literal}' for literal in literals)
    lib = src / 'Lib.antt'
    lib.write_text(body + f'abbrev pub answers : List ℕ\nanswers = [ {values} ]\n')
    antt = root.parent / 'rattle/antt/target/release/antt'
    env = dict(os.environ, ANTT_CACHE_DIR=str(work / 'cache'))
    subprocess.run([antt, 'check', '-j', '3', lib], env=env, check=True)
    nf = subprocess.check_output([antt, 'nf', '-j', '3', lib, 'answers'],
                                 env=env,
                                 text=True).strip().split(' ∷ ')
    if nf.pop() != '[]':
        raise SystemExit('Expected a closed AnTT list of answers')
    antt_costs = list(map(int, nf))
    chez_costs = oracle['arena_answers']([heights for _, heights in cases])
    for (name, heights), antt_cost, (chez_cost, mutant_cost) in zip(cases, antt_costs, chez_costs, strict=True):
        costs = oracle['route_costs'](heights)
        if not antt_cost == min(costs) == chez_cost:
            raise SystemExit(f'{name}: AnTT {antt_cost}, oracle {min(costs)}, Chez {chez_cost}')
        if name == 'two-step-witness' and (mutant_cost, chez_cost) != (2, 0):
            raise SystemExit(f'{name}: expected mutant 2 and Chez 0')
        print(f'{name}: {heights} -> {antt_cost}, {costs.count(antt_cost)}/{len(costs)} optimal routes')
print(f'{len(cases)} AnTT normal forms agree with independent route enumeration and Chez. {perf_counter() - begin:.3f} s')
