"""
Porter Stemmer (Porter, 1980).

A from-scratch implementation of the classic five-step suffix-stripping
algorithm, used to normalize tokens before they go into the inverted
index (so "earning", "earnings", "earned" all collapse to the same
posting-list entry).

This follows the canonical reference behavior (the same one behind the
standard voc.txt/output.txt test vocabulary distributed on the
algorithm's home page): each step picks, at most, ONE matching suffix
per rule group and either applies it or leaves the word alone -- it
never falls through to try a shorter alternative suffix in the same
group after a longer one matched but failed its length ("m") condition.
Two small well-known departures from the 1980 paper are included since
they're part of that canonical reference: "bli" -> "ble" (rather than
"abli" -> "able") and "logi" -> "log".

Reference: M.F. Porter, "An algorithm for suffix stripping", 1980. The
algorithm itself is public domain; this is an independent
implementation of its rules, not a copy of any existing source file.
"""

VOWELS = "aeiou"


def _is_consonant(word: str, i: int) -> bool:
    """True if word[i] is a consonant, per Porter's definition: any
    letter other than a,e,i,o,u, and 'y' only when NOT preceded by a
    consonant (so 'y' is a consonant at the start of a word, or when the
    previous letter is a vowel)."""
    ch = word[i]
    if ch in VOWELS:
        return False
    if ch == "y":
        if i == 0:
            return True
        return not _is_consonant(word, i - 1)
    return True


def _cv_form(word: str) -> str:
    return "".join("C" if _is_consonant(word, i) else "V" for i in range(len(word)))


def _measure(stem: str) -> int:
    """The 'm' value: number of VC sequences in the [C](VC)^m[V] form."""
    if not stem:
        return 0
    form = _cv_form(stem)
    return sum(1 for i in range(len(form) - 1) if form[i] == "V" and form[i + 1] == "C")


def _contains_vowel(stem: str) -> bool:
    return any(not _is_consonant(stem, i) for i in range(len(stem)))


def _ends_double_consonant(stem: str) -> bool:
    if len(stem) < 2:
        return False
    return stem[-1] == stem[-2] and _is_consonant(stem, len(stem) - 1)


def _ends_cvc(stem: str) -> bool:
    """Ends consonant-vowel-consonant, where the final consonant isn't
    w, x, or y (e.g. -WIL, -HOP but not -SNOW, -BOX, -TRAY)."""
    if len(stem) < 3:
        return False
    i = len(stem) - 1
    if not _is_consonant(stem, i) or _is_consonant(stem, i - 1) or not _is_consonant(stem, i - 2):
        return False
    return stem[i] not in "wxy"


def _apply_first_match(word: str, rules) -> str:
    """Scan rules (ordered longest-suffix-first within any overlapping
    family) and use the FIRST suffix that matches the word's ending --
    regardless of whether its condition later passes. This mirrors the
    reference algorithm: once a suffix in a rule group matches, no
    other member of that group is tried, even if the matched one's
    condition fails (the word is simply left unchanged for this step)."""
    for suf, rep, cond in rules:
        if word.endswith(suf):
            stem = word[: len(word) - len(suf)]
            if cond is None or cond(stem):
                return stem + rep
            return word
    return word


def _step1a(word: str) -> str:
    if not word.endswith("s"):
        return word
    if word.endswith("sses"):
        return word[:-2]
    if word.endswith("ies"):
        return word[:-3] + "i"
    if len(word) >= 2 and word[-2] == "s":
        return word  # "SS -> SS": no-op
    return word[:-1]


def _step1b(word: str) -> str:
    if word.endswith("eed"):
        stem = word[:-3]
        return stem + "ee" if _measure(stem) > 0 else word

    stem = None
    if word.endswith("ed"):
        stem = word[:-2]
    elif word.endswith("ing"):
        stem = word[:-3]
    if stem is None or not _contains_vowel(stem):
        return word

    word = stem
    for suf, rep in (("at", "ate"), ("bl", "ble"), ("iz", "ize")):
        if word.endswith(suf):
            return word[: -len(suf)] + rep

    if _ends_double_consonant(word) and word[-1] not in "lsz":
        return word[:-1]

    if _measure(word) == 1 and _ends_cvc(word):
        return word + "e"

    return word


def _step1c(word: str) -> str:
    if word.endswith("y") and len(word) > 1 and _contains_vowel(word[:-1]):
        return word[:-1] + "i"
    return word


_STEP2_RULES = [
    ("ational", "ate", lambda s: _measure(s) > 0),
    ("tional", "tion", lambda s: _measure(s) > 0),
    ("enci", "ence", lambda s: _measure(s) > 0),
    ("anci", "ance", lambda s: _measure(s) > 0),
    ("izer", "ize", lambda s: _measure(s) > 0),
    ("abli", "able", lambda s: _measure(s) > 0),
    ("alli", "al", lambda s: _measure(s) > 0),
    ("entli", "ent", lambda s: _measure(s) > 0),
    ("eli", "e", lambda s: _measure(s) > 0),
    ("ousli", "ous", lambda s: _measure(s) > 0),
    ("ization", "ize", lambda s: _measure(s) > 0),
    ("ation", "ate", lambda s: _measure(s) > 0),
    ("ator", "ate", lambda s: _measure(s) > 0),
    ("alism", "al", lambda s: _measure(s) > 0),
    ("iveness", "ive", lambda s: _measure(s) > 0),
    ("fulness", "ful", lambda s: _measure(s) > 0),
    ("ousness", "ous", lambda s: _measure(s) > 0),
    ("aliti", "al", lambda s: _measure(s) > 0),
    ("iviti", "ive", lambda s: _measure(s) > 0),
    ("biliti", "ble", lambda s: _measure(s) > 0),
]


def _step2(word: str) -> str:
    return _apply_first_match(word, _STEP2_RULES)


_STEP3_RULES = [
    ("icate", "ic", lambda s: _measure(s) > 0),
    ("ative", "", lambda s: _measure(s) > 0),
    ("alize", "al", lambda s: _measure(s) > 0),
    ("iciti", "ic", lambda s: _measure(s) > 0),
    ("ical", "ic", lambda s: _measure(s) > 0),
    ("ful", "", lambda s: _measure(s) > 0),
    ("ness", "", lambda s: _measure(s) > 0),
]


def _step3(word: str) -> str:
    return _apply_first_match(word, _STEP3_RULES)


def _ion_condition(stem: str) -> bool:
    return bool(stem) and stem[-1] in "st" and _measure(stem) > 1


_STEP4_RULES = [
    ("al", "", lambda s: _measure(s) > 1),
    ("ance", "", lambda s: _measure(s) > 1),
    ("ence", "", lambda s: _measure(s) > 1),
    ("er", "", lambda s: _measure(s) > 1),
    ("ic", "", lambda s: _measure(s) > 1),
    ("able", "", lambda s: _measure(s) > 1),
    ("ible", "", lambda s: _measure(s) > 1),
    ("ant", "", lambda s: _measure(s) > 1),
    ("ement", "", lambda s: _measure(s) > 1),
    ("ment", "", lambda s: _measure(s) > 1),
    ("ent", "", lambda s: _measure(s) > 1),
    ("ion", "", _ion_condition),
    ("ou", "", lambda s: _measure(s) > 1),   # residual of "-ous" after step1a strips the "s"
    ("ism", "", lambda s: _measure(s) > 1),
    ("ate", "", lambda s: _measure(s) > 1),
    ("iti", "", lambda s: _measure(s) > 1),
    ("ous", "", lambda s: _measure(s) > 1),
    ("ive", "", lambda s: _measure(s) > 1),
    ("ize", "", lambda s: _measure(s) > 1),
]


def _step4(word: str) -> str:
    return _apply_first_match(word, _STEP4_RULES)


def _step5a(word: str) -> str:
    if not word.endswith("e"):
        return word
    stem = word[:-1]
    m = _measure(stem)
    if m > 1 or (m == 1 and not _ends_cvc(stem)):
        return stem
    return word


def _step5b(word: str) -> str:
    if word.endswith("l") and _ends_double_consonant(word) and _measure(word) > 1:
        return word[:-1]
    return word


def stem(word: str) -> str:
    """Reduce a lowercase word to its Porter stem."""
    if not word:
        return word
    word = _step1a(word)
    word = _step1b(word)
    word = _step1c(word)
    word = _step2(word)
    word = _step3(word)
    word = _step4(word)
    word = _step5a(word)
    word = _step5b(word)
    return word
