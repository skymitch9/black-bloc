from __future__ import annotations

import asyncio

import httpx
import pytest

STAFFER = 7
TO = 8
ADA = 21
BEA = 22
NOBODY = 30
TO_ROLE = 555

ROUTES = [
    ("GET", "/api/brackets", None),
    ("GET", "/api/brackets/1", None),
    ("POST", "/api/brackets", {"name": "x"}),
    ("PATCH", "/api/brackets/1", {"name": "y"}),
    ("POST", "/api/brackets/1/signups/open", {}),
    ("POST", "/api/brackets/1/join", {}),
    ("POST", "/api/brackets/1/sets/W1-1/report", {"score_a": 2, "score_b": 0}),
]


@pytest.fixture
async def people(guild, wf, web):
    from tests.api.conftest import WebRole

    guild.roles.append(WebRole(TO_ROLE, "Tournament Organiser"))
    wf.member(guild, STAFFER, name="sky", staff=True)
    organiser = wf.member(guild, TO, name="tess")
    organiser.roles.append(guild.get_role(TO_ROLE))
    wf.member(guild, ADA, name="ada")
    wf.member(guild, BEA, name="bea")
    wf.member(guild, NOBODY, name="sam")
    await web.store.set(wf.GUILD_ID, "brackets_to_role_id", TO_ROLE)


def as_(client, sign_in, wf, uid):
    client.cookies.clear()
    sign_in(client, uid=uid, staff=uid == STAFFER)
    client.headers.update(wf.SAME_SITE)
    return client


@pytest.mark.parametrize(("method", "route", "payload"), ROUTES)
def test_every_route_needs_a_session(client, method, route, payload):
    response = client.request(method, route, json=payload)
    assert response.status_code == 401
    assert response.json()["message"]


def made(client, **given):
    response = client.post("/api/brackets", json={"name": "Knuck Up 12", **given})
    assert response.status_code == 200, response.text
    return response.json()["tournament"]


async def test_a_member_reads_the_list_and_a_tournament_but_cannot_create(
    client, sign_in, wf, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single")["id"]

    member = as_(client, sign_in, wf, ADA)
    listed = member.get("/api/brackets").json()
    assert (listed["mode"], listed["may_run"]) == ("shadow", False)
    assert [row["id"] for row in listed["tournaments"]] == [tid]
    one = member.get(f"/api/brackets/{tid}").json()
    assert (one["name"], one["state"], one["may_run"], one["mine"]) == (
        "Knuck Up 12",
        "draft",
        False,
        None,
    )
    refused = member.post("/api/brackets", json={"name": "mine"})
    assert refused.status_code == 403
    assert refused.json()["error"] == "not_organiser"
    assert "**Tournament Organiser**" in refused.json()["message"]


async def test_a_whole_single_elimination_through_the_website(client, sign_in, wf, web, people):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single", best_of_finals=3)["id"]
    opened = organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    assert opened.json()["message"] == "Sign-ups for **Knuck Up 12** are open."

    for player in (ADA, BEA):
        joined = as_(client, sign_in, wf, player).post(f"/api/brackets/{tid}/join", json={})
        assert joined.json()["message"] == "You are in **Knuck Up 12**."

    organiser = as_(client, sign_in, wf, TO)
    guest = organiser.post(f"/api/brackets/{tid}/entrants", json={"name": "Remy"}).json()
    remy = next(one["id"] for one in guest["tournament"]["entrants"] if one["guest"])
    removed = organiser.delete(f"/api/brackets/{tid}/entrants/{remy}")
    assert removed.json()["message"] == "Remy is out of **Knuck Up 12**."
    organiser.post(f"/api/brackets/{tid}/signups/close", json={})
    started = organiser.post(f"/api/brackets/{tid}/start", json={}).json()
    assert started["message"] == "**Knuck Up 12** has started — 1 set(s) to play."
    (only,) = started["tournament"]["sets"]
    assert (only["a_name"], only["b_name"], only["state"]) == ("Ada", "Bea", "ready")

    ada = as_(client, sign_in, wf, ADA)
    bad = ada.post(f"/api/brackets/{tid}/sets/W1-1/report", json={"score_a": 3, "score_b": 0})
    assert (bad.status_code, bad.json()["error"]) == (400, "bad_score")
    reported = ada.post(f"/api/brackets/{tid}/sets/W1-1/report", json={"score_a": 2, "score_b": 1})
    assert reported.json()["message"] == (
        "W1-1 reported 2–1. It stands in 12 minute(s) unless Bea disputes it."
    )
    mine = reported.json()["tournament"]
    assert mine["waiting_on"][0]["what"] == "opponent_confirms"

    bea = as_(client, sign_in, wf, BEA)
    final = bea.post(f"/api/brackets/{tid}/sets/W1-1/confirm", json={})
    assert final.json()["message"] == "W1-1 is final: Ada wins 2–1."

    organiser = as_(client, sign_in, wf, TO)
    done = organiser.post(f"/api/brackets/{tid}/complete", json={}).json()
    assert {one["name"]: one["placement"] for one in done["tournament"]["entrants"]} == {
        "Ada": 1,
        "Bea": 2,
        "Remy": None,
    }

    kinds = [kind for kind in await wf.kinds_in(web.db) if "brackets" in kind]
    assert kinds == [
        "web.brackets.created",
        "web.brackets.signups_opened",
        "web.brackets.entrant_added",
        "web.brackets.entrant_added",
        "web.brackets.entrant_added",
        "web.brackets.entrant_removed",
        "web.brackets.signups_closed",
        "web.brackets.started",
        "web.brackets.set_reported",
        "web.brackets.set_confirmed",
        "web.brackets.completed",
    ]


async def test_a_member_outside_the_set_is_refused_in_words(client, sign_in, wf, people):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    for player in (ADA, BEA):
        as_(client, sign_in, wf, player).post(f"/api/brackets/{tid}/join", json={})
    organiser = as_(client, sign_in, wf, STAFFER)
    organiser.post(f"/api/brackets/{tid}/start", json={})
    stranger = as_(client, sign_in, wf, NOBODY)
    refused = stranger.post(
        f"/api/brackets/{tid}/sets/W1-1/report", json={"score_a": 2, "score_b": 0}
    )
    assert refused.status_code == 403
    assert refused.json() == {
        "error": "not_in_set",
        "message": "You are not playing in W1-1, so nothing was done. Its two players and "
        "tournament organisers can report it.",
    }


async def test_an_unknown_tournament_and_a_bad_id_answer_in_words(client, sign_in, wf, people):
    member = as_(client, sign_in, wf, ADA)
    missing = member.get("/api/brackets/999")
    assert missing.status_code == 404
    assert missing.json()["message"] == "There is no tournament 999 here, so nothing was done."
    bad = member.get("/api/brackets/abc")
    assert bad.status_code == 400 and "Copy ID" in bad.json()["message"]


async def test_staff_override_a_finished_set_and_take_it_back(client, sign_in, wf, people):
    staff = as_(client, sign_in, wf, STAFFER)
    tid = made(staff, format="single", best_of_finals=3)["id"]
    for name in ("P1", "P2"):
        staff.post(f"/api/brackets/{tid}/entrants", json={"name": name})
    staff.post(f"/api/brackets/{tid}/start", json={})
    decided = staff.post(
        f"/api/brackets/{tid}/sets/W1-1/override", json={"score_a": 0, "score_b": 2}
    )
    assert decided.json()["message"] == "W1-1 is final: P2 wins 2–0."
    reset = staff.post(f"/api/brackets/{tid}/sets/W1-1/reset", json={})
    assert reset.json()["tournament"]["sets"][0]["state"] == "ready"
    forfeit = staff.post(
        f"/api/brackets/{tid}/sets/W1-1/override", json={"winner": "a", "forfeit": True}
    )
    assert forfeit.json()["message"] == "W1-1 is final: P1 wins by forfeit."


async def test_a_differing_second_report_is_refused_with_the_score_already_reported(
    client, sign_in, wf, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single", best_of_finals=3)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    for player in (ADA, BEA):
        as_(client, sign_in, wf, player).post(f"/api/brackets/{tid}/join", json={})
    as_(client, sign_in, wf, TO).post(f"/api/brackets/{tid}/start", json={})
    ada = as_(client, sign_in, wf, ADA)
    ada.post(f"/api/brackets/{tid}/sets/W1-1/report", json={"score_a": 2, "score_b": 1})
    bea = as_(client, sign_in, wf, BEA)
    differs = bea.post(f"/api/brackets/{tid}/sets/W1-1/report", json={"score_a": 1, "score_b": 2})
    assert differs.status_code == 409
    assert differs.json() == {
        "error": "reported_differently",
        "message": "W1-1 was reported 2–1. Confirm that, or dispute it.",
    }
    view = bea.get(f"/api/brackets/{tid}").json()
    (only,) = view["sets"]
    assert (only["state"], only["score_a"], only["score_b"]) == ("reported", 2, 1)


async def test_every_website_write_lets_the_thread_catch_up_and_a_refusal_does_not(
    client, sign_in, wf, people, monkeypatch
):
    from black_bloc import brackets_thread

    followed = []

    async def follow(bot, guild, tournament_id, outcome, *, move=None):
        followed.append((tournament_id, move, outcome.ok))

    monkeypatch.setattr(brackets_thread, "follow", follow)
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    refused = as_(client, sign_in, wf, ADA).post(f"/api/brackets/{tid}/start", json={})

    assert refused.status_code == 403
    assert followed == [(tid, "create", True), (tid, "open_signups", True)]


async def test_a_website_write_answers_before_the_thread_catches_up(
    client, sign_in, wf, web, people, monkeypatch
):
    from black_bloc import brackets_thread

    gate = asyncio.Event()
    caught_up = []

    async def follow(bot, guild, tournament_id, outcome, *, move=None):
        await gate.wait()
        caught_up.append(move)

    monkeypatch.setattr(brackets_thread, "follow", follow)
    organiser = as_(client, sign_in, wf, TO)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=organiser.app),
        base_url=str(organiser.base_url),
        cookies=dict(organiser.cookies.items()),
        headers=dict(organiser.headers),
    ) as fast:
        answered = await asyncio.wait_for(fast.post("/api/brackets", json={"name": "X"}), 5)

    assert answered.status_code == 200 and caught_up == []
    gate.set()
    await asyncio.gather(*brackets_thread.following(web))
    assert caught_up == ["create"]


async def test_a_follow_that_fails_never_reaches_the_request(
    client, sign_in, wf, web, people, monkeypatch
):
    from black_bloc import brackets_thread

    async def broken(*args, **kwargs):
        raise RuntimeError("discord is down")

    monkeypatch.setattr(brackets_thread, "sync", broken)
    organiser = as_(client, sign_in, wf, TO)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=organiser.app),
        base_url=str(organiser.base_url),
        cookies=dict(organiser.cookies.items()),
        headers=dict(organiser.headers),
    ) as fast:
        answered = await fast.post("/api/brackets", json={"name": "X"})
    await asyncio.gather(*brackets_thread.following(web))

    assert answered.status_code == 200


async def test_the_move_into_knuck_up_is_staff_only_and_refused_in_words_while_shadow(
    client, sign_in, wf, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser)["id"]

    refused = organiser.post(f"/api/brackets/{tid}/move", json={})
    assert refused.status_code == 403 and "staff" in refused.json()["message"]

    shadowed = as_(client, sign_in, wf, STAFFER).post(f"/api/brackets/{tid}/move", json={})
    assert shadowed.status_code == 409
    assert shadowed.json()["error"] == "not_on"
    assert "brackets_mode is shadow" in shadowed.json()["message"]


async def told(web, kind="brackets.would_dm"):
    import json

    cur = await web.db.conn.execute(
        "SELECT target_id, details FROM action_log WHERE kind = ? ORDER BY id", (kind,)
    )
    return [(row[0], json.loads(row[1])) for row in await cur.fetchall()]


async def test_the_list_carries_the_page_words_the_cap_and_the_organisers_name(
    client, sign_in, wf, web, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single", entrant_cap=8)["id"]
    await web.store.set(wf.GUILD_ID, "brackets_waiting_play", "Go play {opponent}")
    listed = as_(client, sign_in, wf, ADA).get("/api/brackets").json()
    (row,) = listed["tournaments"]
    assert (row["id"], row["entrant_cap"], row["to_name"]) == (tid, 8, "Tess")
    assert listed["words"]["brackets_waiting_play"] == "Go play {opponent}"
    assert listed["words"]["brackets_sign_up_label"] == "Sign up"
    one = as_(client, sign_in, wf, ADA).get(f"/api/brackets/{tid}").json()
    assert (one["to_name"], one["shadow"]) == ("Tess", False)


async def test_a_dq_and_a_drop_from_the_site_tell_the_player_with_the_reason(
    client, sign_in, wf, web, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single", best_of_finals=3)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    for player in (ADA, BEA, NOBODY):
        as_(client, sign_in, wf, player).post(f"/api/brackets/{tid}/join", json={})
    organiser = as_(client, sign_in, wf, TO)
    started = organiser.post(f"/api/brackets/{tid}/start", json={}).json()["tournament"]
    ids = {one["name"]: one["id"] for one in started["entrants"]}
    dq = organiser.post(
        f"/api/brackets/{tid}/entrants/{ids['Ada']}/dq", json={"reason": "  no   show "}
    )
    assert dq.status_code == 200, dq.text
    organiser.post(f"/api/brackets/{tid}/entrants/{ids['Bea']}/drop", json={})
    rows = await told(web)
    assert [(target, details["dm"], details["reason"]) for target, details in rows] == [
        (ADA, "brackets_dm_dq", "no show"),
        (BEA, "brackets_dm_dropped", ""),
    ]
    assert rows[0][1]["text"].endswith("Reason: no show")


async def test_a_player_dropping_themselves_is_not_told(client, sign_in, wf, web, people):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    ada = as_(client, sign_in, wf, ADA)
    mine = ada.post(f"/api/brackets/{tid}/join", json={}).json()["tournament"]["mine"]
    left = ada.post(f"/api/brackets/{tid}/entrants/{mine}/drop", json={"reason": "busy"})
    assert left.status_code == 200, left.text
    assert await told(web) == []


async def test_a_removal_from_the_site_tells_the_member_and_never_a_guest(
    client, sign_in, wf, web, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    as_(client, sign_in, wf, ADA).post(f"/api/brackets/{tid}/join", json={})
    organiser = as_(client, sign_in, wf, TO)
    view = organiser.post(f"/api/brackets/{tid}/entrants", json={"name": "Remy"}).json()
    ids = {one["name"]: one["id"] for one in view["tournament"]["entrants"]}
    for name in ("Ada", "Remy"):
        gone = organiser.request(
            "DELETE", f"/api/brackets/{tid}/entrants/{ids[name]}", json={"reason": "late"}
        )
        assert gone.status_code == 200, gone.text
    assert [(target, details["dm"]) for target, details in await told(web)] == [
        (ADA, "brackets_dm_removed")
    ]


async def test_a_decision_and_a_reset_from_the_site_tell_both_players(
    client, sign_in, wf, web, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single", best_of_finals=3)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    for player in (ADA, BEA):
        as_(client, sign_in, wf, player).post(f"/api/brackets/{tid}/join", json={})
    organiser = as_(client, sign_in, wf, TO)
    organiser.post(f"/api/brackets/{tid}/start", json={})
    decided = organiser.post(
        f"/api/brackets/{tid}/sets/W1-1/override",
        json={"score_a": 2, "score_b": 0, "reason": "stream VOD"},
    )
    assert decided.status_code == 200, decided.text
    organiser.post(f"/api/brackets/{tid}/sets/W1-1/reset", json={"reason": "replay"})
    refused = organiser.post(f"/api/brackets/{tid}/sets/W1-1/reset", json={"reason": "again"})
    assert refused.status_code == 409
    found = [
        (target, details["dm"], details["reason"]) for target, details in await told(web)
    ]
    assert found == [
        (ADA, "brackets_dm_decided", "stream VOD"),
        (BEA, "brackets_dm_decided", "stream VOD"),
        (ADA, "brackets_dm_reset", "replay"),
        (BEA, "brackets_dm_reset", "replay"),
    ]
    assert "W1-1 is final: Ada wins 2–0." in (await told(web))[0][1]["text"]


async def test_an_organisers_plain_report_from_the_site_tells_both_players_once(
    client, sign_in, wf, web, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single", best_of_finals=3)["id"]
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    for player in (ADA, BEA):
        as_(client, sign_in, wf, player).post(f"/api/brackets/{tid}/join", json={})
    organiser = as_(client, sign_in, wf, TO)
    organiser.post(f"/api/brackets/{tid}/start", json={})
    for _ in range(2):
        done = organiser.post(
            f"/api/brackets/{tid}/sets/W1-1/report", json={"score_a": 2, "score_b": 1}
        )
        assert done.status_code == 200, done.text
    found = await told(web)
    assert [(target, details["dm"]) for target, details in found] == [
        (ADA, "brackets_dm_reported"),
        (BEA, "brackets_dm_reported"),
    ]
    assert found[0][1]["text"].startswith(
        "Tess recorded W1-1 in **Knuck Up 12**: W1-1 is final: Ada wins 2–1."
    )


async def test_the_list_carries_the_registry_defaults_a_new_tournament_starts_with(
    client, sign_in, wf, web, people
):
    for key, value in (
        ("brackets_format_default", "swiss"),
        ("brackets_best_of", "5"),
        ("brackets_best_of_finals", "7"),
        ("brackets_third_place_default", True),
        ("brackets_grand_final_reset_default", False),
        ("brackets_check_in_minutes", 45),
        ("brackets_entrant_cap_default", 24),
        ("brackets_swiss_rounds_default", 4),
        ("brackets_pool_count_default", 3),
        ("brackets_advance_per_pool_default", 1),
        ("brackets_pools_best_of_default", "5"),
    ):
        await web.store.set(wf.GUILD_ID, key, value)
    defaults = as_(client, sign_in, wf, TO).get("/api/brackets").json()["defaults"]
    assert defaults == {
        "format": "swiss",
        "third_place": True,
        "grand_final_reset": False,
        "swiss_rounds": 4,
        "best_of": 5,
        "best_of_from_round": None,
        "best_of_late": 5,
        "best_of_finals": 7,
        "entrant_cap": 24,
        "check_in_minutes": 45,
        "confirm_minutes": 12,
        "pools_format": "none",
        "pool_count": 3,
        "advance_per_pool": 1,
        "advance_losers_from": None,
        "pools_swiss_rounds": None,
        "pools_best_of": 5,
    }
    made_now = made(as_(client, sign_in, wf, TO))["options"]
    assert {name: made_now[name] for name in defaults} == defaults


async def test_a_swiss_says_the_rounds_the_engine_will_play(client, sign_in, wf, web, people):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="swiss")["id"]
    for name in ("A", "B", "C", "D", "E"):
        organiser.post(f"/api/brackets/{tid}/entrants", json={"name": name})
    assert organiser.get(f"/api/brackets/{tid}").json()["rounds_to_play"] == 3
    organiser.patch(f"/api/brackets/{tid}", json={"swiss_rounds": 2})
    organiser.post(f"/api/brackets/{tid}/signups/open", json={})
    organiser.post(f"/api/brackets/{tid}/signups/close", json={})
    started = organiser.post(f"/api/brackets/{tid}/start", json={}).json()["tournament"]
    assert started["rounds_to_play"] == 2
    single = made(organiser, format="single")
    assert single["rounds_to_play"] is None


async def test_a_channel_in_a_bracket_sentence_reads_as_its_name_on_the_site(
    client, sign_in, guild, wf, web, people
):
    from tests.api.conftest import WebChannel

    guild.channels.append(WebChannel(4242, "knuck-up"))
    await web.store.set(wf.GUILD_ID, "brackets_channel_id", 4242)
    await web.store.set(wf.GUILD_ID, "brackets_mode", "on")
    staffer = as_(client, sign_in, wf, STAFFER)
    tid = made(staffer)["id"]
    refused = staffer.post(f"/api/brackets/{tid}/move", json={})
    assert refused.status_code == 409
    assert refused.json()["message"] == "**Knuck Up 12** is already in #knuck-up, so nothing moved."


async def test_pools_then_the_final_through_the_website(client, sign_in, wf, web, people):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, format="single", pools_format="round_robin", best_of_finals=3)["id"]
    for name in ("A1", "B1", "B2", "A2"):
        organiser.post(f"/api/brackets/{tid}/entrants", json={"name": name})
    started = organiser.post(f"/api/brackets/{tid}/start", json={}).json()
    view = started["tournament"]
    assert (view["state"], view["phase"], view["sets"]) == ("pools", "pools", [])
    assert [pool["letter"] for pool in view["pools"]] == ["A", "B"]
    early = organiser.post(f"/api/brackets/{tid}/advance", json={})
    assert (early.status_code, early.json()["error"]) == (409, "pools_unfinished")
    for pool in view["pools"]:
        (only,) = pool["sets"]
        organiser.post(
            f"/api/brackets/{tid}/sets/{only['key']}/report", json={"score_a": 2, "score_b": 0}
        )
    member = as_(client, sign_in, wf, ADA).post(f"/api/brackets/{tid}/advance", json={})
    assert (member.status_code, member.json()["error"]) == (403, "not_organiser")
    organiser = as_(client, sign_in, wf, TO)
    advanced = organiser.post(f"/api/brackets/{tid}/advance", json={"order": None}).json()
    assert advanced["message"].startswith("**Knuck Up 12**'s final is built")
    final = advanced["tournament"]
    assert (final["state"], final["phase"]) == ("running", "final")
    assert {one["key"] for one in final["sets"]} == {"W1-1", "W1-2", "W2-1"}
    closed = organiser.post(f"/api/brackets/{tid}/sets/A.R1-1/reset", json={})
    assert (closed.status_code, closed.json()["error"]) == (409, "pools_closed")
    back = organiser.post(f"/api/brackets/{tid}/unadvance", json={}).json()
    assert back["message"] == "**Knuck Up 12** is back in its pools; the final's sets are cleared."
    assert (back["tournament"]["state"], back["tournament"]["sets"]) == ("pools", [])


def listed_running(client, sign_in, wf, **given):
    organiser = as_(client, sign_in, wf, TO)
    row = made(organiser, kind="list", format="single", decide_by="votes", **given)
    for name in ("Snickers", "Twix"):
        added = organiser.post(f"/api/brackets/{row['id']}/entrants", json={"name": name})
        assert added.status_code == 200, added.text
    started = organiser.post(f"/api/brackets/{row['id']}/start", json={})
    assert started.status_code == 200, started.text
    return started.json()["tournament"]


async def test_a_list_bracket_reads_its_kind_and_each_sets_vote(client, sign_in, wf, people):
    row = listed_running(client, sign_in, wf)
    assert (row["kind"], row["decide_by"], row["vote_minutes"]) == ("list", "votes", 1440)
    [one] = row["sets"]
    assert (one["votes_a"], one["votes_b"], one["my_vote"], one["vote_open"]) == (0, 0, None, True)
    assert one["vote_closes_at"]
    listed = as_(client, sign_in, wf, ADA).get("/api/brackets").json()
    assert listed["tournaments"][0]["kind"] == "list"
    assert listed["kind_defaults"] == {
        "kind": "fighters",
        "decide_by": "votes",
        "vote_minutes": 1440,
    }


async def test_a_member_votes_and_sees_their_vote_and_an_organiser_closes_it(
    client, sign_in, wf, people
):
    row = listed_running(client, sign_in, wf)
    member = as_(client, sign_in, wf, ADA)
    voted = member.post(f"/api/brackets/{row['id']}/sets/W1-1/vote", json={"slot": "b"})
    assert voted.status_code == 200, voted.text
    assert voted.json()["message"].startswith("You voted for Twix · change any time until ")
    [one] = voted.json()["tournament"]["sets"]
    assert (one["votes_b"], one["my_vote"]) == (1, "b")
    refused = member.post(f"/api/brackets/{row['id']}/sets/W1-1/close-vote", json={})
    assert refused.status_code == 403 and refused.json()["message"]
    bad = member.post(f"/api/brackets/{row['id']}/sets/W1-1/vote", json={"slot": "x"})
    assert (bad.status_code, bad.json()["error"]) == (400, "bad_slot")
    organiser = as_(client, sign_in, wf, TO)
    closed = organiser.post(f"/api/brackets/{row['id']}/sets/W1-1/close-vote", json={})
    assert closed.status_code == 200, closed.text
    assert closed.json()["message"] == "W1-1 is final: Twix wins 1–0."
    late = as_(client, sign_in, wf, BEA).post(
        f"/api/brackets/{row['id']}/sets/W1-1/vote", json={"slot": "a"}
    )
    assert (late.status_code, late.json()["error"]) == (409, "vote_closed")


async def test_hidden_counts_read_none_until_the_vote_closes(client, sign_in, wf, web, people):
    await web.store.set(wf.GUILD_ID, "brackets_votes_visible", False)
    row = listed_running(client, sign_in, wf)
    [one] = row["sets"]
    assert (one["votes_a"], one["votes_b"], one["vote_count"]) == (None, None, 0)


async def test_a_sports_bracket_is_refused_in_words_and_the_kind_cannot_change(
    client, sign_in, wf, people
):
    organiser = as_(client, sign_in, wf, TO)
    sports = organiser.post("/api/brackets", json={"name": "March", "kind": "sports"})
    assert (sports.status_code, sports.json()["error"]) == (400, "bad_option")
    row = made(organiser)
    changed = organiser.patch(f"/api/brackets/{row['id']}", json={"kind": "list"})
    assert (changed.status_code, changed.json()["error"]) == (409, "kind_fixed")
    assert row["kind"] == "fighters"


async def sports_bracket(web, wf):
    from black_bloc import brackets_store as store_
    from black_bloc import sports_names
    from black_bloc.sports import espn
    from tests.sports_fakes import payload

    teams = espn.parse_teams(payload("espn_teams_nba"), "nba")
    await sports_names.upsert(web.db, "team", "nba", "espn", teams)
    values = {"name": "Playoffs", "kind": "sports", "format": "single"}
    return await store_.create(web.db, wf.GUILD_ID, values, TO)


async def test_a_sports_entrant_is_added_by_its_feed_id_and_shown_with_it(
    client, sign_in, wf, web, people
):
    tid = await sports_bracket(web, wf)
    organiser = as_(client, sign_in, wf, TO)
    added = organiser.post(
        f"/api/brackets/{tid}/entrants", json={"ext_source": "espn", "ext_id": "24"}
    )
    assert added.status_code == 200, added.text
    assert added.json()["message"] == "San Antonio Spurs is in **Playoffs**."
    (spurs,) = added.json()["tournament"]["entrants"]
    assert (spurs["name"], spurs["short"], spurs["ext_source"], spurs["ext_id"]) == (
        "San Antonio Spurs",
        "SA",
        "espn",
        "24",
    )
    assert (spurs["ext_league"], spurs["ext_name"]) == ("nba", "San Antonio Spurs")
    lakers = {"name": "Lakers", "ext_source": "espn", "ext_id": "13"}
    unknown = organiser.post(f"/api/brackets/{tid}/entrants", json=lakers)
    assert (unknown.status_code, unknown.json()["error"]) == (400, "ext_unknown")
    assert unknown.json()["message"].startswith("ESPN 13 is not in the sports names list")


async def test_an_organiser_edits_an_entrant_on_the_site_and_a_member_cannot(
    client, sign_in, wf, web, people
):
    tid = await sports_bracket(web, wf)
    organiser = as_(client, sign_in, wf, TO)
    added = organiser.post(f"/api/brackets/{tid}/entrants", json={"name": "Celts"}).json()
    (celts,) = added["tournament"]["entrants"]
    path = f"/api/brackets/{tid}/entrants/{celts['id']}"
    edited = organiser.patch(path, json={"ext_source": "espn", "ext_id": "2", "seed": 3})
    assert edited.status_code == 200, edited.text
    assert edited.json()["message"] == "Saved Celts in **Playoffs**."
    (shown,) = edited.json()["tournament"]["entrants"]
    assert (shown["short"], shown["seed"], shown["ext_id"]) == ("BOS", 3, "2")
    rows = [kind for kind, _ in await wf.web_rows_in(web.db) if "entrant_edited" in kind]
    assert rows == ["web.brackets.entrant_edited"]
    member = as_(client, sign_in, wf, ADA)
    refused = member.patch(path, json={"seed": 1})
    assert (refused.status_code, refused.json()["error"]) == (403, "not_organiser")


async def test_a_sports_bracket_is_imported_synced_edited_and_released_on_the_site(
    client, sign_in, wf, web, people
):
    from tests.sports_fakes import Recorded

    web.sports_fetch = Recorded({"playoff-bracket/2026": "nhl_bracket_2026"})
    organiser = as_(client, sign_in, wf, TO)
    row = made(organiser, kind="sports", league="nhl", season="2025-26")
    assert (row["kind"], row["league"], row["source"], row["fed"]) == ("sports", "nhl", "nhl", True)
    tid = row["id"]
    imported = organiser.post(f"/api/brackets/{tid}/import", json={})
    assert imported.status_code == 200, imported.text
    assert imported.json()["message"] == (
        "Imported **Knuck Up 12** — 16 team(s) and 15 set(s) from NHL."
    )
    sets = imported.json()["tournament"]["sets"]
    assert len(sets) == 15 and not any(one["key"].startswith("pending-") for one in sets)
    asked = organiser.post(f"/api/brackets/{tid}/import", json={})
    assert (asked.status_code, asked.json()["error"]) == (409, "confirm_reimport")
    assert "hand edits included" in asked.json()["message"]
    assert organiser.post(f"/api/brackets/{tid}/import", json={"replace": True}).status_code == 200
    assert organiser.post(f"/api/brackets/{tid}/start", json={}).status_code == 200

    synced = organiser.post(f"/api/brackets/{tid}/sync", json={})
    assert synced.status_code == 200, synced.text
    final = next(one for one in synced.json()["tournament"]["sets"] if one["key"] == "W4-1")
    assert (final["state"], final["decided_by"], final["live_status"]) == (
        "complete",
        "feed",
        "final",
    )

    edited = organiser.patch(
        f"/api/brackets/{tid}/sets/W4-1", json={"score_a": 4, "score_b": 3, "reason": "TV"}
    )
    assert edited.status_code == 200, edited.text
    one = next(s for s in edited.json()["tournament"]["sets"] if s["key"] == "W4-1")
    assert (one["score_a"], one["score_b"], one["held"], one["decided_by"]) == (4, 3, True, "staff")
    released = organiser.post(f"/api/brackets/{tid}/sets/W4-1/release", json={})
    assert released.json()["message"] == "W4-1 is back under the feed."
    again = organiser.post(f"/api/brackets/{tid}/sets/W4-1/release", json={})
    assert (again.status_code, again.json()["error"]) == (409, "not_held")


async def test_a_sports_bracket_by_hand_builds_and_refuses_a_feed_in_words(
    client, sign_in, wf, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid = made(organiser, kind="sports", league="ncaam", source="own")["id"]
    for name in ("Duke", "UNC", "Kansas"):
        added = organiser.post(f"/api/brackets/{tid}/entrants", json={"name": name})
        assert added.status_code == 200
    built = organiser.post(f"/api/brackets/{tid}/build", json={})
    assert built.status_code == 200
    assert built.json()["message"] == "Built **Knuck Up 12** — 2 set(s)."
    import_ = organiser.post(f"/api/brackets/{tid}/import", json={})
    assert (import_.status_code, import_.json()["error"]) == (409, "not_fed")
    assert import_.json()["message"] == "**Knuck Up 12** is run by hand, so it has no feed to read."
    member = as_(client, sign_in, wf, ADA)
    refused = member.patch(f"/api/brackets/{tid}/sets/W1-1", json={"live_status": "live"})
    assert (refused.status_code, refused.json()["error"]) == (403, "not_organiser")


def by_hand_pool(organiser):
    tid = made(organiser, kind="sports", league="nba", source="own")["id"]
    for name in ("Ants", "Bees", "Cats", "Dogs"):
        assert organiser.post(f"/api/brackets/{tid}/entrants", json={"name": name}).status_code
    assert organiser.post(f"/api/brackets/{tid}/build", json={}).status_code == 200
    one = organiser.get(f"/api/brackets/{tid}").json()
    team = {row["name"]: row["id"] for row in one["entrants"]}
    return tid, team


async def test_a_member_fills_a_sheet_on_the_site_and_it_stays_private_until_the_lock(
    client, sign_in, wf, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid, team = by_hand_pool(organiser)
    assert organiser.get(f"/api/brackets/{tid}").json()["picks_on"] is True
    member = as_(client, sign_in, wf, ADA)
    mine = member.get(f"/api/brackets/{tid}/picks").json()
    assert (mine["on"], mine["locked"], mine["may_edit"], mine["picks"]) == (True, False, True, {})
    assert set(mine["tree"]["sets"]) == {"W1-1", "W1-2", "W2-1"}
    sheet = {"W1-1": team["Ants"], "W1-2": team["Cats"], "W2-1": team["Cats"]}
    saved = member.put(f"/api/brackets/{tid}/picks", json={"picks": sheet})
    assert saved.status_code == 200, saved.text
    assert (saved.json()["message"], saved.json()["sheet"]["picks"]) == ("Saved.", sheet)
    wrong = member.put(f"/api/brackets/{tid}/picks", json={"picks": {"W2-1": team["Dogs"]}})
    assert (wrong.status_code, wrong.json()["error"]) == (409, "pick_inconsistent")
    assert "W2-1 needs the pick of the game that feeds it" in wrong.json()["message"]
    other = as_(client, sign_in, wf, BEA)
    hidden = other.get(f"/api/brackets/{tid}/sheets/{ADA}")
    assert (hidden.status_code, hidden.json()["error"]) == (403, "sheet_private")
    assert hidden.json()["message"].startswith("Sheets stay private until picks lock")
    board = other.get(f"/api/brackets/{tid}/leaderboard").json()
    assert [(row["user_id"], row["name"], row["may_open"]) for row in board["rows"]] == [
        (str(ADA), "Ada", False)
    ]
    staff_view = as_(client, sign_in, wf, TO).get(f"/api/brackets/{tid}/sheets/{ADA}")
    assert staff_view.status_code == 200 and staff_view.json()["picks"] == sheet


async def test_after_the_lock_sheets_open_to_everyone_and_staff_edit_one_with_a_reason(
    client, sign_in, wf, people
):
    organiser = as_(client, sign_in, wf, TO)
    tid, team = by_hand_pool(organiser)
    member = as_(client, sign_in, wf, ADA)
    member.put(f"/api/brackets/{tid}/picks", json={"picks": {"W1-1": team["Ants"]}})
    organiser = as_(client, sign_in, wf, TO)
    locked = organiser.patch(
        f"/api/brackets/{tid}", json={"picks_lock_at": "2026-01-01T00:00:00+00:00"}
    )
    assert locked.status_code == 200, locked.text
    member = as_(client, sign_in, wf, ADA)
    late = member.put(f"/api/brackets/{tid}/picks", json={"picks": {"W1-1": team["Dogs"]}})
    assert (late.status_code, late.json()["error"]) == (409, "picks_locked")
    other = as_(client, sign_in, wf, BEA)
    opened = other.get(f"/api/brackets/{tid}/sheets/{ADA}")
    assert opened.status_code == 200
    assert (opened.json()["name"], opened.json()["may_edit"]) == ("Ada", False)
    refused = other.put(f"/api/brackets/{tid}/sheets/{ADA}", json={"picks": {}, "reason": "x"})
    assert (refused.status_code, refused.json()["error"]) == (403, "not_organiser")
    organiser = as_(client, sign_in, wf, TO)
    bare = organiser.put(f"/api/brackets/{tid}/sheets/{ADA}", json={"picks": {}})
    assert (bare.status_code, bare.json()["error"]) == (400, "reason_needed")
    edited = organiser.put(
        f"/api/brackets/{tid}/sheets/{ADA}",
        json={"picks": {"W1-1": team["Dogs"]}, "reason": "asked in modmail"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["message"] == "Saved Ada's sheet."
    assert (edited.json()["sheet"]["edited"], edited.json()["sheet"]["picks"]) == (
        True,
        {"W1-1": team["Dogs"]},
    )


async def test_the_operator_token_is_not_a_member_for_the_picks_routes(client, web, wf):
    web.settings.operator_read_token = "operator-read-token-long-enough-to-be-taken"
    bearer = {"Authorization": "Bearer operator-read-token-long-enough-to-be-taken"}
    for method, route in (
        ("GET", "/api/brackets/1/picks"),
        ("GET", "/api/brackets/1/leaderboard"),
        ("GET", "/api/brackets/1/sheets/21"),
        ("PUT", "/api/brackets/1/picks"),
    ):
        response = client.request(method, route, json={}, headers=bearer)
        assert response.status_code in (401, 403), (route, response.status_code)
        assert response.json()["message"]
