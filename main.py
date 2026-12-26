#!/usr/bin/env python3
"""Entry point for gofilen."""

import sys
from gofilen_pkg.config import Config
from gofilen_pkg.tui.app import run


def main():
    """Main entry point."""
    try:
        config = Config.from_args()
        run(config)
    except Exception as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
