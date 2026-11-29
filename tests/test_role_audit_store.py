from black_bloc import role_audit as ra
from black_bloc import role_audit_store as store

GUILD = 7


def listed(user_id, *role_ids, name=None):
    return ra.Person(
        user_id,
        name or f"m{user_id}",
        tuple(ra.Verdict(one, ra.REMOVABLE, how=ra.PLAIN) for one in role_ids)
        + (ra.Verdict(999, ra.CANT, ra.MANAGED),),
    )


async def test_a_run_stores_every_verdict_and_reads_back_per_person(db):
    run_id = await store.save_run(db, GUILD, [listed(1, 10, 11), listed(2, 12)], ran_by=5)
    run = await store.get_run(db, run_id)
    assert (run["people"], run["roles"], run["ran_by"], run["source"]) == (2, 3, 5, store.PANEL)
    people = await store.run_people(db, run_id)
    assert [one["user_id"] for one in people] == [1, 2]
    assert [row["role_id"] for row in people[0]["rows"]] == [10, 11, 999]
    assert people[0]["rows"][2]["verdict"] == ra.CANT
    assert (await store.latest_run(db, GUILD))["id"] == run_id
    assert await store.latest_run(db, GUILD + 1) is None


async def test_a_run_takes_a_role_once_however_many_confirms_name_it(db):
    run_id = await store.save_run(db, GUILD, [listed(1, 10)])
    first = await store.add_confirm(db, GUILD, run_id, by=5)
    second = await store.add_confirm(db, GUILD, run_id, by=6)
    claim = dict(run_id=run_id, guild_id=GUILD, user_id=1, role_id=10, how=ra.PLAIN)
    taken = await store.claim_removal(db, confirm_id=first, **claim)
    assert taken is not None
    assert await store.claim_removal(db, confirm_id=second, **claim) is None
    assert [row["confirm_id"] for row in await store.removed_in_run(db, run_id, 1)] == [first]
    await store.drop_removal(db, taken)
    assert await store.claim_removal(db, confirm_id=second, **claim) is not None


async def test_a_removal_keeps_the_grants_it_closed(db):
    run_id = await store.save_run(db, GUILD, [listed(1, 10)])
    confirm = await store.add_confirm(db, GUILD, run_id)
    grants = [{"id": 4, "expires_at": "2099-01-01T00:00:00+00:00", "menu_id": 3, "source": "staff"}]
    await store.claim_removal(
        db, confirm_id=confirm, run_id=run_id, guild_id=GUILD, user_id=1, role_id=10,
        how=ra.TIMED, grants=grants,
    )
    [row] = await store.removals_of(db, confirm)
    assert store.grants_of(row) == grants
    await store.mark_returned(db, row["id"], store.RETURNED)
    [row] = await store.removals_of(db, confirm)
    assert row["returned"] == store.RETURNED and row["returned_at"]


async def test_a_confirm_is_reverted_once(db):
    run_id = await store.save_run(db, GUILD, [])
    confirm = await store.add_confirm(db, GUILD, run_id)
    assert await store.claim_revert(db, confirm, 5) is True
    assert await store.claim_revert(db, confirm, 6) is False
    assert (await store.get_confirm(db, confirm))["reverted_by"] == 5
    await store.release_revert(db, confirm)
    assert await store.claim_revert(db, confirm, 7) is True


async def test_keep_is_once_per_person_and_stop_keeping_lifts_it(db):
    assert await store.keep(db, GUILD, 1, by=5, reason=" side account ") is True
    assert await store.keep(db, GUILD, 1, by=6) is False
    [row] = await store.kept(db, GUILD)
    assert (row["user_id"], row["kept_by"], row["reason"]) == (1, 5, "side account")
    assert await store.kept_ids(db, GUILD) == frozenset({1})
    assert await store.unkeep(db, GUILD, 1) is True
    assert await store.unkeep(db, GUILD, 1) is False
    assert await store.kept_ids(db, GUILD) == frozenset()


async def test_the_announced_set_forgets_people_who_left_the_list(db):
    await store.add_announced(db, GUILD, [1, 2])
    assert await store.forget_announced(db, GUILD, [2, 3]) == 1
    assert await store.announced_ids(db, GUILD) == {2}


async def test_the_day_stamp_is_one_row_per_guild(db):
    assert await store.last_day(db, GUILD) is None
    await store.set_day(db, GUILD, "2026-11-29")
    await store.set_day(db, GUILD, "2026-11-30")
    assert await store.last_day(db, GUILD) == "2026-11-30"


async def test_history_is_every_confirm_that_took_a_role_newest_first(db):
    run_id = await store.save_run(db, GUILD, [listed(1, 10)])
    took = await store.add_confirm(db, GUILD, run_id, by=5)
    await store.set_counts(db, took, 1, 1)
    await store.add_confirm(db, GUILD, run_id, by=5)
    later = await store.add_confirm(db, GUILD, run_id, by=6)
    await store.set_counts(db, later, 1, 2)
    assert [row["id"] for row in await store.history(db, GUILD)] == [later, took]
    assert [row["id"] for row in await store.history(db, GUILD, limit=1)] == [later]
    assert await store.history(db, GUILD + 1) == []
