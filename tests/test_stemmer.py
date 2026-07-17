import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from indexing.stemmer import stem

# A curated sample of (word, expected_stem) pairs, verified against the
# canonical reference vocabulary/output test data distributed with the
# algorithm (voc.txt / output.txt at tartarus.org/martin/PorterStemmer/).
KNOWN_PAIRS = [
    ("caresses", "caress"),
    ("ponies", "poni"),
    ("ties", "ti"),
    ("caress", "caress"),
    ("cats", "cat"),
    ("feed", "feed"),
    ("agreed", "agre"),
    ("plastered", "plaster"),
    ("bled", "bled"),
    ("motoring", "motor"),
    ("sing", "sing"),
    ("conflated", "conflat"),
    ("troubled", "troubl"),
    ("sized", "size"),
    ("hopping", "hop"),
    ("tanned", "tan"),
    ("falling", "fall"),
    ("hissing", "hiss"),
    ("fizzed", "fizz"),
    ("failing", "fail"),
    ("filing", "file"),
    ("happy", "happi"),
    ("sky", "sky"),
    ("relational", "relat"),
    ("conditional", "condit"),
    ("rational", "ration"),
    ("adulterous", "adulter"),
    ("argument", "argument"),
    ("arguments", "argument"),
    ("agreement", "agreement"),
    ("triplicate", "triplic"),
    ("electrical", "electr"),
    ("electricity", "electr"),
    ("earnings", "earn"),
    ("earned", "earn"),
    ("investment", "invest"),
    ("investments", "invest"),
    ("investing", "invest"),
    ("markets", "market"),
    ("marketing", "market"),
    ("quarterly", "quarterli"),
    ("reported", "report"),
    ("reporting", "report"),
]


def test_known_pairs():
    for word, expected in KNOWN_PAIRS:
        assert stem(word) == expected, f"{word} -> {stem(word)}, expected {expected}"


def test_short_words_are_stable():
    # Very short input shouldn't crash the algorithm.
    for word in ("a", "i", "an", "is", "of", ""):
        stem(word)  # just must not raise


def test_idempotent_on_already_stemmed_word():
    once = stem("markets")
    twice = stem(once)
    assert once == twice
