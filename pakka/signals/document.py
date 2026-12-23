"""What does the page say about itself as a whole?

`other_document`   it is no purchase bill: a credit note, a quotation, a delivery challan. Said by its title, by the number it
                   carries ("Credit Note No.: CN/12"), by a cell ("Document Type | Credit Note") or by a sentence ("Do not
                   book as purchase invoice", "not valid for input tax credit").
`second_document`  it carries two documents: two values each for two of the things that a bill has only once.
`strangers`        numbers or dates beside a label that we do not understand. Any of them could be the one we look for, under a
                   wording or in a script we do not know, so a value at a label that we do know has not won by that alone.

Bills mention other documents all the time: "Against PO 123", "Delivery Note" as an empty cell, "subject to credit note". So a
title has to stand alone on its line. The kinds that bills also use as labels (order, challan, quotation, statement) count
only where the title stands, above the bill's own number and date, or on a page without any invoice number or invoice title.
"""
from __future__ import annotations

import re
from typing import Sequence

from ..rules import parse_date, state_in
from .closed import _FURNITURE, _HEADERS, _PLACES, CONTACT, REFERENCE, sure_text
from .evidence import _DATE, _ID, OWN, evidence, is_title
from .labels import _PATTERNS, NUMBER_KEYS, PARTY_KEYS, classify, headings, same_column, same_row
from .layout import Seg
from .normalise import FIELD_TYPE, normalise

# kind -> how it is printed. The first group can stand on a page for one reason only; the second group also names references.
_STRONG = {
    "credit note": r"credit\s*[-/]?\s*(notes?|memo)|\bc\.?r\.?\s*note|क्रेडिट\s*(नोट|मेमो)|जमा\s*(पत्र|नोट)|साख\s*पत्र",
    "debit note": r"debit\s*[-/]?\s*(notes?|memo)|\bd\.?r\.?\s*note|डेबिट\s*(नोट|मेमो)|नामे\s*(पत्र|नोट)",
    "proforma invoice": r"\bp(ro|er|re)\s*[\-.]?\s*for\s*ma(\s*(tax\s*)?(invoice|bill))?|प्रो\s*[-]?\s*फ\S{0,3}र?्?मा(\s*(इनवॉइस|इन्वॉइस|बिल|बीजक|चालान))?",
}
_WEAK = {
    "quotation": r"(price\s*|rate\s*|sales?\s*)?(quotations?|quote)|(price|rate)\s*offer|कोटेशन|(दर|भाव|मूल्य)\s*(पत्रक?|सूची|प्रस्ताव)",
    "estimate": r"estimat(e|ion)|(rough|draft|ka?cc?ha)\s*(bill|invoice|estimate)|एस्टी?मेट|(अनुमान|आकलन)(\s*पत्र(क)?)?|प्राक्कलन|कच्चा\s*बिल",
    "delivery challan": r"((delivery|job\s*work|transport|des?patch|dispatch|outward|inward|returnable|non[\s\-]*returnable|material)\s*)*challan|delivery\s*(note|order|slip)|packing\s*(slip|list)"
                        r"|goods\s*(received?|receipt|return)\s*note|\bg\.?r\.?n\b|gate\s*pass|(डिलीवरी|डिलिवरी|सुपुर्दगी)\s*(चालान|नोट)|माल\s*(रसीद|चालान)",
    "purchase order": r"(purchase|sales?|work|job|service|supply)\s*order|order\s*(form|confirmation|acknowledge?ment|copy)|\bindent\b|(क्रय|खरीद|परचेज|कार्य|सेल्स|बिक्री)\s*(आदेश|ऑर्डर)",
    "receipt voucher": r"((cash|bank|advance)\s*)?(receipt|payment|refund|advance|journal|contra|credit|debit|petty\s*cash)\s*voucher|(payment|money|advance|deposit)\s*receipt|(payment|remittance)\s*advice"
                       r"|(रसीद|भुगतान|प्राप्ति|अग्रिम|रिफंड|जमा)\s*वाउचर|(भुगतान|अग्रिम|प्राप्ति)\s*(की\s*)?रसीद",
    "statement": r"((customer|party|vendor|supplier|monthly|outstanding)\s*)?((account\s*)?statement(\s*of\s*accounts?)?|ledger(\s*(account|statement|extract))?)|account\s*summary|खाता\s*(विवरण|बही|सारांश)|लेजर(\s*खाता)?",
    "cancelled bill": r"cancell?ed(\s*(tax\s*)?(invoice|bill|copy))?|void|रद्द(\s*(बिल|किया\s*गया))?",
}
_KIND = re.compile("|".join(f"(?P<k{i}>(?<![^\\W_])(?:{p})(?![^\\W_\\u0900-\\u097f]))" for i, p in enumerate([*_STRONG.values(), *_WEAK.values()])), re.I)
_NAMES = [*_STRONG, *_WEAK]
_BILL = re.compile(r"\b(tax\s*|retail\s*|sales?\s*|gst\s*|commercial\s*|export\s*|cash\s*|purchase\s*)*(invoice|bill(\s*of\s*supply)?|(cash|sales?)\s*memo)\b|(कर|टैक्स|बिक्री|नकद)\s*(बीजक|चालान|इनवॉइस|इन्वॉइस|बिल|मेमो)|बीजक|इनवॉइस|इन्वॉइस|बिल", re.I)
_AROUND = re.compile(r"\b(gst|tax|e|the|sales?|final|original|duplicate|triplicate|quadruplicate|copy|for|only|of|and|a|an|to|no|cum|goods|supply|services|under|rule|section|sec|act|cgst|computer|generated"
                     r"|recipient|buyer|supplier|transporter|customer|office|seller|receiver|consignee|page|not|valid|sale|this|is)\b|केवल|मात्र|मूल|प्रति|द्वितीय|जीएसटी|कर", re.I)
_CUM = re.compile(r"\bcum\b|सह", re.I)
_NUMBERED = re.compile(r"\W*(no|num|number|#|date|dt|dated|ref|id|नं|नंबर|संख्या|सं|क्र|क्रमांक|दिनांक|तिथि|तारीख)(?![^\W_])", re.I)
_ABOUT_OTHERS = re.compile(r"\b(against|ref\w*|subject|vide|per|under|with|by|if|any|will|shall|may|can|our|your|original|their|as\s+per|towards|issue|issued|no|on|from|via|less|adjust\w*|for|see|after|before)\b"
                           r"|विरुद्ध|संदर्भ|के\s*अनुसार|अधीन", re.I)
_WHAT = r"(?:(?:an?|the|our|your|only|merely|just|simply|gst|tax|sales?|rough|e)\s+)*"
_IS = re.compile(r"\b(this|it|document|page|paper|above)\b[\w\s()]{0,20}?\b(is|are|being|serves\s+as)\s+" + _WHAT + "$", re.I)
_AS = re.compile(r"\b(issued|sent|raised|given|book(ed)?|treat(ed)?|record(ed)?|post(ed)?|enter(ed)?|consider(ed)?|use[d]?|account(ed)?)\s+(this\s+|it\s+|the\s+same\s+|only\s+)*as\s+" + _WHAT + "$", re.I)
_FOR = re.compile(r"\bfor\s+" + _WHAT + "$", re.I)
_ADJ = r"(?:an?|the|any|valid|tax|purchase|sales?|final|gst|commercial|regular|actual|proper|original)\s+"
_BILLS = r"(?:" + _ADJ + r")*(?:invoice|bill|purchase)\b(?!\s*(?:of\s+entry|without|unless|if|until|till|no\b))"
_CREDIT = r"(?:(?:the|any|gst|claim\w*|avail\w*|taking|of)\s+)*(?:input\s*(?:tax\s*)?credit|i\.?\s?t\.?\s?c\b\.?|gst\s+credit|tax\s+credit)"
_UNLESS = r"(?!.*\b(?:unless|until|till|if|without|when|after)\b)"
_TAX_BILL = r"(?:बिल|इनवॉइस|इन्वॉइस|इनवॉयस|इन्वॉयस|बीजक|कर\s*चालान|टैक्स\s*चालान)"
_NOT = re.compile(r"\b(?:this|it|document|page|paper)\b[^.;:]{0,80}?\b(?:is|are|does|do|shall|will|can)\s*(?:n't|not)\s+(?:to\s+be\s+(?:\w+\s+){1,3}as\s+|(?:be\s+)?(?:constitute|amount\s+to|serve\s+as|replace|valid\s+as|equivalent\s+to|equal\s+to)\s+)?" + _BILLS +
                  r"|\b(?:can)?not\s+(?:be\s+)?valid\s+as\s+" + _BILLS + r"|[-\u2013\u2014:(|,*]\s*not\s+(?:" + _ADJ + r")+(?:invoice|bill)\b(?!\s*(?:of\s+entry|without|unless|if|until|till|no\b))" +
                  r"|\b(?:can)?not\s+(?:be\s+)?(?:valid|eligible|acceptable|usable|used|meant|admissible)\s+(?:for|to)\s+(?:the\s+purposes?\s+of\s+)?" + _CREDIT + _UNLESS +
                  r"|\bno\s+" + _CREDIT + r"[^.;]{0,40}\b(?:on|against|from|under|with|by|through)\s+(?:the\s+basis\s+of\s+)?this\s+(?:document|paper|page|slip|note|estimate|quotation|challan|receipt|order)\b" + _UNLESS +
                  r"|(?:इनपुट\s*(?:टैक्स\s*|कर\s*)?(?:क्रेडिट|साख)|आईटीसी|आई\.?\s?टी\.?\s?सी\.?|\bITC)\s*(?:का\s*दावा\s*(?:करने\s*)?)?(?:के\s*लिए|हेतु)\s*(?:यह\s*)?(?:दस्तावे[जज़]़?\s*)?(?:मान्य|वैध|पात्र|उपयुक्त)\s*(?:नहीं|नही)|(?:के\s*लिए|हेतु)?\s*(?:अमान्य|अवैध)\s*(?:कर\s*बीजक|इनपुट\s*(?:टैक्स\s*)?क्रेडिट)" +
                  r"|" + _TAX_BILL + r"\s*(?:के\s*(?:रूप|तौर)\s*(?:में|पर))\s*(?:मान्य|वैध)\s*(?:नहीं|नही)" +
                  r"|\b(?:do\s*not|don't|never|should\s+not|must\s+not|shall\s+not|can\s*not|not\s+(?:to\s+)?be)\s+(?:be\s+)?(?:book|treat|record|post|enter|consider|use|account|claim|register|regard|take)\w*\b.{0,40}?\b(?:as|in|under|with|for)\s+" + _BILLS +
                  r"|^\W*not\s+" + _BILLS + r"|" + _TAX_BILL + r"\s*(?:नहीं|नही)\s*(?:है|हैं)|(?:खरीद|क्रय|परचेज)\s*(?:बिल|इनवॉइस|इन्वॉइस|बीजक)?.{0,20}(?:दर्ज|बुक|शामिल|चढ़ाएं|मान)\w*\s*(?:न|ना|नहीं)(?![\u0900-\u097f])", re.I)
_HINDI_IS = re.compile(r"\s*(है|हैं|के\s*(रूप|तौर)\s*(में|पर))(?![\u0900-\u097f])")


# "Document Type | ESTIMATE / QUOTATION", "Type of document: Credit Note"
_TYPE = re.compile(r"\W*(?:(?:type|kind|nature|category|name|title)\s*(?:/\s*\w+\s*)?of\s*(?:the\s*|this\s*)?(?:doc(?:ument)?|voucher|invoice|bill)|(?:doc(?:ument)?|voucher|invoice|bill)\b\.?\s*(?:type|kind|category|nature|name|title)(?:\s*code)?|document|doc\.?(?=\s*:)"
                   r"|(?:दस्तावे(?:ज़|ज़|ज)|डॉक्यूमेंट|डॉक्युमेंट|वाउचर|बिल|बीजक|इनवॉइस)\s*(?:का|के|की)?\s*(?:प्रकार|टाइप|नाम|श्रेणी)|(?:प्रकार|दस्तावे(?:ज़|ज़|ज))(?=\s*:)"
                   r")(?:\s*[/(]\s*(?:(?:document|doc|voucher|type|of|kind)\b\.?\s*|दस्तावे(?:ज़|ज़|ज)\s*|का\s*|प्रकार\s*)+\)?)?(?![^\W_\u0900-\u097f])\s*", re.I)
_CODES = {"crn": "credit note", "cdn": "credit note", "c/n": "credit note", "cn": "credit note", "dbn": "debit note", "d/n": "debit note", "dn": "debit note"}      # as in the e-invoice schema


def _bill_kind(text: str) -> bool:
    """A type cell that says "Tax Invoice", "Invoice cum Challan", "INV"."""
    return _bill_title(text) and not any(re.search(rf"(?<![^\W_])(?:{p})(?![^\W_])", text, re.I) for p in _STRONG.values()) and (not _match(text) or bool(_CUM.search(text)) or _match(text)[0] == "delivery challan") \
        or bool(re.fullmatch(r"\W*(inv|regular|original|sales?|purchase|b2[bc]\w*|gst|tax)\W*", text, re.I))


def _said_kind(text: str) -> str | None:
    if code := _CODES.get(text.strip(" .|-").casefold()):
        return code
    hit = _match(text)
    # only names of kinds, joined by a slash, and nothing else: "Rate as per quotation" is no type
    rest = re.sub(r"[^\W\d_]*\d\S*", " ", _KIND.sub(" ", _no_copy(text)))
    return hit[0] if hit and not re.search(r"[^\W\d_]{2,}", _AROUND.sub(" ", _BILL.sub(" ", rest))) else None


def _type_cell(segs: Sequence[Seg], texts: Sequence[str]) -> str | None:
    """The kind of document in a cell with that label: behind it, to the right, or below."""
    for s, text in zip(segs, texts):
        if not (m := _TYPE.match(text)):
            continue
        rest = text[m.end():].strip(" :|=-\u2013\u2014.")
        if re.search(r"\w", rest):
            if not re.match(r"\s*[:|=\-\u2013\u2014]", text[m.end():]) and not re.search(r"type|kind|nature|प्रकार|टाइप", m[0], re.I):
                continue                                # "Document No. 5", "Document despatched through"
            near = [rest]
        else:
            line = s.box[3] - s.box[1]
            others = [(t, u) for t, u in zip(segs, texts) if t is not s and t.table == s.table and re.search(r"\w", u)]
            right = min((o for o in others if o[0].box[0] >= s.box[2] - 1 and same_row(o[0].box, s.box)), key=lambda o: o[0].box[0], default=None)
            below = min((o for o in others if same_column(o[0].box, s.box) and -0.4 * line <= o[0].box[1] - s.box[3] < (0.5 if s.words is None else 2.5 * line)), key=lambda o: o[0].box[1], default=None)
            near = [o[1] for o in (right, below) if o]
        if any(_bill_kind(u) for u in near):
            continue
        if kind := next((k for u in near if (k := _said_kind(u.strip(" :|")))), None):
            return kind
    return None


def _denied(segs: Sequence[Seg], texts: Sequence[str]) -> bool:
    """A sentence that says it is no tax invoice, also when it runs over two lines."""
    if any(_NOT.search(t) for t in texts):
        return True
    for s, text in zip(segs, texts):
        if s.table is not None or not re.search(r"\b(not|this|valid|input|tax|a|an|be|as|for|is|constitute)\W*$|(यह|कर|टैक्स|लिए|बीजक|मान्य|क्रेडिट|इनपुट)\W*$", text, re.I):
            continue
        line = s.box[3] - s.box[1]
        for t, after in zip(segs, texts):
            if t is not s and t.table is None and -0.4 * line <= t.box[1] - s.box[3] < (0.5 if s.words is None else 1.2 * line) and same_column(t.box, s.box) and _NOT.search(f"{text} {after}"):
                return True
    return False


def _match(text: str) -> tuple[str, re.Match] | None:
    for m in _KIND.finditer(text):
        for i, name in enumerate(_NAMES):
            if m[f"k{i}"]:
                return name, m
    return None


def _bill_title(text: str) -> bool:
    """"TAX INVOICE", "Bill of Supply (Original for Recipient)", "Invoice cum Challan"."""
    text = _KIND.sub(" ", _no_copy(text))
    m = _BILL.search(text)
    return bool(m) and not re.search(r"[^\W\d_]{2,}|\d", _AROUND.sub(" ", _BILL.sub(" ", text)))


def _no_copy(text: str) -> str:
    for _, a, b in reversed(classify(text, frozenset({"copy_mark"}))):
        text = text[:a] + " " + text[b:]
    return text


def _head_ends(segs: Sequence[Seg]) -> int:
    """Index of the first line that gives the bill's own data. The title stands before it."""
    for i, s in enumerate(segs):
        keys = {k for k, a, _ in classify(s.text, NUMBER_KEYS | PARTY_KEYS)} & {"invoice_no", "invoice_date", "date", "buyer", "billing", "consignee", "place_of_supply"}
        if keys or s.table is not None and _HEADERS.match(s.text) and sum(bool(_HEADERS.match(t.text)) for t in segs if t.table == s.table and same_row(t.box, s.box)) >= 3:
            return i
    return len(segs)


def _goods_from(segs: Sequence[Seg]) -> float:
    rows = [s.box[1] for s in segs if _HEADERS.match(s.text) and sum(bool(_HEADERS.match(t.text)) for t in segs if t.table == s.table and same_row(t.box, s.box)) >= 3]
    return min(rows, default=float("inf"))


_OF_THIS = r"((this|the)\s+)?((tax\s*)?invoice|bill|irn|e-?\s*invoice|document)?"
_STATUS = re.compile(r"\W*" + _OF_THIS + r"\s*(status|स्थिति)\W*", re.I)
_CANCELLED = re.compile(r"\W*" + _OF_THIS + r"\s*(status|स्थिति)\W*(cancell?ed|रद्द)\W*(on\b.{0,30})?"
                        r"|\W*" + _OF_THIS + r"\s*((is|was|stands|has\s+been)\s+)?cancell?ed\s*(on|dated|dt\.?|vide|w\.?e\.?f\.?)\b.{0,40}", re.I)


def _right_of(segs: Sequence[Seg], seg: Seg) -> str:
    row = [s for s in segs if s is not seg and same_row(s.box, seg.box) and s.box[0] >= seg.box[2] - 1]
    return min(row, key=lambda s: s.box[0]).text if row else ""


def other_document(segs: Sequence[Seg], beside: Sequence[Seg] = ()) -> str | None:
    """The kind of document this page says it is, when that is not a purchase bill.

    `beside` is the other reading of the page: a title or an invoice number that only one of the two shows is there all the same."""
    texts = [sure_text(s) for s in segs]
    if _denied(segs, texts):
        return "something other than a purchase bill"
    if kind := _type_cell(segs, texts):
        return kind
    if any(_CANCELLED.fullmatch(t) for t in texts) or any(_STATUS.fullmatch(s.text) and re.fullmatch(r"\W*cancell?ed\W*|\W*रद्द\W*", _right_of(segs, s), re.I) for s in segs):
        return "cancelled bill"
    head, goods = None, None
    for i, (s, text) in enumerate(zip(segs, texts)):
        if sum(c.isalpha() for c in text) < 3:
            continue
        if not (hit := _match(re.sub(r"\b(cash\W+credit|credit\W+cash)\s+memo\b", "cash memo", text, flags=re.I))):
            continue
        kind, m = hit
        before, after = text[:m.start()], text[m.end():]
        if not re.search(r"\bnot\b", before[-25:], re.I) and not re.match(r"\s*नहीं", after):
            if _IS.search(before) or _AS.search(before) and not re.search(r"\b(will|may|can|shall|if)\b", before, re.I) or re.search(r"यह|इसे", before) and _HINDI_IS.match(after) \
                    or _FOR.search(before) and re.match(r"\s*(purposes?\s*)?only\b", after, re.I):
                return kind
        if head is None:
            both_ways = [*texts, *(sure_text(s) for s in beside)]
            titled = any(_bill_title(t) for t in both_ways)
            titles = [j for j, t in enumerate(texts) if _bill_title(t)]
            numbered = any(k == "invoice_no" for t in both_ways for k, _, _ in classify(_KIND.sub(" ", t), frozenset({"invoice_no"})))
            head, goods = _head_ends(segs), _goods_from(segs)
        strong = kind in _STRONG
        row = [t for t in segs if t is not s and s.table is not None and t.table == s.table and same_row(t.box, s.box) and re.search(r"\w", t.text)]
        if row and s.box[1] >= goods - 0.1 or s.table is not None and not strong and (titled or row and i >= head):
            continue                                    # a line of goods, a sum, or a cell of the bill's own data
        several = kind in ("quotation", "estimate") and "/" in text and len({n for part in re.split(r"[/|]", text) if (h := _match(part)) for n in [h[0]]}) > 1      # "ESTIMATE / QUOTATION" is no label
        free = strong or several or not (titled or numbered) or i < head and (not titled or bool(titles) and i <= titles[0] + 2)
        rest = re.sub(r"\b(section|sec|rule)\b\.?\s*\d+[\d()A-Za-z]*", " ", _KIND.sub(" ", _no_copy(text)), flags=re.I)
        near = " ".join(t for t in texts[max(0, i - 1):i + 2] if len(t.split()) <= 6)      # the title may be wrapped
        if _CUM.search(near) and _BILL.search(near) and not strong or _CUM.search(rest) and (_BILL.search(rest) or not strong and titled):
            continue                                    # "Tax Invoice cum Delivery Challan"
        both = _BILL.sub(" ", rest)
        if kind == "delivery challan" and re.search(r"[a-z]\W*(/|&|\band\b)", rest, re.I) and _BILL.search(rest) and not re.search(r"[\u0900-\u097f]", text):
            continue                                    # "Invoice / Delivery Challan" is one form for both; "कर चालान / Delivery Challan" is one title in two languages
        alone = not re.search(r"[^\W\d_]{2,}|\d", _AROUND.sub(" ", both))
        if (free or kind == "cancelled bill" and not row) and alone and not re.search(r"[:]\s*$", text):
            return kind                                 # a stamp "CANCELLED" may stand anywhere on the bill
        if _NUMBERED.match(after) and not re.search(r"[^\W\d_]", _AROUND.sub(" ", before)):      # its own number: "Credit Note No.: CN/12"
            if strong and (not titled or i < head) or not strong and not titled and not numbered:
                return kind
        big = strong or m[0].isupper()                  # "Asha Traders     CREDIT NOTE"
        if big and i < head and (strong or not titled) and not re.search(r"\w", _no_copy(after)) and len(before.split()) >= 2 and not _ABOUT_OTHERS.search(before) and not _BILL.search(before) and not before.rstrip().endswith(":"):
            return kind
    return None


def second_document(segs: Sequence[Seg], sure: float = 0.0) -> bool:
    """Two different values each, at the right label, for two things that one bill has only once."""
    twice = 0
    for name in ("invoice_no", "invoice_date", "supplier_gstin", "place_of_supply", "total"):
        e = evidence(name, None, segs)
        found = {r.norm for r in (*e.rivals, *(e.others if name == "supplier_gstin" else ())) if r.conf >= sure and (name != "supplier_gstin" or r.label == "seller")}
        twice += len(found) > 1
    return twice >= 2 or any(re.search(r"\b(second|another|next)\s+(bill|invoice)\b|\bbill\s*2\b|दूसरा\s*(बिल|इनवॉइस)", sure_text(s), re.I) for s in segs)


# ------------------------------------------------------------------------------------- labels that nobody knows
_NAMED = re.compile(r"(\b(no|num|number|nr|id|ref|code|sl|serial)\b\.?|#|नं\.?|नंबर|संख्या|सं\.?|क्र\.?|क्रमांक)\W*$", re.I)
_FOREIGN = re.compile(r"[^\W\d_a-zA-Z\u0900-\u097f\u00c0-\u024f]")


_COLUMN = re.compile(r"\b(item|particulars|description|product|goods|hsn|sac|qty|quantity|unit|uom|rate|price|mrp|disc|batch|amount|amt|value|gst|tax)\b|विवरण|मात्रा|दर|राशि|एचएसएन", re.I)


def _goods(segs: Sequence[Seg]) -> tuple[float, float]:
    """From the header of the goods to the first sum below them. A name with a number there is an article: "Wireless Router N300"."""
    rows = [s.box[1] for s in segs if _COLUMN.search(s.text) and not re.search(r"\d", s.text)
            and len({m[0].casefold() for t in segs if t.table == s.table and same_row(t.box, s.box) for m in _COLUMN.finditer(t.text)}) >= 3]
    top = min(rows, default=float("inf"))
    sums = [s.box[1] for s in segs if s.box[1] > top and s.box[1] not in rows and classify(s.text, frozenset({"taxable", "subtotal", "cgst", "sgst", "igst", "total", "words"}))]
    return top, min(sums, default=float("inf"))


def _unknown_label(text: str, kind: str, token: str, article: bool) -> bool:
    """This text stands before a number or date like a label does, and it is none that we know."""
    text = text.strip()
    if not any(c.isalpha() for c in text) or len(text.split()) > 6 or classify(text, frozenset(_PATTERNS)) or CONTACT.search(text) or REFERENCE.search(text) or _FURNITURE.match(text) or is_title(text):
        return False
    if _FOREIGN.search(text) or kind == "date" or text.endswith((":", ":-", "#")) or _NAMED.search(text):
        return True
    return not article and len(text.split()) <= 3 and not re.fullmatch(r"\d+[xX*]\d+\w*", token) and bool(re.search(r"[A-Za-z].*\d|\d.*[/\-]", token) and len(re.sub(r"\D", "", token)) >= 3)      # "Nambar MN/24-25/9684"


def strangers(field: str, value: str, segs: Sequence[Seg], known: str = "") -> str | None:
    """Another number (or date) next to a label that we do not understand, as text. `known`: numbers in it are judged elsewhere."""
    kind = FIELD_TYPE[field]
    if kind not in ("id", "date"):
        return None
    want, goods = normalise(field, value), _goods(segs)
    for s in segs if kind == "id" else ():              # the same label again, with something that has no digits: "Invoice No: XYZ"
        for key, _, b in classify(s.text, frozenset({"invoice_no"})):
            if (m := re.match(r"\s*[:#=]\s*([^\W\d_]{2,})\s*$", s.text[b:])) and _squeeze(m[1]) not in _squeeze(value) and (s.words is None or min((s.words[i].conf for i in set(s.src) if i >= 0), default=0) >= 80):
                return s.text
    for s in segs:
        for m in (_ID if kind == "id" else _DATE).finditer(s.text):
            token = m[0]
            if normalise(field, token) == want or _squeeze(token) in _squeeze(value) or _squeeze(value) in _squeeze(token):
                continue
            if kind == "date" and parse_date(token) is None or kind == "id" and (len(re.sub(r"\W", "", token)) < 3 or any(d.start() <= m.start() and m.end() <= d.end() and parse_date(d[0]) for d in _DATE.finditer(s.text)) or re.fullmatch(r"\d[\d,]*\.\d\d", token)):
                continue
            if s.words is not None and min((s.words[i].conf for i in s.src[m.start():m.end()] if i >= 0), default=0) < 80 or _squeeze(token) in known:
                continue
            if kind == "id" and (_PLACES.search(s.text) or state_in(s.text.casefold())[1]):       # "Plot No. 12-B, Clock Tower Lane"
                continue
            label, article = s.text[:m.start()], goods[0] < s.box[1] < goods[1]
            if kind == "id" and re.match(r"[\d,.]+/-", s.text[m.start():]) or re.search(r"(₹|\brs\.?|\binr)\s*$", label, re.I):
                continue                                # money
            if s.words is not None and re.search(r"\w", label) and min((s.words[i].conf for i in s.src[:m.start()] if i >= 0), default=0) < 80:
                continue
            if re.search(r"\w", label):
                if _unknown_label(re.split(r"[|;]|\s{3,}", label)[-1], kind, token, article):
                    return s.text
                continue
            if re.search(r"\w", s.text[m.end():]) or s.table is not None and sum(t.table == s.table and same_row(t.box, s.box) for t in segs) > 4:
                continue                                # a line of goods
            left = [t for t in segs if t is not s and t.table == s.table and t.box[2] <= s.box[0] + 1 and same_row(t.box, s.box)]
            line = s.box[3] - s.box[1]
            above = [t for t in segs if t is not s and t.table == s.table and same_column(t.box, s.box) and -0.4 * line <= s.box[1] - t.box[3] < (0.5 if s.words is None else 1.5 * line)]
            for t in (max(left, key=lambda t: t.box[2], default=None), max(above, key=lambda t: t.box[3], default=None)):
                if t is not None and (t.words is None or min((t.words[i].conf for i in set(t.src) if i >= 0), default=0) >= 80) \
                        and not re.search(r"\d", t.text) and _unknown_label(t.text, kind, token, article):
                    return f"{t.text} {s.text}"
    return None


def squeezed(segs: Sequence[Seg]) -> str:
    return "\n".join(_squeeze(s.text) for s in segs)


def _squeeze(text: str) -> str:
    return re.sub(r"\W", "", text).casefold()
