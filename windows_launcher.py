"""Windows entry point: double-click to open the full local inspector."""
import sys
from cybshield import main


if __name__ == "__main__":
    args = sys.argv[1:]
    sys.exit(main(args or ["serve"], open_browser=not args))
