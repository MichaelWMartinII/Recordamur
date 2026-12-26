"""
Tell a changed value from a different fact.

"The API rate limit is 100 requests" and "The API rate limit is 250 requests"
are one fact whose value changed.  "Room 101 has a projector" and "Room 102
has a projector" are two facts.  Both pairs differ by one number, so word
overlap cannot separate them; where the number stands in the sentence can.
"""

from __future__ import annotations

import re

_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
          r"|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b\.?")
_DATE = (rf"{_MONTH}(?:\s+\d{{1,2}}(?:st|nd|rd|th)?\b(?!:))?(?:,?\s+\d{{4}}\b)?"
         rf"|\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTH}(?:\s+\d{{4}}\b)?"
         r"|\d{4}-\d{2}-\d{2}\b"
         r"|\d{1,2}/\d{1,2}(?:/\d{2,4})?\b"
         r"|Q[1-4]\b(?:\s+\d{4}\b)?"
         r"|(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b")
_NUMBER = r"\d{1,2}:\d{2}(?:\s?[ap]m\b)?|[$€£]?v?\d[\d,]*(?:\.\d+)*(?:%|[A-Za-z]{1,3}\b)?"
_VALUE = re.compile(rf"(?<![\w.-])(?:(?P<date>{_DATE})|(?P<number>{_NUMBER}))(?![\w-])")

_FILLER = {"a", "an", "the", "now", "currently", "just"}
_DATE_VERBS = {"is", "are", "expires", "ends", "starts", "begins"}
_VERBS = _DATE_VERBS | {
    "has", "have", "costs", "cost", "takes", "uses", "equals", "allows", "lasts",
    "weighs", "earns", "pays", "needs", "supports", "runs", "requires", "keeps",
    "retains", "defaults", "listens", "polls", "retries", "gets",
}
# An event is something that happened and is never corrected by the next one,
# unless it is a plan: a deadline can move.
_PLANS = {"deadline", "due", "target", "launch", "release", "eta"}


def _values(text: str) -> list[str]:
    out = []
    for m in _VALUE.finditer(text):
        out.append(re.sub(r"[\s,.]+$|,", "", m.group().lower()))
    return out


def value_changed(a: str, b: str) -> bool:
    """The two texts hold different numbers, dates or amounts."""
    return sorted(_values(a)) != sorted(_values(b))


def _shape(text: str) -> tuple[list[str], int]:
    """Words with every value replaced by "\\0", and where the first one stands."""
    words = [
        w for w in re.findall(r"\0|[^\W_]+(?:['’-][^\W_]+)*", _VALUE.sub(" \0 ", text).lower())
        if w not in _FILLER
    ]
    return words, words.index("\0") if "\0" in words else -1


def corrects(new: str, old: str, event: bool = False) -> bool:
    """
    Is ``new`` the statement ``old`` with its value changed?

    Everything but one value must match, and that value must be the first one
    after a present-tense verb.  Before the verb it names the thing ("Room
    101 has…"); after another value it qualifies ("$500 for April").  When in
    doubt the answer is no: two facts kept side by side can still be
    corrected by hand, while a wrong yes hides a true fact.
    """
    shape, at = _shape(new)
    if not event:
        plain, other = " ".join(shape), " ".join(_shape(old)[0])
        if ("no longer " in plain) != ("no longer " in other) and _values(new) == _values(old):
            return plain.replace("no longer ", "") == other.replace("no longer ", "")
    if at < 0 or _shape(old)[0] != shape:
        return False
    # A value before the verb is part of the name ("The v3 launch is on…"), so look past it.
    verb = next((i for i, w in enumerate(shape) if w in _VERBS), len(shape))
    k = shape[:verb].count("\0")
    mine, theirs = list(_VALUE.finditer(new)), list(_VALUE.finditer(old))
    a, b = _values(new), _values(old)
    if len(a) != len(b) or k >= len(a) or a[k] == b[k] or a[:k] + a[k + 1:] != b[:k] + b[k + 1:]:
        return False
    stands = [i for i, w in enumerate(shape) if w == "\0"][k]
    dated = bool(mine[k].group("date") or theirs[k].group("date"))
    before = set(shape[:stands])
    if event and not before & _PLANS:
        return False
    return bool(before & (_DATE_VERBS if dated else _VERBS))


# ---------------------------------------------------------------------------
# A changed name: "Juniper's router is a Halden X2" / "Juniper's router is an Ostrea 440"
# ---------------------------------------------------------------------------

_IS = {"is", "are", "was", "were", "lives", "live"}      # one value at a time
_MAY_HAVE_TWO = {"has", "have", "uses", "use", "runs", "run", "pays", "pay", "keeps", "keep"}
_SMALL = _FILLER | {"of", "in", "on", "at", "to", "for", "with", "and", "or", "by", "our", "my", "their", "its", "it", "that", "this", "as"}
_DENIAL = {"does", "do", "did", "not", "no", "longer", "never"}
# From here on a sentence explains or dates its value. Nothing else is cut: "on staging" says which one it is.
_ASIDE = re.compile(r",?\s(?:because|since|replacing|previously|taking over|(?:changed|moved|switched|up|down) from|instead of|as of|so that)\b.*", re.I | re.S)
_DATED = re.compile(rf"\s*\((?=[^)]*(?:{_DATE}))(?:as of|stated|noted|reported|recorded|confirmed|since|decided)\b[^)]*\)", re.I)


def core(text: str) -> str:
    """The claim alone: "Runs at 5am (as of 2 May), moved from 4am because…" → "Runs at 5am"."""
    text = re.sub(rf"^As of (?:{_DATE}),?\s+", "", _DATED.sub("", text.strip()), flags=re.I)
    return _ASIDE.sub("", text).strip().rstrip(".")


def _claim(text: str) -> tuple[frozenset[str], str, list[str]] | None:
    """(the words that name the thing, the verb, the words of its value), or None when there is no plain "X is Y"."""
    words = re.findall(r"[^\s,;:!?\"“”()]+|[,;]", core(text))
    for i, word in enumerate(words):
        verb = word.lower()
        if i and verb in _IS | _MAY_HAVE_TWO:
            head = [re.sub(r"['’]s?$", "", w.strip(".")) for w in words[:i]]
            tail = [w.strip(".,;*`'") for w in words[i + 1:]]
            return (frozenset(w.lower() for w in head if w.lower() not in _SMALL | _DENIAL and w not in ",;"), verb,
                    [w for w in tail if w and w.lower() not in _SMALL])
    return None


def same_thing(a: str, b: str) -> bool:
    """False when both plainly name what they are about, and it is not the same thing."""
    x, y = _claim(a), _claim(b)
    return x is None or y is None or x[0] == y[0]


def renames(new: str, old: str, sure: bool = True) -> bool:
    """
    Do both give a value for the same thing, and a different one?

    Every word before the verb must match, because that is where the thing is
    named: "Alder's contact is Rosa" says nothing about Birch's contact, or
    about Alder's router.  The words that differ after it must look like names
    or amounts, so "the server is in Ohio" and "the server is slow" both stand.

    sure=False also accepts verbs that can hold for two values at once ("the
    shop uses Stripe" / "uses Square"): enough to point at, not to act on.
    """
    a, b = _claim(new), _claim(old)
    if a is None or b is None or a[0] != b[0] or a[1] != b[1] or not a[0]:
        return False
    if a[1] in _MAY_HAVE_TWO and sure:
        return False
    before = re.split(rf"\s{a[1]}\s", core(new), maxsplit=1, flags=re.I)[0].split()
    bare_name = all(w[:1].isupper() for w in before if w.lower() not in _SMALL)
    called = [w.lower() for w in a[2][:1]] == ["called"]
    if bare_name and a[1] in {"is", "are", "was", "were"} and not called:
        return False          # "Alder is …" can be followed by any number of true things
    mine, theirs = {w.lower(): w for w in a[2]}, {w.lower(): w for w in b[2]}
    changed = [w for k, w in mine.items() if k not in theirs], [w for k, w in theirs.items() if k not in mine]
    if a[1] in _MAY_HAVE_TWO and len(a[2]) > 1 and not mine.keys() & theirs.keys():
        return False          # "has 27 computers" / "has an Ostrea router"
    return all(side and all(re.search(r"[A-Z\d]", w) for w in side) for side in changed)
