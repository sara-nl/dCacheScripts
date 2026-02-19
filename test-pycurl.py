import os
import io
import pycurl
from urllib.parse import quote
import json
import certifi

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


def list_dir(user, password, path):
    """Haal directory listing op via pycurl en retourneer children array"""
    encoded = quote(path, safe="")
    url = f"{BASE}{API}/{encoded}"
    params = "children=true&locality=false&qos=false&optional=false"
    full_url = f"{url}?{params}"

    buffer = io.BytesIO()

    c = pycurl.Curl()
    c.setopt(pycurl.CAINFO, certifi.where())
    c.setopt(c.URL, full_url)
    c.setopt(c.USERPWD, f"{user}:{password}")  # basic auth
    c.setopt(c.WRITEFUNCTION, buffer.write)
    c.setopt(c.FOLLOWLOCATION, True)
    c.setopt(c.SSL_VERIFYPEER, True)
    c.setopt(c.SSL_VERIFYHOST, 2)
    c.setopt(c.TIMEOUT, 60)

    c.perform()
    status = c.getinfo(c.RESPONSE_CODE)
    c.close()

    if status != 200:
        raise RuntimeError(f"HTTP error {status} for {full_url}")

    data = buffer.getvalue().decode("utf-8")
    return json.loads(data).get("children", [])


def walk(user, password, path):
    """Recursief door directories lopen en alles printen"""
    children = list_dir(user, password, path)

    for entry in children:
        name = entry["fileName"]
        ftype = entry["fileType"]
        full = path.rstrip("/") + "/" + name
        print(full)

        if ftype == "DIR":
            walk(user, password, full)


def main():
    host = "dcachetest.grid.surfsara.nl"
    user, password = get_netrc_auth(host)
    walk(user, password, start_path)


if __name__ == "__main__":
    main()

