"""Legacy launch path; use python -m simulator.interactive_simulator with explicit registry IDs."""

import sys

from simulator.producer import main

if __name__ == "__main__":
    if "--interactive" not in sys.argv:
        sys.argv.append("--interactive")
    main()
