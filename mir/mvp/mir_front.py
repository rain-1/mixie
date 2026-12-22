"""Generate admission and installation obligations for reified Rattle MIR."""
import backend
import reflect
from frontend import need

IMPORTS = """use Mixer.MIRFront as Front
from RattleLanguage.Syntax use Ty, raw_pointer, unreachable
from RattleMachine.Machine use Steps
from Mixer.Words use link
"""

READ = """
abbrev source : Pipeline.Module
source = elim (Front.recover original) [ some ps ↦ ps | none ↦ [] ]

pub recognized : Front.recover original ≡ some source
recognized = refl

pub reconstructed : Pipeline.compiled source ≡ original
reconstructed = refl
"""

ADMIT = """
pub admitted : Front.Admitted original supplied
admitted = record { program = source; parsed = recognized; valid = accepted;
    fed = fed; exact = reconstructed }

pub imported : AI.load supplied ≡ original
imported = Front.roundtrip original supplied admitted
"""

INSTALL = """
pub mir-result : AI.load returned ≡ output
mir-result = Front.result returned program output decoded exact

pub mir-correct : Same original output
mir-correct = Front.table original supplied admitted budget returned checked output mir-result

pub mir-runs : (a b : State) →
    (Steps (link original) a b → Steps (link output) a b) ×
    (Steps (link output) a b → Steps (link original) a b)
mir-runs a b = Front.states original supplied admitted budget returned checked output mir-result a b
"""
THEOREMS = ["recognized", "reconstructed", "admitted", "imported", "mir-result", "mir-correct", "mir-runs"]


def table(dest):
    # Isolate the complete emitted MIR table. No source module or opcode stream.
    text = (dest / "src/Lib.antt").read_text()
    return text.split("abbrev pub output : List Function\noutput = ", 1)[1].split("pub supported :", 1)[0].strip()


def proposal(pre, source, expression):
    return (IMPORTS + pre + "abbrev original : List Function\noriginal = " + expression
            + "\n" + READ + source)


def prepare(directory, pre, source, expression, env):
    text = proposal(pre, source, expression)
    lib = reflect.prepare(directory, text, env)
    words = list(map(int, backend.decode(reflect.normal(lib, "image", env))))
    need(0 < len(words) <= 16000, "MIR exceeds analyzer capacity")
    text += reflect.returned(words).replace("returned", "supplied")
    text += "pub fed : supplied ≡ image\nfed = refl\n" + ADMIT
    lib.write_text(text)
    reflect.check(lib, env)
    return text, words


def regressions(root, pre, source, env):
    from compile import HERE

    for name in ("join", "recursive"):
        expression = (HERE / "abstract" / (name + ".mir")).read_text()
        text, words = prepare(root / ("import-" + name), pre, source, expression, env)
        yield name, text, words


def negative_tests(pre, source, env):
    from compile import HERE
    from stage import reject

    expression = (HERE / "abstract/recursive.mir").read_text()
    # These inputs still produce proposals. The full record check or the
    # existing operand discipline must independently reject them.
    test = proposal(pre, source, expression)
    reject(test, "(copy 4)) (copy 6)", "(copy 1)) (copy 6)", "reconstructed", env)
    reject(test, "(function 0 [])", "(function 1 [])", "accepted", env)
    reject(test, "(return (copy 2))", "(return (copy 6))", "accepted", env)
    example = proposal(pre, source, (HERE / "abstract/join.mir").read_text())
    reject(example, "result = int u64", "result = Ty.bool", "reconstructed", env)
    reject(example, "cond (copy 3)", "cond (copy 2)", "reconstructed", env)
    reject(example, "(return (copy 5))", "unreachable", "recognized", env)
