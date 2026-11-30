import re
import unicodedata
from enum import IntEnum
from typing import Literal, Tuple

BoolOperator = Literal["+"] | Literal["-"]

# Languages for which accents are ignored when matching taxonomy entries,
# the same ones as in Product Opener. In other languages (e.g. German),
# removing them would merge too many different words.
UNACCENTED_LANGS = frozenset(
    {"ca", "en", "es", "fr", "it", "nl", "pt", "ro", "sk", "xx"}
)
_ACCENTS = str.maketrans(
    "àáâãäåçèéêëìíîïñòóôõöùúûüýÿășțşţ", "aaaaaaceeeeiiiinooooouuuuyyastst"
)
_LIGATURES = (("œ", "oe"), ("æ", "ae"), ("ß", "ss"))
# characters that separate words
_SEPARATORS = re.compile(
    "[-\\s\x00-\x1f\u200b"
    + re.escape(
        "!\"#$%&'()*+,./:;<=>?@[\\]^_`{|}~¡¢£¤¥¦§¨©ª«¬®¯°±²³´µ¶·¸¹º»¼⅓½⅔¾¿×ˆ˜–—‘’‚“”„†‡•…‰‹›€™"
    )
    + "]+"
)


def split_sort_by_sign(sort_by: str) -> Tuple[BoolOperator, str]:
    """Not really a validator, but a helper to split a sort_by string
    into it's negative sign and the actual field name.
    """
    if negative_operator := sort_by.startswith("-"):
        sort_by = sort_by[1:]
    return "-" if negative_operator else "+", sort_by


def normalize_for_matching(text: str, lang: str) -> str:
    """Normalize a synonym, or what the user typed, to compare them.

    This follows `get_string_id_for_lang` of Product Opener: lower case,
    no accents for some languages, and words joined by `-`.

    :param text: the text to normalize
    :param lang: the language of the text
    :return: the normalized text, e.g. `creme-dessert` for `Crème  dessert!` in
        French
    """
    text = unicodedata.normalize("NFC", text).lower()
    if lang in UNACCENTED_LANGS:
        text = text.translate(_ACCENTS)
        for ligature, letters in _LIGATURES:
            text = text.replace(ligature, letters)
    text = re.sub(r"&(quot|lt|gt);", "-", text)
    return _SEPARATORS.sub("-", text).strip("-")


class MatchType(IntEnum):
    """How a synonym matches the input of the user, the highest is the best"""

    NONE = 0
    # it contains the words of the input in order, with anything between them
    WORDS = 1
    # it contains the input
    INSIDE = 2
    # it starts with the input
    START = 3


def match_type(synonym_id: str, query_id: str) -> MatchType:
    """Tell how a synonym matches the input of the user, both being normalized

    This is `match_stringids` of Product Opener.
    """
    if not query_id:
        return MatchType.NONE
    if synonym_id.startswith(query_id):
        return MatchType.START
    if query_id in synonym_id:
        return MatchType.INSIDE
    position = 0
    for word in query_id.split("-"):
        position = synonym_id.find(word, position)
        if position < 0:
            return MatchType.NONE
        position += len(word)
    return MatchType.WORDS
