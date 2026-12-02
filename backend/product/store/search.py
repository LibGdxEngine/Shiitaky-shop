import re
import unicodedata

# Tashkeel (fathatan..sukun), superscript alef, and tatweel carry no meaning for matching.
_DIACRITICS = re.compile('[ً-ْٰـ]')
_LETTER_MAP = str.maketrans({
    'أ': 'ا',
    'إ': 'ا',
    'آ': 'ا',
    'ٱ': 'ا',
    'ى': 'ي',
    'ة': 'ه',
    **{chr(0x0660 + digit): str(digit) for digit in range(10)},  # Arabic-Indic digits
    **{chr(0x06F0 + digit): str(digit) for digit in range(10)},  # Extended (Persian) digits
})
_WHITESPACE = re.compile(r'\s+')


def normalize_ar(value):
    """
    Folds Arabic spelling variants and Latin case so stored columns and queries compare equal.
    """
    if not value:
        return ''
    value = unicodedata.normalize('NFKC', str(value)).lower()
    value = _DIACRITICS.sub('', value).translate(_LETTER_MAP)
    return _WHITESPACE.sub(' ', value).strip()
