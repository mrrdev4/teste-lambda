import os
import sys

BASE = os.path.join(os.path.dirname(__file__), '..')
for sub in ('lambda', 'batch'):
    sys.path.insert(0, os.path.abspath(os.path.join(BASE, sub)))
