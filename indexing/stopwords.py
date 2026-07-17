"""
A standard general-purpose English stopword list: high-frequency
function words (articles, pronouns, prepositions, auxiliary verbs,
conjunctions) that carry little discriminative value for ranking and
would otherwise dominate every posting list in the index.

Deliberately NOT included: finance-specific words that look generic but
are informative in this corpus ("up", "down", "over", "under" can be
meaningful in headlines like "stocks up" / "Fed under pressure"), so
this list sticks to closed-class function words only.
"""

STOPWORDS = frozenset(
    """
    a about above after again against all am an and any are aren't as at
    be because been before being below between both but by
    can't cannot could couldn't
    did didn't do does doesn't doing don't down during
    each
    few for from further
    had hadn't has hasn't have haven't having he he'd he'll he's her here
    here's hers herself him himself his how how's
    i i'd i'll i'm i've if in into is isn't it it's its itself
    let's
    me more most mustn't my myself
    no nor not
    of off on once only or other ought our ours ourselves out own
    same shan't she she'd she'll she's should shouldn't so some such
    than that that's the their theirs them themselves then there there's
    these they they'd they'll they're they've this those through to too
    under until up
    very
    was wasn't we we'd we'll we're we've were weren't what what's when
    when's where where's which while who who's whom why why's with won't
    would wouldn't
    you you'd you'll you're you've your yours yourself yourselves
    """.split()
)
