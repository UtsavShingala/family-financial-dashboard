"""Who awarded an order, read by rules from the headline or the filing PDF. Pure.

SEBI's disclosure format for orders (Reg. 30, Schedule III) has a row "Name of the entity awarding
the order(s)/contract(s)". PDF text extraction scrambles tables, so the value can sit after the
label, inside it ("awarding the <Client> order(s)/contract(s)"), or run over several lines. The
rule takes the text from that label to the next row and strips the label's own words out.
Without a table, the letter's "Sub:" line often says "Receipt of Order from <Client>".

It answers nothing rather than something wrong: a two-column table of two orders is skipped
(the columns interleave), and so is a value that names nobody ("International Client").
"""

import re

_SUFFIX = re.compile(r"(?:-\$|\s+(?:ltd\.?|limited))+\s*$", re.I)

PARTY = re.compile(
    r"(?:\bfrom|\b(?:bidder|awarded|issued|placed|floated|selected)\s+by)\s+(?:M/s\.?\s*)?"
    r"(?P<p>(?:an?\s+|the\s+)?[A-Z][^.;:]{2,100}?)"
    r"(?=\s+(?:for|worth|amounting|valued|valuing|to\s+the\s+tune|towards|under|dated|on|at|vide|"
    r"aggregating|having|with|pursuant|in\s+respect|is|are|was|were|has|have|being|of\s+rs|"
    r"of\s+inr|of\s+value)\b|\s*[.;,(]|\s*$)"
)
NOT_A_PARTY = re.compile(
    r"^(?:the\s+|its\s+)?(?:board|company|exchange|bse|nse|way|rs\b|inr|hon|shareholders?|"
    r"members?|directors?|management|subsidiary|us|our|their)\b",
    re.I,
)

_LABEL = re.compile(
    r"name\s+of\s+the\s+(?:entity|company|party|customer|client|organi[sz]ation)\b"
    r"(?=.{0,80}?award)",
    re.I | re.S,
)
# the next row of the table: its own label, or a row number / letter at the start of a line
_NEXT_ROW = re.compile(
    r"\n\s*(?:[a-z]\s|\d{1,2}[.)]?\s|[ivx]{1,4}[.)]\s)|"
    r"significant\s+terms|whether\s|nature\s+of|broad\s+consideration|time\s+period|"
    r"brief\s+details|size\s+of|quantum",
    re.I,
)
_LABEL_WORDS = re.compile(
    r"name\s+of\s+the\s+\w+|awarding|awarded|the|order\s*\(s\)|orders?|contract\s*\(s\)|"
    r"contracts?|[/;:|]|\(s\)|\bto\b|\bby\b",
    re.I,
)
_TWO_ORDERS = re.compile(r"\border\s*1\b.{0,40}\border\s*2\b", re.I | re.S)
_NAMES_NOBODY = re.compile(
    r"^(?:an?\s+)?(?:international|domestic|foreign|overseas|indian|government|private|reputed|"
    r"leading|large|major|prestigious)?\s*(?:client|customer|entity|company|party|psu|"
    r"undertaking|player)s?$|^(?:not\s+applicable|n\.?\s*a\.?|nil|confidential|undisclosed|"
    r"as\s+per\s+.*|refer.*|as\s+mentioned.*|-+)$",
    re.I,
)
_SUBJECT = re.compile(r"^\s*(?:sub(?:ject)?|re)\s*[:.-]\s*(?P<s>.+)$", re.I | re.M)
MAX_LEN = 120


def short_name(name: str) -> str:
    """'Orient Cement Ltd' -> 'Orient Cement'; 'Lippi Systems Ltd-$' -> 'Lippi Systems'."""
    return _SUFFIX.sub("", (name or "").strip()) or (name or "").strip()


def _is_self(party: str, company: str) -> bool:
    own = short_name(company).lower()
    return bool(own) and (own in party.lower() or short_name(party).lower() in own)


def party_in_headline(headline: str, company: str) -> str | None:
    """The client named in an order headline, or None. Never the filing company itself."""
    h = " ".join((headline or "").split())
    m = PARTY.search(h)
    if not m:
        return None
    party = m.group("p").strip()
    if h[m.end() :].lstrip().startswith(".."):
        return None  # BSE cut the headline off mid-name: "from National ...."
    if NOT_A_PARTY.match(party) or _is_self(party, company):
        return None
    return party


def party_in_table(body: str) -> str | None:
    """The 'Name of the entity awarding the order' row of the disclosure table, or None."""
    m = _LABEL.search(body or "")
    if not m:
        return None
    rest = body[m.start() :]
    if _TWO_ORDERS.search(body[max(0, m.start() - 200) : m.start() + 300]):
        return None  # two orders in two columns: the names interleave
    nxt = _NEXT_ROW.search(rest, len(m.group(0)))
    window = rest[: nxt.start() if nxt else 300]
    value = _LABEL_WORDS.sub(" ", window)
    value = re.sub(r"\s+", " ", value).strip(" -–,.:;")
    value = re.sub(r"^(?:[a-z]|\d{1,2})[.)]?\s+", "", value)  # a stray row number
    if len(value) < 3 or _NAMES_NOBODY.match(value) or not re.search(r"[A-Za-z]{3}", value):
        return None
    return value[:MAX_LEN]


def party_in_subject(body: str, company: str) -> str | None:
    """'Sub: Receipt of Order from Vedanta Oil and Gas Limited' -> 'Vedanta Oil and Gas Limited'."""
    for m in _SUBJECT.finditer((body or "")[:3000]):
        party = party_in_headline(m.group("s"), company)
        if party:
            return party[:MAX_LEN]
    return None


def counterparty(headline: str, body: str, company: str) -> str | None:
    """The best rule-based answer: the table, then the letter's subject line, then the headline."""
    return (
        party_in_table(body)
        or party_in_subject(body, company)
        or party_in_headline(headline, company)
    )
