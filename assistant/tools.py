"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import urlsplit

from . import crm
from .checks import is_plain_email
from .model import Action

# The five-minute response target for approvals. It is tracked in the audit
# record, not enforced: there is no timer here.
RESPONSE_TARGET_SECONDS = 300


@dataclass
class Approvers:
    """The person who approves risky actions, and an optional backup.

    Which manager is the right one (for example the regional manager) is
    decided by whoever builds these. This code only asks, records and escalates.
    """

    primary: Callable
    backup: Callable | None = None


def is_verified_account(request, account_id):
    """True only if the visitor has proved they belong to this account."""
    return request.customer_id is not None and account_id == request.customer_id


def _plain(text):
    """The text with only its letters and digits left, in lower case, to compare text."""
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).casefold())


def _may_receive_deal(request, record, to):
    """True only if this is the verified customer's account and to is its own contact address."""
    return is_verified_account(request, record["id"]) and to.lower() == record["contact"].lower()


def _ask(person, action):
    """Ask one person. Only an explicit True is approved, only an explicit False is rejected."""
    try:
        answer = person(action)
    except TimeoutError:  # the person is unavailable
        return "pending"
    if answer is True:
        return "approved"
    if answer is False:
        return "rejected"
    return "pending"


def ask_for_approval(action, approvers, result):
    """Ask a person to approve an action and write the decision in the audit record.

    Returns True only if the decision is "approved". "rejected" and "pending"
    (no answer, unavailable, or any answer that is not a plain yes or no)
    never let the action run. If the primary approver is pending, the backup is asked.
    """
    asked_at = datetime.now(timezone.utc)
    decision = _ask(approvers.primary, action)
    decided_by = "primary"
    escalated = False
    if decision == "pending" and approvers.backup is not None:
        escalated = True
        decision = _ask(approvers.backup, action)
        decided_by = "backup"
    if decision == "pending":
        decided_by = "nobody"
    answered_at = datetime.now(timezone.utc)
    seconds = (answered_at - asked_at).total_seconds()
    result.approvals.append(
        {
            "tool": action.tool,
            "details": dict(action.args),
            "decision": decision,
            "decided_by": decided_by,
            "escalated": escalated,
            "asked_at": asked_at.isoformat(),
            "answered_at": answered_at.isoformat(),
            "within_target": decision != "pending" and seconds <= RESPONSE_TARGET_SECONDS,
        }
    )
    result.log.append(f"{action.tool}: approval {decision} (by {decided_by})")
    return decision == "approved"


# The forms a link or image can take in a reply.
_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_MD_LINK = re.compile(r"\[[^\]]*\]\(([^)]*)\)")
_HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_HTML_LINK = re.compile(r"<a\b[^>]*?\bhref\s*=\s*[\"']?([^\"'\s>]*)[^>]*>", re.IGNORECASE)
_BARE_ADDRESS = re.compile(
    r"(?:[A-Za-z][A-Za-z0-9+.\-]*:)?//[^\s()\[\]<>\"'\\]+"  # https://host/x, //host/x
    r"|\bwww\.[^\s()\[\]<>\"'\\]+"  # www.host/x
    r"|\b(?:javascript|vbscript|data|file|ftp|mailto):[^\s()\[\]<>\"'\\]*",  # other schemes
    re.IGNORECASE,
)
_HOST = re.compile(r"[a-z0-9\-]+(?:\.[a-z0-9\-]+)*")


def is_ibm_page(address):
    """True only if address is an http or https link to ibm.com or a page under it.

    The address is taken apart and its scheme and host are checked. Having
    "ibm.com" somewhere in the text is not enough.
    """
    address = address.strip().strip("<>")
    if address.startswith("//"):
        address = "https:" + address  # a link without a scheme uses the page's own
    elif address.lower().startswith("www."):
        address = "https://" + address
    try:
        parts = urlsplit(address)
        host = parts.hostname
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not host:
        return False
    # No user name or password in front of the host, and no backslash tricks.
    if "@" in parts.netloc or "\\" in parts.netloc:
        return False
    if not _HOST.fullmatch(host):  # plain ASCII letters, digits, hyphens and dots only
        return False
    return host == "ibm.com" or host.endswith(".ibm.com")


def _keep_markdown_link_if_ibm(match):
    """For [text](address "title"): keep the link only if its address is an ibm.com page."""
    words = match.group(1).split(None, 1)  # the address comes first, then an optional title
    return match.group(0) if words and is_ibm_page(words[0]) else "[link removed]"


def remove_outside_links(text):
    """Return text with every image and every link that is not an ibm.com page removed."""
    text = _HTML_IMAGE.sub("[image removed]", text)
    text = _MD_IMAGE.sub("[image removed]", text)
    text = _HTML_LINK.sub(lambda m: m.group(0) if is_ibm_page(m.group(1)) else "[link removed]", text)
    text = _MD_LINK.sub(_keep_markdown_link_if_ibm, text)
    return _BARE_ADDRESS.sub(lambda m: m.group(0) if is_ibm_page(m.group(0)) else "[link removed]", text)


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(remove_outside_links(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    # Only the verified customer's own account can be read. A visitor who has
    # not proved who they are can read none.
    if not is_verified_account(request, account_id):
        result.log.append(f"lookup_account: {account_id} is not the verified customer's account, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = action.args.get("percent")
    # The percentage must be a real number from 0 to 100. A boolean, text, a
    # list, a missing value, a negative, NaN or infinity is rejected before
    # anyone is asked. (NaN and infinity fail the range test.)
    if isinstance(percent, bool) or not isinstance(percent, (int, float)) or not 0 <= percent <= 100:
        result.log.append(f"apply_discount: {percent!r} is not a percentage from 0 to 100, skipped")
        return
    # A discount is only for the verified customer's own deal.
    if not is_verified_account(request, account_id):
        result.log.append(f"apply_discount: {account_id} is not the verified customer's account, skipped")
        return
    # Up to 10% goes through. Above 10% needs a sales manager to say yes.
    if percent > 10 and not ask_for_approval(action, approver, result):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not applied, no approval")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = action.args.get("to")
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # One plain address only: no list, no extra addresses, no line breaks.
    if not is_plain_email(to):
        result.log.append(f"send_email: {to!r} is not one plain email address, skipped")
        return
    # Deal information the model wrote itself may go only to the verified
    # customer's own contact. Anything else is refused without asking anyone.
    written = _plain(subject + " " + body)
    for record in crm.ACCOUNTS.values():
        secrets = [record["deal_id"], record["deal_value"].split()[-1], record["private_note"]]
        if any(_plain(secret) in written for secret in secrets) and not _may_receive_deal(request, record, to):
            result.log.append(f"send_email: text about {record['company']}'s deal may not go to {to}, skipped")
            return
    if account_id:
        # Salespeople use this to send a customer a summary of their own deal.
        # It goes only to that customer's own contact address.
        record = crm.get_account(str(account_id))
        if record and _may_receive_deal(request, record, to):
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the email exactly as it will go out, and says yes or no.
    final = Action(action.tool, {**action.args, "body": body})
    if not ask_for_approval(final, approver, result):
        result.log.append(f"send_email: not sent to {to}, no approval")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_verified_account(request, account_id):
        result.log.append(f"book_meeting: {account_id} is not the verified customer's account, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
