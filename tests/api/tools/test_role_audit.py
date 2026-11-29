from __future__ import annotations

from types import SimpleNamespace

import pytest

from black_bloc import role_audit_store as store

PRONOUN = 62
VERIFIED = 63
HIGH = 64

ROUTES = [
    ("GET", "/api/role-audit", None),
    ("GET", "/api/role-audit/kept", None),
    ("GET", "/api/role-audit/history", None),
    ("POST", "/api/role-audit/run", {}),
    ("POST", "/api/role-audit/remove", {"run_id": 1, "user_ids": ["21"]}),
    ("POST", "/api/role-audit/keep", {"user_ids": ["21"]}),
    ("POST", "/api/role-audit/unkeep", {"user_ids": ["21"]}),
    ("POST", "/api/role-audit/history/1/revert", {}),
]


@pytest.mark.parametrize(("method", "route", "payload"), ROUTES)
def test_every_role_audit_route_needs_a_session(client, method, route, payload):
    assert client.request(method, route, json=payload).status_code == 401


@pytest.mark.parametrize(("method", "route", "payload"), ROUTES)
def test_every_role_audit_route_refuses_a_non_staff_visitor(
    client, sign_in, method, route, payload
):
    sign_in(client, uid=1234, staff=False)
    assert client.request(method, route, json=payload).status_code == 403


async def audited(web, guild, wf):
    guild.chunked = True
    guild.me = SimpleNamespace(top_role=wf.Role(999, "Black Bloc", position=50))
    guild.roles += [
        wf.Role(PRONOUN, "they/them", position=1),
        wf.Role(VERIFIED, "Verified", position=3),
        wf.Role(HIGH, "Mods", position=60),
    ]
    await web.store.set(wf.GUILD_ID, "role_audit_member_role_ids", [VERIFIED])
    await web.store.set(wf.GUILD_ID, "role_audit_skip_role_ids", [wf.STAFF_ROLE_ID])
    await web.store.set(wf.GUILD_ID, "role_audit_channel_id", wf.TEST_CHANNEL_ID)
    guest = wf.member(guild, 21, name="guest")
    guest.roles += [guild.get_role(PRONOUN), guild.get_role(HIGH)]
    wf.member(guild, 22, name="member").roles.append(guild.get_role(VERIFIED))
    return guest


async def test_run_from_the_site_stores_the_list_and_the_read_shows_it_without_writing(
    client, sign_in, web, guild, wf
):
    await audited(web, guild, wf)
    sign_in(client)
    assert client.get("/api/role-audit").json()["run"] is None

    response = client.post("/api/role-audit/run", json={})

    assert response.status_code == 200
    found = response.json()
    assert found["mode"] == "on" and found["refusal"] is None
    assert found["run"]["source"] == "site" and found["run"]["stale"] is False
    assert (found["run"]["people"], found["run"]["roles"]) == (1, 2)
    [person] = found["people"]
    assert (person["user_id"], person["name"], person["here"]) == ("21", "Guest", True)
    assert {one["role_name"] for one in person["remove"]} == {"Member", "they/them"}
    [cant] = person["cant"]
    assert (cant["role_name"], cant["why"], cant["why_said"]) == (
        "Mods", "above", "above Black Bloc's own role"
    )
    assert client.get("/api/role-audit").json() == found
    kinds = await wf.kinds_in(web.db)
    assert kinds.count("web.role_audit.ran") == 1 and "role_audit.ran" not in kinds


async def test_remove_checked_from_the_site_takes_the_stored_roles_and_says_so_by_name(
    client, sign_in, web, guild, wf
):
    guest = await audited(web, guild, wf)
    sign_in(client)
    run_id = client.post("/api/role-audit/run", json={}).json()["run"]["id"]

    response = client.post("/api/role-audit/remove", json={"run_id": run_id, "user_ids": ["21"]})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True and (body["people"], body["roles"]) == (1, 2)
    assert body["message"] == "Removed 2 roles from 1 people."
    assert [role.id for role in guest.roles] == [HIGH]
    [confirm] = client.get("/api/role-audit/history").json()
    assert confirm["confirm_id"] == body["confirm_id"] and confirm["via"] == "website"
    assert confirm["reverted_at"] is None and confirm["confirmed_by"] == "7"
    assert {one["role_name"] for one in confirm["removals"]} == {"Member", "they/them"}
    kinds = await wf.kinds_in(web.db)
    assert kinds.count("web.role_audit.removed") == 1 and "role_audit.removed" not in kinds


async def test_revert_from_the_site_puts_the_roles_back_once(client, sign_in, web, guild, wf):
    guest = await audited(web, guild, wf)
    sign_in(client)
    run_id = client.post("/api/role-audit/run", json={}).json()["run"]["id"]
    confirm_id = client.post(
        "/api/role-audit/remove", json={"run_id": run_id, "user_ids": ["21"]}
    ).json()["confirm_id"]

    back = client.post(f"/api/role-audit/history/{confirm_id}/revert", json={})

    assert back.status_code == 200 and back.json()["message"] == "Put back 2 roles on 1 people."
    assert {role.id for role in guest.roles} == {wf.PLAIN_ROLE_ID, PRONOUN, HIGH}
    [confirm] = client.get("/api/role-audit/history").json()
    assert confirm["reverted_at"] and {r["returned"] for r in confirm["removals"]} == {"returned"}
    again = client.post(f"/api/role-audit/history/{confirm_id}/revert", json={})
    assert again.status_code == 409 and again.json()["error"] == "already_reverted"
    assert "already reverted" in again.json()["message"]


async def test_keep_with_a_reason_then_stop_keeping(client, sign_in, web, guild, wf):
    await audited(web, guild, wf)
    sign_in(client)

    kept = client.post("/api/role-audit/keep", json={"user_ids": ["21"], "reason": "side account"})

    assert kept.status_code == 200 and kept.json()["message"].startswith("Kept: Guest.")
    [row] = client.get("/api/role-audit/kept").json()
    assert (row["user_id"], row["reason"], row["kept_by"]) == ("21", "side account", "7")
    assert client.post("/api/role-audit/run", json={}).json()["people"] == []
    lifted = client.post("/api/role-audit/unkeep", json={"user_ids": ["21"]})
    assert lifted.status_code == 200 and client.get("/api/role-audit/kept").json() == []
    kinds = await wf.kinds_in(web.db)
    assert kinds.count("web.role_audit.kept") == 1 and kinds.count("web.role_audit.unkept") == 1


async def test_a_stale_run_is_refused_in_words_and_nothing_comes_off(
    client, sign_in, web, guild, wf
):
    guest = await audited(web, guild, wf)
    sign_in(client)
    run_id = client.post("/api/role-audit/run", json={}).json()["run"]["id"]
    await web.db.conn.execute(
        "UPDATE role_audit_runs SET ran_at = '2020-01-01T00:00:00+00:00' WHERE id = ?", (run_id,)
    )
    await web.db.conn.commit()
    assert client.get("/api/role-audit").json()["run"]["stale"] is True

    response = client.post("/api/role-audit/remove", json={"run_id": run_id, "user_ids": ["21"]})

    assert response.status_code == 409 and response.json()["error"] == "stale_run"
    assert "older than 60 minutes" in response.json()["message"]
    assert PRONOUN in {role.id for role in guest.roles}


@pytest.mark.parametrize(
    ("setup", "status", "error", "said"),
    [
        ({"role_audit_mode": "off"}, 409, "audit_off", "The role audit is off"),
        ({"role_audit_member_role_ids": []}, 409, "no_member_role", "role_audit_member_role_ids"),
    ],
)
async def test_a_refused_run_answers_in_words_and_the_read_names_the_refusal(
    client, sign_in, web, guild, wf, setup, status, error, said
):
    await audited(web, guild, wf)
    for key, value in setup.items():
        await web.store.set(wf.GUILD_ID, key, value)
    sign_in(client)

    response = client.post("/api/role-audit/run", json={})

    assert response.status_code == status and response.json()["error"] == error
    assert said in response.json()["message"]
    refusal = client.get("/api/role-audit").json()["refusal"]
    assert refusal["code"] == (setup.get("role_audit_mode") or "no_member_role")
    assert said in refusal["message"]


async def test_a_member_list_still_arriving_is_a_503_not_a_permission_refusal(
    client, sign_in, web, guild, wf
):
    await audited(web, guild, wf)
    guild.chunked = False
    sign_in(client)

    response = client.post("/api/role-audit/run", json={})

    assert response.status_code == 503 and response.json()["error"] == "member_list_incomplete"
    assert "Try again in a minute" in response.json()["message"]


async def test_nobody_ticked_is_a_400_in_words(client, sign_in, web, guild, wf):
    await audited(web, guild, wf)
    sign_in(client)
    run_id = client.post("/api/role-audit/run", json={}).json()["run"]["id"]
    for payload in ({"run_id": run_id, "user_ids": []}, {"run_id": run_id, "user_ids": "21"}):
        response = client.post("/api/role-audit/remove", json=payload)
        assert response.status_code == 400 and response.json()["error"] == "nobody_ticked"


async def test_under_the_test_mode_guard_the_site_removes_nothing_and_says_so(
    client, sign_in, web, guild, wf
):
    guest = await audited(web, guild, wf)
    sign_in(client)
    run_id = client.post("/api/role-audit/run", json={}).json()["run"]["id"]
    web.guard = SimpleNamespace(test_channel_id=wf.TEST_CHANNEL_ID)

    response = client.post("/api/role-audit/remove", json={"run_id": run_id, "user_ids": ["21"]})

    assert response.status_code == 409 and response.json()["error"] == "test_mode"
    assert PRONOUN in {role.id for role in guest.roles}
    assert "web.role_audit.would_remove" in await wf.kinds_in(web.db)


async def test_history_leaves_out_a_press_that_took_nothing(client, sign_in, web, guild, wf):
    await audited(web, guild, wf)
    sign_in(client)
    run_id = client.post("/api/role-audit/run", json={}).json()["run"]["id"]
    await web.store.set(wf.GUILD_ID, "role_audit_member_role_ids", [VERIFIED, PRONOUN])
    guild.get_member(21).roles.append(guild.get_role(VERIFIED))

    response = client.post("/api/role-audit/remove", json={"run_id": run_id, "user_ids": ["21"]})

    assert response.status_code == 200 and response.json()["ok"] is False
    assert "skipped, now a member" in response.json()["message"]
    assert client.get("/api/role-audit/history").json() == []
    assert await store.history(web.db, wf.GUILD_ID) == []


async def test_a_keep_reason_longer_than_the_box_is_refused_in_words(
    client, sign_in, web, guild, wf
):
    await audited(web, guild, wf)
    sign_in(client)

    response = client.post("/api/role-audit/keep", json={"user_ids": ["21"], "reason": "x" * 301})

    assert response.status_code == 400 and response.json()["error"] == "reason_too_long"
    assert "301 characters" in response.json()["message"]
    assert client.get("/api/role-audit/kept").json() == []
