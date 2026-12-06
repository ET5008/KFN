"""Build a self-contained, interactive dependency map of the KFN codebase.

Stdlib only. Graph rendering uses the Cytoscape copy already installed in
frontend/node_modules, inlined into the page so it works offline.

    python tools/codemap/build.py            # writes tools/codemap/site/index.html
    python tools/codemap/build.py --serve    # ...and serves it on http://localhost:8765
"""
from __future__ import annotations

import argparse
import ast
import functools
import http.server
import json
import re
import subprocess
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SITE = HERE / "site"
CYTOSCAPE = ROOT / "frontend/node_modules/cytoscape/dist/cytoscape.min.js"

TS_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(\s*|^\s*import\s+)["'](\.[^"']+)["']""", re.M)
CONTRACT_NAME = re.compile(r"\b([a-z_]+)\.json\b")


def repo_files(include_migrations: bool) -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    keep = []
    for f in sorted(set(out)):
        p = PurePosixPath(f)
        if f.startswith("tools/codemap/"):
            continue
        if "/migrations/" in f and not include_migrations:
            continue
        if p.suffix in {".py", ".ts", ".tsx"}:
            keep.append(f)
        elif p.suffix == ".json" and f.startswith("contracts/"):
            keep.append(f)
        elif p.suffix == ".md" and (len(p.parts) == 1 or f.startswith(("contracts/", "deploy/", "frontend/"))):
            keep.append(f)
    return keep


def area_of(f: str) -> str:
    rules = [
        ("backend/grouping/tests/", "grouping tests"),
        ("backend/grouping/", "grouping"),
        ("backend/api/tests/", "api tests"),
        ("backend/api/", "api"),
        ("backend/config/", "config"),
        ("backend/", "config"),
        ("frontend/src/pages/", "frontend pages"),
        ("frontend/src/components/", "frontend components"),
        ("frontend/src/test/", "frontend tests"),
        ("frontend/", "frontend"),
        ("contracts/", "contracts"),
        ("scripts/", "scripts"),
        ("deploy/", "deploy"),
    ]
    for prefix, area in rules:
        if f.startswith(prefix) and not f.endswith(".md"):
            return area
    return "docs"


def group_of(f: str) -> str:
    parent = str(PurePosixPath(f).parent)
    if parent == ".":
        return "(root)"
    return parent


# ---------------------------------------------------------------- Python imports
def py_module_index(files: list[str]) -> dict[str, str]:
    """Map dotted module names (rooted at backend/ and at repo root) to files."""
    index = {}
    for f in files:
        if not f.endswith(".py"):
            continue
        p = PurePosixPath(f)
        for base in ("backend", ""):
            if base and not f.startswith(base + "/"):
                continue
            rel = p.relative_to(base) if base else p
            parts = list(rel.with_suffix("").parts)
            if parts[-1] == "__init__":
                parts = parts[:-1]
            if parts:
                index.setdefault(".".join(parts), f)
    return index


def py_package_of(f: str) -> list[str]:
    p = PurePosixPath(f)
    parts = list(p.parent.parts)
    if parts and parts[0] == "backend":
        parts = parts[1:]
    return parts


def py_analyse(f: str, src: str, index: dict[str, str]) -> tuple[set[str], list[str]]:
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return set(), []
    symbols = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    targets: set[str] = set()

    def resolve(mod: str):
        # Longest prefix that is a known module.
        parts = mod.split(".")
        while parts:
            hit = index.get(".".join(parts))
            if hit:
                return hit
            parts.pop()
        return None

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if (t := resolve(a.name)):
                    targets.add(t)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                pkg = py_package_of(f)
                pkg = pkg[: len(pkg) - (node.level - 1)] if node.level > 1 else pkg
                base = ".".join(pkg + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            # `from pkg import submodule` -> prefer the submodule file.
            for a in node.names:
                t = index.get(f"{base}.{a.name}") if base else None
                if t:
                    targets.add(t)
                elif (t := resolve(base)):
                    targets.add(t)
    targets.discard(f)
    return targets, symbols


# ---------------------------------------------------------------- TS imports
def ts_analyse(f: str, src: str, fileset: set[str]) -> set[str]:
    targets = set()
    base = PurePosixPath(f).parent
    for spec in TS_IMPORT.findall(src):
        joined = PurePosixPath(*_normalise((base / spec).parts))
        for cand in (str(joined), *(f"{joined}{ext}" for ext in (".ts", ".tsx", "/index.ts", "/index.tsx"))):
            if cand in fileset:
                targets.add(cand)
                break
    return targets


def _normalise(parts):
    out = []
    for p in parts:
        if p == "..":
            out.pop()
        elif p != ".":
            out.append(p)
    return out


# ---------------------------------------------------------------- build
def build(include_migrations: bool) -> dict:
    files = repo_files(include_migrations)
    fileset = set(files)
    index = py_module_index(files)
    contracts = {PurePosixPath(f).stem: f for f in files if f.startswith("contracts/") and f.endswith(".json")}

    nodes, edges = [], []
    for f in files:
        src = (ROOT / f).read_text(encoding="utf-8", errors="replace")
        lines = src.count("\n") + (0 if src.endswith("\n") or not src else 1)
        symbols: list[str] = []
        imports: set[str] = set()
        if f.endswith(".py"):
            imports, symbols = py_analyse(f, src, index)
        elif f.endswith((".ts", ".tsx")):
            imports = ts_analyse(f, src, fileset)
        nodes.append({"id": f, "label": PurePosixPath(f).name, "area": area_of(f),
                      "group": group_of(f), "lines": lines, "symbols": symbols})
        for t in sorted(imports):
            edges.append({"source": f, "target": t, "kind": "import"})
        if not f.startswith("contracts/") or f.endswith(".md"):
            for name in sorted(set(CONTRACT_NAME.findall(src)) & contracts.keys()):
                if contracts[name] != f:
                    edges.append({"source": f, "target": contracts[name], "kind": "contract"})
    return {"nodes": nodes, "edges": edges}


@functools.lru_cache
def template() -> str:
    return (HERE / "template.html").read_text(encoding="utf-8")


def write_site(data: dict) -> Path:
    if not CYTOSCAPE.exists():
        raise SystemExit(f"Missing {CYTOSCAPE.relative_to(ROOT)}: run `npm install` in frontend/ first.")
    cy = CYTOSCAPE.read_text(encoding="utf-8").replace("</script", "<\\/script")
    payload = json.dumps(data).replace("</", "<\\/")
    html = template().replace("/*__CYTOSCAPE__*/", cy).replace('"__DATA__"', payload)
    SITE.mkdir(exist_ok=True)
    out = SITE / "index.html"
    out.write_text(html, encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serve", nargs="?", const=8765, type=int, metavar="PORT", help="serve the site (default port 8765)")
    ap.add_argument("--migrations", action="store_true", help="include Django migrations")
    args = ap.parse_args()

    data = build(args.migrations)
    out = write_site(data)
    print(f"Wrote {out.relative_to(ROOT)}: {len(data['nodes'])} files, {len(data['edges'])} edges")

    if args.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
        with http.server.ThreadingHTTPServer(("127.0.0.1", args.serve), handler) as srv:
            print(f"Serving on http://localhost:{args.serve}  (Ctrl+C to stop)")
            try:
                srv.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
