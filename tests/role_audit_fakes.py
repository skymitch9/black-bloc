"""The role audit's fakes: a guild, its members and roles, a channel, a bot."""

import asyncio

from black_bloc.config import load_settings
from black_bloc.settings_store import SettingsStore

GUILD = 7
MEMBER = 100
STAFF = 101
PRONOUN = 200
OTHER = 201
FAN = 202
TIMED = 203
LIVE = 204
HIGH = 300
NOTICES = 900
STAFF_ID = 55


class FakeRole:
    def __init__(self, role_id, *, position=5, managed=False):
        self.id = role_id
        self.name = f"role-{role_id}"
        self.position = position
        self.managed = managed

    def is_default(self):
        return self.id == GUILD


class FakeMember:
    def __init__(self, guild, user_id, *role_ids):
        self.id = user_id
        self.bot = False
        self.guild = guild
        self.display_name = f"m{user_id}"
        self.roles = [guild.role(GUILD), *(guild.role(one) for one in role_ids)]
        self.dms = []
        self.refuses = False
        self.refuse_ids = set()
        self.edits = 0
        guild.members[user_id] = self

    def wears(self, role_id):
        return any(role.id == role_id for role in self.roles)

    async def remove_roles(self, *roles, reason=None):
        if self.refuses or any(one.id in self.refuse_ids for one in roles):
            raise RuntimeError("missing permissions")
        await asyncio.sleep(0)
        self.edits += 1
        gone = {role.id for role in roles}
        self.roles = [one for one in self.roles if one.id not in gone]

    async def add_roles(self, *roles, reason=None):
        if self.refuses:
            raise RuntimeError("missing permissions")
        self.edits += 1
        self.roles = [*self.roles, *(one for one in roles if not self.wears(one.id))]

    async def send(self, content=None, **_kwargs):
        self.dms.append(content)


class FakeMessage:
    def __init__(self, channel, message_id, content, view):
        self.channel = channel
        self.id = message_id
        self.content = content
        self.view = view

    async def edit(self, content=None, view=None, **_kwargs):
        self.content = content
        self.view = view


class FakeChannel:
    def __init__(self, channel_id):
        self.id = channel_id
        self.sent = []

    async def send(self, content=None, view=None, **_kwargs):
        message = FakeMessage(self, 5000 + len(self.sent), content, view)
        self.sent.append(message)
        return message

    def get_partial_message(self, message_id):
        return next(one for one in self.sent if one.id == message_id)


class FakeGuild:
    def __init__(self):
        self.id = GUILD
        self.name = "Black in a Flash!"
        self.chunked = True
        self.members = {}
        self.roles = {GUILD: FakeRole(GUILD, position=0)}
        self.me = type("Me", (), {"top_role": FakeRole(999, position=50)})()

    def role(self, role_id, **extra):
        if role_id not in self.roles:
            self.roles[role_id] = FakeRole(role_id, **extra)
        return self.roles[role_id]

    def get_role(self, role_id):
        return self.roles.get(int(role_id))

    def get_member(self, user_id):
        return self.members.get(int(user_id))

    def get_channel(self, _channel_id):
        return None


class FakeBot:
    def __init__(self, db, store_, guild):
        self.db = db
        self.store = store_
        self.guild = guild
        self.guard = None
        self.channels = {NOTICES: FakeChannel(NOTICES)}

    def get_guild(self, guild_id):
        return self.guild if guild_id == self.guild.id else None

    def get_channel(self, channel_id):
        return self.channels.get(int(channel_id))


class Guard:
    test_channel_id = None

    def allows_channel(self, _channel_id):
        return False


async def make_bot(db):
    settings = SettingsStore(db, load_settings(_env_file=None))
    await settings.load()
    await settings.set(GUILD, "role_audit_member_role_ids", [MEMBER])
    await settings.set(GUILD, "role_audit_skip_role_ids", [STAFF])
    await settings.set(GUILD, "role_audit_channel_id", NOTICES)
    guild = FakeGuild()
    guild.role(HIGH, position=60)
    return FakeBot(db, settings, guild)


class FakePerms:
    manage_guild = True


class FakeResponse:
    def __init__(self):
        self.messages = []
        self.deferred = False

    def is_done(self):
        return self.deferred or bool(self.messages)

    async def defer(self, ephemeral=False, thinking=False):
        self.deferred = True

    async def send_message(self, content=None, **kwargs):
        self.messages.append({"content": content, **kwargs})


class FakeFollowup:
    def __init__(self, response):
        self.response = response

    async def send(self, content=None, **kwargs):
        self.response.messages.append({"content": content, **kwargs})


class FakeInteraction:
    def __init__(self, bot, *, staff=True):
        self.client = bot
        self.guild = bot.guild
        self.channel_id = 1
        self.user = type("User", (), {})()
        self.user.id = STAFF_ID
        self.user.guild = bot.guild
        self.user.roles = []
        perms = FakePerms()
        perms.manage_guild = staff
        self.user.guild_permissions = perms
        self.response = FakeResponse()
        self.followup = FakeFollowup(self.response)
        self.edits = []

    async def edit_original_response(self, **kwargs):
        self.edits.append(kwargs)
        return type("Message", (), {"id": 77, "embeds": [kwargs.get("embed")]})()

    @property
    def said(self):
        return [one["content"] for one in self.response.messages if one.get("content")]
