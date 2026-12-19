import os
import sys

# use a throwaway in-memory db for tests
os.environ["DB_PATH"] = ":memory:"
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
