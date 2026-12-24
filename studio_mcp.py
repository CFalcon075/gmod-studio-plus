"""Starts the connection for AI agents. The agent's program starts this file by itself; see README.md."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from studio.mcp_server import main  # noqa: E402

if __name__ == "__main__":
    main()
