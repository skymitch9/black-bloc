import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from datetime import date
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="drives the real PowerShell script")

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "backup_db.ps1"

FAKE = r"""
import os, shutil, sys
args = sys.argv[1:]
with open(os.environ["FAKE_CALLS"], "a", encoding="utf-8") as f:
    f.write(" ".join(args) + "\n")
if args[0] == "status":
    sys.exit(1 if os.environ.get("FAKE_STATUS") == "fail" else 0)
if args[:2] == ["ssh", "console"]:
    command = args[args.index("-C") + 1]
    if "dbsnapshot" in command:
        mode = os.environ.get("FAKE_SNAPSHOT")
        if mode == "fail":
            print("Error: ssh shell: Process exited with status 3")
            sys.exit(1)
        print("snapshot written to /data/black_bloc-nightly-snapshot.sqlite3")
        if mode == "handle":
            print("Error: The handle is invalid.")
            sys.exit(1)
    sys.exit(0)
if args[:3] == ["ssh", "sftp", "get"]:
    remote, local = args[3], args[4]
    source = os.environ.get("FAKE_TAR" if remote.endswith(".tar") else "FAKE_DB", "")
    if source:
        shutil.copyfile(source, local)
    sys.exit(0)
sys.exit(9)
"""


def build_db(path: Path, marker: str, wal: bool = False) -> Path:
    con = sqlite3.connect(path)
    if wal:
        con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, body TEXT)")
    con.executemany(
        "INSERT INTO t (body) VALUES (?)", [(f"{marker}-{i}-" + "x" * 200,) for i in range(200)]
    )
    con.commit()
    con.close()
    assert path.stat().st_size > 10_000
    return path


def build_tar(path: Path, body: bytes) -> Path:
    with tarfile.open(path, "w") as tar:
        info = tarfile.TarInfo("guides/shot.png")
        info.size = len(body)
        tar.addfile(info, io.BytesIO(body))
    return path


@pytest.fixture
def env(tmp_path):
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "fake.py").write_text(FAKE, encoding="utf-8")
    flyctl = tools / "flyctl.cmd"
    flyctl.write_text(
        f'@"{sys.executable}" "{tools / "fake.py"}" %*\r\n@exit /b %ERRORLEVEL%\r\n',
        encoding="ascii",
    )
    backups = tmp_path / "backups"
    backups.mkdir()
    return {"tools": tools, "flyctl": flyctl, "dir": backups, "calls": tmp_path / "calls.txt"}


def run(env, python=sys.executable, **fake):
    child = dict(os.environ)
    for key in ("FAKE_STATUS", "FAKE_SNAPSHOT", "FAKE_DB", "FAKE_TAR"):
        child.pop(key, None)
    child["FAKE_CALLS"] = str(env["calls"])
    child.update({f"FAKE_{k.upper()}": str(v) for k, v in fake.items()})
    return subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT),
            "-Flyctl",
            str(env["flyctl"]),
            "-Dir",
            str(env["dir"]),
            "-Python",
            str(python),
        ],
        env=child,
        capture_output=True,
        text=True,
        timeout=120,
    )


def log_lines(env):
    path = env["dir"] / "backup.log"
    return path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []


def day_file(env):
    return env["dir"] / f"backup-{date.today():%Y-%m-%d}.sqlite3"


def day_tar(env):
    return env["dir"] / f"guides-{date.today():%Y-%m-%d}.tar"


def no_parts(env):
    return not list(env["dir"].glob("*.part"))


def earlier(env, tmp_path):
    good = build_db(tmp_path / "earlier.sqlite3", "earlier")
    shutil.copyfile(good, day_file(env))
    return good.read_bytes()


def db_lines(env):
    return [line for line in log_lines(env) if " ok by " in line or " FAILED (" in line]


def test_a_clean_first_run_is_ok_with_integrity(env, tmp_path):
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, db=served)
    assert done.returncode == 0, done.stdout + done.stderr
    last = db_lines(env)[-1]
    assert " ok by login " in last and last.endswith("integrity ok")
    assert day_file(env).read_bytes() == served.read_bytes()
    assert no_parts(env)


def test_b_an_empty_pull_never_reports_the_earlier_file_as_ok(env, tmp_path):
    before = earlier(env, tmp_path)
    done = run(env)
    assert done.returncode == 1
    lines = db_lines(env)
    assert len(lines) == 1 and " FAILED (no file came back" in lines[0]
    assert "the earlier copy for today was kept" in lines[0]
    assert not any(" ok by " in line for line in log_lines(env))
    assert day_file(env).read_bytes() == before


def garbage(path: Path) -> Path:
    path.write_bytes(os.urandom(20_000))
    return path


def tiny(path: Path) -> Path:
    path.write_bytes(b"SQLite format 3\x00" + b"\x00" * 100)
    return path


def corrupt(path: Path) -> Path:
    build_db(path, "bad")
    data = bytearray(path.read_bytes())
    for offset in range(4096, len(data), 4096):
        data[offset : offset + 64] = b"\xff" * 64
    path.write_bytes(bytes(data))
    return path


@pytest.mark.parametrize(
    ("make", "words"),
    [(garbage, "not a SQLite database"), (tiny, "too small"), (corrupt, "integrity check failed")],
)
def test_c_a_bad_pull_keeps_the_earlier_file(env, tmp_path, make, words):
    before = earlier(env, tmp_path)
    bad = make(tmp_path / "bad.bin")
    done = run(env, db=bad)
    assert done.returncode == 1
    last = db_lines(env)[-1]
    assert " FAILED (" in last and words in last and "earlier copy for today was kept" in last
    assert not any(" ok by " in line for line in log_lines(env))
    assert day_file(env).read_bytes() == before
    assert no_parts(env)


def test_d_a_good_new_pull_replaces_the_earlier_file(env, tmp_path):
    before = earlier(env, tmp_path)
    served = build_db(tmp_path / "served.sqlite3", "newer")
    done = run(env, db=served)
    assert done.returncode == 0, done.stdout + done.stderr
    assert db_lines(env)[-1].endswith("integrity ok")
    assert day_file(env).read_bytes() == served.read_bytes() != before
    assert no_parts(env)


def test_e_a_failed_snapshot_pulls_nothing(env, tmp_path):
    before = earlier(env, tmp_path)
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, db=served, snapshot="fail")
    assert done.returncode == 1
    last = db_lines(env)[-1]
    assert " FAILED (snapshot" in last and "earlier copy for today was kept" in last
    assert day_file(env).read_bytes() == before
    assert "sftp" not in env["calls"].read_text(encoding="utf-8")


def test_e_a_windowless_flyctl_error_after_a_good_snapshot_still_backs_up(env, tmp_path):
    served = build_db(tmp_path / "served.sqlite3", "windowless")
    done = run(env, db=served, snapshot="handle")
    assert done.returncode == 0, done.stdout + done.stderr
    assert " ok by login " in db_lines(env)[-1]
    assert day_file(env).read_bytes() == served.read_bytes()


def test_e_the_stale_remote_snapshot_is_removed_before_the_snapshot(env, tmp_path):
    served = build_db(tmp_path / "served.sqlite3", "new")
    run(env, db=served)
    calls = env["calls"].read_text(encoding="utf-8").splitlines()
    rm = calls.index(next(c for c in calls if "rm -f /data/black_bloc-nightly-snapshot" in c))
    snap = calls.index(next(c for c in calls if "dbsnapshot" in c))
    assert rm < snap


def test_f_an_unreachable_app_pulls_nothing(env, tmp_path):
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, db=served, status="fail")
    assert done.returncode == 1
    assert log_lines(env)[-1].endswith(
        "FAILED (flyctl cannot reach black-bloc by login - token file missing or revoked,"
        " or the login lapsed; nothing was pulled)"
    )
    assert env["calls"].read_text(encoding="utf-8").splitlines() == ["status --app black-bloc"]
    assert not day_file(env).exists()


def test_g_an_empty_tar_pull_keeps_the_earlier_tar(env, tmp_path):
    old = build_tar(tmp_path / "old.tar", b"old")
    shutil.copyfile(old, day_tar(env))
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, db=served)
    assert done.returncode == 0
    lines = log_lines(env)
    assert any(" NO SHOTS (" in line for line in lines)
    assert not any(" shots " in line for line in lines)
    assert day_tar(env).read_bytes() == old.read_bytes()
    assert no_parts(env)


def test_g_a_good_tar_pull_replaces_the_earlier_tar(env, tmp_path):
    old = build_tar(tmp_path / "old.tar", b"old")
    shutil.copyfile(old, day_tar(env))
    new = build_tar(tmp_path / "new.tar", b"new picture bytes")
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, db=served, tar=new)
    assert done.returncode == 0
    assert any(f" shots {day_tar(env)} " in line for line in log_lines(env))
    assert day_tar(env).read_bytes() == new.read_bytes()


def test_g_a_garbage_tar_is_not_reported_as_shots(env, tmp_path):
    bad = garbage(tmp_path / "bad.tar")
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, db=served, tar=bad)
    assert done.returncode == 0
    assert not any(" shots " in line for line in log_lines(env))
    assert not day_tar(env).exists()
    assert no_parts(env)


def test_h_without_python_it_says_integrity_was_not_run(env, tmp_path):
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, python=tmp_path / "missing" / "python.exe", db=served)
    assert done.returncode == 0, done.stdout + done.stderr
    last = db_lines(env)[-1]
    assert last.endswith("integrity not run") and "integrity ok" not in last
    assert day_file(env).read_bytes() == served.read_bytes()


def test_i_the_token_never_reaches_the_log_or_the_output(env, tmp_path):
    sentinel = "SENTINEL-TOKEN-7f3a9c"
    (env["dir"] / "fly-backup-token.txt").write_text(sentinel + "\n", encoding="utf-8")
    served = build_db(tmp_path / "served.sqlite3", "new")
    done = run(env, db=served)
    assert done.returncode == 0, done.stdout + done.stderr
    text = (env["dir"] / "backup.log").read_text(encoding="utf-8-sig")
    assert sentinel not in text and sentinel not in done.stdout + done.stderr
    assert " ok by token " in db_lines(env)[-1]


def test_leftover_parts_of_an_earlier_run_are_cleared(env, tmp_path):
    left = env["dir"] / "backup-2000-01-01.dead.part"
    left.write_bytes(b"x")
    other = env["dir"] / "keep.part.txt"
    other.write_bytes(b"x")
    served = build_db(tmp_path / "served.sqlite3", "new")
    run(env, db=served)
    assert not left.exists() and other.exists()


def test_a_wal_database_like_the_live_one_passes_and_leaves_no_sidecars(env, tmp_path):
    served = build_db(tmp_path / "served.sqlite3", "wal", wal=True)
    assert served.read_bytes()[18:20] == b"\x02\x02"
    done = run(env, db=served)
    assert done.returncode == 0, done.stdout + done.stderr
    assert db_lines(env)[-1].endswith("integrity ok")
    assert day_file(env).read_bytes() == served.read_bytes()
    assert sorted(p.name for p in env["dir"].iterdir()) == sorted(
        ["backup.log", day_file(env).name]
    )
