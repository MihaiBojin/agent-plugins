"""How simple a document reads: its length, sentence and word lengths, readability, the marks rules forbid, and
the habits of machine-written text that a pattern can find."""

import re

from metrics import CONTRACTION, sentences

WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")
PASSIVE = re.compile(r"\b(?:is|are|was|were|be|been|being)\s+(?:\w+ly\s+)?\w+ed\b", re.IGNORECASE)
# The humanizer's tells that a pattern can find. One-line closers, forced triads and inflation need the judge.
TELLS = {
    # An en dash between two digits is a numeric range, such as 20–25 °C, which the rule allows.
    'dashes': re.compile(r'—|(?<!\d)–|–(?!\d)| -- '),
    'contrasts': re.compile(r"\bnot (?:just|only|merely)\b|\bit'?s not\b[^.\n]{0,60}[,;] it'?s\b"
                            r"|\bthis (?:does not|doesn't) mean\b|, no \w+ing\b", re.IGNORECASE),
    'ai_words': re.compile(r'\b(?:additionally|align(?:s|ed)? with|crucial|delve[sd]?|enhanc\w*|garner\w*|'
                           r'intricate|meticulous\w*|pivotal|showcas\w*|testament|underscor\w*|valuable|vibrant|'
                           r'seamless\w*|leverag\w*|robust)\b', re.IGNORECASE),
    'bold_labels': re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+\*\*[^*\n]+\*\*', re.MULTILINE),
    'staged_openers': re.compile(r"\b(?:let'?s (?:dive|explore|break)|here'?s (?:the thing|what you need)|"
                                 r'without further ado)\b', re.IGNORECASE),
    'ing_riders': re.compile(r', (?:ensuring|highlighting|underscoring|emphasizing|reflecting|showcasing|'
                             r'fostering|contributing to)\b', re.IGNORECASE),
}
# A dash right after a time at the start of a line, such as "09:12 — Dana merged": a separator, not a connector.
TIMELINE_DASH = re.compile(r'^[\s*+|-]*\**\d{1,2}:\d{2}(?::\d{2})?\b[^—–\n]{0,24}[—–]', re.MULTILINE)

# A colon inside a sentence that joins two clauses, as a dash would: "The run failed: the disk was full."
COLON = re.compile(r"(?<=[A-Za-z)\]\"”']): (?=[a-z])")
# Where the clause that a colon closes starts: after a sentence end, a table cell, bold markers or a bracket.
CLAUSE_START = re.compile(r'[.!?|;]\s|\*\*|[(\[]')


def colon_connectors(text):
    """Colons with a clause of three words or more before them, an upper bound for those that join clauses: one
    before a list written in the sentence counts too. A label such as "Note: restart it" or "Expected: 0 rows"
    is shorter, and so is a marker in brackets such as "[Missing: owner]"."""
    return sum(len(WORD.findall(CLAUSE_START.split(line[:found.start()])[-1])) >= 3
               for line in text.splitlines() for found in COLON.finditer(line))


def syllables(word):
    """Vowel groups, less a silent final e: a count good enough to compare documents, not to hyphenate."""
    word = word.lower().strip("'’-")
    groups = re.findall(r'[aeiouy]+', word)
    count = len(groups) - (word.endswith('e') and not word.endswith(('le', 'ee')) and len(groups) > 1)
    return max(count, 1)


def prose(text):
    """The text without code blocks and inline code, whose words are not the writer's to choose."""
    return re.sub(r'`[^`\n]*`', ' ', re.sub(r'```.*?```', ' ', text, flags=re.DOTALL))


def measure(text):
    lines = text.splitlines()
    words = WORD.findall(prose(text))
    spans = [len(WORD.findall(sentence)) for sentence in sentences(prose(text))]
    counts = [syllables(word) for word in words]
    per_sentence = sum(spans) / len(spans) if spans else 0.0
    per_word = sum(counts) / len(counts) if counts else 0.0
    return {
        'words': len(words),
        'sentences': len(spans),
        'words_per_sentence': round(per_sentence, 2),
        'long_sentences': sum(span > 25 for span in spans),
        'chars_per_word': round(sum(len(word) for word in words) / len(words), 2) if words else 0.0,
        'long_words_pct': round(100 * sum(count >= 3 for count in counts) / len(counts), 1) if counts else 0.0,
        # Flesch-Kincaid grade level: the school grade a reader needs, from sentence and word length.
        'grade': round(0.39 * per_sentence + 11.8 * per_word - 15.59, 2) if words else 0.0,
        'passive': len(PASSIVE.findall(prose(text))),
        'contractions': len(CONTRACTION.findall(prose(text))),
        'headings': sum(bool(re.match(r'\s*#{1,6}\s', line)) for line in lines),
        'bullets': sum(bool(re.match(r'\s*[-*+]\s', line)) for line in lines),
        'numbered_items': sum(bool(re.match(r'\s*\d+[.)]\s', line)) for line in lines),
        'tables': sum(bool(re.match(r'\s*\|?\s*:?-{3,}:?\s*\|', line)) for line in lines),
        **{name: len(pattern.findall(prose(text))) for name, pattern in TELLS.items()},
        'timeline_dashes': len(TIMELINE_DASH.findall(prose(text))),
        # Not in TELLS: no rule forbids it yet, and the count exists to decide whether one should.
        'colon_connectors': colon_connectors(prose(text)),
    }


def tells_per_1000(values):
    """Pattern tells per 1,000 words, with a dash that separates a time from its event left out."""
    found = sum(values.get(name, 0) for name in TELLS) - values.get('timeline_dashes', 0)
    return 1000 * found / values['words'] if values.get('words') else 0.0
