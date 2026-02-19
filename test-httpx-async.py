import os
import sys
import asyncio
from urllib.parse import quote
import httpx

BASE = "https://dcacheview.grid.surfsara.nl:22881"
API = "/api/v1/namespace"
start_path = "/pnfs/grid.sara.nl/data/users/onno"


# Get concurrency from the command line, else use 10 as default.
if len(sys.argv) > 1:
    CONCURRENCY = int(sys.argv[1])
else:
    CONCURRENCY = 10


# ---------- netrc ----------
def get_netrc_auth(host):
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


# ---------- HTTP ----------
async def list_dir(client, sem, path):
    encoded = quote(path, safe="")
    url = f"{BASE}{API}/{encoded}"

    params = {
        "children": "true",
        "locality": "false",
        "qos": "false",
        "optional": "false",
    }

    async with sem:
        r = await client.get(url, params=params)
        r.raise_for_status()
        data = r.json()

    return data.get("children", [])


# ---------- Walker ----------
async def walk(client, sem, path):
    children = await list_dir(client, sem, path)

    tasks = []

    for entry in children:
        name = entry["fileName"]
        ftype = entry["fileType"]
        full = path.rstrip("/") + "/" + name

        print(full)

        if ftype == "DIR":
            tasks.append(asyncio.create_task(walk(client, sem, full)))

    if tasks:
        await asyncio.gather(*tasks)


# ---------- Main ----------
async def main():
    host = "dcachetest.grid.surfsara.nl"
    user, password = get_netrc_auth(host)

    limits = httpx.Limits(
        max_connections=20,
        max_keepalive_connections=20
    )

    timeout = httpx.Timeout(60.0)

    sem = asyncio.Semaphore(CONCURRENCY)

    async with httpx.AsyncClient(
        auth=(user, password),
        limits=limits,
        timeout=timeout,
        #http2=True,   # vaak sneller tegen dCache
    ) as client:
        await walk(client, sem, start_path)


if __name__ == "__main__":
    asyncio.run(main())

