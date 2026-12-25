"""
git_helper — everyday git by voice: status, log, diff, branch, pull, commit, push.

Safe by design: a fixed set of actions (no arbitrary git arguments, no force
push, no reset), `pull` is fast-forward only, and `push` waits behind the
on-screen CONFIRM banner because it cannot be taken back.
"""
from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path

PLUGIN = {
    "name": "git_helper",
    "description": (
        "Runs safe git commands on a repository: status, log, diff, branch, pull, "
        "commit (stages everything and commits with a message) and push (needs the "
        "user to press CONFIRM). Use for 'git status', 'what changed in my project', "
        "'commit with message fix login', 'push my code'. The repository is the "
        "repo_path given, else the default repo from settings."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "status, log, diff, branch, pull, commit or push"},
            "repo_path": {"type": "STRING", "description": "Folder of the repository (optional if a default is set)"},
            "message": {"type": "STRING", "description": "Commit message (commit only)"},
        },
        "required": ["action"],
    },
    "tier": "extra",
}

PLUGIN_SETTINGS = {
    "namespace": "git_helper",
    "title": "Git helper",
    "fields": [
        {"key": "default_repo", "label": "Default repository folder", "type": "text", "default": "",
         "placeholder": r"C:\Users\you\projects\my-app"},
    ],
}

_CNW = {"creationflags": subprocess.CREATE_NO_WINDOW} if platform.system() == "Windows" else {}
_MAX = 1500


def _git(repo: Path, *args: str, timeout: int = 60) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    p = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, env=env, **_CNW)
    out = (p.stdout or "").strip()
    err = (p.stderr or "").strip()
    if p.returncode != 0:
        raise RuntimeError((err or out or f"git exited with {p.returncode}")[:400])
    return out or err


def _branch(repo: Path) -> str:
    """Current branch name; works in a brand-new repo that has no commit yet."""
    try:
        return _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    except Exception:
        return _git(repo, "symbolic-ref", "--short", "HEAD")


def _has_commits(repo: Path) -> bool:
    try:
        _git(repo, "rev-parse", "--verify", "HEAD")
        return True
    except Exception:
        return False


def _clip(text: str) -> str:
    return text if len(text) <= _MAX else text[:_MAX] + " … (cut off)"


def _repo(parameters: dict) -> tuple[Path | None, str]:
    path = (parameters.get("repo_path") or "").strip()
    if not path:
        try:
            from memory.config_manager import get_plugin_config
            path = str(get_plugin_config("git_helper").get("default_repo", "")).strip()
        except Exception:
            path = ""
    if not path:
        return None, "Sir, which repository? Give me the folder, or set a default in plugin settings."
    p = Path(os.path.expanduser(path))
    if not p.is_dir():
        return None, f"Sir, the folder '{path}' does not exist."
    try:
        _git(p, "rev-parse", "--is-inside-work-tree")
    except Exception:
        return None, f"Sir, '{path}' is not a git repository."
    return p, ""


def run(parameters: dict, player=None, session_memory=None) -> str:
    action = (parameters.get("action") or "").strip().lower()
    if action not in ("status", "log", "diff", "branch", "pull", "commit", "push"):
        return "Sir, I can do status, log, diff, branch, pull, commit or push."
    repo, err = _repo(parameters)
    if err:
        return err
    name = repo.name
    try:
        if action == "status":
            branch = _branch(repo)
            short = _git(repo, "status", "--short")
            if not short:
                return f"{name} on '{branch}': working tree clean."
            n = len(short.splitlines())
            return f"{name} on '{branch}': {n} changed file(s). {_clip(short.replace(chr(10), '; '))}"

        if action == "log":
            if not _has_commits(repo):
                return f"{name} has no commits yet."
            return f"Recent commits in {name}: " + _clip(
                _git(repo, "log", "-n", "6", "--pretty=format:%h %s (%cr)").replace("\n", "; "))

        if action == "diff":
            stat = _git(repo, "diff", "--stat", "HEAD") if _has_commits(repo) else _git(repo, "diff", "--stat")
            return f"Changes in {name}: " + _clip(stat.replace("\n", "; ")) if stat else f"No changes in {name}."

        if action == "branch":
            cur = _branch(repo)
            allb = _git(repo, "branch", "--format=%(refname:short)").replace("\n", ", ") or "(none yet — no commits)"
            return f"{name} is on '{cur}'. Branches: {_clip(allb)}."

        if action == "pull":
            if _git(repo, "status", "--porcelain"):
                return f"Sir, {name} has uncommitted changes, so I did not pull. Commit or stash them first."
            return f"Pull in {name}: " + _clip(_git(repo, "pull", "--ff-only", timeout=120).replace("\n", "; "))

        if action == "commit":
            msg = (parameters.get("message") or "").strip()
            if not msg:
                return "Sir, what should the commit message be?"
            if not _git(repo, "status", "--porcelain"):
                return f"Nothing to commit in {name}."
            _git(repo, "add", "-A")
            out = _git(repo, "commit", "-m", msg[:300])
            return f"Committed in {name}: {_clip(out.splitlines()[0] if out else msg)}"

        if action == "push":
            branch = _branch(repo)

            def _do() -> str:
                try:
                    return f"Pushed {name}/{branch}: " + _clip(_git(repo, "push", timeout=180).replace("\n", "; "))
                except Exception as e:
                    return f"Push failed: {e}"

            from maya import confirm
            return confirm.request("git_push", f"Push {name}", f"git push on branch '{branch}'", _do)
    except Exception as e:
        return f"Sir, git failed in {name}: {e}"
    return "Done."
