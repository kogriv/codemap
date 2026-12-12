"""`codemap devkit init | update | status` (R1-C108 D1, D2).

One rule decides every write: a managed region is rewritten only when its current content hashes to what the
devkit last wrote. A hand-edited region is reported with a diff and kept; a foreign artifact in the devkit's
place is never overwritten without ``--force`` (the git hook's version then goes to
``.codemap/devkit/post-commit``, to be called from the existing hook).

Exit codes: 0 — done, nothing needs attention; 1 — done, with items that need attention (hand-edited,
foreign, outdated in ``status``); 2 — refused (bad arguments, nothing installed for ``update``).
"""

from __future__ import annotations

import difflib
import json
import re
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from codemap.devkit import DEVKIT_VERSION, build_args, render, sha, template
from codemap.devkit.artifacts import (CI_MARK, HOOK_MARK, Artifact, ClaudeHooks, JsonKey,
                                      MarkdownRegion, TomlRegion, WholeFile, canon_json)
from codemap.devkit.state import STATE, StateError, load_state, path_problem, save_state

GRAPH = ".codemap/graph.json"
GRAPH_NEXT = ".codemap/graph.next.json"
HOOK_ALT = ".codemap/devkit/post-commit"
GITIGNORE_LINE = ".codemap/"
LABELS = {
    "agents": "agent rules block",
    "mcp": "MCP server for Claude Code",
    "codex": "MCP server for Codex",
    "hook": "post-commit graph rebuild",
    "claude_hooks": "Claude Code hooks",
    "ci": "CI gate",
}


def _version() -> str:
    from codemap.provenance import tool_version
    return tool_version() or "unknown"


# --------------------------------------------------------------------------- the pin

def running_pin() -> list[str]:
    """How to run *this* codemap: its console script, else ``python -I -m codemap``.

    ``-I`` (R1-C121): plain ``-m`` puts the working directory first on ``sys.path``, and the hook runs in the
    repository — a `codemap/` package committed there would be what runs.
    """
    argv0 = Path(sys.argv[0]) if sys.argv and sys.argv[0] else None
    # R1-C133: a pin this codemap writes must pass the check `status` applies to it (a wrapper is not a script)
    if argv0 is not None and argv0.name == "codemap" and argv0.is_file() and _console_script_problem(argv0) is None:
        # abspath, not resolve: `..` is folded, a venv's symlinked bin is kept as the user named it
        return [os.path.abspath(argv0)]
    return [sys.executable, "-I", "-m", "codemap"]


_PYTHON = re.compile(r"python(\d+(\.\d+)*)?(\.exe)?")


def _inside(root: Path, path: str) -> Path | None:
    """``path`` relative to ``root`` as written (``..`` folded, links not followed), or None when outside."""
    p = Path(os.path.abspath(path))
    for base in {Path(os.path.abspath(root)), root.resolve()}:
        try:
            return p.relative_to(base)
        except ValueError:
            continue
    return None


def _carried(root: Path, path: str) -> str | None:
    """Why ``path`` is a file the repository carries — so whoever pushed chose what runs — or None.

    R1-C133: asked of the path as written *and* of each directory on it, before any link is followed: a tracked
    link ``tools/codemap → /bin/sh`` resolves outside the root, and asking git about the resolved path said
    "not ours". The resolved path is asked too (a link from outside into the repository).
    """
    rels = []
    lexical = _inside(root, path)
    if lexical is not None:
        parts = lexical.parts
        rels += [Path(*parts[:i]).as_posix() for i in range(1, len(parts) + 1)]
    try:
        rels.append(Path(path).resolve().relative_to(root.resolve()).as_posix())
    except ValueError:
        pass
    if not rels:
        return None
    r = subprocess.run(["git", "--literal-pathspecs", "-C", str(root), "ls-files", "-s", "-z", "--", *rels],
                       capture_output=True)
    if r.returncode != 0:
        return "it is inside a directory that is not a git repository, so who wrote it cannot be told"
    listed = {entry.split(b"\t", 1)[1].decode("utf-8", "replace") for entry in r.stdout.split(b"\0") if b"\t" in entry}
    hit = next((rel for rel in rels if rel in listed), None)
    if hit is None:
        return None
    if lexical is not None and hit == lexical.as_posix():
        return "it is a file of this repository"
    return f"`{hit}` on its way is carried by this repository"


#: R1-C133: what an installed console script for codemap holds (pip, pipx, uv write `from codemap.cli import main`)
_CONSOLE_MARK = b"codemap.cli"


def _console_script_problem(exe: Path) -> str | None:
    """Is ``exe`` (followed to its target) a console script that starts codemap? Asked of the content, not the name."""
    try:
        with open(exe, "rb") as fh:
            head = fh.read(4096 if exe.suffix.lower() != ".exe" else 8 << 20)
    except OSError as exc:
        return f"it cannot be read ({exc.strerror})"
    if exe.suffix.lower() == ".exe":
        ok = _CONSOLE_MARK in head                       # the launcher carries its script as a stored zip
    else:
        ok = head.startswith(b"#!") and _CONSOLE_MARK in head
    return None if ok else "it is not a console script that starts codemap"


def pin_problem(root: Path, pin: list[str] | None) -> str | None:
    """Why ``pin`` is not a codemap the devkit may run or write into the hook, or None (R1-C121, R1-C133).

    `.mcp.json` is a project file: the command in it is whatever the last push said. Accepted are only the
    shapes the devkit itself writes — the absolute path of a `codemap` console script, or an absolute python
    run as `-I -m codemap` — never a file the repository carries, nor one reached through a directory or link
    it carries; and a console script is accepted by what it holds, not by its name.
    """
    if not pin or not all(isinstance(a, str) and a for a in pin):
        return "no command"
    exe = Path(pin[0])
    if not exe.is_absolute():
        return f"{pin[0]!r} is not an absolute path"
    if len(pin) == 1:
        if exe.name not in ("codemap", "codemap.exe"):
            return f"{exe.name!r} is not a codemap console script"
    elif pin[1:] == ["-I", "-m", "codemap"]:
        if not _PYTHON.fullmatch(exe.name):
            return f"{exe.name!r} is not a python interpreter"
    else:
        return f"{shlex.join(pin)!r} is not `<codemap>` or `<python> -I -m codemap`"
    if not exe.is_file():
        return f"{pin[0]} does not exist"
    carried = _carried(root, pin[0])
    if carried:
        return f"{pin[0]}: {carried}, not an installed codemap"
    if len(pin) == 1:
        script = _console_script_problem(exe)
        if script:
            return f"{pin[0]}: {script}"
    return None


def pin_from_mcp(entry: dict | None) -> list[str] | None:
    """The pin recorded in an `.mcp.json` codemap entry: its command plus the args before `serve`."""
    if not isinstance(entry, dict) or not isinstance(entry.get("command"), str):
        return None
    args = [a for a in entry.get("args", []) if isinstance(a, str)]
    head = args[:args.index("serve")] if "serve" in args else []
    return [entry["command"], *head]


def pin_version(pin: list[str]) -> str | None:
    try:
        out = subprocess.run([*pin, "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    parts = (out.stdout or "").split()
    return parts[1] if len(parts) > 1 and parts[0] == "codemap" else None


def pin_has_mcp(pin: list[str]) -> bool | None:
    """Can the pinned interpreter import `mcp`? (`serve --mcp` needs the `codmap[mcp]` extra.)

    Callers pass only a pin :func:`pin_problem` accepted (R1-C121): this runs an interpreter.
    """
    py = None
    if len(pin) >= 3 and pin[-2] == "-m":
        py = pin[0]
    else:
        try:
            first = Path(pin[0]).read_text(encoding="utf-8", errors="replace").splitlines()[0]
        except (OSError, IndexError):
            first = ""
        if first.startswith("#!"):
            py = first[2:].strip().split()[0] if first[2:].strip() else None
    if not py:
        return None
    try:
        r = subprocess.run([py, "-I", "-c", "import mcp"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.returncode == 0


# --------------------------------------------------------------------------- rendering




def context(st: dict, pin: list[str], codemap_version: str, root: Path | None = None) -> dict:
    pkg = st["package"]
    return {
        "devkit_version": DEVKIT_VERSION,
        "codemap_version": codemap_version,
        "package": pkg,
        "package_name": Path(pkg).name,
        "graph": st.get("graph", GRAPH),
        "graph_next": GRAPH_NEXT,
        # R1-C121: what goes into shell (the hook) and into a YAML `run:` line is quoted as one argument —
        # the state is checked against a plain alphabet too, this is the second wall, not the only one.
        "package_sh": shlex.quote(pkg),
        "graph_sh": shlex.quote(st.get("graph", GRAPH)),
        "graph_next_sh": shlex.quote(GRAPH_NEXT),
        "build_args": build_args(st),
        "agents_file": st.get("agents_file", "AGENTS.md"),
        "pin_shell": shlex.join(pin),
        "pin_assign": shlex.quote(shlex.join(pin)),
        "pin_command_toml": json.dumps(pin[0]),
        "pin_args_toml": "".join(json.dumps(a) + ", " for a in pin[1:]),
        # Codex resolves a relative `cwd` against `.codex/`; an absolute root leaves nothing to assume.
        "root_toml": json.dumps(str(root) if root is not None else "."),
        "outside_languages": outside_languages(root, st.get("agents_lang", "en")),
    }


def outside_languages(root: Path | None, lang: str = "en") -> str:
    """R1-C110 D4: the languages under the root that codemap does not read, named in the rules block.
    Names only, never counts: a count would turn the block "outdated" on every new file."""
    if root is None:
        return ""
    from codemap.advise import detect_languages
    # Shell scripts are glue, not a code graph anyone asks codemap about: naming them is noise.
    langs = sorted(k for k in detect_languages(root) if k not in ("python", "shell"))
    if not langs:
        return ""
    if lang == "ru":   # R1-C120: the Russian block named them in English
        return f"; в этом репозитории есть ещё {', '.join(langs)}, их codemap не читает"
    return f"; this repository also has {', '.join(langs)}, which it does not read"


def mcp_entry(ctx: dict, pin: list[str]) -> str:
    args = shlex.split(render(template("mcp_claude.args"), ctx))
    return canon_json(json.dumps({"command": pin[0], "args": [*pin[1:], *args]}))


def claude_hooks(ctx: dict) -> str:
    return canon_json(render(template("claude_hooks.json"), ctx))


def git_hooks_dir(root: Path) -> Path | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--git-path", "hooks"], cwd=root,
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0 or not out.stdout.strip():
        return None
    p = Path(out.stdout.strip())
    return p if p.is_absolute() else root / p


def _hook_mode(root: Path) -> str:
    """Read the request only. Git adds one newline, any other whitespace belongs to the value."""
    try:
        result = subprocess.run(["git", "config", "--local", "--get", "codemap.hookMode"],
                                cwd=root, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "error"
    if result.returncode == 1:
        return "background"
    if result.returncode:
        return "error"
    value = result.stdout.removesuffix(b"\n")
    return value.decode("ascii") if value in (b"background", b"foreground", b"off") else "invalid"


@dataclass
class Item:
    key: str
    art: Artifact
    content: str
    canonical: bool = False      # compare as canonical JSON


def items(root: Path, st: dict, pin: list[str], codemap_version: str) -> tuple[list[Item], list[str]]:
    """The artifacts this repository's options call for, with their rendered content; plus skip notes."""
    ctx = context(st, pin, codemap_version, root)
    opts = st.get("options", {})
    out: list[Item] = []
    notes: list[str] = []
    block = "agents_block.ru.md" if st.get("agents_lang") == "ru" else "agents_block.md"
    out.append(Item("agents", MarkdownRegion("agents", root / ctx["agents_file"]),
                    render(template(block), ctx)))
    mcp = JsonKey("mcp", root / ".mcp.json")
    mcp.recorded = (st.get("artifacts", {}).get("mcp") or {}).get("sha256")
    out.append(Item("mcp", mcp, mcp_entry(ctx, pin), canonical=True))
    if opts.get("codex"):
        out.append(Item("codex", TomlRegion("codex", root / ".codex" / "config.toml"),
                        render(template("codex_region.toml"), ctx)))
    if opts.get("hook", True):
        hooks = git_hooks_dir(root)
        if hooks is None:
            notes.append("post-commit hook skipped: not a git repository")
        else:
            art = WholeFile("hook", hooks / "post-commit")
            art.marker, art.mode, art.alt = HOOK_MARK, 0o755, root / HOOK_ALT
            out.append(Item("hook", art, render(template("post-commit.sh"), ctx)))
    if opts.get("claude_hooks"):
        out.append(Item("claude_hooks", ClaudeHooks("claude_hooks", root / ".claude" / "settings.json"),
                        claude_hooks(ctx), canonical=True))
    ci = opts.get("ci")
    if ci in ("github", "gitlab"):
        path = (root / ".github" / "workflows" / "codemap.yml" if ci == "github"
                else root / ".gitlab" / "codemap-ci.yml")
        art = WholeFile("ci", path)
        art.marker = CI_MARK
        out.append(Item("ci", art, render(template(
            "github-workflow.yml" if ci == "github" else "gitlab-ci.yml"), ctx)))
    return out, notes


# --------------------------------------------------------------------------- classification

@dataclass
class Outcome:
    key: str
    path: str
    status: str                  # current | created | updated | outdated | edited | foreign | missing
    #                              | foreign→alt | overwritten
    attention: bool = False
    detail: list[str] = field(default_factory=list)


def _same(cur: str | None, new: str, canonical: bool) -> bool:
    if cur is None:
        return False
    return (canon_json(cur) == canon_json(new)) if canonical else cur == new


def _diff(cur: str, new: str, path: str) -> list[str]:
    lines = list(difflib.unified_diff(cur.splitlines(), new.splitlines(), f"{path} (now)",
                                      f"{path} (devkit)", lineterm="", n=1))
    return lines[:40] + ([f"… {len(lines) - 40} more diff line(s)"] if len(lines) > 40 else [])


def process(root: Path, st: dict, it: Item, *, write: bool, force: bool) -> Outcome:
    art, new = it.art, it.art.normalize(it.content)
    rel = str(art.path.relative_to(root)) if art.path.is_relative_to(root) else str(art.path)
    recorded = (st.get("artifacts", {}).get(it.key) or {}).get("sha256")
    cur = art.current()

    def do(status: str, attention: bool = False, detail=None, path: Path | None = None) -> Outcome:
        target = path or art.path
        if write:
            if path is None:
                art.write(new)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(new, encoding="utf-8")
                target.chmod(0o755)
            st.setdefault("artifacts", {})[it.key if path is None else it.key + "@alt"] = {
                "path": str(target.relative_to(root)) if target.is_relative_to(root) else str(target),
                "sha256": sha(new)}
        return Outcome(it.key, str(target.relative_to(root)) if target.is_relative_to(root) else str(target),
                       status, attention, detail or [])

    if art.foreign():
        if force:
            return do("overwritten", detail=["a foreign artifact was replaced (--force)"])
        alt = art.alternative()
        if alt is not None:
            alt_cur = alt.read_text(encoding="utf-8") if alt.is_file() else None
            o = (do("foreign→alt", True, path=alt) if alt_cur != new or not write else
                 Outcome(it.key, str(alt.relative_to(root)), "foreign→alt", True))
            o.detail = [f"{rel} belongs to someone else and was not touched; the devkit's version is "
                        f"{alt.relative_to(root)} — call it from the existing hook: "
                        f"`\"$(git rev-parse --show-toplevel)/{alt.relative_to(root)}\"`"]
            return o
        return Outcome(it.key, rel, "foreign", True,
                       [f"{rel} has a `codemap` entry the devkit did not write; not touched "
                        "(`--force` replaces it)" if it.key == "mcp" else
                        f"{rel} is not the devkit's; not touched (`--force` replaces it)"])
    if cur is None:
        return do("created" if write else "missing", attention=not write)
    if recorded is None or sha(cur) != recorded:
        if _same(cur, new, it.canonical):
            if write:
                st.setdefault("artifacts", {})[it.key] = {"path": rel, "sha256": sha(cur)}
            return Outcome(it.key, rel, "current")
        if force:
            return do("overwritten", detail=["a hand edit was replaced (--force)"])
        return Outcome(it.key, rel, "edited", True,
                       ["edited by hand since the devkit wrote it; kept (`--force` rewrites it):",
                        *_diff(cur, new, rel)])
    if _same(cur, new, it.canonical):
        return Outcome(it.key, rel, "current")
    return do("updated") if write else Outcome(it.key, rel, "outdated", True)


# --------------------------------------------------------------------------- commands

def _ensure_gitignore(root: Path, write: bool) -> bool:
    p = root / ".gitignore"
    text = p.read_text(encoding="utf-8") if p.is_file() else ""
    if any(ln.strip() in (GITIGNORE_LINE, ".codemap", "/.codemap/", "/.codemap") for ln in text.splitlines()):
        return False
    if write:
        sep = "" if not text or text.endswith("\n") else "\n"
        p.write_text(text + sep + GITIGNORE_LINE + "\n", encoding="utf-8")
    return True


def _report(title: str, outcomes: list[Outcome], notes: list[str]) -> None:
    print(f"# {title}\n")
    for o in outcomes:
        mark = "!" if o.attention else " "
        print(f"{mark} {LABELS.get(o.key, o.key):<28} {o.path:<34} {o.status}")
    for o in outcomes:
        for d in o.detail:
            print(f"    {d}")
    for n in notes:
        print(f"  {n}")


def _build_graph(root: Path, st: dict, pin: list[str]) -> tuple[bool, str]:
    graph = root / st.get("graph", GRAPH)
    graph.parent.mkdir(parents=True, exist_ok=True)
    cmd = [*pin, "build", st["package"], *shlex.split(build_args(st)), "-o", str(graph)]
    r = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    return r.returncode == 0, (r.stderr or "").strip()[-2000:]


def _query(root: Path, st: dict):
    from codemap import store
    from codemap.query import Query
    return Query(store.load(str(root / st.get("graph", GRAPH))))


def graph_unfit(root: Path, graph: Path) -> str | None:
    """Why ``graph`` must not be the base of a contract, or None (R1-C114).

    A contract written from a graph built by another codemap, or from one behind its source tree,
    allows pairs the gate (run with the pinned codemap on the current tree) will not see, or misses
    pairs it will: the ratchet would be wrong on its first run.
    """
    from codemap import store
    from codemap.serve.currency import graph_currency
    g = store.load(str(graph))
    prov = g.provenance or {}
    built_by = (prov.get("tool") or {}).get("version")
    running = _version()
    if built_by and running != "unknown" and built_by != running:
        return f"the graph was built by codemap {built_by}, this is codemap {running}"
    cur = graph_currency(str(graph), prov.get("scope_id"), roots=prov.get("roots"), target=g.target,
                         base=str(root))
    if cur.get("status") == "behind":
        parts = [f"{cur[k]} {k}" for k in ("changed", "added", "removed") if cur.get(k)]
        return f"the graph is behind its source tree ({', '.join(parts) or 'the scope differs'})"
    return None


def _contract(root: Path, st: dict, *, ratchet: bool, dry_run: bool, notes: list[str]) -> None:
    from codemap.arch import layer_pairs
    from codemap.devkit.ratchet import RatchetError, edit_region, starter_flags
    graph = root / st.get("graph", GRAPH)
    has_table = (root / "codemap.toml").is_file() and any(
        ln.strip() == "[architecture]"
        for ln in (root / "codemap.toml").read_text(encoding="utf-8").splitlines())
    if has_table and not ratchet:
        notes.append("codemap.toml already has `[architecture]`: left as it is "
                     "(`codemap devkit ratchet` adds the `allowed` region to it)")
        return
    if not graph.is_file():
        notes.append("contract not written: no graph (`--no-build`); run `codemap devkit ratchet` after a build")
        return
    unfit = graph_unfit(root, graph)
    if unfit:
        notes.append(f"contract not written: {unfit}; rebuild it with the pinned codemap, then run "
                     "`codemap devkit ratchet`")
        return
    q = _query(root, st)
    used = sorted(layer_pairs(q))
    try:
        res = edit_region(root, used, create_table_flags=None if has_table else starter_flags(q),
                          package_name=Path(st["package"]).name, graph=st.get("graph", GRAPH),
                          dry_run=dry_run)
    except RatchetError as exc:
        notes.append(f"contract not edited: {exc}")
        return
    what = "starter contract written" if res.created_table else "`allowed` region written"
    notes.append(f"codemap.toml: {what} — {len(used)} layer pair(s) allowed as of this graph")


def _choose_agents_file(root: Path, given: str | None) -> str:
    if given:
        return given
    if (root / "AGENTS.md").is_file():
        return "AGENTS.md"
    if (root / "CLAUDE.md").is_file():
        return "CLAUDE.md"
    return "AGENTS.md"


def init(root: Path, *, package: str, consumers: list[str], docs: list[str], agents_file: str | None,
         claude_hooks: bool, codex: bool, ci: str | None, hook: bool, build: bool, ratchet: bool,
         dry_run: bool, force: bool, agents_lang: str | None = None) -> int:
    root = root.resolve()
    _refuse_paths(root, [("--package", package), *(("--consumer", c) for c in consumers),
                         *(("--docs", d) for d in docs),
                         *((("--agents-file", agents_file),) if agents_file else ())])
    st = load_state(root)
    if st is not None:
        print(f"The devkit is already installed here (v{st.get('devkit_version')}); running `update` with the "
              "options given now added to the recorded ones.\n")
        opts = st.setdefault("options", {})
        if not hook and opts.get("hook", True):
            print("--no-hook is install-only. This update keeps the recorded hook option. "
                  "To skip future builds with the managed v10+ hook, run "
                  "`git config --local codemap.hookMode off`. Older or custom hooks may ignore it.\n")
        opts["claude_hooks"] = opts.get("claude_hooks") or claude_hooks
        opts["codex"] = opts.get("codex") or codex
        opts["ci"] = ci or opts.get("ci")
        # R1-C115: the rules file and its language move too, as `update` with them would.
        return update(root, force=force, repin=False, dry_run=dry_run, _state=st,
                      agents_file=agents_file, agents_lang=agents_lang)
    for p, what in [(package, "--package"), *((c, "--consumer") for c in consumers),
                    *((d, "--docs") for d in docs)]:
        if not (root / p).is_dir():
            print(f"error: {what} {p}: no such directory under {root}", file=sys.stderr)
            return 2
    pin = running_pin()
    if any(any(ch.isspace() for ch in part) for part in pin):
        print(f"error: the codemap executable path contains whitespace ({pin}); the hook cannot run it safely",
              file=sys.stderr)
        return 2
    version = _version()
    st = {"devkit_version": DEVKIT_VERSION, "written_by": version, "package": package.rstrip("/"),
          "consumers": consumers, "docs": docs, "graph": GRAPH,
          "agents_file": _choose_agents_file(root, agents_file),
          **({"agents_lang": agents_lang} if agents_lang and agents_lang != "en" else {}),
          "options": {"hook": hook, "claude_hooks": claude_hooks, "codex": codex, "ci": ci},
          "artifacts": {}}
    notes: list[str] = []
    graph = root / GRAPH
    # Artifacts first, graph second (R1-C117): the rules file may sit inside a `--docs` root, and a graph
    # built before it is written is behind its tree on the first `check`.
    if _ensure_gitignore(root, write=not dry_run):
        notes.append(".gitignore: `.codemap/` added (graphs and the hooks' digest are local)")
    its, skip = items(root, st, pin, version)
    notes += skip
    outcomes = [process(root, st, it, write=not dry_run, force=force) for it in its]
    if build and not dry_run:
        unfit = graph_unfit(root, graph) if graph.is_file() else "there is no graph"
        if unfit:
            ok, err = _build_graph(root, st, pin)
            if not ok:
                notes.append(f"graph build FAILED — {err.splitlines()[-1] if err else 'no message'}")
            else:
                deep = "for a deep graph run `codemap build … --deep`"
                notes.append(f"graph rebuilt ({unfit}; fast tier — {deep})"
                             if graph.is_file() and unfit != "there is no graph"
                             else f"graph built (fast tier; {deep})")
    _contract(root, st, ratchet=ratchet, dry_run=dry_run, notes=notes)
    if any(o.key == "mcp" and o.status == "created" for o in outcomes):
        notes.append(".mcp.json names the codemap executable by its absolute path on this machine "
                     f"({pin[0]}); whether to commit it is this project's decision")
    mcp_missing = _mcp_notes(root, st, pin, outcomes, notes)
    if graph.is_file() and not dry_run:
        from codemap.devkit.hooks import index
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            index(root)
    if not dry_run:
        save_state(root, st)
        notes.append(f"{STATE} written — commit it: it records the devkit version and what the devkit wrote")
    _report(f"codemap devkit v{DEVKIT_VERSION} — init{' (dry run)' if dry_run else ''}", outcomes, notes)
    return 1 if mcp_missing or any(o.attention for o in outcomes) else 0


def _linked_worktree(root: Path) -> bool:
    """True in a `git worktree add` checkout: its path is usually temporary, the main checkout's is not."""
    def rev(arg):
        r = subprocess.run(["git", "rev-parse", arg], cwd=root, capture_output=True, text=True)
        return (root / r.stdout.strip()).resolve() if r.returncode == 0 and r.stdout.strip() else None
    common, own = rev("--git-common-dir"), rev("--git-dir")
    return common is not None and own is not None and common != own


def _mcp_notes(root: Path, st: dict, pin: list[str], outcomes, notes: list[str]) -> bool:
    """What `status` says about the MCP entry, said when it is written (R1-C117). True: needs attention."""
    keys = {o.key for o in outcomes if o.status in ("created", "updated", "overwritten", "current")}
    missing = False
    if "mcp" in keys or "codex" in keys:
        if pin_has_mcp(pin) is False:
            missing = True
            notes.append("MCP: the pinned interpreter cannot import `mcp` — `serve --mcp` will not start, the MCP "
                         "entries written here are dead until the extra is installed: `pip install 'codmap[mcp]'` "
                         "(or `uv tool install --force 'codmap[mcp]'`)")
    if "codex" in keys and _linked_worktree(root):
        notes.append(f".codex/config.toml: `cwd` is this linked worktree ({root}); once it is merged and removed, "
                     "run `codemap devkit update` in the main checkout to point it there")
    return missing


def update(root: Path, *, force: bool, repin: bool, dry_run: bool, _state: dict | None = None,
           agents_file: str | None = None, agents_lang: str | None = None) -> int:
    root = root.resolve()
    if agents_file:
        _refuse_paths(root, [("--agents-file", agents_file)])
    st = _state if _state is not None else load_state(root)
    if st is None:
        print(f"error: no devkit here ({STATE} not found) — run `codemap devkit init --package <path>`",
              file=sys.stderr)
        return 2
    notes: list[str] = []
    pin, version = _pin_and_version(root, st, repin, notes)
    if agents_lang:
        if agents_lang == "en":
            st.pop("agents_lang", None)
        else:
            st["agents_lang"] = agents_lang
    if agents_file and agents_file != st.get("agents_file"):
        _move_agents_block(root, st, agents_file, write=not dry_run, notes=notes)
    its, skip = items(root, st, pin, version)
    notes += skip
    outcomes = [process(root, st, it, write=not dry_run, force=force) for it in its]
    if not dry_run:
        st["devkit_version"] = DEVKIT_VERSION
        st["written_by"] = _version()
        save_state(root, st)
    if repin:
        notes.append(f"re-pinned to {shlex.join(pin)} (codemap {version})")
    written = [o for o in outcomes if o.status in ("created", "updated", "overwritten")]
    mcp_missing = _mcp_notes(root, st, pin, written, notes)
    _report(f"codemap devkit v{DEVKIT_VERSION} — update{' (dry run)' if dry_run else ''}", outcomes, notes)
    return 1 if mcp_missing or any(o.attention for o in outcomes) else 0


def _move_agents_block(root: Path, st: dict, new_file: str, *, write: bool, notes: list[str]) -> None:
    """R1-C115: the rules block goes to ``new_file``; the old one leaves its file only if it is untouched."""
    from codemap.devkit.artifacts import remove_region
    old_file = st.get("agents_file", "AGENTS.md")
    old = MarkdownRegion("agents", root / old_file)
    cur = old.current()
    recorded = (st.get("artifacts", {}).get("agents") or {}).get("sha256")
    if cur is None:
        notes.append(f"rules block: none in {old_file}; writing it to {new_file}")
    elif recorded is not None and sha(cur) == recorded:
        if write:
            remove_region(old)
        notes.append(f"rules block moved: {old_file} → {new_file} (link to it from {old_file} in your own words)")
    else:
        notes.append(f"rules block: the one in {old_file} was edited by hand — kept there; the devkit now "
                     f"manages the copy in {new_file}. Remove the old one yourself once you have looked")
    st["agents_file"] = new_file
    st.get("artifacts", {}).pop("agents", None)


def _refuse_paths(root: Path, given: list[tuple[str, str]]) -> None:
    """R1-C121: a path given on the command line meets the same rule as one read from the state."""
    problems = [path_problem(root, v.rstrip("/"), flag) for flag, v in given]
    problems = [p for p in problems if p]
    if problems:
        raise StateError("; ".join(problems))


def _pin_and_version(root: Path, st: dict, repin: bool,
                     notes: list[str] | None = None) -> tuple[list[str], str]:
    """Keep the project's pin unless asked to move it (D2): from `.mcp.json`, else this codemap.

    R1-C121: a pin is kept only when :func:`pin_problem` accepts it — `.mcp.json` is a project file, and the
    kept pin is run here (`--version`) and written into the post-commit hook. A refused one is named in
    ``notes`` and replaced by this codemap.
    """
    if not repin:
        entry = JsonKey("mcp", root / ".mcp.json").entry()
        recorded = (st.get("artifacts", {}).get("mcp") or {}).get("sha256")
        pin = pin_from_mcp(entry) if entry is not None and recorded is not None else None
        problem = pin_problem(root, pin) if pin else None
        if pin and problem is None:
            ci = root / ".github" / "workflows" / "codemap.yml"
            gl = root / ".gitlab" / "codemap-ci.yml"
            ver = None
            for f in (ci, gl):
                if f.is_file():
                    m = re.search(r"codmap==([\w.\-+]+)", f.read_text(encoding="utf-8"))
                    if m:
                        ver = m.group(1)
            return pin, ver or pin_version(pin) or _version()
        if pin and notes is not None:
            notes.append(f"the codemap command in .mcp.json was not run and is not kept — {problem}. The devkit "
                         f"runs only an installed codemap; it uses this one ({shlex.join(running_pin())})")
    return running_pin(), _version()


def _hook_status(root: Path, st: dict, outcomes: list[Outcome]) -> tuple[str, str, list[str]]:
    mode = _hook_mode(root)
    hook = next((o for o in outcomes if o.key == "hook"), None)
    if hook is None:
        state = "unavailable" if st.get("options", {}).get("hook", True) else "disabled"
    elif hook.status == "foreign→alt":
        state = "foreign"
    else:
        state = hook.status
    advice = []
    if mode in ("invalid", "error"):
        advice.append("The v10+ hook skips builds and indexing. Check local Git config and choose "
                      "background, foreground or off, e.g. `git config --local codemap.hookMode off`.")
    elif mode == "off":
        advice.append("Off skips new v10+ hook builds and indexing. To resume, run "
                      "`git config --local codemap.hookMode background`.")
    if state in ("missing", "outdated"):
        advice.append("Run `codemap devkit update` to install the current hook. "
                      "Hooks before v10 ignore codemap.hookMode.")
    elif state == "foreign":
        advice.append(f"Check whether the existing hook calls the current {HOOK_ALT} before relying on this mode.")
    elif state == "edited":
        advice.append("Review the hook diff and merge the v10+ mode handling before relying on this mode.")
    elif state == "disabled":
        advice.append("Hook installation is disabled. Check any existing hook separately or rebuild manually.")
    elif state == "unavailable":
        advice.append("Cannot locate Git hooks. Check the checkout or rebuild manually.")
    elif hook is not None and not os.access(root / hook.path, os.X_OK):
        advice.append(f"Git may skip this hook. Check execute permission on {hook.path}.")
    return mode, state, advice


def status(root: Path, fmt: str = "text") -> int:
    from codemap.devkit.hooks import currency_line
    root = root.resolve()
    st = load_state(root)
    if st is None:
        if fmt == "json":
            print(json.dumps({"installed": False}))
        else:
            print(f"No devkit here ({STATE} not found) — `codemap devkit init --package <path>` installs it.")
        return 1
    pin_notes: list[str] = []
    pin, version = _pin_and_version(root, st, repin=False, notes=pin_notes)
    its, notes = items(root, st, pin, version)
    notes = pin_notes + notes
    outcomes = [process(root, st, it, write=False, force=False) for it in its]
    mode, hook_status, advice = _hook_status(root, st, outcomes)
    installed = st.get("devkit_version")
    behind = installed != DEVKIT_VERSION
    pv = pin_version(pin)
    mcp_ok = pin_has_mcp(pin)
    # Only mention automatic refresh in the first-build hint for a matching, enabled hook.
    automatic = hook_status == "current" and mode in ("background", "foreground")
    graph_state = st if automatic else {**st, "options": {**st.get("options", {}), "hook": False}}
    info = [f"devkit: v{installed} in this repository, v{DEVKIT_VERSION} in the installed codemap "
            f"({_version()})" + (" — `codemap devkit update`" if behind else ""),
            f"pin: {shlex.join(pin)} → codemap {pv or 'not runnable'}"
            + ("" if pv is None or pv == _version() else f" (the installed codemap is {_version()}; "
               "moving the pin is this project's decision: `codemap devkit update --repin`)"),
            f"codemap.hookMode (requested): {mode} — managed post-commit hook: {hook_status}",
            *advice,
            f"graph: {currency_line(root, graph_state)}"]
    if mcp_ok is False:
        info.append("MCP: the pinned interpreter cannot import `mcp` — `serve --mcp` will not start; "
                    "install the extra: `pip install 'codmap[mcp]'`")
    attention = behind or any(o.attention for o in outcomes) or pv is None or mcp_ok is False
    attention = attention or mode == "invalid"
    if fmt == "json":
        print(json.dumps({"installed": True, "devkit_version": installed,
                          "devkit_available": DEVKIT_VERSION, "pin": pin, "pin_version": pv,
                          "mcp_importable": mcp_ok,
                          "hook_mode": mode, "hook_status": hook_status, "hook_advice": advice,
                          "artifacts": [{"key": o.key, "path": o.path, "status": o.status} for o in outcomes],
                          "needs_attention": attention}, indent=2))
    else:
        _report("codemap devkit — status", outcomes, notes)
        print()
        for ln in info:
            print(f"  {ln}")
    return 1 if attention else 0
