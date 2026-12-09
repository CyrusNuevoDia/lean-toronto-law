#!/usr/bin/env python3
"""Require the named proofs to reject plausible mistakes about §349-5."""
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
MODEL = "TorontoLaw/AnimalRescue.lean"
MUTATIONS = [
    (MODEL, "| .hypotheticalCatReference => qualifies",
     "| .hypotheticalCatReference => .no", "establishedFlipIff"),
    (MODEL, "(decide (6 < f.cats))", "(decide (7 < f.cats))", "sevenRescueCatsFlips"),
    (MODEL, "| .hypotheticalCatReference => qualifies",
     "| .hypotheticalCatReference => if qualifies = .unknown then .no else qualifies",
     "sevenCatsWithUnknownRescue"),
    ("tests/AnimalRescueSource.lean", 'prints 10 4 "349-5B" = false ∧',
     'prints 10 4 "349-5B" = true ∧', "reviewedChapter349Evidence"),
]


def main():
    with TemporaryDirectory(prefix="toronto-rescue-mutants-") as scratch:
        for i, (module, target, replacement, expected) in enumerate(MUTATIONS):
            source = (ROOT / module).read_text(encoding="utf-8")
            if source.count(target) != 1:
                raise SystemExit(f"Mutation no longer identifies exactly one line: {expected}")
            mutant = source.replace(target, replacement)
            path = Path(scratch) / f"Mutant{i}.lean"
            path.write_text(mutant, encoding="utf-8")
            result = subprocess.run(
                ["lake", "env", "lean", str(path)], cwd=ROOT, capture_output=True, text=True
            )
            diagnostics = result.stdout + result.stderr
            rejected = set()
            for line in re.findall(r"\.lean:(\d+):\d+: error:", diagnostics):
                names = re.findall(r"^theorem (\w+)", "\n".join(mutant.splitlines()[:int(line)]), re.M)
                if names:
                    rejected.add(names[-1])
            if result.returncode == 0 or expected not in rejected:
                raise SystemExit(f"Expected {expected} to reject its mutant:\n{diagnostics}")
            print(f"Rejected mutant: {expected}")


if __name__ == "__main__":
    main()
