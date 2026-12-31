"""Локальный протокол UkWood, без перенаправлений и повторов команд."""
import asyncio
import re

import aiohttp
from yarl import URL


class ApiError(Exception):
    pass


class Unauthorized(ApiError):
    pass


def address(value):
    value = value.strip()
    url = URL(value if "://" in value else "http://" + value)
    if (url.scheme != "http" or not url.host or url.user is not None
            or url.path != "/" or url.query or url.fragment
            or any(c.isspace() for c in url.host) or not url.port):
        raise ValueError
    return str(url.origin())


class Client:
    def __init__(self, session, host, token=""):
        self.session = session
        self.host = address(host)
        self.headers = {"X-Requested-With": "GyverTwink"}
        if token:
            if not re.fullmatch(r"[a-zA-Z0-9._~-]{8,32}", token):
                raise Unauthorized
            self.headers["X-GT-Token"] = token

    async def request(self, path, data=None):
        try:
            async with asyncio.timeout(6):
                async with self.session.request(
                    "GET" if data is None else "POST", self.host + "/api/" + path,
                    headers=self.headers, data=data, allow_redirects=False,
                ) as response:
                    if response.status in (401, 429):
                        raise Unauthorized
                    if response.status != 200:
                        raise ApiError(f"HTTP {response.status}")
                    result = await response.json()
                    if not isinstance(result, dict):
                        raise ApiError
                    return result
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise ApiError from err

    async def state(self):
        state = await self.request("state")
        if not {"fw","cur","count","bright","power","auto","rnd","period","ledAm","ledMax","maxMa"} <= state.keys():
            raise ApiError
        if not isinstance(state["count"], int) or not 1 <= state["count"] <= 255:
            raise ApiError
        if not isinstance(state["cur"], int) or not 0 <= state["cur"] < state["count"]:
            raise ApiError
        if "id" in state and (not isinstance(state["id"], str) or not re.fullmatch("[0-9a-f]{6}", state["id"])):
            raise ApiError
        return state
