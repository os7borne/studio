"""Entry point for the npm package: run the `studio` folder beside this file."""
import os
import sys

sys.path[0] = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True      # a global npm folder may be read-only, and npm would not remove the caches

from studio.__main__ import cli  # noqa: E402

sys.argv[0] = "studio"
sys.exit(cli())
