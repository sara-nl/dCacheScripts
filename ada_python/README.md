# ADA Python Version

This is a Python rewrite of the original ADA (Advanced dCache API tool) bash script.

## Features Implemented

This initial Python version implements the following commands:

- `whoami` - Show user information
- `list` - List directory contents
- `mkdir` - Create directories (with recursive option)
- `mv` - Move/rename files and directories
- `delete` - Delete files and directories
- `version` - Show version information

## Requirements

- Python 3.6+
- Standard library modules only (no external dependencies)

## Installation

No special installation is required. Just ensure the script is executable:

```bash
chmod +x ada.py
```

## Usage

The Python version maintains compatibility with the original bash script's command-line interface:

```bash
# Show help
./ada.py --help

# Show version
./ada.py version

# List directory contents
./ada.py --api https://your-dcache-api.example.com/api/v1 list /path/to/directory

# Create a directory
./ada.py --api https://your-dcache-api.example.com/api/v1 mkdir /path/to/newdir

# Create directory recursively
./ada.py --api https://your-dcache-api.example.com/api/v1 mkdir --recursive /path/to/newdir

# Move/rename
./ada.py --api https://your-dcache-api.example.com/api/v1 mv /source /destination

# Delete
./ada.py --api https://your-dcache-api.example.com/api/v1 delete /path/to/file
```

## Authentication

The Python version supports the same authentication methods as the original:

- Token file: `--tokenfile <file>`
- Netrc file: `--netrc [file]`
- Proxy: `--proxy [file]`

## Configuration

Configuration files are supported in the same locations as the original:

- `~/.ada/ada.conf`
- `/etc/ada.conf`
- `etc/ada.conf` (relative to script directory)

## Differences from Original

1. **Simplified Error Handling**: The Python version has more structured error handling.

2. **No External Dependencies**: Uses only Python standard library (urllib instead of curl).

3. **Partial Implementation**: Not all commands from the original bash script are implemented yet.

4. **Type Hints**: Uses Python type hints for better code maintainability.

## Future Work

Additional commands to implement:

- Label management (setlabel, rmlabel, lslabel, findlabel)
- Extended attributes (setxattr, lsxattr, rmxattr, findxattr)
- Checksum operations
- Stage/unstage operations
- Event monitoring
- Quota and space information
- Channel management

## Development

To extend this implementation:

1. Add new methods to the `APIClient` class for new API endpoints
2. Add new command parsers in the `parse_args` method
3. Implement the command logic in the `AdaCLI` class
4. Add error handling as needed

## Testing

The script includes basic error handling and debugging output (with `--debug` flag).

## License

Same license as the original ADA project.