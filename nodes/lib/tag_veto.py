"""TagVeto: drop suggested tags that contradict the reference tags.

Runtime port of experiments/logic-v2.2.0.
Lift comes from the statistics file (artifact.STATS): the solo posts of
the 2026 Danbooru dump, over the 20,811 general tags of the sampler.
Once the reference tags put more than one figure in the picture (2girls,
hug, yuri, multiple views, ...), lift comes from all 9.23M posts instead:
two girls may well have blonde and red hair.

Which suggestion is *best* is subjective; which suggestion is
*impossible* is not. Two frequent tags that almost never share a post
are mutually exclusive in practice, which shows up as
lift = observed / expected co-occurrence far below 1.

Judgment rules:
  - veto when lift < lift_th. The default 0.5 vetoes pairs seen together
    under half as often as chance; a pair never seen together has lift 0
    and is vetoed at any threshold.
  - against a tag the generator drew, a pair never seen together counts
    only when chance alone would have put it together NEVER_MIN_EXPECTED
    times or more, in the table judged or across all posts: below that,
    never seeing it says nothing either way. A tag the user wrote keeps the
    strict reading, since its rarity is often why it was written
    ("affectionate" keeps "moaning" out though they would meet 1.3 times).
  - character-count/gender tags are only compared with each other
    (1boy vs large_breasts is avoidance, not substitution).
  - fixed tags are assumed consistent and always kept; surviving
    suggestions immediately become references.

lift_th is the only tuned parameter.
"""

import re
from collections import OrderedDict, namedtuple
from functools import lru_cache

try:
    from . import artifact, tag_alias, tag_solo, tag_subject
except ImportError:  # flat import (playground scripts put nodes/lib on sys.path)
    import artifact
    import tag_alias
    import tag_solo
    import tag_subject

DEFAULT_LIFT_TH = 0.5
# an unseen pair is evidence of avoidance at alpha 0.05 only when
# P(unseen) = e^-E < 0.05, i.e. E > ln 20 = 3.0
NEVER_MIN_EXPECTED = 3.0


# --- tag normalization -----------------------------------------------------

_WEIGHT_RE = re.compile(r":\s*-?[0-9.]+\s*$")
_SUBJECT_RE = re.compile(r"^\d+\+?(boy|girl|other)s?$")
_SUBJECT_TAGS = {
    "solo",
    "solo_focus",
    "male_focus",
    "female_focus",
    "multiple_boys",
    "multiple_girls",
    "multiple_others",
    "no_humans",
    "everyone",
}


def normalize(tag):
    """Prompt token -> Danbooru form: '(blonde hair:1.2)' -> 'blonde_hair'.

    Emphasis and weight are peeled off together, alternating until
    nothing more comes away. Weight is anchored to the end of the
    string, so stripping it once before the brackets leaves "(blonde
    hair:1.2)" as "blonde_hair:1.2" -- a tag no vocabulary has, silently
    dropping from the context the very tag the weight says matters most.

    The weight may be negative: "(particles:-1.2)" is a prompt asking
    for less of something, and leaving the minus unmatched left the tag
    as "particles:-1.2" -- out of every vocabulary, so the request was
    dropped rather than honoured. See weight_of for reading it.

    Renaming is deliberately not done here: which of a tag's spellings
    is the live one is a property of the table being asked, so each
    table folds the alias group onto its own vocabulary instead (see
    tag_alias.expand_index).
    """
    t = tag.strip().lower().replace("\\(", "(").replace("\\)", ")")
    previous = None
    while previous != t:
        previous = t
        # a weight needs a tag in front of it: ":3" is the emoticon
        t = _WEIGHT_RE.sub("", t).strip() or t
        if t.startswith("(") and t.endswith(")"):
            t = t[1:-1].strip()
    return re.sub(r"\s+", "_", t.replace("_", " ").strip())


def weight_of(tag):
    """The weight a prompt token carries, 1.0 when it names none.

    Only the outermost weight is read: "((blonde hair:1.2))" is 1.2 to
    everything here, since bracket emphasis multiplies on the diffusion
    side and means nothing to a co-occurrence table.
    """
    t = tag.strip().lower().replace("\\(", "(").replace("\\)", ")")
    while True:
        m = _WEIGHT_RE.search(t)
        if m and m.start():
            try:
                return float(m.group(0).lstrip(":").strip())
            except ValueError:
                return 1.0
        if t.startswith("(") and t.endswith(")"):
            t = t[1:-1].strip()
            continue
        return 1.0


def split_prompt_tags(prompt):
    """Prompt text -> its tags, with grouping brackets resolved.

    Commas inside an emphasis group belong to the group, not to the
    prompt: "1girl, (mother and son, age difference)" is three tags, not
    a "(mother and son" and an "age difference)". Splitting on every
    comma leaves those two halves unbalanced, and neither survives
    normalize() -- the group vanishes from the context entirely, which
    is the opposite of what wrapping it was meant to do.

    Escaped brackets are part of the tag ("bar \\(place\\)") and never
    group, so only unescaped ones open and close a level.
    """
    tags, depth, start = [], 0, 0
    for i, ch in enumerate(prompt):
        if ch == "(" and (i == 0 or prompt[i - 1] != "\\"):
            depth += 1
        elif ch == ")" and (i == 0 or prompt[i - 1] != "\\"):
            depth = max(0, depth - 1)
        elif ch == "," and depth == 0:
            tags.append(prompt[start:i])
            start = i + 1
    tags.append(prompt[start:])

    out = []
    for tag in tags:
        stripped = tag.strip()
        # a group is only worth reopening when it holds several tags;
        # "(blonde hair:1.2)" is one tag and normalize() handles it
        if stripped.startswith("(") and stripped.endswith(")") and "," in stripped:
            inner = _WEIGHT_RE.sub("", stripped[1:-1].strip()).strip()
            out.extend(split_prompt_tags(inner))
        elif stripped:
            out.append(tag)
    return out


@lru_cache(maxsize=None)
def is_subject(tag):
    """Character-count/gender tags (1boy, 2girls, solo, ...)."""
    return tag in _SUBJECT_TAGS or bool(_SUBJECT_RE.match(tag))


# --- the filter ------------------------------------------------------------

Verdict = namedtuple("Verdict", "raw tag keep source ref lift")


class TagVeto:
    """Judge suggestions against reference tags with the lift tables of the
    statistics file: solo posts, or all posts once the references are crowded."""

    def __init__(self):
        import numpy as np

        self._np = np
        self._data = artifact.stats("TagVeto")
        self.vocab = [str(t) for t in self._data["tags"]]
        self._n = len(self.vocab)
        # aliases resolve to the same row, so a prompt may spell a tag
        # any way Danbooru ever has; self.vocab stays the real names
        self.index = tag_alias.expand_index({t: i for i, t in enumerate(self.vocab)})
        # one bit per pair (i < j, packed upper triangle) for "never
        # together", and the pairs with 0 < lift < 1 as a sorted array of
        # i*n+j keys for binary-search lookup (a dict would cost ~10x the
        # memory for 10M pairs); lift is stored in 1/256 steps, read at the
        # middle. The all-posts pairs load on the first crowded prompt; its
        # never bits and tag counts on the first drawn tag, which also asks
        # them (see _unproven).
        self._nevers = {}
        self._tables = {False: self._read_lifts("lift_solo")}
        # the subject-conjunction table, mapped onto this vocabulary (the
        # sampler maps its own copy onto its own), loaded on first use
        self._joint = artifact.lazy(lambda: tag_subject.SubjectJoint(self.vocab))
        # conflict masks over the whole vocabulary, (ref, multi, lift_th)
        # -> bool array; the sampler asks the same prompt tags every round,
        # execution and generator
        self._masks = OrderedDict()
        self._is_subject_row = np.array([is_subject(t) for t in self.vocab], dtype=bool)

    def _read_lifts(self, name):
        """(pair keys, pair lifts) of one lift table."""
        np, d = self._np, self._data
        keys = d[name + "_a"].astype(np.int64) * self._n + d[name + "_b"]
        return keys, (d[name + "_lift"].astype(np.float32) + 0.5) / 256

    def _never(self, multi):
        """(never bits, tag counts, posts) of the solo or the all-posts
        table; counts and posts give a pair's expected count."""
        if multi not in self._nevers:
            np, d = self._np, self._data
            name = "lift_all" if multi else "lift_solo"
            counts = d["counts_e" if multi else "lift_solo_counts"]
            self._nevers[multi] = (
                d[name + "_bits"],
                counts.astype(np.float64),
                float(d[name + "_posts"]),
            )
        return self._nevers[multi]

    def _table(self, multi):
        """The solo table, or (multi) the all-posts one, loaded on first use."""
        if multi not in self._tables:
            self._tables[multi] = self._read_lifts("lift_all")
        return self._tables[multi]

    # --- pair level -------------------------------------------------------

    def pair_lift(self, a, b, multi=False, drawn=False):
        """lift below 1 for a pair, or None when the data says nothing (lift
        1 or more, or out of vocabulary). None always means "no veto".
        drawn: b is a tag the generator drew, not one the user wrote."""
        i, j = sorted((self.index.get(a, -1), self.index.get(b, -1)))
        if i < 0 or i == j:
            return None
        np = self._np
        lift = self._lifts(np.array([i]), np.array([j]), multi, drawn)[0]
        return None if lift >= 1 else float(lift)

    def _bit(self, packed, i, j):
        """Packed upper-triangle bit for ids i < j (arrays)."""
        n = self._n
        k = i * (2 * n - i - 1) // 2 + (j - i - 1)
        return (packed[k >> 3] >> (7 - (k & 7))) & 1 == 1

    def _expected(self, i, j, multi):
        """Expected co-occurrence of ids i, j (arrays) in one table."""
        counts, posts = self._never(multi)[1:]
        return counts[i] * counts[j] / posts

    def _unproven(self, i, j, multi):
        """Never-together pairs among ids i < j (arrays) that say nothing:
        expected under NEVER_MIN_EXPECTED times in this table and, for the
        solo table, not never-together across all posts where that was
        expected either -- fewer solo posts make fewer pairs judgeable, and
        what never meets in any picture does not meet in a one-person one."""
        evidence = self._expected(i, j, multi) >= NEVER_MIN_EXPECTED
        if not multi:
            evidence |= self._bit(self._never(True)[0], i, j) & (
                self._expected(i, j, True) >= NEVER_MIN_EXPECTED
            )
        return self._bit(self._never(multi)[0], i, j) & ~evidence

    def _lifts(self, i, j, multi, drawn=False):
        """Lift for ids i < j (arrays), 1.0 where it is 1 or more.

        A never-together pair reads as lift 0, except against a drawn tag
        where it is unproven (see _unproven): there it reads as 1.
        """
        np = self._np
        pair_keys, pair_lift = self._table(multi)
        never = self._bit(self._never(multi)[0], i, j)
        if drawn:
            never &= ~self._unproven(i, j, multi)
        keys = i * self._n + j
        pos = np.minimum(np.searchsorted(pair_keys, keys), len(pair_keys) - 1)
        hit = pair_keys[pos] == keys
        return np.where(never, 0.0, np.where(hit, pair_lift[pos], 1.0))

    def conflict(self, cand, refs, lift_th=DEFAULT_LIFT_TH, multi=False, fixed=None):
        """First reference tag that cand contradicts, or None. multi judges
        on all posts rather than solo ones (see crowded). The first `fixed`
        refs are the user's (all of them when None), the rest were drawn.

        Read off the same cached masks as conflict_mask: the filter and
        the generator's last check ask the prompt's tags every run, and a
        pair-table lookup per pair cost more than the mask each one reuses.
        """
        fixed = len(refs) if fixed is None else fixed
        cand_id = self.vocab_ids([cand])
        for k, ref in enumerate(refs):
            if (
                ref != cand
                and self.conflict_mask(cand_id, ref, lift_th, multi, k >= fixed)[0]
            ):
                return ref
        return None

    _MASK_CACHE = 2048  # 21 KB each: the prompt tags of a session, not a corpus

    def conflict_mask(
        self, cand_ids, ref, lift_th=DEFAULT_LIFT_TH, multi=False, drawn=False
    ):
        """Which of `cand_ids` contradict one reference tag.

        Same verdict as conflict() gives for a single ref, computed over
        the whole candidate array at once. The sampler asks this of
        every candidate at every step, so as a Python loop over
        pair_lift it was the most expensive thing it did; vectorised it
        is ~40x cheaper for the same answers.

        cand_ids are indices into this table's own vocabulary, -1 for
        tags it does not know (never a conflict, since pair_lift returns
        None for them and None means no veto). Returns a bool array of
        the same length.

        The verdict for a ref over the whole vocabulary is kept, since
        the prompt tags come back as refs every round, every execution
        and in every generator of a chain: a lookup of the pair table
        costs about as much as the rest of a sampling step.
        """
        np = self._np
        key = (ref, multi, lift_th)
        masks = self._masks.get(key)
        if masks is None:
            masks = self._conflict_mask_all(ref, lift_th, multi)
            self._masks[key] = masks
            if len(self._masks) > self._MASK_CACHE:
                self._masks.popitem(last=False)
        else:
            self._masks.move_to_end(key)
        mask = masks[drawn]
        return np.where(cand_ids >= 0, mask[np.maximum(cand_ids, 0)], False)

    def _conflict_mask_all(self, ref, lift_th, multi):
        """(as the user's, as drawn) conflict_mask over every id of this
        table's vocabulary, from one lookup: a generator's picks come back
        as the next generator's prompt tags in a chain."""
        np = self._np
        out = np.zeros(self._n, dtype=bool)
        ri = self.index.get(ref)
        if ri is None:
            return out, out
        # who gets judged: not the reference itself, and on the same side
        # of the subject/not-subject line -- the guard conflict() applies
        # one pair at a time
        j = np.nonzero(self._is_subject_row == self._is_subject_row[ri])[0]
        j = j[j != ri]
        lo, hi = np.minimum(j, ri), np.maximum(j, ri)
        lifts = self._lifts(lo, hi, multi)
        drawn = out.copy()
        out[j] = lifts < lift_th
        drawn[j] = np.where(self._unproven(lo, hi, multi), 1.0, lifts) < lift_th
        return out, drawn

    def _subject_banned(self, tag, refs):
        """Whether the subject tags among refs rule tag out together."""
        joint, j = self._joint(), self.index.get(tag)
        if not joint or j is None:
            return False
        return bool(joint.mask([self.index[r] for r in refs if r in self.index])[j])

    def vocab_ids(self, tags):
        """Map tags onto this table's vocabulary once, -1 where absent."""
        np = self._np
        return np.array([self.index.get(t, -1) for t in tags], dtype=np.int64)

    # --- prompt level -----------------------------------------------------

    def judge(self, inputs, suggestions, lift_th=DEFAULT_LIFT_TH):
        """Judge (raw, tag) suggestions against (raw, tag) inputs.

        The same three checks TagSuggest applies while sampling, so a
        tag the generator could not have drawn is one this filter drops:
        the solo guard (tag_solo) for a one-person input, what the subject
        tags rule out together (tag_subject), and the pairwise veto.
        Inputs are always kept. A surviving suggestion joins the
        references as a drawn tag (see _lifts), so two mutually contradictory suggestions cannot
        both pass; suggestion order (the generator's ranking) decides
        which one wins. Once the references are crowded, every later
        suggestion is judged on all posts. Returns a list of Verdict rows.
        """
        rows, seen, refs = [], set(), []

        for raw, tag in inputs:
            if tag and tag not in seen:
                seen.add(tag)
                # a weight at or below zero asks for less of the tag, not
                # for it: the sampler leaves it out of its references too
                if weight_of(raw) > 0:
                    refs.append(tag)
                rows.append(Verdict(raw, tag, True, "input", None, None))
        # read off the inputs alone, as the sampler reads it off the prompt
        alone, female = tag_solo.context(refs)
        fixed = len(refs)

        for raw, tag in suggestions:
            if not tag or tag in seen:
                continue
            seen.add(tag)
            multi = tag_solo.crowded(refs)
            needs_two, male = tag_solo.ruled_out(tag)
            if alone and (needs_two or (female and male)):
                rows.append(
                    Verdict(raw, tag, False, "suggestion", "(solo guard)", None)
                )
                continue
            if self._subject_banned(tag, refs):
                rows.append(
                    Verdict(raw, tag, False, "suggestion", "(subject tags)", None)
                )
                continue
            ref = self.conflict(tag, refs, lift_th, multi, fixed)
            if ref is None:
                refs.append(tag)
                rows.append(Verdict(raw, tag, True, "suggestion", None, None))
            else:
                rows.append(
                    Verdict(
                        raw,
                        tag,
                        False,
                        "suggestion",
                        ref,
                        self.pair_lift(tag, ref, multi, ref not in refs[:fixed]),
                    )
                )
        return rows


# --- module-level API ------------------------------------------------------


@artifact.lazy
def load_veto():
    """The veto table, or False when the artifact is missing."""
    return TagVeto()


def veto_available():
    return bool(load_veto())


def veto_verdicts(generated_prompt, fixed_prompt="", lift_th=DEFAULT_LIFT_TH):
    """TagVeto.judge over two prompts: Verdict rows, the fixed tags first."""
    return load_veto().judge(_split(fixed_prompt), _split(generated_prompt), lift_th)


def filter_by_veto(generated_prompt, fixed_prompt="", lift_th=DEFAULT_LIFT_TH):
    """Drop generated tags that contradict the fixed tags (or earlier
    surviving generated tags). Returns (filtered_prompt, report_table).
    """
    rows = veto_verdicts(generated_prompt, fixed_prompt, lift_th)
    kept = [r.raw for r in rows if r.keep]
    return ", ".join(kept), _format_table(rows, load_veto(), lift_th)


def _split(prompt):
    pairs = [(raw.strip(), normalize(raw)) for raw in prompt.split(",")]
    return [(raw, tag) for raw, tag in pairs if tag]


# --- report table ----------------------------------------------------------

_TABLE_MAX_ROWS = 20


def _table_cell(row, veto):
    if not row.keep:
        return (
            row.tag,
            row.ref,
            "-" if row.lift is None else "%.3f" % row.lift,
            "VETOED",
        )
    verdict = "kept" if row.tag in veto.index else "kept (OOV)"
    return (row.tag, "-", "-", verdict)


def _format_table(rows, veto, lift_th):
    """One line per suggestion. Every VETOED row is shown; the first kept
    rows fill what is left of _TABLE_MAX_ROWS. Not a random sample: the
    global random state belongs to the workflow, and a table that changes
    between runs of the same prompt reads as a different verdict."""
    cells = [_table_cell(r, veto) for r in rows if r.source == "suggestion"]
    if not cells:
        return ""

    if len(cells) > _TABLE_MAX_ROWS:
        vetoed = [c for c in cells if c[3] == "VETOED"]
        kept = [c for c in cells if c[3] != "VETOED"]
        cells = vetoed + kept[: max(0, _TABLE_MAX_ROWS - len(vetoed))]

    header = ("tag", "vs", "lift", "verdict")
    widths = [
        max(len(row[col]) for row in [header] + cells) for col in range(len(header))
    ]

    def fmt(row):
        return "| %s |" % " | ".join(
            cell.rjust(w) if col == 2 else cell.ljust(w)
            for col, (cell, w) in enumerate(zip(row, widths))
        )

    lines = [fmt(header), "|%s|" % "|".join("-" * (w + 2) for w in widths)]
    lines += [fmt(c) for c in cells]
    lines.append("(veto: solo guard, subject tags, then lift < %.2f)" % lift_th)
    return "\n".join(lines)
