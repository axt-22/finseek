"""
Phase 4: trie-based autocomplete.

Builds a character-trie over word-level phrases extracted from article
titles (e.g. "Tesla earnings beat expectations" contributes "Tesla",
"Tesla earnings", "earnings beat", "beat expectations", ... up to
max_phrase_words long), so a prefix like "Tes" can complete to whole
phrases ("Tesla", "Tesla earnings") rather than just single words.

This intentionally lives outside BaseStorage: it's a derived, in-memory
structure rebuilt from titles already in storage, not something that
needs its own persistence or write path.
"""
DEFAULT_MAX_PHRASE_WORDS = 4
_STRIP_CHARS = ".,!?\"'\u2018\u2019\u201c\u201d:;()[]{}"


class _TrieNode:
    __slots__ = ("children", "display", "count")

    def __init__(self):
        self.children: dict[str, "_TrieNode"] = {}
        self.display: str | None = None  # first-seen casing for this phrase
        self.count: int = 0              # how many titles contributed this phrase


class PhraseTrie:
    def __init__(self, max_phrase_words: int = DEFAULT_MAX_PHRASE_WORDS):
        self.root = _TrieNode()
        self.max_phrase_words = max_phrase_words
        self.titles_indexed = 0

    def add_title(self, title: str | None):
        """Extract every word-boundary-aligned phrase (length 1..max_phrase_words)
        from one title and insert each into the trie. Matching is
        case-insensitive (keyed by lowercase); the first casing seen for
        a given phrase is what gets suggested."""
        if not title:
            return
        words = [w.strip(_STRIP_CHARS) for w in title.split()]
        words = [w for w in words if w]
        n = len(words)
        for i in range(n):
            for j in range(i + 1, min(i + self.max_phrase_words, n) + 1):
                self._insert(" ".join(words[i:j]))
        self.titles_indexed += 1

    def _insert(self, phrase: str):
        node = self.root
        for ch in phrase.lower():
            node = node.children.setdefault(ch, _TrieNode())
        if node.display is None:
            node.display = phrase
        node.count += 1

    def suggest(self, prefix: str, limit: int = 5) -> list[str]:
        """Phrases beginning with `prefix` (case-insensitive), ranked by
        how many titles contributed them (most common first), tied
        broken alphabetically. Empty list for an empty prefix or one
        with no matches."""
        prefix = (prefix or "").strip()
        if not prefix:
            return []

        node = self.root
        for ch in prefix.lower():
            node = node.children.get(ch)
            if node is None:
                return []

        matches: list[tuple[str, int]] = []
        self._collect(node, matches)
        matches.sort(key=lambda pair: (-pair[1], pair[0]))
        return [display for display, _ in matches[:limit]]

    def _collect(self, node: _TrieNode, out: list[tuple[str, int]]):
        if node.display is not None:
            out.append((node.display, node.count))
        for child in node.children.values():
            self._collect(child, out)


def build_from_titles(titles, max_phrase_words: int = DEFAULT_MAX_PHRASE_WORDS) -> PhraseTrie:
    trie = PhraseTrie(max_phrase_words=max_phrase_words)
    for title in titles:
        trie.add_title(title)
    return trie
