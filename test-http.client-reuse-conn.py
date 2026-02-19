import os
import base64
import json
from urllib.parse import quote
import http.client
import ssl

BASE_HOST = "dcacheview.grid.surfsara.nl"
BASE_PORT = 22881
API = "/api/v1/namespace"
start_path = "/pnfs/grid.sara.nl/data/users/onno"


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


def make_auth_header(user, password):
    token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


def list_dir(conn, user, password, path):
    """Haal directory listing op via de herbruikbare connection"""
    encoded_path = quote(path, safe="")
    params = "children=true&locality=false&qos=false&optional=false"
    url = f"{API}/{encoded_path}?{params}"

    headers = {
        "Authorization": make_auth_header(user, password),
        "Accept": "application/json"
    }

    conn.request("GET", url, headers=headers)
    resp = conn.getresponse()
    data = resp.read()
    if resp.status != 200:
        raise RuntimeError(f"HTTP error {resp.status}: {data.decode()}")

    return json.loads(data).get("children", [])


def walk(conn, user, password, path):
    """Recursief door directories lopen, hergebruikt dezelfde connection"""
    children = list_dir(conn, user, password, path)
    for entry in children:
        name = entry["fileName"]
        ftype = entry["fileType"]
        full = path.rstrip("/") + "/" + name
        print(full)

        if ftype == "DIR":
            walk(conn, user, password, full)


def main():
    user, password = get_netrc_auth(BASE_HOST)
    context = ssl.create_default_context()
    conn = http.client.HTTPSConnection(BASE_HOST, BASE_PORT, context=context, timeout=60)
    try:
        walk(conn, user, password, start_path)
    finally:
        conn.close()


if __name__ == "__main__":
    main()

