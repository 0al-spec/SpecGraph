"""Compare complete managed file sets against known SpecGraph distributions."""

import hashlib
import os
import tempfile
from pathlib import Path

from . import __version__
from .distribution import SKILL_FILES, skill_contents
from .recognized_skill_spec import classify
from .safe_skill_selection_spec import SAFE_SELECTION
from .skill_copy import Selection, SkillCopy
from .skill_versions import KNOWN
from .writable_skill_spec import WRITABLE

EVIDENCE = "specgraph-criterion-evidence"
CONTRIBUTORS = {
    EVIDENCE: SKILL_FILES[EVIDENCE],
    "specgraph-bootstrap": (
        "SKILL.md",
        "agents/openai.yaml",
        "references/routing.md",
        "references/stages.md",
    ),
    **{
        "specgraph-supervisor" + suffix: ("SKILL.md", "agents/openai.yaml")
        for suffix in (
            "",
            "-apply-split",
            "-branch-continue",
            "-child-materialize",
            "-gate-review",
            "-plateau-detect",
            "-runtime-debug",
            "-split-proposal",
        )
    },
}


def fingerprint(contents: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for name, data in sorted(contents.items()):
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def _read(folder, names):
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        raise ValueError(f"Unsafe skill directory: {folder}")
    found = {}
    for name in names:
        path = folder / name
        if path.parent.is_symlink() or path.is_symlink():
            raise ValueError(f"Symlink in skill path: {path}")
        if path.exists():
            if not path.is_file():
                raise ValueError(f"Expected a regular file: {path}")
            found[name] = path.read_bytes()
    return found


def _source(checkout, skill):
    if checkout is None:
        return skill_contents(skill)
    folder = checkout.expanduser() / ".codex" / "skills" / skill
    if folder.parent.is_symlink() or folder.parent.parent.is_symlink():
        raise ValueError("Contributor skill roots must not be symlinks")
    contents = _read(folder, CONTRIBUTORS[skill])
    if set(contents) != set(CONTRIBUTORS[skill]) or fingerprint(contents) != KNOWN[skill][0]:
        raise ValueError(
            f"Unknown contributor source for {skill}. Use a matching trusted checkout."
        )
    return contents


def _write(path, old, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if old is None:
        with path.open("xb") as stream:
            stream.write(data)
        return
    # Replace a managed file atomically without mutating any hard-linked copies.
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        if path.is_symlink() or path.read_bytes() != old:
            raise ValueError(f"Skill changed during sync: {path}")
        os.chmod(temp, path.stat().st_mode & 0o777)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def _install_missing(folder: Path, wanted: dict[str, bytes]) -> None:
    """Publish a new skill only after every managed file has been verified."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix=".install-") as staging:
        candidate = Path(staging) / folder.name
        for key, data in wanted.items():
            _write(candidate / key, None, data)
        if _read(candidate, wanted) != wanted:
            raise ValueError(f"Skill verification failed: {folder}")
        if folder.exists() or folder.is_symlink():
            raise ValueError(f"Skill changed during sync: {folder}")
        candidate.rename(folder)


def sync_skills(root: Path, *, name=None, checkout=None, apply=False):
    root = root.expanduser().absolute()
    if root.is_symlink() or (root.exists() and not root.is_dir()):
        raise ValueError(f"Unsafe skills root: {root}")
    catalog = SKILL_FILES if checkout is None else CONTRIBUTORS
    if name is not None and name not in catalog:
        raise ValueError(f"Unknown skill for selected source: {name}")
    rows, changes = [], []
    for skill in [name] if name else catalog:
        folder = root / skill
        wanted = _source(checkout, skill)
        current = _read(folder, wanted)
        status = classify(
            SkillCopy(folder.exists(), current == wanted, fingerprint(current), KNOWN[skill])
        )
        changed = sorted(key for key in wanted if current.get(key) != wanted[key])
        rows.append({"skill": skill, "status": status, "changed_files": changed})
        if WRITABLE.is_satisfied_by(status):
            changes.append((folder, current, wanted, rows[-1]))
    selection = Selection(tuple(row["status"] for row in rows))
    blocked = not SAFE_SELECTION.is_satisfied_by(selection)
    if apply and not blocked:
        for folder, current, wanted, row in changes:
            if _read(folder, wanted) != current:
                raise ValueError(f"Skill changed during sync: {folder}")
            if row["status"] == "missing":
                _install_missing(folder, wanted)
            else:
                for key in row["changed_files"]:
                    _write(folder / key, current.get(key), wanted[key])
            if _read(folder, wanted) != wanted:
                raise ValueError(f"Skill verification failed: {folder}")
            row["status"] = "installed" if not current else "updated"
    return {
        "runtime_version": __version__,
        "root": str(root),
        "apply": apply,
        "source": str(checkout) if checkout else "bundled",
        "blocked": blocked,
        "skills": rows,
    }
