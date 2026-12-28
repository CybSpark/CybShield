"""Windows entry point: double-click to open the full local inspector."""
import sys
from multiprocessing import freeze_support
from cybshield import main


if __name__ == "__main__":
    freeze_support()
    args = sys.argv[1:]
    sys.exit(main(args or ["serve", "--port", "0"], open_browser=not args))
