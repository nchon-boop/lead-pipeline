"""Master-franchise exception (added on top of the chain rule).

Chains and centrally billed franchises are still scored out. The exception: brands where a master franchisee
oversees independent offices that pick their own tools. One master deal can open a whole country.
Starter list from research, unverified: edit it as you confirm brands."""
import re

MASTER = re.compile(r'\b(re/?max|century ?21|coldwell banker|keller williams|sotheby|realty one|\bera\b inmobiliaria|'
                    r'school of rock|maple bear|tutor doctor|mathnasium|the little gym|gymboree|aqua-?tots|'
                    r'club pilates|orangetheory|9round|snap fitness)\b', re.I)

def independent_office(name):
    """True for an office of a master-franchise brand: keep it, don't score it out as a chain."""
    return bool(MASTER.search(name or ''))
