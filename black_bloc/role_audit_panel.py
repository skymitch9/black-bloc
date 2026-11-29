"""The /roleaudit panel: the stored list paged, ticked people, and the moves that are valid."""

from __future__ import annotations

from typing import Any

import discord

from . import role_audit as ra
from . import role_audit_act as act
from . import role_audit_store as store
from .golive import parse_ts
from .panels import Panel, answer, clamped, panel_minutes, retire, still_staff
from .settings_store import ROLE_AUDIT_NUDGE_KEY

PAGE = 25
OPTION_LIMIT = 100
PANEL_MINUTES_KEY = "rolemenu_panel_minutes"
SITE_PAGE = "members.html"
SITE_ANCHOR = "audit"


def word(bot: Any, guild_id: int, key: str, limit: int | None = None, **fields: Any) -> str:
    return act.word(bot, guild_id, key, limit, **fields)


def site_url(bot: Any) -> str | None:
    origin = str(getattr(getattr(bot, "settings", None), "origin", "") or "").strip()
    return f"{origin.rstrip('/')}/{SITE_PAGE}#{SITE_ANCHOR}" if origin else None


def nudged(bot: Any, guild_id: int, people: list[Any]) -> bool:
    return len(people) > int(bot.store.get(guild_id, ROLE_AUDIT_NUDGE_KEY))


def removable_ids(one: dict[str, Any]) -> list[int]:
    return [int(row["role_id"]) for row in one["rows"] if row["verdict"] == ra.REMOVABLE]


def cant_rows(one: dict[str, Any]) -> list[Any]:
    return [row for row in one["rows"] if row["verdict"] == ra.CANT]


def role_name(guild: Any, role_id: int) -> str:
    return str(getattr(guild.get_role(int(role_id)), "name", role_id))


def person_lines(bot: Any, guild: Any, one: dict[str, Any]) -> list[str]:
    lines = [word(bot, guild.id, "role_audit_person_line", member=act.member_of(one["user_id"]),
                  roles=act.roles_of(removable_ids(one)))]
    cant = cant_rows(one)
    if cant:
        said = ", ".join(
            f"<@&{int(row['role_id'])}> ({act.cant_said(bot, guild.id, row['why'])})"
            for row in cant
        )
        lines.append(word(bot, guild.id, "role_audit_cant_line", roles=said))
    return lines


class PeoplePick(discord.ui.Select):
    def __init__(self, bot: Any, guild: Any, people: list[dict[str, Any]], picked: list[int]):
        options = [
            discord.SelectOption(
                label=str(one["name"] or one["user_id"])[:OPTION_LIMIT],
                value=str(one["user_id"]),
                description=", ".join(role_name(guild, r) for r in removable_ids(one))[
                    :OPTION_LIMIT
                ]
                or None,
                default=int(one["user_id"]) in picked,
            )
            for one in people
        ]
        super().__init__(
            placeholder=word(bot, guild.id, "role_audit_pick_placeholder", OPTION_LIMIT),
            min_values=0,
            max_values=len(options),
            options=options,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        if not await still_staff(interaction):
            return
        self.view.picked = [int(one) for one in self.values]
        await interaction.response.defer()


class KeptPick(discord.ui.Select):
    def __init__(self, bot: Any, guild: Any, kept: list[Any], picked: list[int]):
        options = [
            discord.SelectOption(
                label=str(getattr(guild.get_member(int(row["user_id"])), "display_name", None)
                          or row["user_id"])[:OPTION_LIMIT],
                value=str(row["user_id"]),
                description=(str(row["reason"])[:OPTION_LIMIT] if row["reason"] else None),
                default=int(row["user_id"]) in picked,
            )
            for row in kept[:PAGE]
        ]
        super().__init__(
            placeholder=word(bot, guild.id, "role_audit_kept_placeholder", OPTION_LIMIT),
            min_values=0,
            max_values=len(options),
            options=options,
            row=1,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        if not await still_staff(interaction):
            return
        self.view.kept_picked = [int(one) for one in self.values]
        await interaction.response.defer()


class Move(discord.ui.Button):
    def __init__(self, label: str, run: Any, *, row: int, style=discord.ButtonStyle.secondary):
        super().__init__(label=label, style=style, row=row)
        self.run = run

    async def callback(self, interaction: discord.Interaction) -> None:
        if not await still_staff(interaction):
            return
        await interaction.response.defer()
        await self.run(interaction, self.view)


class AuditPanel(Panel):
    def __init__(
        self, bot: Any, guild: Any, run_row: Any, people: list[dict[str, Any]], kept: list[Any],
        *, page: int = 0,
    ) -> None:
        super().__init__(
            panel_minutes(bot.store, guild.id, PANEL_MINUTES_KEY),
            footer=word(bot, guild.id, "role_audit_panel_footer"),
            again=run_again,
        )
        self.run_id = int(run_row["id"])
        self.run_row = run_row
        self.people = people
        self.kept = kept
        self.pages = max(1, -(-len(people) // PAGE))
        self.page = min(max(0, int(page)), self.pages - 1)
        self.picked: list[int] = []
        self.kept_picked: list[int] = []
        self.draw(bot, guild)

    @property
    def shown(self) -> list[dict[str, Any]]:
        return self.people[self.page * PAGE : (self.page + 1) * PAGE]

    def draw(self, bot: Any, guild: Any) -> None:
        """A move nobody can make is not drawn."""
        self.clear_items()
        label = {key: word(bot, guild.id, key, 80) for key in (
            "role_audit_remove_button", "role_audit_keep_button", "role_audit_unkeep_button",
            "role_audit_run_button", "role_audit_previous_button", "role_audit_next_button",
        )}
        if self.shown:
            self.add_item(PeoplePick(bot, guild, self.shown, self.picked))
        if self.kept:
            self.add_item(KeptPick(bot, guild, self.kept, self.kept_picked))
        if self.shown and act.mode_of(bot, guild.id) == act.ON:
            self.add_item(Move(label["role_audit_remove_button"], ask_remove, row=2,
                               style=discord.ButtonStyle.danger))
        if self.shown:
            self.add_item(Move(label["role_audit_keep_button"], keep_picked, row=2))
        if self.kept:
            self.add_item(Move(label["role_audit_unkeep_button"], unkeep_picked, row=2))
        self.add_item(Move(label["role_audit_run_button"], run_again, row=2))
        if self.page > 0:
            self.add_item(Move(label["role_audit_previous_button"], previous_page, row=3))
        if self.page < self.pages - 1:
            self.add_item(Move(label["role_audit_next_button"], next_page, row=3))
        url = site_url(bot)
        if url and nudged(bot, guild.id, self.people):
            self.add_item(discord.ui.Button(
                label=word(bot, guild.id, "role_audit_site_button", 80),
                style=discord.ButtonStyle.link, url=url, row=4,
            ))

    def embed(self, bot: Any, guild: Any) -> discord.Embed:
        roles = sum(len(removable_ids(one)) for one in self.people)
        at = parse_ts(self.run_row["ran_at"])
        when = f"<t:{int(at.timestamp())}:R>" if at else str(self.run_row["ran_at"])
        lines = [word(bot, guild.id, "role_audit_run_line", when=when, people=len(self.people),
                      roles=roles)]
        if nudged(bot, guild.id, self.people):
            lines.append(word(bot, guild.id, "role_audit_site_nudge_line",
                              people=len(self.people)))
        if not self.people:
            lines.append(word(bot, guild.id, "role_audit_empty_said"))
        for one in self.shown:
            lines.extend(person_lines(bot, guild, one))
        if self.kept:
            lines.append(word(bot, guild.id, "role_audit_kept_line",
                              members=", ".join(act.member_of(r["user_id"]) for r in self.kept)))
        if self.pages > 1:
            lines.append(word(bot, guild.id, "role_audit_page_line", page=self.page + 1,
                              pages=self.pages))
        return discord.Embed(title=word(bot, guild.id, "role_audit_title", 256),
                             description=clamped(lines))


async def build(bot: Any, guild: Any, run_id: int, page: int = 0) -> AuditPanel:
    run_row = await store.get_run(bot.db, run_id)
    people = await store.run_people(bot.db, run_id)
    return AuditPanel(bot, guild, run_row, people, await store.kept(bot.db, guild.id), page=page)


async def show(
    interaction: discord.Interaction, panel: AuditPanel, *, content: str | None = None,
    previous: Any = None,
) -> None:
    bot, guild = interaction.client, interaction.guild
    retire(previous)
    panel.message = await interaction.edit_original_response(
        content=(content or "")[:2000] or None,
        embed=panel.embed(bot, guild),
        view=panel,
        allowed_mentions=discord.AllowedMentions.none(),
    )


async def fresh(
    interaction: discord.Interaction, *, content: str | None = None, previous: Any = None,
    page: int = 0,
) -> None:
    """A new run, then the panel drawn from what was stored; a refusal is said, never drawn."""
    bot, guild = interaction.client, interaction.guild
    found = await act.run(bot, guild, by=interaction.user)
    if found.code is not None:
        said = act.refusal_said(bot, guild.id, found.code)
        await answer(interaction, "\n".join(one for one in (content, said) if one))
        return
    await show(interaction, await build(bot, guild, found.run_id, page), content=content,
               previous=previous)


async def open_panel(interaction: discord.Interaction) -> None:
    if not interaction.response.is_done():
        await interaction.response.defer(ephemeral=True, thinking=True)
    await fresh(interaction)


async def run_again(interaction: discord.Interaction, view: Any) -> None:
    await fresh(interaction, previous=view, page=getattr(view, "page", 0))


async def turn(interaction: discord.Interaction, view: AuditPanel, step: int) -> None:
    bot, guild = interaction.client, interaction.guild
    await show(interaction, await build(bot, guild, view.run_id, view.page + step),
               previous=view)


async def previous_page(interaction: discord.Interaction, view: AuditPanel) -> None:
    await turn(interaction, view, -1)


async def next_page(interaction: discord.Interaction, view: AuditPanel) -> None:
    await turn(interaction, view, 1)


async def keep_picked(interaction: discord.Interaction, view: AuditPanel) -> None:
    done = await act.keep(interaction.client, interaction.guild, interaction.user, view.picked)
    if not done.ok:
        await answer(interaction, done.said)
        return
    await fresh(interaction, content=done.said, previous=view, page=view.page)


async def unkeep_picked(interaction: discord.Interaction, view: AuditPanel) -> None:
    done = await act.unkeep(interaction.client, interaction.guild, interaction.user,
                            view.kept_picked)
    if not done.ok:
        await answer(interaction, done.said)
        return
    await fresh(interaction, content=done.said, previous=view, page=view.page)


def picked_counts(view: AuditPanel) -> tuple[int, int]:
    chosen = {int(one["user_id"]): one for one in view.people}
    people = [chosen[one] for one in view.picked if one in chosen]
    return len(people), sum(len(removable_ids(one)) for one in people)


class ConfirmRemove(Panel):
    """Yes / Keep it, on the card that asked; the panel's ticks travel with it."""

    def __init__(self, bot: Any, guild: Any, panel: AuditPanel) -> None:
        super().__init__(
            panel_minutes(bot.store, guild.id, PANEL_MINUTES_KEY),
            footer=word(bot, guild.id, "role_audit_panel_footer"),
            again=run_again,
        )
        self.panel = panel
        self.page = panel.page
        self.add_item(Move(word(bot, guild.id, "role_audit_confirm_yes", 80), remove_picked,
                           row=0, style=discord.ButtonStyle.danger))
        self.add_item(Move(word(bot, guild.id, "role_audit_confirm_no", 80), back_to_panel,
                           row=0))


async def ask_remove(interaction: discord.Interaction, view: AuditPanel) -> None:
    bot, guild = interaction.client, interaction.guild
    people, roles = picked_counts(view)
    if not people:
        await answer(interaction, word(bot, guild.id, "role_audit_nobody_said"))
        return
    embed = view.embed(bot, guild)
    embed.add_field(name="​", value=word(bot, guild.id, "role_audit_confirm_question",
                                               roles=roles, people=people), inline=False)
    card = ConfirmRemove(bot, guild, view)
    retire(view)
    card.message = await interaction.edit_original_response(
        embed=embed, view=card, allowed_mentions=discord.AllowedMentions.none()
    )


async def back_to_panel(interaction: discord.Interaction, view: ConfirmRemove) -> None:
    bot, guild = interaction.client, interaction.guild
    panel = await build(bot, guild, view.panel.run_id, view.panel.page)
    panel.picked = list(view.panel.picked)
    panel.draw(bot, guild)
    await show(interaction, panel, previous=view)


async def remove_picked(interaction: discord.Interaction, view: ConfirmRemove) -> None:
    bot, guild = interaction.client, interaction.guild
    done = await act.remove_checked(
        bot, guild, interaction.user, view.panel.run_id, view.panel.picked
    )
    await fresh(interaction, content=done.said, previous=view, page=view.panel.page)


__all__ = [
    "PAGE",
    "SITE_ANCHOR",
    "SITE_PAGE",
    "AuditPanel",
    "ConfirmRemove",
    "KeptPick",
    "PeoplePick",
    "build",
    "fresh",
    "open_panel",
    "person_lines",
    "site_url",
]
