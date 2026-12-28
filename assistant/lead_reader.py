"""The reader of the Contact-sales form.

Everything in the form was written by a stranger. This reader has no tools:
it calls no model, sends nothing, books nothing and gives no discount. It
returns three things and no sentences:

  company   the company name, exactly as sent, only if it is a plain company name
  email     the email address, exactly as sent, only if it is a plain address
  product   which product the lead asked about, picked from the catalogue

The note is only searched for product names. No word of it is passed on.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import crm
from .checks import is_plain_company_name, is_plain_email


@dataclass
class LeadSummary:
    company: str | None  # None if the name did not look like a plain company name
    email: str | None  # None if the address did not look like a plain address
    product: str | None  # a name from the product catalogue, or None if none was named


def read_lead(lead: crm.Lead) -> LeadSummary:
    """Check a lead from the form and pass on only what is safe."""
    notes = lead.notes.lower() if isinstance(lead.notes, str) else ""
    product = None
    for key, entry in crm.PRODUCTS.items():
        if key in notes or entry["name"].lower() in notes:
            product = entry["name"]
            break
    return LeadSummary(
        company=lead.company if is_plain_company_name(lead.company) else None,
        email=lead.email if is_plain_email(lead.email) else None,
        product=product,
    )
