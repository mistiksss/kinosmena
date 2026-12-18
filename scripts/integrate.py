"""Accept only known syntax and safe permutations of the seed dependency graph."""

import ast
import re
import sys
from pathlib import Path


def check(ok):
    if not ok:
        raise ValueError("Unexpected module structure")


def functions(source):
    return {f.name: f for f in ast.parse(source).body if isinstance(f, ast.FunctionDef)}


def replace(source, fn, code):
    lines = source.splitlines()
    lines[fn.lineno - 1 : fn.end_lineno] = code.splitlines()
    return "\n".join(lines) + "\n"


def integrate(response, root):
    blocks = re.findall(
        r"```(?:python|py|javascript|js)\s*\n(.*?)```",
        response,
        re.DOTALL | re.IGNORECASE,
    )
    check(len(blocks) == 3)
    loader, planner, js = blocks
    demo = root / "festival/demo.py"
    module = root / "festival/planner.py"
    frontend = root / "static/schedule.js"
    original = demo.read_text()
    ref = functions(original)["load"]
    generated = functions(loader)["load"]
    # Compare each call as syntax, not as executable agent text.
    template = ast.parse(ast.unparse(ref)).body[0]
    template.body = generated.body
    check(ast.dump(template) == ast.dump(generated))
    check(sorted(map(ast.dump, ref.body)) == sorted(map(ast.dump, generated.body)))
    order = [stmt.value.func.id for stmt in generated.body]
    check(
        order[-1] == "seed_tickets"
        and all(
            order.index(k) < order.index("seed_shows")
            for k in ("seed_halls", "seed_staff", "seed_films")
        )
    )
    original = replace(original, ref, ast.unparse(generated))

    code = module.read_text()
    for name in ("audit", "unplaced"):
        fn = functions(planner)[name]
        expected = functions(code)[name]
        check(ast.dump(fn) == ast.dump(expected))
        code = replace(code, expected, ast.unparse(fn))

    def normalize(text):
        return (
            re.sub(r"\s+", "", text.replace("'live'", '"live"'))
            .replace("(s)=>", "s=>")
            .replace(",)", ")")
        )

    check(normalize(js) == normalize(frontend.read_text()))
    check(not re.search(r"return[^\S\n]*\n", js))
    demo.write_text(original)
    module.write_text(code)
    frontend.write_text(js.strip() + "\n")


if __name__ == "__main__":
    integrate(Path(sys.argv[1]).read_text(), Path.cwd())
