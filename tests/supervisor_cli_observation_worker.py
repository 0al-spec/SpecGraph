"""Run one real Supervisor CLI call and stop at the first audited side effect."""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

FILE_MUTATIONS = {
    "os.chflags",
    "os.chmod",
    "os.chown",
    "os.link",
    "os.mkdir",
    "os.remove",
    "os.rename",
    "os.rmdir",
    "os.symlink",
    "os.truncate",
    "os.utime",
}
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
PROCESS_CREATION = {"os.exec", "os.fork", "os.forkpty", "os.posix_spawn", "os.system"}


class UnexpectedEffect(BaseException):
    """Avoid normal application error handling so the test can report the attempted effect."""


def reject_effects(event: str, args: tuple[object, ...]) -> None:
    if event == "subprocess.Popen":
        # The stale-runtime listing consults the local Git metadata. The fixture
        # has no repository and the caller stops Git discovery at its parent.
        workspace = Path.cwd()
        if (
            args[0] == "git"
            and args[1] == ["git", "worktree", "list", "--porcelain"]
            and args[2] in (workspace, str(workspace))
        ):
            return
        raise UnexpectedEffect(event)
    if event in FILE_MUTATIONS or event in PROCESS_CREATION or event.startswith("socket."):
        raise UnexpectedEffect(event)
    if event == "open" and isinstance(args[2], int) and args[2] & WRITE_FLAGS:
        raise UnexpectedEffect(event)


def main() -> None:
    source = Path(sys.argv[1])
    sys.argv = sys.argv[1:]
    sys.path.insert(0, str(source.parent))
    sys.addaudithook(reject_effects)
    try:
        runpy.run_path(str(source), run_name="__main__")
    except UnexpectedEffect as exc:
        print(f"unexpected Supervisor effect: {exc}", file=sys.stderr)
        raise SystemExit(97) from None


if __name__ == "__main__":
    main()
