import os
import asyncio
from urllib.parse import quote

import aiohttp


BASE = "https://dcacheview.grid.surfsara.nl:22881"
API = "/api/v1/namespace"
start_path = "/pnfs/grid.sara.nl/data/users/onno"


def get_netrc_auth(host):
    """Lees credentials uit ~/.netrc zonder escape-interpretatie"""
    netrc_path = os.path.expanduser("~/.netrc")
    current_machine = None
    login = password = None

    with open(netrc_path) as f:
        for line in f:
            parts = line.split()
            if not parts:
                continue
            if parts[0] == "machine" and parts[1] == host:
                current_machine = host
            elif current_machine:
                if parts[0] == "login":
                    login = parts[1]
                elif parts[0] == "password":
                    password = parts[1]
                elif parts[0] == "machine":
                    break

    if not login or not password:
        raise RuntimeError(f"No credentials found in .netrc for {host}")

    return login, password


async def list_dir(session, path):
    """Haal directory listing op en retourneer children array"""
    encoded = quote(path, safe="")
    url = f"{BASE}{API}/{encoded}"

    params = {
        "children": "true",
        "locality": "false",
        "qos": "false",
        "optional": "false",
    }

    async with session.get(url, params=params) as resp:
        resp.raise_for_status()
        data = await resp.json()
        return data.get("children", [])


async def walk(session, path):
    """Recursief door directories lopen en alles printen"""
    children = await list_dir(session, path)

    for entry in children:
        name = entry["fileName"]
        ftype = entry["fileType"]
        full = path.rstrip("/") + "/" + name
        print(full)

        if ftype == "DIR":
            await walk(session, full)


async def main():
    host = "dcachetest.grid.surfsara.nl"
    user, password = get_netrc_auth(host)

    auth = aiohttp.BasicAuth(user, password)

    timeout = aiohttp.ClientTimeout(total=60)

    # max_connections equivalent
    connector = aiohttp.TCPConnector(limit=20)

    async with aiohttp.ClientSession(
        auth=auth,
        timeout=timeout,
        connector=connector,
    ) as session:
        await walk(session, start_path)


if __name__ == "__main__":
    asyncio.run(main())

