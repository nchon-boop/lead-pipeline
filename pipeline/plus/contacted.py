"""Everyone already contacted: email lists in data/sent/ and WhatsApp lists in data/whatsapp-sent/.
Any new list is checked against both, by phone, email, website and similar name (match.py)."""
import csv, glob
from plus.match import Index

def load():
    ix = Index()
    for f in glob.glob('data/sent/**/*.csv', recursive=True) + glob.glob('data/whatsapp-sent/**/*.csv', recursive=True):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')): ix.add(r, f)
    return ix
