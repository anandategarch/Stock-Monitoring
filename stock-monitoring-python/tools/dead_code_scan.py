"""tools/dead_code_scan.py — cross-reference simbol vs seluruh repo.

Kandidat "mati" = simbol (fungsi/class/konstanta top-level + method class)
yang namanya TIDAK muncul di file manapun (source/test/tools/workflow/spec/
bat/md) SELAIN baris definisinya sendiri. Konservatif by design:
- pencarian teks mentah → referensi via string/getattr ikut terhitung
- nama sama di modul lain dihitung (over-estimate usage, arah AMAN)
Output: daftar kandidat utk review manual (BUKAN penghapus otomatis).
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT.parent

# File sumber yang dianalisis (definisi simbol)
SRC_FILES = (
    sorted(PROJECT.glob("src/**/*.py"))
    + sorted(PROJECT.glob("tools/*.py"))
    + [PROJECT / f for f in (
        "build_exe.py", "run_app.py", "screenshot_ui.py",
        "screenshot_ui_qt.py", "test_engine_parity.py",
        "test_mock.py", "test_ui_qt.py")]
)

SKIP_NAME_PARTS = {"__pycache__", ".git", "node_modules", "vendor",
                   "docs/screenshots"}


def repo_texts() -> list[tuple[Path, str]]:
    out = []
    for p in REPO_ROOT.rglob("*"):
        if not p.is_file():
            continue
        sp = str(p)
        if any(part in sp for part in SKIP_NAME_PARTS):
            continue
        if p.suffix.lower() not in {".py", ".md", ".json", ".yml", ".yaml",
                                    ".toml", ".spec", ".bat", ".sh", ".txt",
                                    ".cfg", ".ini"}:
            continue
        try:
            out.append((p, p.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            pass
    return out


def collect_defs(path: Path) -> dict[str, list[tuple[int, str]]]:
    """name -> [(lineno, kind)] untuk simbol yang DIDEFINISIKAN di file."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:
        return {}
    defs: dict[str, list[tuple[int, str]]] = {}

    def add(name: str, lineno: int, kind: str):
        defs.setdefault(name, []).append((lineno, kind))

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add(node.name, node.lineno, "func")
        elif isinstance(node, ast.ClassDef):
            add(node.name, node.lineno, "class")
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not (sub.name.startswith("__")
                            and sub.name.endswith("__")):
                        add(sub.name, sub.lineno, "method")
                elif isinstance(sub, ast.Assign):
                    for t in sub.targets:
                        if isinstance(t, ast.Name):
                            add(t.id, sub.lineno, "classattr")
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and not t.id.startswith("_REPO"):
                    add(t.id, node.lineno, "modconst")
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            add(node.target.id, node.lineno, "modconst")
    return defs


def count_occurrences(texts, name: str) -> int:
    """Hitung kemunculan kata `name` di seluruh teks repo (word-boundary)."""
    n = 0
    for _p, txt in texts:
        n += txt.count(name)  # substring count — konservatif (aman)
    return n


def main() -> int:
    texts = repo_texts()
    print(f"File teks repo yang di-scan: {len(texts)}")

    # Kumpulkan definisi per file
    all_defs: list[tuple[Path, str, int, str]] = []
    for f in SRC_FILES:
        for name, locs in collect_defs(f).items():
            for lineno, kind in locs:
                all_defs.append((f, name, lineno, kind))

    print(f"Total definisi simbol: {len(all_defs)}")

    # Hitung kemunculan tiap nama di seluruh repo
    from collections import Counter
    occ = Counter()
    for _f, name, _ln, _kd in all_defs:
        if name not in occ:
            occ[name] = count_occurrences(texts, name)

    # Definisi = 1 kemunculan di baris def + mungkin docstring/alias.
    # Kandidat mati: kemunculan total <= jumlah definisi simbol nama itu
    # (yaitu hanya baris def, tanpa pemakaian).
    ndef = Counter(name for _f, name, _ln, _kd in all_defs)

    candidates = []
    for f, name, lineno, kind in all_defs:
        total = occ[name]
        defs = ndef[name]
        # alias re-export `X = Mixin.X` / import menambah kemunculan;
        # kandidat = total <= defs (hanya def, tanpa konsumen)
        if total <= defs:
            candidates.append((str(f.relative_to(PROJECT)), lineno, name,
                               kind, total, defs))

    print(f"\n=== KANDIDAT DEAD CODE (total kemunculan <= jumlah def) ===")
    for f, ln, name, kind, total, defs in sorted(candidates):
        print(f"  {f}:{ln}  {kind:9s}  {name}  (occ={total}, defs={defs})")

    print(f"\nTotal kandidat: {len(candidates)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
