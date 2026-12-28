"""macOS-App-Bundle-Einstiegspunkt fuer SSHCnfgr.app.

Verhalten:
- Start ueber Finder/Dock/Spotlight (`SSHCnfgr`, ohne Argumente): startet direkt die Qt6-GUI.
- Aufruf mit CLI-Argumenten (z. B. `tui`, `import`, `generate`, `--help`): delegiert an die CLI.
- Aufruf ueber einen Symlink namens `sshcnfgr` ohne Argumente: startet wie gewohnt die TUI.
"""

from __future__ import annotations

import sys
from pathlib import Path

from sshcnfgr.cli import cli


def main() -> None:
    # macOS LaunchServices kann bei GUI-Starts ein -psn_0_...-Argument uebergeben.
    filtered_args = [arg for arg in sys.argv[1:] if not arg.startswith("-psn_")]
    sys.argv = [sys.argv[0], *filtered_args]

    invoked_name = Path(sys.argv[0]).name
    if len(sys.argv) == 1 and invoked_name != "sshcnfgr":
        sys.argv.append("gui")
    cli()


if __name__ == "__main__":
    main()
