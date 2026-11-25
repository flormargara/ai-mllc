import sys
from pathlib import Path

# The lint modules sit beside the tests; make them importable regardless of
# how pytest is invoked.
sys.path.insert(0, str(Path(__file__).resolve().parent))
