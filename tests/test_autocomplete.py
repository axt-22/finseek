import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from indexing.autocomplete import PhraseTrie, build_from_titles


def test_single_word_prefix_matches_whole_word():
    trie = PhraseTrie()
    trie.add_title("Tesla earnings beat expectations")
    assert "Tesla" in trie.suggest("Tes")


def test_prefix_matches_multi_word_phrases_too():
    trie = PhraseTrie()
    trie.add_title("Tesla earnings beat expectations")
    trie.add_title("Tesla stock surges on delivery numbers")

    suggestions = trie.suggest("Tes")
    assert "Tesla" in suggestions
    assert "Tesla earnings" in suggestions
    assert "Tesla stock" in suggestions


def test_more_common_phrases_rank_first():
    trie = PhraseTrie()
    trie.add_title("Tesla earnings beat expectations")
    trie.add_title("Tesla earnings top forecasts")
    trie.add_title("Tesla stock dips")

    suggestions = trie.suggest("Tesla e", limit=5)
    assert suggestions[0] == "Tesla earnings"  # appears in 2 titles vs 0 others matching "Tesla e"


def test_case_insensitive_matching_preserves_first_seen_casing():
    trie = PhraseTrie()
    trie.add_title("Tesla earnings beat expectations")
    assert trie.suggest("tesla")[0] == "Tesla"
    assert trie.suggest("TESLA")[0] == "Tesla"


def test_no_match_returns_empty_list():
    trie = PhraseTrie()
    trie.add_title("Tesla earnings beat expectations")
    assert trie.suggest("xyz") == []


def test_empty_prefix_returns_empty_list():
    trie = PhraseTrie()
    trie.add_title("Tesla earnings beat expectations")
    assert trie.suggest("") == []
    assert trie.suggest("   ") == []


def test_phrase_length_is_capped_by_max_phrase_words():
    trie = PhraseTrie(max_phrase_words=2)
    trie.add_title("Tesla earnings beat expectations today")
    suggestions = trie.suggest("Tesla", limit=50)
    assert "Tesla earnings" in suggestions
    assert "Tesla earnings beat" not in suggestions  # 3 words > max_phrase_words=2


def test_limit_caps_number_of_suggestions():
    trie = PhraseTrie()
    for i in range(10):
        trie.add_title(f"Tesla update number {i}")
    suggestions = trie.suggest("Tesla", limit=3)
    assert len(suggestions) == 3


def test_build_from_titles_handles_none_and_empty():
    trie = build_from_titles(["Tesla earnings beat expectations", None, "", "  "])
    assert "Tesla" in trie.suggest("Tes")
    assert trie.titles_indexed == 2  # None/empty titles are skipped, not counted


def test_punctuation_is_stripped_from_words():
    trie = PhraseTrie()
    trie.add_title('Fed Chair says: "rates will pause."')
    assert "Fed" in trie.suggest("Fed")
    # the trailing colon/quote shouldn't leak into the stored phrase
    suggestions = trie.suggest("says")
    assert suggestions[0] == "says"  # exact bare word, not "says:" or "says\""
