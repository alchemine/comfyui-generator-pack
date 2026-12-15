"""Core logic: tag spelling and the bucket ClassifyTags and WeightTags sort tags into.

Standalone (no ComfyUI dependency) so it can be unit-tested and reused.
"""

import re

try:
    from . import tag_category, tag_characters
    from .tag_data import (
        CLOTHES,
        CATEGORIES,
        ACCESSORIES,
        PATTERNS,
        PATTERN_EXCEPTIONS,
    )
except ImportError:
    import tag_category
    import tag_characters
    from tag_data import (
        CLOTHES,
        CATEGORIES,
        ACCESSORIES,
        PATTERNS,
        PATTERN_EXCEPTIONS,
    )

_WEIGHT_RE = re.compile(r"^(.+):[0-9.-]+\s*$")


def unwrap(tag):
    """Strip the weight syntax, keeping the tag's own spelling.

    Only a wrapper is syntax: "(smile:1.2)", "((smile))" and "[smile]"
    are smile, while ":)" and "star (sky)" keep their parentheses and
    ":3" keeps its digit.
    """
    t = tag.strip()
    while len(t) > 1 and t[0] + t[-1] in ("()", "[]"):
        t = t[1:-1]
    if m := _WEIGHT_RE.match(t):
        t = m.group(1)
    return t


def normalize(tag):
    """Lowercase, underscores->spaces, strip weights/parens/backslashes."""
    t = unwrap(tag).lower()
    t = t.replace("\\(", "(").replace("\\)", ")")
    t = t.replace("_", " ")
    return re.sub(r"\s+", " ", t).strip()


def split_prompt(prompt):
    return [normalize(t) for t in prompt.split(",") if normalize(t)]


# --- lookup tables ---------------------------------------------------------

_TAG_INDEX = {}  # tag -> (category, subcat or None)
for _sub, _tags in CLOTHES.items():
    for _t in _tags:
        _TAG_INDEX.setdefault(normalize(_t), ("clothes", _sub))
for _cat, _tags in CATEGORIES.items():
    for _t in _tags:
        _TAG_INDEX.setdefault(normalize(_t), (_cat, None))
for _t in ACCESSORIES:
    _TAG_INDEX.setdefault(normalize(_t), ("accessories", None))


def classify(tag):
    """Return (category, subcategory) for a normalized tag, or (None, None)."""
    if tag in _TAG_INDEX:
        return _TAG_INDEX[tag]
    if tag in PATTERN_EXCEPTIONS:
        return (None, None)
    for suffix, cat, sub in PATTERNS:
        # word-boundary match; compound words (sundress, microskirt) allowed
        # for longer suffixes only, to avoid e.g. "zebra" ~ "bra".
        if (
            tag == suffix
            or tag.endswith(" " + suffix)
            or (len(suffix) >= 5 and tag.endswith(suffix))
        ):
            return (cat, sub)
    return (None, None)


# --- subject tags ----------------------------------------------------------

# Character-count/gender tags. They legitimately co-occur rarely with
# opposite-gender body tags (1boy vs large breasts: cos 0.82, lift 0.00),
# but that is not a same-axis substitution -- never remove them.
_SUBJECT_RE = re.compile(r"^\d+\+?\s*(boy|girl|other)s?$")  # 1boy, 2girls, 6+girls
_SUBJECT_TAGS = {
    "solo",
    "solo focus",
    "male focus",
    "female focus",
    "multiple boys",
    "multiple girls",
    "no humans",
    "everyone",
    "loli",
}


def is_subject(tag):
    """True for character count/gender tags (1boy, 2girls, solo, ...)."""
    return tag in _SUBJECT_TAGS or bool(_SUBJECT_RE.match(tag))


# --- co-occurrence ---------------------------------------------------------

CATEGORY_GROUPS = {
    "body": ("body", "hair", "eyes"),
    "pose": ("pose", "sex"),
    "bg_details": ("objects", "lighting", "effects"),
}

BUCKETS = (
    "subject",
    "pose",
    "expressions",
    "body",
    "clothes",
    "background",
    "bg_details",
    "framing",
    "character",
    "others",
)

# category (categories_v2.2.json) -> bucket. The categories no widget
# draws -- creatures, style, text, meta, concept -- land in others.
_CATEGORY_BUCKET = {
    category: bucket
    for bucket in BUCKETS
    for category in CATEGORY_GROUPS.get(bucket, (bucket,))
}

# tag_data classify() category -> bucket, for tags without a wiki group
_STATIC_BUCKET = {
    "clothes": "clothes",
    "accessories": "clothes",
    "pose": "pose",
    "expression": "expressions",
    "eye_color": "body",
    "hair_length": "body",
    "hair_style": "body",
    "hair_color": "body",
    "background": "background",
}


def bucket_of(tag):
    """Return the bucket name for a normalized tag."""
    if is_subject(tag):
        return "subject"
    if tag in tag_characters.character_names():
        return "character"

    labels = tag_category.load_labels()
    if labels and labels.knows(tag):
        return _CATEGORY_BUCKET.get(labels.category_name(tag), "others")

    cat, _sub = classify(tag)
    if cat is not None:
        return _STATIC_BUCKET.get(cat, "others")
    # last-resort suffix heuristics for common unmapped variants
    if tag.endswith(" hair"):
        return "body"
    if tag.endswith(" eyes"):
        return "body"
    return "others"


def classify_tags(text):
    """Split a prompt and group its tags by bucket.

    Returns {bucket: [tag, ...]} with every bucket present (possibly
    empty), tags in input order, duplicates dropped.
    """
    out = {b: [] for b in BUCKETS}
    seen = set()
    for t in split_prompt(text):
        if t in seen:
            continue
        seen.add(t)
        out[bucket_of(t)].append(t)
    return out
