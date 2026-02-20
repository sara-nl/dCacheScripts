import os
import sys
import asyncio
from urllib.parse import quote
import aiohttp

BASE = "https://dcacheview.grid.surfsara.nl:22881"
API = "/api/v1/namespace"
start_path = "/pnfs/grid.sara.nl/data/users/onno"


# Get concurrency from the command line, else use 10 as default.
if len(sys.argv) > 1:
    CONCURRENCY = int(sys.argv[1])
else:
    CONCURRENCY = 10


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


async def list_dir(session, path):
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


async def worker(name, session, queue):
    while True:
        path = await queue.get()

        try:
            children = await list_dir(session, path)

            for entry in children:
                name = entry["fileName"]
                ftype = entry["fileType"]
                full = path.rstrip("/") + "/" + name

                print(full)

                if ftype == "DIR":
                    await queue.put(full)

        finally:
            queue.task_done()


async def main():
    host = "dcachetest.grid.surfsara.nl"
    user, password = get_netrc_auth(host)

    auth = aiohttp.BasicAuth(user, password)
    timeout = aiohttp.ClientTimeout(total=60)

    connector = aiohttp.TCPConnector(limit=CONCURRENCY)

    queue = asyncio.Queue()
    await queue.put(start_path)

    async with aiohttp.ClientSession(
        auth=auth,
        timeout=timeout,
        connector=connector,
    ) as session:

        tasks = [
            asyncio.create_task(worker(i, session, queue))
            for i in range(CONCURRENCY)
        ]

        await queue.join()

        for t in tasks:
            t.cancel()

        await asyncio.gather(*tasks, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())

