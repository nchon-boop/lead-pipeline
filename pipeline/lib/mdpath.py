"""Markdown copies of every list go here (set LEADS_MD_DIR to change it)."""
import os
MDDIR = os.environ.get('LEADS_MD_DIR') or 'data/md'
def md_path(name):
    os.makedirs(MDDIR, exist_ok=True)
    return os.path.join(MDDIR, name)
