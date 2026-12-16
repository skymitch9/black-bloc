from __future__ import annotations

import json
import time
import types

from black_bloc.api import auth
from black_bloc.api.settings_api import CORE_KEYS, namespace_of
from black_bloc.api.writes import WRITE_RATE
from black_bloc.settings_store import KEY_CHOICES, KEY_TYPES


def test_every_registry_key_lands_in_a_namespace():
    for key in KEY_TYPES:
        assert namespace_of(key)
    assert all(namespace_of(key) == "core" for key in CORE_KEYS)
    assert namespace_of("golive_mode") == "golive"
    assert namespace_of("automod_rules") == "automod"


async def test_the_retired_role_menu_switch_is_neither_listed_nor_written(
    client, sign_in, web, wf
):
    """Request #17: member self-pick is retired, so the Role menus tab has no On/Off switch."""
    sign_in(client)

    listed = {row["key"] for row in client.get("/api/settings").json()["rolemenu"]}
    assert "rolemenu_mode" not in listed
    assert "rolemenu_end_earlier_holds" in listed

    refused = client.put("/api/settings/rolemenu_mode", json={"value": "on"})
    assert refused.status_code >= 400 and refused.json()["message"]


def test_settings_need_a_session(client):
    assert client.get("/api/settings").status_code == 401
    assert client.put("/api/settings/golive_mode", json={"value": "on"}).status_code == 401
    assert client.delete("/api/settings/golive_mode").status_code == 401
    assert client.get("/api/settings/audit").status_code == 401


def test_settings_refuse_a_non_staff_visitor(client, sign_in):
    sign_in(client, uid=1234, staff=False)
    assert client.get("/api/settings").status_code == 403
    assert client.put("/api/settings/golive_mode", json={"value": "on"}).status_code == 403
    assert client.delete("/api/settings/golive_mode").status_code == 403
    assert client.get("/api/settings/audit").status_code == 403


def test_the_index_is_grouped_by_namespace_with_type_default_and_help(client, sign_in):
    sign_in(client)
    body = client.get("/api/settings").json()

    assert set(body) >= {"core", "golive", "tempvoice", "honeypot", "events", "automod", "modmail"}
    core = {row["key"] for row in body["core"]}
    assert core == set(CORE_KEYS) | {"core_log_level"}
    golive = {row["key"]: row for row in body["golive"]}
    assert golive["golive_mode"]["type"] == "enum"
    assert golive["golive_mode"]["choices"] == ["off", "shadow", "on"]
    assert golive["golive_mode"]["value"] == "shadow"
    assert golive["golive_template"]["help"]
    assert {row["key"] for rows in body.values() for row in rows} == set(KEY_TYPES)


def test_ids_are_strings_so_a_snowflake_survives_the_page(client, sign_in, wf):
    sign_in(client)
    client.put("/api/settings/log_channel_id", json={"value": str(wf.TEST_CHANNEL_ID)})
    body = client.get("/api/settings").json()
    row = next(r for r in body["core"] if r["key"] == "log_channel_id")
    assert row["value"] == str(wf.TEST_CHANNEL_ID)


async def test_a_change_is_stored_logged_and_audited(client, sign_in, web, wf):
    sign_in(client, uid=7)

    response = client.put("/api/settings/golive_mode", json={"value": "on"})

    assert response.status_code == 200
    assert response.json()["value"] == "on"
    assert web.store.get(wf.GUILD_ID, "golive_mode") == "on"
    assert "web.settings.set" in await wf.kinds_in(web.db)
    audit = client.get("/api/settings/audit").json()["audit"]
    assert audit[0]["key"] == "golive_mode"
    assert audit[0]["updated_by_id"] == "7"


async def test_the_audit_resolves_who_changed_it(client, sign_in, web, guild, wf):
    wf.member(guild, 7, name="lead", staff=True)
    sign_in(client, uid=7)
    client.put("/api/settings/golive_cooldown_minutes", json={"value": 30})

    row = client.get("/api/settings/audit").json()["audit"][0]

    assert row["updated_by_name"] == "Lead"
    assert row["value"] == 30
    assert row["namespace"] == "golive"


async def test_the_audit_never_lists_the_retired_marathon_member_key(client, sign_in, web, wf):
    await web.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) "
        "VALUES (?, 'marathon_member_role_ids', '[11]', 7, '2999-01-01T00:00:00+00:00')",
        (wf.GUILD_ID,),
    )
    await web.db.conn.commit()
    sign_in(client)
    client.put("/api/settings/golive_mode", json={"value": "on"})

    audit = client.get("/api/settings/audit", params={"limit": 1}).json()["audit"]

    assert [row["key"] for row in audit] == ["golive_mode"]


async def test_a_stored_shadow_member_rule_mode_shows_as_on_with_two_choices(
    client, sign_in, web, wf
):
    await web.db.conn.execute(
        "INSERT INTO settings(guild_id, key, value, updated_by, updated_at) "
        "VALUES (?, 'marathon_member_rule_mode', '\"shadow\"', 7, '2026-12-01T00:00:00+00:00')",
        (wf.GUILD_ID,),
    )
    await web.db.conn.commit()
    await web.store.load()
    sign_in(client)

    rows = {row["key"]: row for row in client.get("/api/settings").json()["marathon"]}
    row = rows["marathon_member_rule_mode"]

    assert row["value"] == "on" and row["default"] == "on"
    assert row["choices"] == ["off", "on"]
    assert client.get("/api/marathons/member-rule").json()["mode"] == "on"


def test_a_refused_value_comes_back_as_the_validators_own_sentence(client, sign_in, web, wf):
    sign_in(client)

    response = client.put("/api/settings/golive_mode", json={"value": "sideways"})

    assert response.status_code == 400
    assert response.json()["error"] == "bad_value"
    assert "off, test, on" in response.json()["message"]
    assert web.store.get(wf.GUILD_ID, "golive_mode") == "shadow"


def test_the_clamped_keys_refuse_with_the_reason_not_just_the_number(client, sign_in):
    sign_in(client)
    response = client.put("/api/settings/honeypot_purge_days", json={"value": 9})
    assert response.status_code == 400
    assert "Discord itself refuses" in response.json()["message"]


def test_an_unknown_key_is_refused_by_name(client, sign_in):
    sign_in(client)
    response = client.put("/api/settings/not_a_setting", json={"value": 1})
    assert response.status_code == 400
    assert response.json()["error"] == "unknown_setting"
    assert "not_a_setting" in response.json()["message"]
    assert client.delete("/api/settings/not_a_setting").status_code == 400


def test_a_change_with_no_value_at_all_says_so(client, sign_in):
    sign_in(client)
    response = client.put("/api/settings/golive_mode", json={})
    assert response.status_code == 400
    assert response.json()["error"] == "no_value"


def test_a_channel_can_be_sent_as_a_string_or_a_number(client, sign_in, web, wf):
    sign_in(client)

    assert client.put(
        "/api/settings/golive_channel_id", json={"value": str(wf.OTHER_CHANNEL_ID)}
    ).json()["value"] == str(wf.OTHER_CHANNEL_ID)
    assert web.store.get(wf.GUILD_ID, "golive_channel_id") == wf.OTHER_CHANNEL_ID

    client.put("/api/settings/golive_channel_id", json={"value": wf.TEST_CHANNEL_ID})
    assert web.store.get(wf.GUILD_ID, "golive_channel_id") == wf.TEST_CHANNEL_ID


def test_a_list_of_channels_arrives_as_strings_and_stores_as_numbers(client, sign_in, web, wf):
    sign_in(client)
    response = client.put(
        "/api/settings/honeypot_channel_ids",
        json={"value": [str(wf.OTHER_CHANNEL_ID), str(wf.TEST_CHANNEL_ID)]},
    )
    assert response.json()["value"] == [str(wf.OTHER_CHANNEL_ID), str(wf.TEST_CHANNEL_ID)]
    assert web.store.get(wf.GUILD_ID, "honeypot_channel_ids") == [
        wf.OTHER_CHANNEL_ID,
        wf.TEST_CHANNEL_ID,
    ]


def test_a_multi_enum_round_trips_and_comes_back_in_the_registrys_own_order(
    client, sign_in, web, wf
):
    """Checklist 33 — the dashboard half of `request_channel_moves`, stored order-stable."""
    sign_in(client)
    response = client.put(
        "/api/settings/request_channel_moves", json={"value": ["done", "filed"]}
    )

    assert response.status_code == 200
    assert response.json()["value"] == ["filed", "done"]
    assert web.store.get(wf.GUILD_ID, "request_channel_moves") == ["filed", "done"]
    assert response.json()["choices"] == list(KEY_CHOICES["request_channel_moves"])

    empty = client.put("/api/settings/request_channel_moves", json={"value": []})
    assert empty.status_code == 200 and empty.json()["value"] == []

    for bad in ("done", ["shipped"]):
        refused = client.put("/api/settings/request_channel_moves", json={"value": bad})
        assert refused.status_code == 400, bad
        assert "request_channel_moves" in refused.json()["message"]


def test_a_bool_takes_true_and_refuses_a_word(client, sign_in, web, wf):
    sign_in(client)
    assert client.put("/api/settings/birthday_show_age", json={"value": True}).status_code == 200
    assert web.store.get(wf.GUILD_ID, "birthday_show_age") is True
    assert client.put("/api/settings/birthday_show_age", json={"value": "yes"}).status_code == 400


async def test_delete_puts_the_default_back(client, sign_in, web, wf):
    sign_in(client)
    client.put("/api/settings/golive_mode", json={"value": "on"})

    response = client.delete("/api/settings/golive_mode")

    assert response.status_code == 200
    assert response.json()["cleared"] is True
    assert response.json()["value"] == "shadow"
    assert web.store.get(wf.GUILD_ID, "golive_mode") == "shadow"
    assert "web.settings.clear" in await wf.kinds_in(web.db)


def test_the_audit_limit_is_clamped(client, sign_in):
    sign_in(client)
    assert client.get("/api/settings/audit", params={"limit": 10000}).json()["limit"] == 500
    assert client.get("/api/settings/audit", params={"limit": 0}).json()["limit"] == 1


def test_writes_are_rate_limited_per_session(client, sign_in, monkeypatch):
    sign_in(client)
    frozen = time.time()
    monkeypatch.setattr(auth, "time", types.SimpleNamespace(time=lambda: frozen))
    for _ in range(WRITE_RATE):
        assert client.put("/api/settings/golive_mode", json={"value": "on"}).status_code == 200

    response = client.put("/api/settings/golive_mode", json={"value": "on"})

    assert response.status_code == 429
    assert response.json()["error"] == "slow_down"
    assert client.get("/api/settings").status_code == 200


async def test_a_website_change_records_that_it_came_from_the_website(client, sign_in, web, wf):
    """Owner, 2026-08-27: the log says whether Discord or the website set a key."""
    sign_in(client, uid=7)

    client.put("/api/settings/golive_mode", json={"value": "on"})

    cur = await web.db.conn.execute(
        "SELECT kind, details FROM action_log WHERE kind = 'web.settings.set'"
    )
    row = (await cur.fetchall())[0]
    assert json.loads(row["details"])["via"] == "website"

    audit = client.get("/api/settings/audit").json()["audit"][0]
    assert audit["key"] == "golive_mode"
    assert audit["via"] == "website"


async def test_clearing_from_the_website_says_so_too(client, sign_in, web, wf):
    sign_in(client, uid=7)
    client.put("/api/settings/golive_mode", json={"value": "on"})

    client.delete("/api/settings/golive_mode")

    cur = await web.db.conn.execute(
        "SELECT details FROM action_log WHERE kind = 'web.settings.clear'"
    )
    assert json.loads((await cur.fetchall())[0]["details"])["via"] == "website"
    # A cleared key leaves the settings table, so the audit has nothing to show for it;
    # the Logs page is where a clear is read, and that row carries the word.
    logged = client.get("/api/actions?limit=10").json()["actions"]
    assert next(one for one in logged if one["kind"] == "web.settings.clear")["via"] == "website"


async def test_one_write_leaves_one_row_and_the_route_no_longer_writes_its_own(
    client, sign_in, web, wf
):
    """KI-21, first half: the PUT and the DELETE go through `set_key` / `clear_key` with
    `via=website`, so the shared writer builds the `web.` head and the route notes nothing."""
    import inspect

    from black_bloc.api import settings_api

    sign_in(client, uid=7)

    client.put("/api/settings/golive_mode", json={"value": "on"})
    client.delete("/api/settings/golive_mode")

    kinds = [kind for kind in await wf.kinds_in(web.db) if "settings." in kind]
    assert kinds == ["web.settings.set", "web.settings.clear"]
    assert "note(" not in inspect.getsource(settings_api.build_router)


async def test_a_key_that_was_never_set_is_a_200_that_says_nothing_was_cleared(
    client, sign_in, web, wf
):
    """`clear_key` refuses a key with no stored row; the website's door has always answered
    200 with `cleared: false`, and the page reads that flag."""
    sign_in(client, uid=7)

    response = client.delete("/api/settings/golive_mode")

    assert response.status_code == 200
    assert response.json()["cleared"] is False
    assert [kind for kind in await wf.kinds_in(web.db) if "settings." in kind] == []


async def test_the_website_cannot_arm_automod_past_the_panels_own_refusal(
    client, sign_in, web, wf
):
    """KI-21: the generic PUT validated against KEY_CHOICES only, so `on` landed on a guild
    whose staff channel is still the test channel and whose staff set is empty."""
    sign_in(client, uid=7)

    refused = client.put("/api/settings/automod_mode", json={"value": "on"})

    assert refused.status_code == 409
    assert refused.json()["error"] == "not_armable"
    assert "still the test channel" in refused.json()["message"]
    assert web.store.get(wf.GUILD_ID, "automod_mode") == "shadow"
    assert [kind for kind in await wf.kinds_in(web.db) if "automod" in kind] == []

    shadow = client.put("/api/settings/automod_mode", json={"value": "shadow"})

    assert shadow.status_code == 200 and shadow.json()["value"] == "shadow"
    assert [kind for kind in await wf.kinds_in(web.db) if "automod" in kind] == [
        "web.automod.mode"
    ]


async def test_the_website_cannot_arm_the_honeypot_past_its_own_refusal(
    client, sign_in, web, wf, guild
):
    sign_in(client, uid=7)
    # No role can see the staff channel any more, so nobody would be exempt from the trap.
    # The signed-in staffer keeps the door through Manage Server, which is not a role rule.
    guild.get_channel(wf.TEST_CHANNEL_ID).viewers = set()
    guild.members[7].guild_permissions = types.SimpleNamespace(manage_guild=True)

    refused = client.put("/api/settings/honeypot_mode", json={"value": "on"})

    assert refused.status_code == 409
    assert refused.json()["error"] == "no_staff_roles"
    assert refused.json()["message"]
    assert web.store.get(wf.GUILD_ID, "honeypot_mode") != "on"

    shadow = client.put("/api/settings/honeypot_mode", json={"value": "shadow"})

    assert shadow.status_code == 200
    assert [kind for kind in await wf.kinds_in(web.db) if "honeypot" in kind] == [
        "web.honeypot.mode"
    ]


async def test_a_website_edit_of_the_exempt_list_leaves_the_row_the_panel_leaves(
    client, sign_in, web, wf
):
    """KI-21, widened: the route rewrote honeypot_exempt_role_ids with NO honeypot row at all."""
    sign_in(client, uid=7)

    response = client.put(
        "/api/settings/honeypot_exempt_role_ids", json={"value": [str(wf.PLAIN_ROLE_ID)]}
    )

    assert response.status_code == 200
    assert response.json()["value"] == [str(wf.PLAIN_ROLE_ID)]
    assert [kind for kind in await wf.kinds_in(web.db) if "honeypot" in kind] == [
        "web.honeypot.exempt_set"
    ]


def test_a_gated_key_still_refuses_a_value_the_registry_does_not_know(client, sign_in, web, wf):
    """The gate is asked as well as the validator, never instead of it."""
    sign_in(client, uid=7)

    refused = client.put("/api/settings/automod_mode", json={"value": "sideways"})

    assert refused.status_code == 400 and refused.json()["error"] == "bad_value"
    assert "off, test, on" in refused.json()["message"]

    junk = client.put("/api/settings/honeypot_exempt_role_ids", json={"value": "nonsense"})

    assert junk.status_code == 400 and junk.json()["error"] == "bad_value"
    assert web.store.get(wf.GUILD_ID, "honeypot_exempt_role_ids") == []


def test_every_gated_key_is_a_real_setting_a_cog_actually_guards(client, sign_in):
    """The table is the audit's result; a key that leaves the registry must not linger here."""
    from black_bloc.api.settings_api import gated_writers
    from black_bloc.cogs.moderation import automod, honeypot

    found = gated_writers()

    assert set(found) <= set(KEY_TYPES)
    assert set(found) == {"automod_mode", "honeypot_mode", "honeypot_exempt_role_ids"}
    assert automod.arming_refusal is not None and honeypot.arming_refusal is not None


async def test_a_key_the_action_log_never_saw_reports_no_via_rather_than_guessing(
    client, sign_in, web, wf
):
    """A key written before this landed has nothing to read, and says so with a null."""
    await web.store.set(wf.GUILD_ID, "golive_mode", "shadow", by=7)
    sign_in(client, uid=7)

    row = next(
        one
        for one in client.get("/api/settings/audit").json()["audit"]
        if one["key"] == "golive_mode"
    )

    assert row["via"] is None


async def test_every_action_row_the_page_reads_carries_a_via(client, sign_in, web, wf):
    sign_in(client, uid=7)
    client.put("/api/settings/golive_mode", json={"value": "on"})

    rows = client.get("/api/actions?limit=10").json()["actions"]

    assert rows
    assert all(row["via"] in ("discord", "website", "operator") for row in rows)
    assert next(row for row in rows if row["kind"] == "web.settings.set")["via"] == "website"


async def test_the_consent_model_answers_with_a_count_and_changes_once_confirmed(
    client, sign_in, web, wf
):
    sign_in(client)
    wf.member(web.guild, 21, name="ada")
    wf.member(web.guild, 22, name="bea")

    asked = client.put("/api/settings/chat_memory_consent", json={"value": "optin"})

    assert asked.status_code == 409 and asked.json()["error"] == "confirm_needed"
    assert asked.json()["message"].startswith("**")
    assert "would stop being remembered" in asked.json()["message"]
    assert web.store.get(wf.GUILD_ID, "chat_memory_consent") == "optout"

    done = client.put(
        "/api/settings/chat_memory_consent", json={"value": "optin", "confirm": True}
    )

    assert done.status_code == 200 and done.json()["value"] == "optin"
    back = client.delete("/api/settings/chat_memory_consent")
    assert back.status_code == 409 and back.json()["error"] == "confirm_needed"
    gone = client.delete("/api/settings/chat_memory_consent?confirm=true")
    assert gone.status_code == 200
    assert web.store.get(wf.GUILD_ID, "chat_memory_consent") == "optout"
