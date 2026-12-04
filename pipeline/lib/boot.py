"""Every script imports this first: run from the repo root (or LEADS_HOME), whatever folder you call it from."""
import os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(os.environ.get('LEADS_HOME') or ROOT)
for d in ('data/maps', 'data/cache', 'data/out', 'data/csv', 'data/md', 'data/sent'):
    os.makedirs(d, exist_ok=True)
