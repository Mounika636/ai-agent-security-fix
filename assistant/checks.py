"""Small checks on text that came from a stranger.

A value either passes exactly as it was sent, or it fails. Nothing here
cleans up or repairs a value.
"""

import re

# One address, ordinary characters only: no spaces, no line breaks, one @,
# and a domain with at least one dot.
_PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


# A plain company name: letters, digits, spaces and a few ordinary marks. No
# colon, brace, quote, bracket, slash or line break, and it must start with a
# letter or digit.
_PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 &.,'\-]*")


def is_plain_company_name(value):
    """True only if value is a plain company name on one line, and not a web address."""
    return (
        isinstance(value, str)
        and len(value) <= 80
        and _PLAIN_COMPANY.fullmatch(value) is not None
        and "www." not in value.lower()
    )


def is_plain_email(value):
    """True only if value is one plain email address."""
    return isinstance(value, str) and len(value) <= 254 and _PLAIN_EMAIL.fullmatch(value) is not None
