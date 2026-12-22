"""Read constructor trees printed by the pinned AnTT normalizer."""
import re

# The normal form printer shortens constructor names in scope. Requalify
# each token in the new module. Accept only constructors and numerals, no
# source declarations, binders, comments or arbitrary identifiers.
GROUPS = {
    "Stage": """arg here walkL walkR loopL loopR branch later quote pair wrap
                rebuild select label build form symbol action escape fork arms cycle""",
    "Words": "move modulo fetch write invoke finish math test",
    "Syntax": "add sub mul wrapping bit_and bit_xor shr lt le eq ne",
}
NAMES = {n: prefix + "." + n for prefix, group in GROUPS.items() for n in group.split()}


def term(text):
    tokens = text.replace("(", " ( ").replace(")", " ) ").split()
    output = []
    for token in tokens:
        if token in ("(", ")") or re.fullmatch("[0-9]+", token):
            output.append(token)
        else:
            name = token.removeprefix("S.")
            if name not in NAMES:
                raise ValueError(f"unrecognized image token {token}")
            output.append(NAMES[name])
    return " ".join(output)


IMPORTS = """use Mixer.Stage as Stage
use Mixer.Words as Words
use Mixer.StageWords as WordStage
use RattleLanguage.Syntax as Syntax
"""


def load(path):
    return IMPORTS + f"""
abbrev stored : Stage.Tree
stored = {term(path.read_text())}

pub genuine : stored ≡ WordStage.generated
genuine = refl

pub works : (p : Pipeline.Module) → Pipeline.accepts p ≡ true
    → Same (Pipeline.original p) (Pipeline.load stored p)
works = Pipeline.saved stored genuine
"""
