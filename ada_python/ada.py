#!/usr/bin/env python3

"""
ADA - Advanced dCache API tool to manage data stored in dCache.

This is a Python rewrite of the original bash script.
"""

import os
import sys
import json
import argparse
import base64
import re
import time
import subprocess
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from datetime import datetime
import urllib.parse
import http.client
import ssl

# Constants
ADA_VERSION = "master"
DEFAULT_CONFIG_FILES = [
    "~/.ada/ada.conf",
    "/etc/ada.conf",
    "etc/ada.conf"
]

class AdaError(Exception):
    """Base exception for ADA errors."""
    pass

class Config:
    """Handle configuration loading and management."""
    
    def __init__(self):
        self.api = None
        self.debug = False
        self.igtf = True
        self.channel_timeout = 3600
        self.auth_method = None
        self.auth_file = None
        self.token = None
        self.token_debug_info = None
        
    def load_from_files(self):
        """Load configuration from config files."""
        for config_file in DEFAULT_CONFIG_FILES:
            config_path = Path(config_file).expanduser()
            if config_path.exists():
                self._load_config_file(config_path)
    
    def _load_config_file(self, config_path: Path):
        """Load a single config file."""
        # Check permissions
        if os.access(config_path, os.W_OK) and config_path.stat().st_mode & 0o002:
            raise AdaError(f"Config file '{config_path}' is world writable. This is a security risk.")
        
        # Simple parsing - would need to be enhanced for full bash-like config
        with open(config_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    if '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        
                        if key == 'api':
                            self.api = value
                        elif key == 'debug':
                            self.debug = value.lower() == 'true'
                        elif key == 'igtf':
                            self.igtf = value.lower() == 'true'
                        elif key == 'channel_timeout':
                            self.channel_timeout = int(value)
    
    def load_from_environment(self):
        """Load configuration from environment variables."""
        if os.getenv('ada_channel_timeout'):
            self.channel_timeout = int(os.getenv('ada_channel_timeout'))
        if os.getenv('ada_debug'):
            self.debug = os.getenv('ada_debug').lower() == 'true'
        if os.getenv('ada_api'):
            self.api = os.getenv('ada_api')
        if os.getenv('ada_igtf'):
            self.igtf = os.getenv('ada_igtf').lower() == 'true'
        if os.getenv('ada_netrcfile'):
            self.auth_method = 'netrc'
            self.auth_file = os.getenv('ada_netrcfile')
        if os.getenv('ada_tokenfile'):
            self.auth_method = 'tokenfile'
            self.auth_file = os.getenv('ada_tokenfile')
            self.token_debug_info = f"Token source: $ada_tokenfile={os.getenv('ada_tokenfile')}"
        if os.getenv('BEARER_TOKEN'):
            self.auth_method = 'token'
            self.token = os.getenv('BEARER_TOKEN')
            self.token_debug_info = "Token source: $BEARER_TOKEN"

class APIClient:
    """Handle API communication with dCache."""
    
    def __init__(self, config: Config):
        self.config = config
        self.base_url = config.api
        self.debug = config.debug
        self.auth_headers = self._get_auth_headers()
    
    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers based on config."""
        headers = {
            'Accept': 'application/json'
        }
        
        if self.config.auth_method in ['token', 'tokenfile']:
            if self.config.token:
                headers['Authorization'] = f"Bearer {self.config.token}"
            elif self.config.auth_file:
                # Read token from file
                with open(self.config.auth_file, 'r') as f:
                    token = f.read().strip()
                headers['Authorization'] = f"Bearer {token}"
        
        return headers
    
    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None, params: Optional[Dict] = None) -> Dict:
        """Make an HTTP request to the dCache API."""
        url = f"{self.base_url}/{endpoint}"
        
        if self.debug:
            print(f"Making {method} request to {url}", file=sys.stderr)
            if data:
                print(f"Data: {json.dumps(data, indent=2)}", file=sys.stderr)
        
        # Use urllib for simplicity - in production you might want requests library
        headers = self.auth_headers.copy()
        if data:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(data).encode('utf-8')
        
        # Parse URL
        parsed_url = urllib.parse.urlparse(url)
        
        # Create connection
        conn = http.client.HTTPSConnection(parsed_url.netloc)
        
        # Add query parameters if any
        if params:
            query_string = urllib.parse.urlencode(params)
            path = f"{parsed_url.path}?{query_string}"
        else:
            path = parsed_url.path
        
        try:
            conn.request(method, path, body=data, headers=headers)
            response = conn.getresponse()
            
            if response.status >= 400:
                error_msg = f"API request failed with status {response.status}"
                if self.debug:
                    error_msg += f": {response.read().decode('utf-8')}"
                raise AdaError(error_msg)
            
            result = response.read().decode('utf-8')
            
            if self.debug:
                print(f"Response: {result}", file=sys.stderr)
            
            try:
                return json.loads(result)
            except json.JSONDecodeError:
                return result
        finally:
            conn.close()
    
    def get_user_info(self) -> Dict:
        """Get user information from dCache."""
        return self._make_request('GET', 'user')
    
    def get_namespace(self, path: str, **params) -> Dict:
        """Get namespace information for a path."""
        encoded_path = urllib.parse.quote(path, safe='')
        return self._make_request('GET', f'namespace/{encoded_path}', params=params)
    
    def list_directory(self, path: str) -> List[Dict]:
        """List contents of a directory."""
        result = self.get_namespace(path, children=True)
        return result.get('children', [])
    
    def create_directory(self, path: str) -> str:
        """Create a directory."""
        parent = str(Path(path).parent)
        name = Path(path).name
        
        encoded_parent = urllib.parse.quote(parent, safe='')
        data = {
            "action": "mkdir",
            "name": name
        }
        
        result = self._make_request('POST', f'namespace/{encoded_parent}', data=data)
        return result.get('status', 'unknown')
    
    def move_file(self, source: str, destination: str) -> str:
        """Move/rename a file or directory."""
        encoded_source = urllib.parse.quote(source, safe='')
        data = {
            "action": "mv",
            "destination": destination
        }
        
        result = self._make_request('POST', f'namespace/{encoded_source}', data=data)
        return result.get('status', 'unknown')
    
    def delete_path(self, path: str) -> str:
        """Delete a file or directory."""
        encoded_path = urllib.parse.quote(path, safe='')
        result = self._make_request('DELETE', f'namespace/{encoded_path}')
        return result.get('status', 'unknown')

    def get_stat(self, path: str) -> Dict:
        """Get detailed statistics for a file or directory."""
        encoded_path = urllib.parse.quote(path, safe='')
        params = {
            'children': 'true',
            'locality': 'true', 
            'locations': 'true',
            'qos': 'true',
            'xattr': 'true',
            'labels': 'true',
            'checksum': 'true',
            'optional': 'true'
        }
        return self._make_request('GET', f'namespace/{encoded_path}', params=params)

    def get_longlist(self, path: str) -> Dict:
        """Get long listing information for a file or directory."""
        encoded_path = urllib.parse.quote(path, safe='')
        params = {
            'children': 'true',
            'locality': 'true',
            'qos': 'true'
        }
        return self._make_request('GET', f'namespace/{encoded_path}', params=params)

class AdaCLI:
    """Main CLI interface for ADA."""
    
    def __init__(self):
        self.config = Config()
        self.api_client = None
    
    def parse_args(self, args: List[str]):
        """Parse command line arguments."""
        parser = argparse.ArgumentParser(
            description='ADA - Advanced dCache API tool to manage your data in dCache',
            formatter_class=argparse.RawDescriptionHelpFormatter
        )
        
        # General options
        parser.add_argument('--api', help='The dCache API URL to talk to.')
        parser.add_argument('--debug', action='store_true', help='Show what is going on.')
        parser.add_argument('--igtf', choices=['true', 'false'], help='Whether the API uses an IGTF compatible certificate.')
        
        # Authentication options
        auth_group = parser.add_mutually_exclusive_group()
        auth_group.add_argument('--tokenfile', help='Authenticate with the token in this file.')
        auth_group.add_argument('--netrc', nargs='?', const='~/.netrc', help='Authenticate with a curl netrc file.')
        auth_group.add_argument('--proxy', nargs='?', help='Authenticate with a Grid proxy.')
        
        # Commands
        commands = parser.add_subparsers(dest='command', help='Available commands')
        
        # Whoami command
        commands.add_parser('whoami', help='Show how dCache identifies you.')
        
        # List command
        list_parser = commands.add_parser('list', help='List a directory.')
        list_parser.add_argument('directory', help='Directory to list')
        
        # Mkdir command
        mkdir_parser = commands.add_parser('mkdir', help='Create a directory.')
        mkdir_parser.add_argument('directory', help='Directory to create')
        mkdir_parser.add_argument('--recursive', action='store_true', help='Create parent directories as needed.')
        
        # Mv command
        mv_parser = commands.add_parser('mv', help='Move/rename a file or directory.')
        mv_parser.add_argument('source', help='Source file or directory')
        mv_parser.add_argument('destination', help='Destination path')
        
        # Delete command
        delete_parser = commands.add_parser('delete', help='Delete a file or directory.')
        delete_parser.add_argument('path', help='File or directory to delete')
        delete_parser.add_argument('--recursive', action='store_true', help='Delete recursively.')
        delete_parser.add_argument('--force', action='store_true', help='Force deletion without confirmation.')
        
        # Stat command
        stat_parser = commands.add_parser('stat', help='Show detailed information about a file or directory.')
        stat_parser.add_argument('path', help='File or directory to show statistics for')
        
        # Longlist command
        longlist_parser = commands.add_parser('longlist', help='List a file or directory with details.')
        longlist_parser.add_argument('path', help='File or directory to list with details')
        longlist_parser.add_argument('--from-file', help='Read paths from a file')
        
        # Viewtoken command
        commands.add_parser('viewtoken', help='View all properties of the provided bearer token.')
        
        # Label commands
        setlabel_parser = commands.add_parser('setlabel', help='Set a label on a file.')
        setlabel_parser.add_argument('path', help='File to set label on')
        setlabel_parser.add_argument('label', help='Label to set')
        
        rmlabel_parser = commands.add_parser('rmlabel', help='Remove a label from a file.')
        rmlabel_parser.add_argument('path', help='File to remove label from')
        rmlabel_parser.add_argument('label', nargs='?', help='Label to remove (or --all to remove all labels)')
        
        lslabel_parser = commands.add_parser('lslabel', help='List labels on a file.')
        lslabel_parser.add_argument('path', help='File to list labels for')
        lslabel_parser.add_argument('label', nargs='?', help='Specific label to check')
        
        # Extended attribute commands
        setxattr_parser = commands.add_parser('setxattr', help='Set extended attributes on a file.')
        setxattr_parser.add_argument('path', help='File to set attributes on')
        setxattr_parser.add_argument('file', nargs='?', help='File containing attributes (or - for stdin)')
        
        rmxattr_parser = commands.add_parser('rmxattr', help='Remove extended attributes from a file.')
        rmxattr_parser.add_argument('path', help='File to remove attributes from')
        rmxattr_parser.add_argument('attribute', nargs='?', help='Attribute name to remove (or --all to remove all)')
        
        lsxattr_parser = commands.add_parser('lsxattr', help='List extended attributes on a file.')
        lsxattr_parser.add_argument('path', help='File to list attributes for')
        lsxattr_parser.add_argument('attribute', nargs='?', help='Specific attribute to show')
        
        # Version command
        commands.add_parser('version', help='Show version number.')
        
        return parser.parse_args(args)
    
    def setup(self):
        """Setup configuration and API client."""
        # Load configuration
        self.config.load_from_files()
        self.config.load_from_environment()
        
        # Apply command line overrides
        if self.args.api:
            self.config.api = self.args.api
        if self.args.debug:
            self.config.debug = True
        if self.args.igtf:
            self.config.igtf = self.args.igtf.lower() == 'true'
        
        # Set authentication method
        if self.args.tokenfile:
            self.config.auth_method = 'tokenfile'
            self.config.auth_file = self.args.tokenfile
            self.config.token_debug_info = f"Token source: --tokenfile {self.args.tokenfile}"
        elif self.args.netrc:
            self.config.auth_method = 'netrc'
            self.config.auth_file = self.args.netrc if self.args.netrc != '~/.netrc' else str(Path.home() / '.netrc')
        elif self.args.proxy:
            self.config.auth_method = 'proxy'
            self.config.auth_file = self.args.proxy if self.args.proxy else f"/tmp/x509up_u{os.getuid()}"
        
        # Initialize API client
        if not self.config.api:
            raise AdaError("No API specified. Use --api <api> or specify a default API in a configuration file.")
        
        self.api_client = APIClient(self.config)
    
    def run(self, args: List[str]):
        """Run the ADA command."""
        self.args = self.parse_args(args)
        
        # Handle special commands that don't need API setup
        if self.args.command == 'version':
            print(ADA_VERSION)
            return 0
        
        try:
            self.setup()
            return self.execute_command()
        except AdaError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1
        except Exception as e:
            if self.config.debug:
                print(f"Unexpected error: {e}", file=sys.stderr)
                import traceback
                traceback.print_exc()
            else:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
    
    def execute_command(self) -> int:
        """Execute the specified command."""
        if self.args.command == 'whoami':
            return self.whoami()
        elif self.args.command == 'list':
            return self.list_directory()
        elif self.args.command == 'mkdir':
            return self.make_directory()
        elif self.args.command == 'mv':
            return self.move_file()
        elif self.args.command == 'delete':
            return self.delete_path()
        elif self.args.command == 'stat':
            return self.show_stat()
        elif self.args.command == 'longlist':
            return self.long_list()
        elif self.args.command == 'viewtoken':
            return self.view_token()
        elif self.args.command == 'setlabel':
            return self.set_label()
        elif self.args.command == 'rmlabel':
            return self.remove_label()
        elif self.args.command == 'lslabel':
            return self.list_labels()
        elif self.args.command == 'setxattr':
            return self.set_xattr()
        elif self.args.command == 'rmxattr':
            return self.remove_xattr()
        elif self.args.command == 'lsxattr':
            return self.list_xattr()
        else:
            raise AdaError(f"Command '{self.args.command}' not implemented yet.")
    
    def whoami(self) -> int:
        """Show user information."""
        user_info = self.api_client.get_user_info()
        print(json.dumps(user_info, indent=2))
        return 0
    
    def list_directory(self) -> int:
        """List directory contents."""
        items = self.api_client.list_directory(self.args.directory)
        for item in items:
            name = item.get('fileName', '')
            file_type = item.get('fileType', 'UNKNOWN')
            
            # Format output similar to original
            if file_type == 'DIR':
                print(f"{name}/")
            elif file_type == 'REGULAR':
                print(name)
            elif file_type == 'LINK':
                print(f"{name}§")
        return 0
    
    def make_directory(self) -> int:
        """Create a directory."""
        if self.args.recursive:
            # Create parent directories if needed
            path = Path(self.args.directory)
            parent = path.parent
            
            if parent != Path('/'):
                # Check if parent exists, create if not
                try:
                    self.api_client.get_namespace(str(parent))
                except AdaError:
                    # Parent doesn't exist, create it recursively
                    # This is a simplified approach - the original has a counter limit
                    self._create_directory_recursive(str(parent))
        
        status = self.api_client.create_directory(self.args.directory)
        print(status)
        return 0
    
    def _create_directory_recursive(self, path: str):
        """Recursively create directories."""
        parent = str(Path(path).parent)
        
        if parent != Path('/'):
            try:
                self.api_client.get_namespace(parent)
            except AdaError:
                self._create_directory_recursive(parent)
        
        self.api_client.create_directory(path)
    
    def move_file(self) -> int:
        """Move/rename a file or directory."""
        status = self.api_client.move_file(self.args.source, self.args.destination)
        print(status)
        return 0
    
    def delete_path(self) -> int:
        """Delete a file or directory."""
        if not self.args.force and self.args.recursive:
            # Ask for confirmation (simplified)
            response = input(f"Delete {self.args.path}? (y/N) ")
            if response.lower() != 'y':
                print("Deletion cancelled.")
                return 0
        
        status = self.api_client.delete_path(self.args.path)
        print(status)
        return 0

    def show_stat(self) -> int:
        """Show detailed statistics for a file or directory."""
        stat_info = self.api_client.get_stat(self.args.path)
        print(json.dumps(stat_info, indent=2))
        return 0

    def long_list(self) -> int:
        """List a file or directory with details."""
        if self.args.from_file:
            # Read paths from file
            try:
                with open(self.args.from_file, 'r') as f:
                    paths = [line.strip() for line in f if line.strip()]
            except FileNotFoundError:
                raise AdaError(f"File '{self.args.from_file}' not found.")
        else:
            paths = [self.args.path]
        
        for path in paths:
            self._long_list_single_path(path)
        
        return 0

    def _long_list_single_path(self, path: str):
        """Long list a single path."""
        # First, get the path type
        try:
            stat_info = self.api_client.get_longlist(path)
        except AdaError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return
        
        file_type = stat_info.get('fileType', 'UNKNOWN')
        
        if file_type == 'DIR':
            # Directory - list children
            children = stat_info.get('children', [])
            for child in children:
                self._format_long_list_item(child)
        elif file_type in ['REGULAR', 'LINK']:
            # Single file - show its details
            self._format_long_list_item(stat_info)
        else:
            print(f"Unknown file type: {file_type}", file=sys.stderr)

    def _format_long_list_item(self, item: Dict):
        """Format a single item for long listing."""
        name = item.get('fileName', '')
        file_type = item.get('fileType', 'UNKNOWN')
        size = item.get('size', '-')
        mtime = item.get('mtime', 0)
        
        # Convert mtime from milliseconds to seconds and format
        if mtime:
            try:
                mtime_str = datetime.fromtimestamp(mtime / 1000).strftime('%Y-%m-%d %H:%M UTC')
            except:
                mtime_str = "-"
        else:
            mtime_str = "-"
        
        # Get QoS information
        current_qos = item.get('currentQos', '')
        target_qos = item.get('targetQos', '')
        if target_qos:
            qos_str = f"{current_qos}→{target_qos}"
        else:
            qos_str = current_qos
        
        # Get locality
        locality = item.get('fileLocality', '')
        
        # Format the output similar to the original
        if file_type == 'DIR':
            print(f"{name}/\t{size}\t{mtime_str}\t{qos_str}\t{locality}")
        elif file_type == 'REGULAR':
            print(f"{name}\t{size}\t{mtime_str}\t{qos_str}\t{locality}")
        elif file_type == 'LINK':
            print(f"{name}§\t{size}\t{mtime_str}\t{qos_str}\t{locality}")
        else:
            print(f"{name}\t{size}\t{mtime_str}\t{qos_str}\t{locality}")

    def view_token(self) -> int:
        """View all properties of the provided bearer token."""
        # Check if we have a token
        if not self.config.token and not self.config.auth_file:
            raise AdaError("Command 'viewtoken' requires a token, but no token was found.")
        
        # Get the token
        token = self.config.token
        if not token and self.config.auth_file:
            try:
                with open(self.config.auth_file, 'r') as f:
                    token = f.read().strip()
            except FileNotFoundError:
                raise AdaError(f"Token file '{self.config.auth_file}' not found.")
        
        # Show token source info
        if self.config.token_debug_info:
            print(self.config.token_debug_info)
        
        # Determine token type and decode
        if self._is_jwt_token(token):
            # JWT/OIDC token
            return self._view_jwt_token(token)
        else:
            # Probably a Macaroon
            return self._view_macaroon_token(token)

    def _is_jwt_token(self, token: str) -> bool:
        """Check if token looks like a JWT token."""
        # JWT tokens typically have 3 parts separated by dots
        parts = token.split('.')
        return len(parts) == 3 and all(part.strip() for part in parts)

    def _view_jwt_token(self, token: str) -> int:
        """View JWT/OIDC token properties."""
        try:
            # Split token and decode payload
            parts = token.split('.')
            if len(parts) != 3:
                print("Invalid JWT token format")
                return 1
            
            # Decode the payload (second part)
            payload_b64 = parts[1]
            # Add padding if needed
            payload_b64 += '=' * (4 - len(payload_b64) % 4)
            
            try:
                payload_json = base64.b64decode(payload_b64).decode('utf-8')
                payload = json.loads(payload_json)
                
                # Convert timestamp fields to human readable format
                for field in ['exp', 'nbf', 'iat']:
                    if field in payload and isinstance(payload[field], (int, float)):
                        try:
                            payload[field] = datetime.fromtimestamp(payload[field]).strftime('%Y-%m-%d %H:%M:%S UTC')
                        except:
                            pass
                
                print(json.dumps(payload, indent=2))
                return 0
                
            except (base64.binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as e:
                print(f"Error decoding JWT token: {e}")
                return 1
                
        except Exception as e:
            print(f"Error processing JWT token: {e}")
            return 1

    def _view_macaroon_token(self, token: str) -> int:
        """View Macaroon token properties."""
        try:
            # Macaroons are typically base64 encoded
            try:
                decoded_bytes = base64.b64decode(token)
                # Macaroons start with a version byte and have a specific format
                if decoded_bytes and len(decoded_bytes) > 0:
                    # Skip the version byte and parse the rest
                    macaroon_data = decoded_bytes[1:]
                    # For now, just show the decoded bytes as a preview
                    print(f"Macaroon token (base64 decoded preview):")
                    print(f"Length: {len(decoded_bytes)} bytes")
                    print(f"First 100 bytes: {decoded_bytes[:100]}")
                    return 0
                else:
                    print("Invalid macaroon format")
                    return 1
            except base64.binascii.Error:
                # Not base64 encoded, show as plain text
                print(f"Token (plain): {token[:100]}...")
                return 0
        except Exception as e:
            print(f"Error processing macaroon token: {e}")
            return 1

    def set_label(self) -> int:
        """Set a label on a file."""
        # Check if label is --all (which would be an error)
        if self.args.label == '--all':
            raise AdaError("You specified '--all' with command setlabel; did you want to do 'rmlabel --all'?")
        
        status = self.api_client.set_label(self.args.path, self.args.label)
        print(status)
        return 0

    def remove_label(self) -> int:
        """Remove a label from a file."""
        label = self.args.label
        
        if label == '--all':
            # Remove all labels
            status = self.api_client.remove_label(self.args.path, None)
        elif label:
            # Remove specific label
            status = self.api_client.remove_label(self.args.path, label)
        else:
            raise AdaError("Command 'rmlabel' requires a label or --all.")
        
        print(status)
        return 0

    def list_labels(self) -> int:
        """List labels on a file."""
        specific_label = self.args.label
        
        try:
            labels = self.api_client.list_labels(self.args.path, specific_label)
            for label in labels:
                print(label)
            return 0
        except AdaError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1

    def set_xattr(self) -> int:
        """Set extended attributes on a file."""
        # Read attributes from file or stdin
        attributes = {}
        
        if self.args.file:
            if self.args.file == '-':
                # Read from stdin
                print("Reading attributes from stdin. Terminate with ctrl+d.")
                try:
                    attributes_json = sys.stdin.read()
                    attributes = json.loads(attributes_json)
                except json.JSONDecodeError as e:
                    raise AdaError(f"Invalid JSON: {e}")
                except Exception as e:
                    raise AdaError(f"Error reading from stdin: {e}")
            else:
                # Read from file
                try:
                    with open(self.args.file, 'r') as f:
                        attributes_json = f.read()
                        attributes = json.loads(attributes_json)
                except FileNotFoundError:
                    raise AdaError(f"File '{self.args.file}' not found.")
                except json.JSONDecodeError as e:
                    raise AdaError(f"Invalid JSON in file '{self.args.file}': {e}")
        else:
            # No file specified, read from stdin
            print("No file containing attributes specified. Will read attributes from stdin. Terminate with ctrl+d.")
            try:
                attributes_json = sys.stdin.read()
                attributes = json.loads(attributes_json)
            except json.JSONDecodeError as e:
                raise AdaError(f"Invalid JSON: {e}")
            except Exception as e:
                raise AdaError(f"Error reading from stdin: {e}")
        
        status = self.api_client.set_xattr(self.args.path, attributes)
        print(status)
        return 0

    def remove_xattr(self) -> int:
        """Remove extended attributes from a file."""
        attribute_name = self.args.attribute
        
        if attribute_name == '--all':
            # Remove all attributes
            status = self.api_client.remove_xattr(self.args.path, '--all')
        elif attribute_name:
            # Remove specific attribute
            status = self.api_client.remove_xattr(self.args.path, attribute_name)
        else:
            raise AdaError("Attribute name or --all is required for rmxattr.")
        
        print(status)
        return 0

    def list_xattr(self) -> int:
        """List extended attributes on a file."""
        attribute_name = self.args.attribute
        
        try:
            attributes = self.api_client.list_xattr(self.args.path, attribute_name)
            print(json.dumps(attributes, indent=2))
            return 0
        except AdaError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1



def main():
    """Main entry point."""
    cli = AdaCLI()
    return cli.run(sys.argv[1:])

if __name__ == '__main__':
    sys.exit(main())
