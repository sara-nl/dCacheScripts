import sys
import logging
import os
from urllib.parse import quote
import requests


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


def list_dir(session, path):
    """Haal directory listing op en retourneer children array"""
    encoded = quote(path, safe="")
    url = f"{BASE}{API}/{encoded}"

    params = {
        "children": "true",
        "locality": "false",
        "qos": "false",
        "optional": "false",
    }

    r = session.get(url, params=params, timeout=60)
    r.raise_for_status()
    data = r.json()
    return data.get("children", [])


def walk(session, path):
    """Recursief door directories lopen en alles printen"""
    for entry in list_dir(session, path):
        name = entry["fileName"]
        ftype = entry["fileType"]
        full = path.rstrip("/") + "/" + name
        print(full)
        if ftype == "DIR":
            walk(session, full)


def main():
    host = "dcachetest.grid.surfsara.nl"
    user, password = get_netrc_auth(host)

    # Geen expliciete connection pooling configuratie
    session = requests.Session()
    session.auth = (user, password)

    walk(session, start_path)

    session.close()


if __name__ == "__main__":
    main()
