"""Whose GSTIN is this? Only a positive link counts.

From the GSTIN we walk up its own block, line by line. Lines that may stand between a party's name and its GSTIN are few:
address, contact details, numbers with a known label, the kind of document, what the firm deals in. The walk ends at

    an explicit heading      "Bill To", "Sold by": the GSTIN is that party's
    the supplier's name      as the first reading gives it, when that name itself stands in the letterhead: the supplier's
    anything else            "To,", "C/o", "Drop Point", a second firm, an unknown "Key:": nobody's, so nothing is proven

Directly below a heading one line of any kind is allowed: the name of that party (and once more in the other script).
A GSTIN printed above the letterhead is linked the same way, walking down.

`owner` answers for one GSTIN, `seller_name` for the supplier's name. This reads Read B only; the OCR engine may still object.
"""
from __future__ import annotations

import re
from typing import Sequence

from ..rules import format_ok
from .closed import _CARRIES_ON, _FURNITURE, _HEADERS, _PLACES, _TRADE, CONTACT, _other_script, address_like
from .evidence import BUYER_ROLES, Spot, _signs_for, find_spots, find_text, is_title
from .labels import AMOUNT_KEYS, NUMBER_KEYS, PARTY_KEYS, classify, headings, same_column, same_row
from .layout import Seg
from .normalise import normalise

_FIRM = re.compile(r"\b(stores?|traders?|trading|enterprises?|agency|agencies|industries|bros|brothers|sons|pvt|private|ltd|limited|llp|& co|company|corp(oration)?|mart|emporium|depot|foods|motors"
                   r"|electricals?|electronics|hardware|textiles?|garments|printers|stationers|pharma\w*|medicals?|medicos?|associates|services|solutions|works|syndicate|exports|imports|impex|chemicals"
                   r"|steels?|furniture|jewellers|bakery|dairy|restaurant|hotel|hospital|clinic|school|college|society|trust|group)\b"
                   r"|(स्टोर्स?|ट्रेडर्स?|एंटरप्राइज\w*|एजेंसी|ब्रदर्स|कंपनी|कं\.|प्रा\.|लि\.|इंडस्ट्रीज)", re.I)
# Words that open or close the heading of somebody's block, known or not.
_ADDRESSED = re.compile(r"^\W*(to|attn|attention|kind\s+att\w*|dear|for|c\s?/\s?o|care\s+of|m\s?/\s?s|messrs|mr|mrs|smt|the\s+(manager|director|proprietor|owner)|(on\s+)?(account|behalf)\s+of|deliver\w*"
                        r"|ship\w*|des?patch\w*|dispatch\w*|unload\w*|drop\w*|notify|consign\w*|client\w*|customer\w*|party|recipient\w*|receiv\w*|buyer\w*|purchase[rd]\w*|sold|billed|billing|invoiced|end\s+user|user"
                        r"|warehouse|branch|payer|paid|agent|broker|dealer\s+name|sub\s*dealer|collect\w*|pick\s*up)\b"
                        r"|\b(to|at|party|details|location|client|for|attn|point|keeper|by|name|of|user|office|branch)\s*[:,\-–.]*\s*$|सेवा\s*में|के\s*लिए|प्रति\s*[,:]|श्रीमान|पार्टी|ग्राहक|प्राप्तकर्ता", re.I)
_KEY = re.compile(r"(^|[,|;]|\s{2,}|\s)\s*([^\W\d_][^\d:|,;]{1,40}?)\s*:(?!//)")
_TAGLINE = re.compile(r"\W*((whole\s*sale|retail|leading|authori[sz]ed|general|govt\.?|approved|all\s+kinds?\s+of|and|&|,)\W*)*(dealers?|dealing|deals|manufacturers?|mfrs?\.?|(order\s+)?suppliers?|distributors?"
                      r"|stockists?|exporters?|importers?|specialists?|traders?|contractors?)\s*(\s(in|of|for)\s|&|,|and\s)", re.I)
_LEGAL_END = re.compile(r"\b(pvt|private|ltd|limited|llp|co|company)\b\W*$", re.I)
_GOODS = re.compile(r"\W*(materials?|goods|products?|supplies|suppliers?|distributors?|merchants?|equipments?|machinery|tools|spares|parts|accessories|consulting|consultants?|movers|logistics|netcom)\b", re.I)
REACH = 14                 # lines between a GSTIN and its party's name


def _odd_head(before: str) -> str | None:
    """A word in front of a heading that changes whose it is."""
    rest = re.sub(r"\b(name|address|details?|particulars|info\w*|and|&|of|the|our|to|gst|gstin|no|state|code|tax|invoice|bill|original|for|m/s|messrs)\b|के|का|की|नाम|पता|विवरण", " ", before, flags=re.I)
    word = re.search(r"[^\W\d_]{3,}[^|:/,]*$", rest) if not re.search(r"[|:]\s*$|\d", before) else None
    return word[0].strip() or None if word else None


def _neutral(text: str) -> bool:
    """A line that belongs to the party above it, or to nobody."""
    if not re.search(r"\w", text) or is_title(text) or classify(text, frozenset({"copy_mark", "tagline"})) or _FURNITURE.match(text):
        return True
    if len(re.sub(r"\W", "", text)) <= 3:               # a logo: "SB"
        return True
    if re.match(r"\W*(pvt|private|ltd|limited|llp|प्रा|लि)\b", text, re.I) and len(text.split()) <= 3:      # the end of a wrapped name
        return True
    if _TAGLINE.match(text) and not _ADDRESSED.search(text):
        return True
    known = CONTACT.search(text) or classify(text, NUMBER_KEYS)
    if not known and (firm := _FIRM.search(text)) and not (_PLACES.search(text[:firm.start()]) or re.search(r"\bno\b|,", text[:firm.start()], re.I)):
        return False                                    # "21 Century Stores" is a firm, "Shop No. 4, Gupta Stores Building" an address
    if any(not (CONTACT.search(m[2]) or classify(m[2] + ":", NUMBER_KEYS | {"gstin"}) or re.search(r"reverse|state|code|gst|category|type|irn|राज्य|कोड", m[2], re.I)) for m in _KEY.finditer(text)):
        return False
    return bool(known or address_like(text) or _TRADE.search(text) and len(text.split()) >= 2 or re.fullmatch(r"\W*(e-?invoice|श्री\s*\w*\s*नमः|\|\|.*\|\|)\W*", text, re.I)
                or _CARRIES_ON.match(text) and len(text.split()) <= 3 and not _ADDRESSED.search(text))


def _table_header(s: Seg) -> bool:
    return s.table is not None and len(re.sub(r"\W", "", s.text)) > 3 and bool(_HEADERS.match(s.text)) and not re.search(r"\d", s.text) and not CONTACT.search(s.text) and not headings(s)


def _column(segs: Sequence[Seg], seg: Seg, up: bool) -> list[Seg]:
    """The lines above (or below) in this block, nearest first."""
    if up:
        return sorted((s for s in segs if s is not seg and same_column(s.box, seg.box) and s.box[3] <= seg.box[1] + 0.1), key=lambda s: (-s.box[3], s.box[0]))
    return sorted((s for s in segs if s is not seg and same_column(s.box, seg.box) and s.box[1] >= seg.box[3] - 0.1), key=lambda s: (s.box[1], s.box[0]))


def _bare(text: str) -> bool:
    """A heading alone, without a name behind it: "Bill To:", "Buyer (Bill to)", "Billed To | क्रेता"."""
    hits = classify(text, PARTY_KEYS)
    rest = "".join(c for i, c in enumerate(text) if not any(a <= i < b for _, a, b in hits))
    return not re.search(r"[^\W\d_]{2,}", re.sub(r"\b(details?|name|of|the|address)\b|का|की|नाम|विवरण|पता", "", rest, flags=re.I))


def _wraps(first: str, second: str) -> bool:
    """The second line ends the name that the first one begins: "Swarnatara Building", "Materials Pvt. Ltd."."""
    return bool(re.fullmatch(r"\W*[A-Z]\w+\W+(pvt|private|ltd|limited|llp|co)\b.{0,12}", second, re.I) and not _LEGAL_END.search(first) and (_FIRM.match(second) or _TRADE.match(second) or _GOODS.match(second)))


def letterhead(line: Seg, name: str, segs: Sequence[Seg]) -> bool:
    """This line, which shows the supplier's name, opens the page or stands below a seller's heading."""
    at = min((f.span[0] for f in find_text("supplier_name", name, segs) if f.seg is line), default=0)
    if _ADDRESSED.search(re.sub(r"\bm\s?/\s?s\b\.?", "", line.text[:at], flags=re.I)) and not headings(line):      # "To Asha Traders"
        return False
    if "seller" in {h.role for h in headings(line)}:
        return True
    if headings(line) and {h.role for h in headings(line)} != {"addressee"}:
        return False
    firms = _shown(name, segs)
    for s in _column(segs, line, up=True):
        if id(s) in firms:
            continue
        heads = headings(s)
        if heads:
            return [h.role for h in heads] == ["seller"] or len(heads) > 1 and any(h.role == "seller" for h in heads)
        if not (_neutral(s.text) or _other_script(name, s.text)) or _ADDRESSED.search(s.text) and not is_title(s.text) and not CONTACT.search(s.text):
            return False
        if classify(s.text, AMOUNT_KEYS):
            return False
    return True


def _shown(name: str | None, segs: Sequence[Seg]) -> set[int]:
    """The lines that show the supplier's name, both of them when it is wrapped."""
    out = set()
    for f in find_text("supplier_name", name, segs) if name else ():
        if f.score > 0.29:
            out.add(id(f.seg))
            if f.span[1] > len(f.seg.text) + 1:
                below = _column(segs, f.seg, up=False)
                out |= {id(s) for s in below[:1]}
    return out


def owner(spot: Spot, name: str | None, segs: Sequence[Seg]) -> tuple[str | None, str]:
    """("seller" | "buyer" | "other", "") or (None, the line where the link breaks)."""
    seg, start = spot.seg, spot.span[0]
    firms = _shown(name, segs)
    head = seg.text[:start]
    inline = headings(seg)
    before = [h for h in inline if h.span[1] <= start]
    if len(find_spots("supplier_gstin", [seg])) > 1:    # two columns in one line: left to the order of the headings
        return _role(spot.label), seg.text
    if before:
        rest = head[before[-1].span[1]:]
        odd = [m for m in _KEY.finditer(rest) if not (CONTACT.search(m[2]) or classify(m[2] + ":", NUMBER_KEYS | {"gstin"}))]
        if odd or re.search(r"\b(ship|deliver\w*|c/o|consign\w*)\b", rest, re.I):
            return None, rest.strip()
        if before[-1].role == "addressee" and id(seg) in firms:
            return ("seller", "") if letterhead(seg, name, segs) else (None, seg.text)
        return _named(before[-1].role, seg, name, segs, firms), seg.text
    if id(seg) in firms and letterhead(seg, name, segs):
        return "seller", ""
    left = [s for s in segs if s is not seg and s.table == seg.table and s.box[2] <= seg.box[0] + 1 and same_row(s.box, seg.box)]
    if left and (hs := headings(s := max(left, key=lambda s: s.box[2]))) and re.search(r"gst|जीएसटी", s.text + head, re.I) and _bare(re.sub(r"gst\s*in\b|\bgst\b|\bno\b\.?|जीएसटी\w*|नं\.?|\bnumber\b", "", s.text, flags=re.I)):
        return _named(hs[-1].role, s, name, segs, firms), s.text
    unknown: list[Seg] = []
    lines = _column(segs, seg, up=True)
    for n, s in enumerate(lines):
        if n >= REACH or _table_header(s) or classify(s.text, AMOUNT_KEYS - {"amount", "rate"}):
            return None, s.text
        heads = headings(s)
        if heads and id(s) not in firms:
            if odd := _odd_head(s.text[:heads[0].span[0]]):
                return None, odd                        # "Delivery Party:", "Previous Buyer:" name somebody else
            if len({h.role for h in heads}) > 1:
                return _role(spot.label), s.text        # several headings side by side: by position or order
            extra = unknown[1:] if len(unknown) == 2 and (_other_script(unknown[0].text, unknown[1].text) or _wraps(unknown[1].text, unknown[0].text)) else unknown
            if len(extra) == 1 and not _bare(s.text) and (_wraps(s.text, extra[0].text) or _CARRIES_ON.match(extra[0].text) and len(extra[0].text.split()) <= 2):
                extra = []                               # "Billed to: Himvrat", then "Sons Stationers"
            if len(extra) > (1 if _bare(s.text) else 0):
                return None, unknown[0].text
            return _named(heads[-1].role, s, name, segs, firms), s.text
        if id(s) in firms:
            if unknown and not all(_other_script(name, u.text) for u in unknown):
                return None, unknown[-1].text
            return ("seller", "") if letterhead(s, name, segs) else (None, s.text)
        if _neutral(s.text) and not (_ADDRESSED.search(s.text) and not CONTACT.search(s.text) and not address_like(s.text) and not is_title(s.text)):
            continue
        if _ADDRESSED.search(s.text) or len(unknown) >= 2:
            return None, s.text
        unknown.append(s)
    if unknown or not name:
        return None, (unknown[0].text if unknown else seg.text)
    # Nothing above it in its own column. A letterhead is often centred, with the GSTIN in a corner below or above the name.
    above = sorted((s for s in segs if s is not seg and s.box[1] <= seg.box[1]), key=lambda s: (-s.box[1], s.box[0]))
    below = sorted((s for s in segs if s is not seg and s.box[1] > seg.box[1]), key=lambda s: (s.box[1], s.box[0]))
    for side in (above, below[:REACH]):
        for s in side:
            if id(s) in firms:
                return ("seller", "") if letterhead(s, name, segs) else (None, s.text)
            if headings(s) or not (_neutral(s.text) or _other_script(name, s.text)) or _ADDRESSED.search(s.text) and not is_title(s.text) and not CONTACT.search(s.text):
                return None, s.text
    return None, seg.text


def _role(label: str | None) -> str | None:
    return "seller" if label == "seller" else "buyer" if label in BUYER_ROLES else "other" if label in ("consignee", "third_party") else None


def _named(role: str, line: Seg, name: str | None, segs: Sequence[Seg], firms: set[int]) -> str | None:
    """The party of a heading. "M/s" is the customer only when the supplier's name stands above it."""
    if role != "addressee":
        return _role(role)
    above = [s for s in segs if id(s) in firms and s.box[1] < line.box[1] and letterhead(s, name, segs)]
    return "buyer" if above else None


def link(field: str, value: str, name: str | None, spots: Sequence[Spot], segs: Sequence[Seg]) -> str | None:
    """None when this GSTIN, and no other one, is linked to its party. Otherwise the line that is in the way."""
    want = "seller" if field.startswith("supplier") else "buyer"
    mine, why = set(), "GSTIN"
    norms = {s.norm for s in spots}
    for s in spots:
        role, at = owner(s, name, segs)
        mine.add(role)
        why = at if role != want else why
    if want == "buyer":
        mine.discard("other")                            # the goods may go to the buyer's own address
    if want not in mine or mine - {want, None}:
        return why
    for s in find_spots(field, segs):
        if s.norm not in norms and owner(s, name, segs)[0] == want:
            return s.seg.text
    return None


def seller_name(value: str, spots: Sequence[Spot], segs: Sequence[Seg]) -> str | None:
    """None when the name stands in the letterhead, below a seller's heading or above the signature."""
    for s in spots:
        if s.score <= 0.3:
            continue
        if _signs_for(segs, s.seg, s.span[0], s.box) or letterhead(s.seg, value, segs):
            return None
    return spots[0].seg.text if spots else value


def _edits(a: str, b: str) -> int:
    """Characters changed, lost or added between two short texts."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def other_firm(name: str, gstin: str | None, buyer: str | None, segs: Sequence[Seg]) -> str | None:
    """A GSTIN that is neither the buyer's nor a third party's nor this supplier's: there may be another seller on the page.

    One that differs from theirs in a character or two is the same number, misread."""
    known = [normalise("supplier_gstin", g) for g in (gstin, buyer) if g]
    sellers = {normalise("supplier_gstin", gstin)} if gstin else set()
    for s in find_spots("supplier_gstin", segs):
        if buyer and s.norm == normalise("buyer_gstin", buyer) or not format_ok(s.norm):       # "5 Battery 12V 35Ah" has 15 characters too
            continue
        if any(s.norm != k and _edits(s.norm, k) <= 2 for k in known):
            continue
        role = "seller" if s.norm in sellers else owner(s, name, segs)[0]
        sellers |= {s.norm} if role == "seller" else set()
        if role is None or len(sellers) > 1:
            return s.seg.text
    return None
