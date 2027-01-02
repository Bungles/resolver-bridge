# resolver-bridge: Forge itself for Resolver (Config > System Settings: RESTART FORGE, FORGE & EXTENSIONS).
#
# Routes (JSON), under /resolver-bridge/, require pairing and any configured Forge login (except discovery and pairing):
#   POST restart                 Forge stops and its webui.bat starts it again (only when started from webui.bat;
#                                otherwise 400 and nothing happens). Answers first, restarts a second later.
#   GET  system[?check=1]        what's on the PC: Forge Neo (release, branch, newer releases with their notes), this
#                                bridge's version, the extensions Resolver uses (installed, turned off, new changes),
#                                what was updated since Forge started (pending a restart). Read from the PC each time,
#                                so updates made another way (the tray, Forge's own tab) show. check=1 also asks GitHub
#                                (git fetch, GitHub's releases list) first.
#   POST system/forge {tag}      Forge to that release (full releases on its own branch only); its own files become
#                                the release's (requires clean tracked files; files git ignores untouched)
#   POST system/forge {tag, back: true}  back to the release it was on before its last update from here (kept in
#                                state.json beside this folder; only while Forge is still on the release it went to)
#   POST system/extension {key}  one of the extensions below updated (as Forge's Extensions tab: fast-forward only)
#   POST system/install {key}    one of the extensions below installed (git clone into extensions/)
#
#   POST system/extension {key: "bridge"}  this bridge updated the same way, from its own repo (a git copy only)
#   POST system/enable {key, on}  one of the extensions below turned on / off in Forge (Forge's own list of turned-off
#                                extensions, as its Extensions tab; after a restart)
#   POST system/uninstall {key | copy, permanent}  one of the extensions below, or another copy of this bridge found in
#                                extensions (only those), moved to the Recycle Bin (permanent: deleted); after a restart.
#                                Its settings in Forge's config stay
#
# System actions require a paired phone and explicit local permission.

import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import traceback

import rb_security as security

def _log(*a, **k):
    """print(), clear of Forge's progress bars: tqdm.write takes the bar off its line, prints, then puts it back, so the
    message doesn't land over the bar (Ollie 2026-12-20)."""
    msg = k.get("sep", " ").join(str(x) for x in a)
    # A finished bar can leave the cursor at the start of its line (tqdm only moves bars still running): that line is
    # cleared first, on a console only.
    try:
        import shutil
        import sys
        fp = k.get("file") or sys.stdout
        if fp.isatty():
            msg = "\r" + " " * max(0, shutil.get_terminal_size((80, 20)).columns - 1) + "\r" + msg
    except Exception:
        pass
    try:
        from tqdm import tqdm
        tqdm.write(msg, file=k.get("file"), end=k.get("end", "\n"))
    except Exception:
        print(msg, file=k.get("file"), end=k.get("end", "\n"))


TAG = "[resolver-bridge]"
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(os.path.dirname(HERE), "state.json")
RELEASES = os.path.join(os.path.dirname(HERE), "releases.json")  # the last GitHub releases read, kept across restarts
# The extensions Resolver uses: key, name, repo, what the app uses it for.
EXTS = (
    ("adetailer", "ADetailer-Neo", "https://github.com/Haoming02/ADetailer-Neo", "ADetailer passes"),
    # Another ADetailer (Ollie 2026-12-20): only one of the two may be on, as both add an ADetailer panel and script.
    ("adetailerultimate", "ADetailer Ultimate", "https://github.com/xXIlRizzoXx/adetailer-ultimate", "ADetailer passes"),
    ("forgecouple", "sd-forge-couple", "https://github.com/Haoming02/sd-forge-couple", "Forge Couple"),
    ("tagcomplete", "Tag Autocomplete Neo", "https://github.com/eduardoabreu81/sd-webui-tagcomplete-neo", "Tag autocomplete"),
)


# The bridge itself (Ollie 2026-11-29): updated from GitHub like the extensions, when it's a git copy. The repo was
# forge-neo-progress-bridge before; GitHub sends the old address on to the new one.
BRIDGE = ("bridge", "Resolver Bridge", "https://github.com/Bungles/resolver-bridge", "Browser, restarts and updates")


def _bridge_dir():
    return os.path.dirname(HERE)


BRIDGE_DIR = _bridge_dir


class BadRequest(Exception):
    pass

# ---------------------------------------------------------------------------
# Forge (tests replace these)
# ---------------------------------------------------------------------------

def _forge_dir():
    from modules.paths_internal import script_path
    return script_path


def _ext_dir():
    from modules.paths_internal import extensions_dir
    return extensions_dir


def _restartable():
    from modules import restart
    return restart.is_restartable()


def _restart():
    from modules import restart
    restart.restart_program()


def _public():
    try:
        from modules import shared
        return bool(getattr(shared.cmd_opts, "share", False) or getattr(shared.cmd_opts, "ngrok", None))
    except Exception:
        return False


def _allowed():
    return security.capabilities()["system"]


def _disabled():
    from modules import shared
    return list(shared.opts.data.get("disabled_extensions", []) or [])


def _set_disabled(names):
    from modules import shared
    shared.opts.data["disabled_extensions"] = list(names)
    shared.opts.save(shared.config_filename)


def _recycle_dir(p, permanent=False):
    """A whole folder to the Recycle Bin (Send2Trash, then PowerShell on Windows), or deleted for good."""
    if permanent:
        import stat
        def unlock(fn, path, _exc):  # git's object files are read-only on Windows
            os.chmod(path, stat.S_IWRITE)
            fn(path)
        try:
            shutil.rmtree(p, onerror=unlock)
        except Exception as e:
            raise BadRequest(f"Windows wouldn't delete it (is something in it open?): {e}")
        return
    try:
        from send2trash import send2trash
        send2trash(p)
        if not os.path.exists(p):
            return
    except Exception as e:
        _log(f"{TAG} Send2Trash couldn't recycle {os.path.basename(p)}: {e}")
    if os.name == "nt":
        env = dict(os.environ, RB_RECYCLE=p)
        cmd = ("Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("
               "$env:RB_RECYCLE, 'OnlyErrorDialogs', 'SendToRecycleBin')")
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd], env=env, capture_output=True,
                           text=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode == 0 and not os.path.exists(p):
            return
        raise BadRequest("Windows wouldn't put it in the Recycle Bin (is something in it open?): "
                         + ((r.stderr or r.stdout or "").strip().splitlines() or [f"exit {r.returncode}"])[-1][:200])
    raise BadRequest("Couldn't put it in the trash (send2trash isn't working).")


def _get_json(url):
    import requests
    r = requests.get(url, timeout=20, headers={"Accept": "application/vnd.github+json", "User-Agent": "resolver-bridge"})
    r.raise_for_status()
    return r.json()


FORGE_DIR, EXT_DIR, RESTARTABLE, RESTART, ALLOWED, DISABLED, GET_JSON, PUBLIC = \
    _forge_dir, _ext_dir, _restartable, _restart, _allowed, _disabled, _get_json, _public
SET_DISABLED, RECYCLE_DIR = _set_disabled, _recycle_dir
GIT = os.environ.get("GIT", "git")

# ---------------------------------------------------------------------------
# git
# ---------------------------------------------------------------------------

def git(cwd, *args, timeout=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}  # no console window on Windows
    try:
        r = subprocess.run([GIT, *args], cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env,
                           encoding="utf-8", errors="replace", **kw)
    except FileNotFoundError:
        raise BadRequest("Git isn't installed on the PC (or isn't on its PATH), so nothing can be installed or updated.")
    if r.returncode:
        raise BadRequest("Git operation failed. Check the repository on the PC.")
    return r.stdout.strip()


def _try(cwd, *args):
    try:
        return git(cwd, *args)
    except Exception:
        return ""


# Forge's launch settings (its command line arguments, --api-auth among them): changed on almost every PC, so they never
# stop an update and aren't touched by one; they're set aside, the update done, and written back as they were (1.8.6).
KEEP_FILES = ("webui-user.bat", "webui-user.sh")


def _changed(p, keep=()):
    """Files of the repository changed on the PC (staged or not; new files that git doesn't track aren't counted),
    the ones in keep left out."""
    out = _try(p, "-c", "core.quotepath=off", "diff", "--name-only", "HEAD")
    return [f for f in out.splitlines() if f.strip() and f not in keep]


def _set_aside(p, keep):
    """The kept files that are changed: their contents, then git's own copy back, so the update can go ahead."""
    held = {}
    for f in _changed(p):
        if f in keep and os.path.isfile(os.path.join(p, f)):
            with open(os.path.join(p, f), "rb") as fh:
                held[f] = fh.read()
    if held:
        git(p, "checkout", "HEAD", "--", *held)
    return held


def _put_back(p, held):
    for f, data in held.items():
        with open(os.path.join(p, f), "wb") as fh:
            fh.write(data)


def _force_clean(p, name, files):
    """UPDATE ANYWAY: each changed file copied to update-backups (with a changes.patch of them all), then git's own
    copy put back, so the update takes the new version. Returns the backup folder."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = str(security.STATE / "update-backups" / f"{re.sub(r'[^A-Za-z0-9._-]+', '-', name).strip('-')}-{stamp}")
    os.makedirs(dest, exist_ok=True)
    for f in files:
        src = os.path.join(p, f)
        if os.path.isfile(src):  # deleted on the PC: nothing to copy (the patch says so)
            os.makedirs(os.path.dirname(os.path.join(dest, f)), exist_ok=True)
            shutil.copy2(src, os.path.join(dest, f))
    with open(os.path.join(dest, "changes.patch"), "w", encoding="utf-8") as fh:
        fh.write(_try(p, "diff", "--binary", "HEAD", "--", *files) + "\n")
    git(p, "checkout", "HEAD", "--", *files)
    return dest


def _local_check(p, name, keep=(), force=False):
    """Before an update: changed files stop it (named), unless force backs them up first. Returns the backup or None."""
    files = _changed(p, keep)
    if not files:
        return None
    if not force:
        raise BadRequest("Save local changes on the PC before updating: " + ", ".join(files[:6]) + (f" and {len(files) - 6} more" if len(files) > 6 else ""))
    return _force_clean(p, name, files)


def _norm_url(u):
    u = (u or "").strip().lower().rstrip("/")
    return u[:-4] if u.endswith(".git") else u


def _gh(url):
    """owner/repo of a github.com URL, or None."""
    m = re.match(r"^(?:https://|git@)github\.com[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", (url or "").strip(), re.I)
    return f"{m.group(1)}/{m.group(2)}" if m else None


def vkey(v):
    """A release name as numbers to compare (2.30.1 > 2.30 > 2.9)."""
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))) or (0,)

# ---------------------------------------------------------------------------
# What's on the PC
# ---------------------------------------------------------------------------

_lock = threading.Lock()
_releases = {}  # owner/repo -> GitHub's releases (from the last check)
_pending = []   # what was updated since Forge started (shown until a restart)
_start = {}     # the turned-off list as Forge started with it (what's loaded now)
_checked = {"at": 0}


def _loaded_off():
    if "off" not in _start:
        try:
            _start["off"] = set(DISABLED())
        except Exception:
            return set()
    return _start["off"]


def bridge_version():
    try:
        src = open(os.path.join(BRIDGE_DIR(), "scripts", "rb_models.py"), encoding="utf-8").read()
        return re.search(r'^VERSION = "([^"]+)"', src, re.M).group(1)
    except Exception:
        return "?"


def _when(t):
    """An ISO time as a moment, so git's local times and GitHub's UTC ones compare. Unreadable: the start of time."""
    from datetime import datetime, timezone
    try:
        d = datetime.fromisoformat((t or "").strip().replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)


def _notes(rel):
    return {"tag": rel.get("tag_name"), "date": rel.get("published_at") or "", "notes": (rel.get("body") or "").strip()}


_REL_FIELDS = ("tag_name", "published_at", "body", "target_commitish")


def _load_releases():
    """The releases read before this Forge start: without them a restart (after updating one extension) dropped Forge's
    own update and the release notes until the next check, while the git copies still knew their new changes."""
    try:
        d = json.load(open(RELEASES, encoding="utf-8"))
        if isinstance(d, dict):
            for repo, rels in d.items():
                if isinstance(rels, list) and repo not in _releases:
                    _releases[repo] = [r for r in rels if isinstance(r, dict)]
    except Exception:
        pass


def _save_releases():
    try:
        with open(RELEASES + ".tmp", "w", encoding="utf-8") as f:
            json.dump({k: [{f2: r.get(f2) for f2 in _REL_FIELDS} for r in v] for k, v in _releases.items()}, f)
        os.replace(RELEASES + ".tmp", RELEASES)
    except Exception as e:
        _log(f"{TAG} couldn't save releases.json: {e}")


def _fetch_releases(repo):
    try:
        _releases[repo] = [r for r in GET_JSON(f"https://api.github.com/repos/{repo}/releases?per_page=40")
                           if not r.get("draft") and not r.get("prerelease")]
    except Exception as e:
        _log(f"{TAG} couldn't read {repo}'s releases: {e}")
        raise
    _save_releases()


_load_releases()


def forge_status(check=False):
    d = FORGE_DIR()
    out = {"name": "Forge Neo"}
    if not os.path.isdir(os.path.join(d, ".git")):
        return dict(out, error="Not a git copy, so it can't be updated from here.")
    branch = _try(d, "rev-parse", "--abbrev-ref", "HEAD")
    if branch in ("", "HEAD"):  # on a release's commit itself (detached): the branch origin follows
        branch = _try(d, "rev-parse", "--abbrev-ref", "origin/HEAD").split("/", 1)[-1] or "neo"
    remote = _try(d, "config", "--get", "remote.origin.url")
    repo = _gh(remote)
    if check and repo:
        try:
            git(d, "fetch", "--tags", "origin", timeout=180)
        except Exception as e:
            out["error"] = f"Couldn't reach GitHub: {e}"
        try:
            _fetch_releases(repo)
        except Exception as e:
            out.setdefault("error", f"Couldn't read the releases: {e}")
    tag = _try(d, "describe", "--tags", "--abbrev=0")
    exact = _try(d, "describe", "--tags", "--exact-match")
    dirty = [l for l in _try(d, "status", "--porcelain", "--untracked-files=no").splitlines() if l.strip()]
    out.update({"version": tag or "?", "exact": bool(exact), "branch": branch, "repo": repo, "dirty": len(dirty),
                "changed": _changed(d, KEEP_FILES),
                "date": _try(d, "log", "-1", "--format=%cI")})
    if not repo:
        out.setdefault("error", "Not from GitHub, so updates can't be checked.")
        return out
    rel = [r for r in _releases.get(repo, []) if (r.get("target_commitish") or branch) == branch and vkey(r.get("tag_name")) > vkey(tag)]
    rel.sort(key=lambda r: vkey(r.get("tag_name")), reverse=True)
    out["newer"] = [_notes(r) for r in rel]
    out["latest"] = rel[0]["tag_name"] if rel else (tag or None)
    st = _state()
    out["previous"] = st.get("forge_prev") if st.get("forge_to") and st.get("forge_to") == tag and out["exact"] else None
    return out


def _state():
    try:
        d = json.load(open(STATE, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_state(d):
    try:
        if d:
            with open(STATE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(STATE + ".tmp", STATE)
        elif os.path.exists(STATE):
            os.remove(STATE)
    except Exception as e:
        _log(f"{TAG} couldn't save state.json: {e}")


def _origin(p):
    """A git copy's origin URL, read from .git/config (git itself only when that can't be read)."""
    cfg = os.path.join(p, ".git", "config")
    try:
        sect = None
        for line in open(cfg, encoding="utf-8", errors="replace"):
            t = line.strip()
            if t.startswith("["):
                sect = t.replace(" ", "").lower()
            elif sect == '[remote"origin"]' and "=" in t and t.split("=", 1)[0].strip().lower() == "url":
                return t.split("=", 1)[1].strip()
        return ""
    except OSError:
        return _try(p, "config", "--get", "remote.origin.url")


def _installed(url):
    root = EXT_DIR()
    if not os.path.isdir(root):
        return None
    want = _norm_url(url)
    name = want.rsplit("/", 1)[-1]
    for f in sorted(os.listdir(root)):
        p = os.path.join(root, f)
        if os.path.isdir(os.path.join(p, ".git")) and _norm_url(_origin(p)) == want:
            return f
    return name if os.path.isdir(os.path.join(root, name)) else None


def ext_status(key, name, url, use, check=False):
    out = {"key": key, "name": name, "repo": _gh(url), "use": use}
    f = _installed(url)
    if not f:
        return dict(out, installed=False)
    p = os.path.join(EXT_DIR(), f)
    out.update({"installed": True, "folder": f, "enabled": f not in DISABLED(), "loaded": f not in _loaded_off()})
    if not os.path.isdir(os.path.join(p, ".git")):
        return dict(out, error="Not a git copy, so it can't be updated from here.")
    return _git_status(out, p, check)


def _git_status(out, p, check):
    """A git copy's new changes and newer releases (an extension or this bridge); check: GitHub asked first."""
    if check:
        try:
            git(p, "fetch", timeout=120)
        except Exception as e:
            out["error"] = f"Couldn't reach GitHub: {e}"
        try:
            _fetch_releases(out["repo"])
        except Exception:
            pass
    out["date"] = _try(p, "log", "-1", "--format=%cI")
    out["changed"] = _changed(p)
    log = _try(p, "log", "HEAD..@{u}", "--format=%cI%x09%s", "-n", "40")
    out["new"] = [dict(zip(("date", "msg"), l.split("\t", 1))) for l in log.splitlines() if "\t" in l]
    out["count"] = int(_try(p, "rev-list", "--count", "HEAD..@{u}") or 0)
    rel = [r for r in _releases.get(out["repo"], []) if _when(r.get("published_at")) > _when(out["date"])]
    out["releases"] = [_notes(r) for r in sorted(rel, key=lambda r: _when(r.get("published_at")), reverse=True)]
    return out


def _other_copy(q):
    """Another copy of this bridge, or the old forge-neo-progress-bridge it replaces (both patch the same progress)."""
    if os.path.isfile(os.path.join(q, "scripts", "rb_models.py")):
        return True
    try:
        return "forge-neo-progress-bridge" in open(os.path.join(q, "scripts", "bridge.py"), encoding="utf-8", errors="replace").read()
    except OSError:
        return False


BRIDGE_ZIP = "https://github.com/Bungles/resolver-bridge/releases/latest/download/resolver-bridge.zip"
_zip_tried = [0.0]


def _zip_status(out, check):
    """Ours installed from the release ZIP (1.8.1): compared with the GitHub releases instead of git, and updated from
    the latest release's ZIP (update_bridge). Read once per Forge start, again on each check, and after a failure only
    every 10 minutes."""
    repo = _gh(BRIDGE[2])
    if check or (repo not in _releases and time.time() - _zip_tried[0] > 600):
        _zip_tried[0] = time.time()
        try:
            _fetch_releases(repo)
        except Exception:
            pass
    rels = _releases.get(repo)
    out["zip"] = True
    if rels is None:
        return dict(out, error="COULDN'T CHECK GITHUB")
    mine = vkey(out["version"])
    newer = sorted((r for r in rels if vkey(r.get("tag_name")) > mine), key=lambda r: vkey(r.get("tag_name")), reverse=True)
    same = [r for r in rels if vkey(r.get("tag_name")) == mine]
    out.update({"count": len(newer), "releases": [_notes(r) for r in newer]})
    if newer:
        out["latest"] = re.sub(r"^[vV]", "", newer[0].get("tag_name") or "")
    if same and same[0].get("published_at"):
        out["date"] = same[0]["published_at"]
    return out


def bridge_status(check=False):
    """Like an extension's, for the bridge's own folder; plus any other copy of it in extensions (two copies load twice)."""
    p = BRIDGE_DIR()
    out = {"key": "bridge", "name": BRIDGE[1], "repo": _gh(BRIDGE[2]), "use": BRIDGE[3], "installed": True,
           "version": bridge_version(), "folder": os.path.basename(p), "copies": [], "source": bridge_source(),
           "sources": list(SOURCES)}
    root = EXT_DIR()
    if os.path.isdir(root):
        for f in sorted(os.listdir(root)):
            q = os.path.join(root, f)
            if os.path.isdir(q) and os.path.realpath(q) != os.path.realpath(p) and not f.endswith(".resolver-part") and _other_copy(q):
                out["copies"].append(f)
    if not os.path.isdir(os.path.join(p, ".git")):
        out.pop("repo")
        if out["source"] != "bungles" or out["version"] == "?":
            return dict(out, manualUpdate=True)  # the stock bridge (its own ZIP, by hand), or a version that can't be read
        return _zip_status(out, check)
    out = _git_status(out, p, check)
    # The version an update brings, from GitHub's copy of rb_models.py.
    if out.get("count"):
        m = re.search(r'^VERSION = "([^"]+)"', _try(p, "show", "@{u}:scripts/rb_models.py"), re.M)
        if m and m.group(1) != out["version"]:
            out["latest"] = m.group(1)
    return out


# Shown only to an app that knows only one ADetailer may be on (it asks with rivals=1: Resolver 8.0 and later), or
# when it's installed already; Resolver's dev branch and older apps would offer it beside ADetailer-Neo.
ASK_FOR = {"adetailerultimate"}


def _status(check, rivals=True):
    # Forge, the bridge and each extension at once (a check asks GitHub for each).
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=5) as ex:
        b = ex.submit(bridge_status, check)
        f = ex.submit(forge_status, check)
        es = [ex.submit(ext_status, *e, check=check) for e in EXTS]
        xs = [x.result() for x in es]
        xs = [x for x in xs if rivals or x.get("key") not in ASK_FOR or x.get("installed")]
        return {"restartable": bool(RESTARTABLE()), "allowed": bool(ALLOWED()), "public": bool(PUBLIC()), "capabilities": security.capabilities(), "bridge": b.result(),
                "forge": f.result(), "extensions": xs, "pending": list(_pending), "checked": _checked["at"]}


def status(check=False, rivals=True):
    """Reading what's on the PC needs no lock (so the app's quick looks aren't held up by a check or an update); asking
    GitHub (git fetch) waits for any update running, and updates wait for it."""
    if not check:
        return _status(False, rivals)
    with _lock:
        if time.time() - _checked["at"] < 30:
            return _status(False, rivals)
        _checked["at"] = time.time()
        return _status(True, rivals)

# ---------------------------------------------------------------------------
# Updates
# ---------------------------------------------------------------------------

def _need_allowed():
    if not ALLOWED():
        raise BadRequest("Enable system actions in the Resolver Bridge tab on the PC.")


def _note(what):
    if what not in _pending:
        _pending.append(what)


def update_forge(tag, back=False, force=False):
    _need_allowed()
    with _lock:
        d = FORGE_DIR()
        st = forge_status()
        if (st.get("repo") or "").lower() != "haoming02/sd-webui-forge-classic":
            raise BadRequest("Update this Forge distribution on the PC")
        if back:
            if not tag or st.get("previous") != tag:
                raise BadRequest("Forge Neo can only go back to the release it was on before its last update from here.")
        elif not any(n["tag"] == tag for n in st.get("newer", [])):
            raise BadRequest(f"{tag} isn't a newer Forge Neo release.")
        was = st.get("version") if st.get("version") not in (None, "?") else None  # its release (or the one it's based on)
        if back and not st.get("exact"):
            raise BadRequest("Cannot roll back a modified release")
        saved = _local_check(d, "Forge Neo", KEEP_FILES, force)
        git(d, "fetch", "origin", f"refs/tags/{tag}:refs/tags/{tag}", timeout=180)
        held = _set_aside(d, KEEP_FILES)
        try:
            # Advance clean checkouts only. Rollback requires the recorded release.
            if not back:
                git(d, "merge", "--ff-only", "refs/tags/" + tag, timeout=180)
            else:
                git(d, "reset", "--keep", "refs/tags/" + tag, timeout=180)
        finally:
            _put_back(d, held)
        # The release it was on, so it can go back (once); going back forgets it.
        _save_state({} if back else ({"forge_prev": was, "forge_to": tag} if was else {}))
        _note(f"Forge Neo {tag}")
        _log(f"{TAG} Forge Neo updated to {tag} (restart to use it)" + (f"; the files changed on the PC are in {saved}" if saved else ""))
        return dict({"version": tag}, **({"backup": saved} if saved else {}))


# Extensions that can't be on together: turning one on (or installing it) with alone=True turns the other off.
RIVALS = {"adetailer": "adetailerultimate", "adetailerultimate": "adetailer"}


def _ext(key):
    for e in EXTS:
        if e[0] == key:
            return e
    raise BadRequest(f"unknown extension: {key}")


def _safe_update(p, repo, name="", force=False):
    """Returns the backup folder of files changed on the PC (force), or None."""
    if not security.regular(p) or _norm_url(_origin(p)) != _norm_url(repo):
        raise BadRequest("Unexpected extension repository")
    if _changed(p) and not force:
        _local_check(p, name)
    upstream = git(p, "rev-parse", "--abbrev-ref", "@{u}")
    if not upstream.startswith("origin/"):
        raise BadRequest("The current branch must track origin")
    saved = _local_check(p, name or os.path.basename(p), force=force)
    git(p, "fetch", "origin", timeout=120)
    git(p, "merge", "--ff-only", "@{u}")
    return saved


def update_bridge(force=False):
    """Fast-forward to the configured upstream, as the extensions; its own files (hashes, downloads, state) aren't in the
    repo, so they stay. The new code runs after a restart."""
    _need_allowed()
    with _lock:
        p = BRIDGE_DIR()
        if not os.path.isdir(os.path.join(p, ".git")):
            if bridge_source() != "bungles" or bridge_version() == "?":
                raise BadRequest("Update Resolver Bridge on the PC using the latest ZIP from the Resolver repository.")
            # Ours from the release ZIP (1.8.1): the latest release's ZIP, swapped in as switch_bridge does.
            def fill(new, root):
                os.makedirs(new)
                _fetch_zip(BRIDGE_ZIP, new, "The latest Resolver Bridge ZIP")
            backup = _replace_bridge(fill, BRIDGE[1], "updating")
            # The release list read before stays: the new copy's version is compared with it (UP TO DATE until a newer
            # release), not reported as unreadable while Forge restarts (1.8.3).
            _note(BRIDGE[1])
            _log(f"{TAG} Resolver Bridge updated from its latest release ZIP (restart to use it); the previous copy is in {backup}")
            return {"date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        saved = _safe_update(p, BRIDGE[2], BRIDGE[1], force)
        _note(BRIDGE[1])
        _log(f"{TAG} Resolver Bridge updated (restart to use it)" + (f"; the files changed on the PC are in {saved}" if saved else ""))
        return dict({"date": _try(p, "log", "-1", "--format=%cI")}, **({"backup": saved} if saved else {}))


# ---------------------------------------------------------------------------
# Which Resolver Bridge (Ollie 2026-12-26): ours from git, or the stock one from the dev's release ZIP. Only these two
# addresses, only with system actions allowed on the PC. The folder keeps its name and its own files, so the pairing
# (kept per folder) and downloads carry over; the old copy is kept outside extensions until the next switch.
# ---------------------------------------------------------------------------

SOURCES = {
    "bungles": ("Bungles' Resolver Bridge", "https://github.com/Bungles/resolver-bridge"),
    "original": ("the stock Resolver Bridge",
                 "https://github.com/bojrodev/Resolver-Stable-Diffusion-Client-for-android/releases/latest/download/resolver-bridge.zip"),
}
KEEP = {"hashes.json", "downloads.json", "state.json", "outputs.jsonl", "releases.json"}  # the bridge's own files, not in either copy
ZIP_MAX = 64 << 20


def bridge_source():
    """bungles for ours, original for the dev's. Ours from 1.8 says BUILD = "bungles" in rb_models.py, so his can use
    any version number (1, 1.8, 2.0). Without it: our releases before 1.8 (1.5-1.7.x) are ours; anything else is his.
    A copy that can't be read is ours: this code is answering."""
    try:
        src = open(os.path.join(BRIDGE_DIR(), "scripts", "rb_models.py"), encoding="utf-8").read()
    except Exception:
        return "bungles"
    if re.search(r'^BUILD = "bungles"', src, re.M):
        return "bungles"
    m = re.search(r'^VERSION = "([^"]+)"', src, re.M)
    if not m:
        return "bungles"
    parts = re.findall(r"\d+", m.group(1))[:2]
    old_ours = "." in m.group(1) and len(parts) == 2 and (int(parts[0]), int(parts[1])) < (1, 8)
    return "bungles" if old_ours else "original"


def _rm(path):
    def unlock(fn, p, _):
        os.chmod(p, 0o700)  # git's read-only pack files on Windows
        fn(p)
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path, onerror=unlock)
    elif os.path.lexists(path):
        os.chmod(path, 0o700)
        os.remove(path)


def _fetch_original(dest):
    _fetch_zip(SOURCES["original"][1], dest, "The stock bridge's ZIP")


def _fetch_zip(url, dest, what):
    r = security.safe_get(url, {"User-Agent": "Resolver-Bridge/" + bridge_version()}, timeout=60, hosts={"github.com"})
    try:
        if r.status_code != 200:
            raise BadRequest(f"GitHub answered {r.status_code} for {what[0].lower() + what[1:]}.")
        data = bytearray()
        for chunk in r.iter_content(1 << 16):
            data.extend(chunk)
            if len(data) > ZIP_MAX:
                raise BadRequest(what + " is too large.")
    finally:
        r.close()
    import io
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(bytes(data)))
    except zipfile.BadZipFile:
        raise BadRequest(what + " couldn't be read.")
    names = [n for n in z.namelist() if not n.endswith("/")]
    # The folder holding scripts/bridge.py: the ZIP's top or one folder down.
    tops = [n[:-len("scripts/bridge.py")] for n in names if n.endswith("scripts/bridge.py") and n.count("/") <= 2]
    if not tops:
        raise BadRequest(what + " has no scripts/bridge.py.")
    top = min(tops, key=len)
    total = 0
    for info in z.infolist():
        n = info.filename
        if info.is_dir() or not n.startswith(top):
            continue
        rel = n[len(top):]
        parts = rel.replace("\\", "/").split("/")
        if not rel or rel.startswith("/") or ".." in parts or ":" in rel:
            raise BadRequest(what + " has an unsafe path.")
        total += info.file_size
        if total > 4 * ZIP_MAX:
            raise BadRequest(what + " is too large.")
        out = os.path.join(dest, *parts)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with z.open(info) as src, open(out, "wb") as f:
            shutil.copyfileobj(src, f)


def switch_bridge(source):
    if source not in SOURCES:
        raise BadRequest("Unknown bridge source.")
    _need_allowed()
    name, url = SOURCES[source]

    def fill(new, root):
        if source == "bungles":
            git(root, "clone", url, new, timeout=600)
        else:
            os.makedirs(new)
            _fetch_original(new)
    with _lock:
        backup = _replace_bridge(fill, name, "switching to")
        _note(BRIDGE[1])
        _log(f"{TAG} switched to {name} (restart Forge to use it); the previous copy is in {backup}")
        return {"source": source, "backup": backup}


def _replace_bridge(fill, name, doing):
    """The bridge folder's files swapped for a new copy (fill(new, root) puts it in new), keeping the bridge's own files
    and the folder's name; the copy in use is kept in bridge-backup, and put back if the swap fails. Call with _lock."""
    p, root = BRIDGE_DIR(), EXT_DIR()
    backup = str(security.STATE / "bridge-backup")
    tmp = tempfile.mkdtemp(suffix=".resolver-part", dir=root)
    new = os.path.join(tmp, "new")
    try:
        fill(new, root)
        if not os.path.isfile(os.path.join(new, "scripts", "bridge.py")):
            raise BadRequest(f"The download of {name} looks incomplete.")
        # The copy in use, kept outside extensions (Forge would load it there too).
        _rm(backup)
        shutil.copytree(p, backup, ignore=shutil.ignore_patterns("__pycache__"), symlinks=True)
        try:
            for f in os.listdir(p):
                if f not in KEEP:
                    _rm(os.path.join(p, f))
            for f in os.listdir(new):
                if f not in KEEP:
                    shutil.move(os.path.join(new, f), os.path.join(p, f))
        except Exception:
            # Put the old copy back as it was.
            for f in os.listdir(p):
                if f not in KEEP:
                    _rm(os.path.join(p, f))
            for f in os.listdir(backup):
                if f not in KEEP:
                    shutil.copytree(os.path.join(backup, f), os.path.join(p, f), symlinks=True) if os.path.isdir(os.path.join(backup, f)) \
                        else shutil.copy2(os.path.join(backup, f), os.path.join(p, f))
            raise
    except BadRequest:
        raise
    except Exception as e:
        _log(f"{TAG} {doing} {name} failed:\n{traceback.format_exc()}")
        raise BadRequest(f"Couldn't {'switch to' if doing.startswith('switch') else 'update'} {name}: {e}")
    finally:
        _rm(tmp)
    return backup


def update_extension(key, force=False):
    if key == "bridge":
        return update_bridge(force)
    _need_allowed()
    k, name, url, use = _ext(key)
    with _lock:
        f = _installed(url)
        if not f:
            raise BadRequest(f"{name} isn't installed.")
        p = os.path.join(EXT_DIR(), f)
        saved = _safe_update(p, url, name, force)  # as Forge's own Extensions tab updates
        _note(name)
        _log(f"{TAG} {name} updated (restart to use it)" + (f"; the files changed on the PC are in {saved}" if saved else ""))
        return dict({"date": _try(p, "log", "-1", "--format=%cI")}, **({"backup": saved} if saved else {}))


def install_extension(key, alone=False):
    _need_allowed()
    k, name, url, use = _ext(key)
    with _lock:
        if _installed(url):
            raise BadRequest(f"{name} is already installed.")
        root = EXT_DIR()
        folder = url.rstrip("/").rsplit("/", 1)[-1]
        dest = os.path.join(root, folder)
        if os.path.lexists(dest):
            raise BadRequest(f"There's already a folder called {folder} in extensions.")
        tmp = tempfile.mkdtemp(suffix=".resolver-part", dir=root)
        try:
            git(root, "clone", url, tmp, timeout=600)
            os.replace(tmp, dest)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        _note(name)
        _log(f"{TAG} {name} installed (restart to use it)")
        if alone:
            _rival_off(key)
        return {"folder": folder}


def _unnote(*whats):
    for w in whats:
        if w in _pending:
            _pending.remove(w)


def _set_on(key, on):
    """enable_extension's work, with the lock already held."""
    k, name, url, use = _ext(key)
    f = _installed(url)
    if not f:
        raise BadRequest(f"{name} isn't installed.")
    _loaded_off()
    off = [x for x in DISABLED() if x != f] + ([] if on else [f])
    SET_DISABLED(off)
    _unnote(f"{name} on", f"{name} off")
    if (f in _loaded_off()) == bool(on):
        _note(f"{name} {'on' if on else 'off'}")
    _log(f"{TAG} {name} turned {'on' if on else 'off'} (restart to use it)")


def _rival_off(key):
    """The extension that can't be on with key, turned off if it's installed and on (lock held)."""
    r = RIVALS.get(key)
    if not r:
        return None
    rk, rname, rurl, ruse = _ext(r)
    f = _installed(rurl)
    if f and f not in DISABLED():
        _set_on(r, False)
        return r
    return None


def enable_extension(key, on, alone=False):
    """On / off in Forge's own list of turned-off extensions (by folder name, as its Extensions tab); takes effect after
    a restart. Turning it back as it was cancels the restart line."""
    _need_allowed()
    _ext(key)
    with _lock:
        _set_on(key, on)
        rival = _rival_off(key) if on and alone else None
        return {"enabled": bool(on), "off": rival}


def uninstall_extension(key=None, copy=None, permanent=False):
    """One of the extensions Resolver uses, or another copy of this bridge (as named in the status), out of extensions:
    to the Recycle Bin, or deleted for good. Never this bridge's own folder; nothing else."""
    _need_allowed()
    with _lock:
        root = EXT_DIR()
        if copy:
            if copy not in bridge_status()["copies"]:
                raise BadRequest(f"{copy} isn't another copy of Resolver Bridge.")
            f, name = copy, copy
        else:
            k, name, url, use = _ext(key)
            f = _installed(url)
            if not f:
                raise BadRequest(f"{name} isn't installed.")
        p = os.path.join(root, f)
        if not security.regular(p) or os.path.dirname(os.path.realpath(p)) != os.path.realpath(root) or os.path.realpath(p) == os.path.realpath(BRIDGE_DIR()):
            raise BadRequest("That folder can't be removed from here.")
        _loaded_off()
        RECYCLE_DIR(p, bool(permanent))
        if f in DISABLED():  # a later install starts turned on
            SET_DISABLED([x for x in DISABLED() if x != f])
        _unnote(f"{name} on", f"{name} off")
        _note(f"{name} removed")
        _log(f"{TAG} {name} {'deleted' if permanent else 'moved to the Recycle Bin'} (restart to finish)")
        return {"removed": f, "permanent": bool(permanent)}


def restart():
    _need_allowed()
    if not RESTARTABLE():
        raise BadRequest("Forge wasn't started from webui.bat, so it can't restart itself. Restart it on the PC.")
    _log(f"{TAG} restarting Forge for Resolver")
    threading.Timer(1.0, RESTART).start()
    return {"restarting": True}

# ---------------------------------------------------------------------------
# Routes and the Settings switch
# ---------------------------------------------------------------------------

def register(app):
    from fastapi import Request
    from fastapi.responses import JSONResponse
    from starlette.concurrency import run_in_threadpool

    public, dep = security.dependencies()
    body = security.body

    def ok(fn):
        try:
            return fn()
        except BadRequest as e:
            return JSONResponse({"error": str(e)}, status_code=400)
        except subprocess.TimeoutExpired:
            return JSONResponse({"error": "git took too long (is GitHub reachable?)"}, status_code=500)
        except Exception:
            _log(f"{TAG} error:\n{traceback.format_exc()}")
            return JSONResponse({"error": "Bridge operation failed. See the Forge console."}, status_code=500)

    P = "/resolver-bridge"

    @app.post(P + "/restart", dependencies=dep)
    def _restart_route():
        return ok(restart)

    @app.get(P + "/system", dependencies=dep)
    def _system(check: int = 0, rivals: int = 0):
        return ok(lambda: status(bool(check), bool(rivals)))

    @app.post(P + "/system/forge", dependencies=dep)
    async def _forge(request: Request):
        b = await body(request)
        return await run_in_threadpool(ok, lambda: update_forge(str(b.get("tag") or ""), b.get("back") is True, b.get("force") is True))

    @app.post(P + "/system/bridge-source", dependencies=dep)
    async def _bridge_source(request: Request):
        b = await body(request)
        return await run_in_threadpool(ok, lambda: switch_bridge(str(b.get("source") or "")))

    @app.post(P + "/system/extension", dependencies=dep)
    async def _extension(request: Request):
        b = await body(request)
        return await run_in_threadpool(ok, lambda: update_extension(str(b.get("key") or ""), b.get("force") is True))

    @app.post(P + "/system/install", dependencies=dep)
    async def _install(request: Request):
        b = await body(request)
        return await run_in_threadpool(ok, lambda: install_extension(str(b.get("key") or ""), b.get("alone") is True))

    @app.post(P + "/system/enable", dependencies=dep)
    async def _enable(request: Request):
        b = await body(request)
        return await run_in_threadpool(ok, lambda: enable_extension(str(b.get("key") or ""), b.get("on") is True, b.get("alone") is True))

    @app.post(P + "/system/uninstall", dependencies=dep)
    async def _uninstall(request: Request):
        b = await body(request)
        if b.get("permanent") is True:
            security.require_permanent()
        return await run_in_threadpool(ok, lambda: uninstall_extension(str(b.get("key") or ""), str(b.get("copy") or ""),
                                                                      b.get("permanent") is True))

    _loaded_off()  # what Forge started with
    _log(f"{TAG} system routes registered under {P}/")


def _on_app_started(_demo, app):
    try:
        register(app)
    except Exception:
        _log(f"{TAG} couldn't register the system routes:\n{traceback.format_exc()}")


try:
    from modules import script_callbacks
    script_callbacks.on_app_started(_on_app_started)
except Exception:
    pass
