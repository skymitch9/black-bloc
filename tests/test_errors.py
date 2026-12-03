import socket

import aiohttp
from aiohttp.abc import AbstractResolver

from black_bloc import errors


class NoDns(AbstractResolver):
    async def resolve(self, host, port=0, family=socket.AF_INET):
        raise socket.gaierror(socket.EAI_AGAIN, "Temporary failure in name resolution")

    async def close(self):
        pass


class OfflineBot:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def start(self, token):
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(resolver=NoDns())) as http:
            await http.get("https://discord.com/api/v10/users/@me")


def test_no_network_at_boot_ends_in_words_and_its_own_exit_code(capsys):
    assert errors.run(OfflineBot(), "not-a-token") == errors.EXIT_NETWORK
    said = capsys.readouterr().err
    assert said.startswith("black-bloc: could not reach Discord (")
    assert "discord.com" in said and "Temporary failure in name resolution" in said
    assert "network and DNS" in said and "Traceback" not in said
    assert said.count("\n") == 1


def test_the_network_exit_is_new_and_non_zero_so_the_host_restarts_it():
    codes = (errors.EXIT_CONFIG, errors.EXIT_LOGIN, errors.EXIT_RESTART, errors.EXIT_NETWORK)
    assert errors.EXIT_NETWORK == 5
    assert len(set(codes)) == len(codes) and 0 not in codes and 1 not in codes
