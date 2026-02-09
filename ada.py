import os
import sys
import requests
import json
import argparse
import getpass
import base64
import urllib.parse
import subprocess

# Define constants
ADA_VERSION = "master"
CONFIG_FILES = [os.path.expanduser("~/.ada/ada.conf"), "/etc/ada.conf", os.path.join(os.path.dirname(__file__), "etc/ada.conf")]

# Define functions
def get_permissions(file_path):
    # Get permissions of a file
    return os.stat(file_path).st_mode

def view_token(token):
    # View token properties
    if "." in token:
        # JWT token
        payload = token.split(".")[1]
        payload = base64.b64decode(payload).decode("utf-8")
        print(json.loads(payload))
    else:
        # Macaroon token
        print(base64.b64decode(token).decode("utf-8"))

def validate_expiration_timestamp(exp_unix, token_debug_info):
    # Validate expiration timestamp
    if not exp_unix:
        print(f"ERROR: {token_debug_info}")
        return False
    now = int(os.time())
    if now >= exp_unix:
        print(f"ERROR: Token has expired {now - exp_unix} seconds ago.")
        return False
    if now >= exp_unix - 60:
        print(f"ERROR: Token will expire in {exp_unix - now} seconds.")
        return False
    return True

def check_token(token, token_debug_info, command):
    # Check token validity
    if "." in token:
        # JWT token
        payload = token.split(".")[1]
        payload = base64.b64decode(payload).decode("utf-8")
        exp_unix = json.loads(payload).get("exp")
        if not validate_expiration_timestamp(exp_unix, token_debug_info):
            return False
        if command == "stage" and "storage.stage" not in json.loads(payload).get("scope", []):
            print("ERROR: Token does not have storage.stage permission.")
            return False
    else:
        # Macaroon token
        token_decoded = base64.b64decode(token).decode("utf-8")
        exp = json.loads(token_decoded).get("before")
        if not exp:
            print(f"ERROR: {token_debug_info}")
            return False
        exp_unix = int(exp)
        if not validate_expiration_timestamp(exp_unix, token_debug_info):
            return False
        if command == "stage" and "activity:STAGE" not in token_decoded:
            print("ERROR: Token does not have STAGE activity permission.")
            return False
    return True

def setup_dirs():
    # Set up directories
    ada_dir = os.path.expanduser("~/.ada")
    os.makedirs(ada_dir, exist_ok=True)
    os.makedirs(os.path.join(ada_dir, "headers"), exist_ok=True)
    os.makedirs(os.path.join(ada_dir, "channels"), exist_ok=True)

def get_webdav_door(api):
    # Get WebDAV door
    response = requests.get(f"{api}/scripts/config.js")
    if response.status_code == 200:
        config = json.loads(response.text)
        return config.get("dcache-view.endpoints.webdav")
    else:
        return None

def pathtype(path, api):
    # Get path type
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}")
    if response.status_code == 200:
        return response.json().get("fileType")
    else:
        return None

def is_dir(path, api):
    # Check if path is a directory
    path_type = pathtype(path, api)
    return path_type == "DIR"

def get_pnfsid(path, api):
    # Get PNFS ID
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}")
    if response.status_code == 200:
        return response.json().get("pnfsId")
    else:
        return None

def is_online(path, api):
    # Check if path is online
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}?locality=true&qos=true")
    if response.status_code == 200:
        return response.json().get("fileLocality") == "ONLINE"
    else:
        return False

def get_subdirs(path, api):
    # Get subdirectories
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}?children=true")
    if response.status_code == 200:
        return [child.get("fileName") for child in response.json().get("children", []) if child.get("fileType") == "DIR"]
    else:
        return []

def get_files_in_dir(path, api):
    # Get files in directory
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}?children=true")
    if response.status_code == 200:
        return [child.get("fileName") for child in response.json().get("children", []) if child.get("fileType") == "REGULAR"]
    else:
        return []

def get_children(path, api):
    # Get children
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}?children=true")
    if response.status_code == 200:
        return [child.get("fileName") for child in response.json().get("children", [])]
    else:
        return []

def dir_has_items(path, api):
    # Check if directory has items
    return bool(get_children(path, api))

def delete_path(path, recursive, force, api):
    # Delete path
    if recursive and is_dir(path, api):
        for child in get_children(path, api):
            delete_path(f"{path}/{child}", recursive, force, api)
    response = requests.delete(f"{api}/namespace/{urllib.parse.quote(path)}")
    if response.status_code != 200:
        print(f"ERROR: {response.text}")

def get_status_requestid(request_id, api):
    # Get status of request ID
    response = requests.get(f"{api}/bulk-requests/{request_id}")
    if response.status_code == 200:
        return response.json()
    else:
        return None

def delete_requestid(request_id, api):
    # Delete request ID
    response = requests.delete(f"{api}/bulk-requests/{request_id}")
    if response.status_code != 200:
        print(f"ERROR: {response.text}")

def bulk_request(activity, pathlist, recursive, request_id, api):
    # Make bulk request
    data = {
        "activity": activity,
        "target": [f"/{path}" for path in pathlist],
        "expand_directories": "ALL" if recursive else "NONE"
    }
    if request_id:
        data["id"] = request_id
    response = requests.post(f"{api}/bulk-requests", json=data)
    if response.status_code == 201:
        return response.json().get("uid")
    else:
        print(f"ERROR: {response.text}")
        return None

def with_files_in_dir_do(function, path, recursive, api):
    # Execute function on files in directory
    for file in get_files_in_dir(path, api):
        function(f"{path}/{file}", api)
    if recursive:
        for subdir in get_subdirs(path, api):
            with_files_in_dir_do(function, f"{path}/{subdir}", recursive, api)

def get_checksums(path, api):
    # Get checksums
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}?checksum=true")
    if response.status_code == 200:
        return response.json().get("checksums")
    else:
        return None

def get_channel_by_name(channel_name, api):
    # Get channel by name
    response = requests.get(f"{api}/events/channels?client-id={channel_name}")
    if response.status_code == 200:
        return response.json()[0]
    else:
        return None

def get_channels(api):
    # Get channels
    response = requests.get(f"{api}/events/channels")
    if response.status_code == 200:
        return response.json()
    else:
        return []

def channel_subscribe(channel_url, path, recursive, api):
    # Subscribe to channel
    data = {"path": path}
    response = requests.post(f"{channel_url}/subscriptions/inotify", json=data)
    if response.status_code != 200:
        print(f"ERROR: {response.text}")
    if recursive:
        for subdir in get_subdirs(path, api):
            channel_subscribe(channel_url, f"{path}/{subdir}", recursive, api)

def get_subscriptions_by_channel(channel_url):
    # Get subscriptions by channel
    response = requests.get(f"{channel_url}/subscriptions")
    if response.status_code == 200:
        return response.json()
    else:
        return []

def list_subscription(subscription):
    # List subscription
    response = requests.get(subscription)
    if response.status_code == 200:
        return response.json()
    else:
        return None

def get_path_from_subscription(subscription):
    # Get path from subscription
    response = requests.get(subscription)
    if response.status_code == 200:
        return response.json().get("path")
    else:
        return None

def follow_channel(channel_url, path, recursive, api):
    # Follow channel
    subscriptions = get_subscriptions_by_channel(channel_url)
    for subscription in subscriptions:
        print(list_subscription(subscription))
    if recursive:
        for subdir in get_subdirs(path, api):
            channel_subscribe(channel_url, f"{path}/{subdir}", recursive, api)

def list_online_files(path, recursive, api):
    # List online files
    response = requests.get(f"{api}/namespace/{urllib.parse.quote(path)}?children=true&locality=true&qos=true")
    if response.status_code == 200:
        return [child.get("fileName") for child in response.json().get("children", []) if child.get("fileType") == "REGULAR" and child.get("fileLocality") == "ONLINE"]
    else:
        return []

def get_dcache_versions(api):
    # Get dCache versions
    response = requests.get(f"{api}/cells")
    if response.status_code == 200:
        return [cell.get("version") for cell in response.json()]
    else:
        return []

def get_quota(api):
    # Get quota
    response = requests.get(f"{api}/quota/user?user=true")
    if response.status_code == 200:
        return response.json()
    else:
        return None

def to_json(metadata):
    # Convert metadata to JSON
    if not metadata:
        return None
    if isinstance(metadata, dict):
        return json.dumps(metadata)
    elif isinstance(metadata, str):
        try:
            return json.dumps(json.loads(metadata))
        except json.JSONDecodeError:
            # Try to parse as key-value pairs
            pairs = [pair.split("=") for pair in metadata.split(",")]
            return json.dumps(dict(pairs))
    else:
        return None

# Main function
def main():
    parser = argparse.ArgumentParser(description="ADA - Advanced dCache API tool")
    parser.add_argument("--api", help="dCache API URL")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    parser.add_argument("--tokenfile", help="Token file")
    parser.add_argument("--netrc", help="Netrc file")
    parser.add_argument("--proxy", help="Proxy file")
    parser.add_argument("--whoami", action="store_true", help="Show user identity")
    parser.add_argument("--viewtoken", action="store_true", help="View token properties")
    parser.add_argument("--list", help="List directory")
    parser.add_argument("--longlist", help="List directory with details")
    parser.add_argument("--stat", help="Show file status")
    parser.add_argument("--mkdir", help="Create directory")
    parser.add_argument("--mv", help="Move file")
    parser.add_argument("--delete", help="Delete file")
    parser.add_argument("--setlabel", help="Set label")
    parser.add_argument("--rmlabel", help="Remove label")
    parser.add_argument("--lslabel", help="List labels")
    parser.add_argument("--findlabel", help="Find files with label")
    parser.add_argument("--setxattr", help="Set extended attribute")
    parser.add_argument("--lsxattr", help="List extended attributes")
    parser.add_argument("--findxattr", help="Find files with extended attribute")
    parser.add_argument("--rmxattr", help="Remove extended attribute")
    parser.add_argument("--checksum", help="Get checksums")
    parser.add_argument("--stage", help="Stage file")
    parser.add_argument("--unstage", help="Unstage file")
    parser.add_argument("--request-id", help="Request ID")
    parser.add_argument("--stat-request", help="Get request status")
    parser.add_argument("--delete-request", help="Delete request")
    parser.add_argument("--events", help="Subscribe to events")
    parser.add_argument("--report-staged", help="Report staged files")
    parser.add_argument("--channels", help="List channels")
    parser.add_argument("--delete-channel", help="Delete channel")
    parser.add_argument("--space", help="Get space information")
    parser.add_argument("--quota", help="Get quota information")
    args = parser.parse_args()

    # Set up directories
    setup_dirs()

    # Load configuration files
    config = {}
    for config_file in CONFIG_FILES:
        if os.path.exists(config_file):
            with open(config_file, "r") as f:
                config.update(json.load(f))

    # Set up API URL and token
    api = args.api or config.get("api")
    token = args.tokenfile or config.get("token")

    # Check token validity
    if token and not check_token(token, "Token source: --tokenfile", "whoami"):
        print("ERROR: Invalid token")
        return

    # Perform actions
    if args.whoami:
        response = requests.get(f"{api}/user")
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.viewtoken:
        view_token(token)
    elif args.list:
        response = requests.get(f"{api}/namespace/{urllib.parse.quote(args.list)}?children=true")
        if response.status_code == 200:
            print(response.json().get("children"))
        else:
            print(f"ERROR: {response.text}")
    elif args.longlist:
        response = requests.get(f"{api}/namespace/{urllib.parse.quote(args.longlist)}?children=true&locality=true&qos=true")
        if response.status_code == 200:
            print(response.json().get("children"))
        else:
            print(f"ERROR: {response.text}")
    elif args.stat:
        response = requests.get(f"{api}/namespace/{urllib.parse.quote(args.stat)}?children=true&locality=true&qos=true")
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.mkdir:
        response = requests.post(f"{api}/namespace/{urllib.parse.quote(args.mkdir)}", json={"action": "mkdir"})
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.mv:
        response = requests.post(f"{api}/namespace/{urllib.parse.quote(args.mv)}", json={"action": "mv", "destination": args.destination})
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.delete:
        delete_path(args.delete, False, False, api)
    elif args.setlabel:
        response = requests.post(f"{api}/namespace/{urllib.parse.quote(args.setlabel)}", json={"action": "set-label", "label": args.label})
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.rmlabel:
        response = requests.post(f"{api}/namespace/{urllib.parse.quote(args.rmlabel)}", json={"action": "rm-label", "label": args.label})
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.lslabel:
        response = requests.get(f"{api}/namespace/{urllib.parse.quote(args.lslabel)}?labels=true")
        if response.status_code == 200:
            print(response.json().get("labels"))
        else:
            print(f"ERROR: {response.text}")
    elif args.findlabel:
        find_label(args.findlabel, args.regex, False, api)
    elif args.setxattr:
        response = requests.post(f"{api}/namespace/{urllib.parse.quote(args.setxattr)}", json={"action": "set-xattr", "attributes": to_json(args.metadata)})
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.lsxattr:
        response = requests.get(f"{api}/namespace/{urllib.parse.quote(args.lsxattr)}?xattr=true")
        if response.status_code == 200:
            print(response.json().get("extendedAttributes"))
        else:
            print(f"ERROR: {response.text}")
    elif args.findxattr:
        find_xattr(args.findxattr, args.attribute_name, args.regex, False, api)
    elif args.rmxattr:
        response = requests.post(f"{api}/namespace/{urllib.parse.quote(args.rmxattr)}", json={"action": "rm-xattr", "names": [args.attribute_name]})
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.checksum:
        response = requests.get(f"{api}/namespace/{urllib.parse.quote(args.checksum)}?checksum=true")
        if response.status_code == 200:
            print(response.json().get("checksums"))
        else:
            print(f"ERROR: {response.text}")
    elif args.stage:
        bulk_request("PIN", [args.stage], False, None, api)
    elif args.unstage:
        bulk_request("UNPIN", [args.unstage], False, None, api)
    elif args.stat_request:
        response = get_status_requestid(args.request_id, api)
        if response:
            print(response)
        else:
            print(f"ERROR: Request ID {args.request_id} not found")
    elif args.delete_request:
        delete_requestid(args.request_id, api)
    elif args.events:
        channel_url = get_channel_by_name(args.events, api)
        if channel_url:
            follow_channel(channel_url, args.path, False, api)
        else:
            print(f"ERROR: Channel {args.events} not found")
    elif args.report_staged:
        channel_url = get_channel_by_name(args.report_staged, api)
        if channel_url:
            follow_channel(channel_url, args.path, False, api)
        else:
            print(f"ERROR: Channel {args.report_staged} not found")
    elif args.channels:
        response = get_channels(api)
        if response:
            print(response)
        else:
            print(f"ERROR: No channels found")
    elif args.delete_channel:
        channel_url = get_channel_by_name(args.delete_channel, api)
        if channel_url:
            response = requests.delete(channel_url)
            if response.status_code == 200:
                print(f"Channel {args.delete_channel} deleted")
            else:
                print(f"ERROR: {response.text}")
        else:
            print(f"ERROR: Channel {args.delete_channel} not found")
    elif args.space:
        response = requests.get(f"{api}/poolgroups/{args.space}/space")
        if response.status_code == 200:
            print(response.json())
        else:
            print(f"ERROR: {response.text}")
    elif args.quota:
        response = get_quota(api)
        if response:
            print(response)
        else:
            print(f"ERROR: No quota information found")

if __name__ == "__main__":
    main()