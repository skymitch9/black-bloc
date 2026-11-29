"""The role audit's restart-safe buttons: Revert on a removal notice, Open on the daily post."""

from __future__ import annotations

import re
from typing import Any

import discord

from .command_errors import SafeDynamicItem
from .panels import answer, db_up, still_staff
from .settings_store import GUILD_ONLY

BUTTON_MAX = 80
REVERT_TEMPLATE = r"raudit:revert:(?P<confirm_id>[0-9]+)"
OPEN_TEMPLATE = r"raudit:open"
OPEN_ID = "raudit:open"


def revert_id(confirm_id: int) -> str:
    return f"raudit:revert:{int(confirm_id)}"


async def staff_here(interaction: discord.Interaction) -> bool:
    if interaction.guild is None:
        await answer(interaction, GUILD_ONLY)
        return False
    return await still_staff(interaction) and await db_up(interaction)


def label(bot: Any, guild_id: int, key: str) -> str:
    from .role_audit_act import word

    return word(bot, guild_id, key, BUTTON_MAX)


class RevertButton(
    SafeDynamicItem, discord.ui.DynamicItem[discord.ui.Button], template=REVERT_TEMPLATE
):
    """Revert on a removal notice: one press puts back what that confirm took."""

    def __init__(self, confirm_id: int, button: Any = None) -> None:
        self.confirm_id = int(confirm_id)
        super().__init__(button or discord.ui.Button(custom_id=revert_id(confirm_id), label="?"))

    @classmethod
    async def from_custom_id(cls, interaction: discord.Interaction, item: Any, match: re.Match):
        return cls(int(match["confirm_id"]), item)

    async def on_click(self, interaction: discord.Interaction) -> None:
        from .role_audit_act import revert

        if not await staff_here(interaction):
            return
        await interaction.response.defer(ephemeral=True)
        done = await revert(interaction.client, interaction.guild, interaction.user,
                            self.confirm_id)
        await answer(interaction, done.said[:2000])


class OpenButton(
    SafeDynamicItem, discord.ui.DynamicItem[discord.ui.Button], template=OPEN_TEMPLATE
):
    """The daily post's one button: the audit panel, for staff, on this server."""

    def __init__(self, button: Any = None) -> None:
        super().__init__(button or discord.ui.Button(custom_id=OPEN_ID, label="?"))

    @classmethod
    async def from_custom_id(cls, interaction: discord.Interaction, item: Any, match: re.Match):
        return cls(item)

    async def on_click(self, interaction: discord.Interaction) -> None:
        from .role_audit_panel import open_panel

        if not await staff_here(interaction):
            return
        await open_panel(interaction)


def revert_view(bot: Any, guild_id: int, confirm_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(
        RevertButton(
            confirm_id,
            discord.ui.Button(
                custom_id=revert_id(confirm_id),
                label=label(bot, guild_id, "role_audit_revert_button"),
                style=discord.ButtonStyle.primary,
            ),
        )
    )
    return view


def open_view(bot: Any, guild_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(
        OpenButton(
            discord.ui.Button(
                custom_id=OPEN_ID,
                label=label(bot, guild_id, "role_audit_open_button"),
                style=discord.ButtonStyle.primary,
            )
        )
    )
    return view


DYNAMIC_ITEMS = (RevertButton, OpenButton)

__all__ = [
    "DYNAMIC_ITEMS",
    "OPEN_ID",
    "OpenButton",
    "RevertButton",
    "open_view",
    "revert_id",
    "revert_view",
]
