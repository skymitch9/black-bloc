import sqlite3
import sys

import pytest

from black_bloc.dbsnapshot import snapshot, target_for


def test_snapshot_copies_rows(tmp_path):
    source = tmp_path / "live.sqlite3"
    live = sqlite3.connect(source)
    live.execute("CREATE TABLE things(name TEXT)")
    live.execute("INSERT INTO things VALUES ('kept')")
    live.commit()
    live.close()

    target = tmp_path / "copy.sqlite3"
    snapshot(str(source), str(target))

    copy = sqlite3.connect(target)
    assert copy.execute("SELECT name FROM things").fetchone() == ("kept",)
    copy.close()


def test_target_sits_beside_the_source():
    assert target_for("/data/black_bloc.sqlite3") == "/data/black_bloc-nightly-snapshot.sqlite3"


def test_a_missing_source_raises_and_creates_nothing(tmp_path):
    source = tmp_path / "missing.sqlite3"
    target = tmp_path / "copy.sqlite3"

    with pytest.raises(sqlite3.OperationalError):
        snapshot(str(source), str(target))

    assert not source.exists()
    assert not target.exists()


def test_a_wal_database_with_an_open_writer_snapshots_whole(tmp_path):
    source = tmp_path / "live.sqlite3"
    writer = sqlite3.connect(source, isolation_level=None)
    writer.execute("PRAGMA journal_mode=WAL")
    writer.execute("CREATE TABLE things(n INTEGER)")
    writer.executemany("INSERT INTO things VALUES (?)", [(n,) for n in range(500)])
    writer.execute("BEGIN")
    writer.execute("INSERT INTO things VALUES (-1)")
    try:
        assert (tmp_path / "live.sqlite3-wal").exists()
        target = tmp_path / "copy.sqlite3"
        snapshot(str(source), str(target))
        assert (tmp_path / "live.sqlite3-wal").exists()
        assert (tmp_path / "live.sqlite3-shm").exists()
        writer.execute("COMMIT")
        writer.execute("INSERT INTO things VALUES (-2)")
        assert writer.execute("SELECT count(*) FROM things").fetchone() == (502,)
    finally:
        writer.close()

    copy = sqlite3.connect(target)
    assert copy.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert copy.execute("SELECT count(*), min(n), max(n) FROM things").fetchone() == (500, 0, 499)
    copy.close()


def test_a_closed_wal_database_snapshots_whole(tmp_path):
    source = tmp_path / "live.sqlite3"
    writer = sqlite3.connect(source, isolation_level=None)
    writer.execute("PRAGMA journal_mode=WAL")
    writer.execute("CREATE TABLE things(n INTEGER)")
    writer.execute("INSERT INTO things VALUES (7)")
    writer.close()

    target = tmp_path / "copy.sqlite3"
    snapshot(str(source), str(target))

    copy = sqlite3.connect(target)
    assert copy.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert copy.execute("SELECT n FROM things").fetchall() == [(7,)]
    copy.close()

@pytest.mark.parametrize("folder", ["with space #1", "what?now"])
def test_odd_characters_in_the_path_work(tmp_path, folder):
    if "?" in folder and sys.platform == "win32":
        pytest.skip("Windows refuses ? in a file name")
    home = tmp_path / folder
    home.mkdir()
    source = home / "live #db.sqlite3"
    live = sqlite3.connect(source)
    live.execute("CREATE TABLE things(name TEXT)")
    live.execute("INSERT INTO things VALUES ('kept')")
    live.commit()
    live.close()

    target = home / "copy.sqlite3"
    snapshot(str(source), str(target))

    copy = sqlite3.connect(target)
    assert copy.execute("SELECT name FROM things").fetchone() == ("kept",)
    copy.close()
