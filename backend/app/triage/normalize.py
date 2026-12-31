"""Text normalisation and language detection shared by the backend and the ML pipeline.

The trained scikit-learn pipeline references :func:`normalize_text` by import path
(``app.triage.normalize.normalize_text``), so this module must stay importable with the
``backend`` folder on ``sys.path`` and its behaviour must not change without retraining.
"""
from __future__ import annotations

import re
import unicodedata

__all__ = ["normalize_text", "detect_language", "ROMAN_URDU_WORDS", "is_arabic_script"]

# Arabic-script code points that Urdu writers type interchangeably.
_CHAR_MAP = {
    "\u064a": "\u06cc",  # Arabic yeh -> Farsi/Urdu yeh
    "\u0649": "\u06cc",  # alef maksura -> Urdu yeh
    "\u0643": "\u06a9",  # Arabic kaf -> keheh
    "\u0647": "\u06c1",  # Arabic heh -> heh goal
    "\u06c0": "\u06c1",
    "\u0629": "\u06c1",  # teh marbuta
    "\u06d4": ".",  # Urdu full stop
    "\u061f": "?",  # Arabic question mark
    "\u060c": ",",  # Arabic comma
    "\u061b": ";",
    "\u2019": "'",
    "\u2018": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u0640": "",  # tatweel
}
for _i in range(10):
    _CHAR_MAP[chr(0x06F0 + _i)] = str(_i)  # Extended Arabic-Indic (Urdu) digits
    _CHAR_MAP[chr(0x0660 + _i)] = str(_i)  # Arabic-Indic digits
_TRANSLATE = str.maketrans(_CHAR_MAP)

_DIACRITICS = re.compile("[\u064b-\u065f\u0670\u06d6-\u06ed]")
_REPEATS = re.compile(r"(\w)\1{2,}")
_SPACES = re.compile(r"\s+")
_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]")
_LATIN = re.compile("[a-zA-Z]")
_WORD = re.compile(r"[a-z']+")

# Frequent Roman Urdu function words and health words. Used only for language detection.
ROMAN_URDU_WORDS = frozenset(
    """
    mujhe mujhy mujhay mjhe mje mera meri mere mery hai hain hy hn nahi nahin nai nhi nahe
    bohat bohot bahut bht bhot boht dard drd bukhar bukhaar bkhar sar sir pait pet paet kal aaj
    se say ho hoa hua raha rahi rahe rha rhi kya kia kyun kab kitna kitni saans sans khansi khaasi
    ulti ultiyan chakkar chakar zukam zukaam nazla gala galay kamar seena sina seenay ji jee haan
    han theek thik thora thoda thori zyada ziada zada bacha bachay bachy bachi beta beti ammi abbu
    hamal haamla hamla khoon kamzori kamzor tez halka halki din dino hafta hafte mahina mahine
    subah raat shaam lag lagta lagti lagi raha gaya gayi wala wali sath saath aur ya lekin magar
    bhi abhi pehle baad mein main mai mein ne ko ka ki ke tha thi the hogya hogaya hogai ho gaya
    jaldi jalan kharish sujan sojan zakhm chot behosh dil dhadkan pasina ghabrahat pareshan
    udaas neend bhook pyaas peshab dawai dawa goli sahab jism badan haath paon tang
    tangen ankh aankh kaan naak daant munh zuban gardan pith peeth
    """.split()
)

_ENGLISH_HINTS = frozenset(
    """
    i i'm im my me have has had pain since days day week the and with feel feeling fever
    headache cough chest breathing is am are was it this that for of to very bad
    """.split()
)


def is_arabic_script(text: str) -> bool:
    """True when most letters in *text* are Arabic-script (Urdu)."""
    arabic = len(_ARABIC.findall(text or ""))
    latin = len(_LATIN.findall(text or ""))
    return arabic > 0 and arabic >= latin


def normalize_text(text: object) -> str:
    """Normalise free text for matching and for the ML model.

    - Unicode NFKC, lower case
    - unify Urdu letter variants and digits, strip Arabic diacritics and tatweel
    - squeeze letters repeated 3+ times ("sooooo" -> "soo", "dardddd" -> "dardd")
    - collapse whitespace
    """
    if text is None:
        return ""
    value = unicodedata.normalize("NFKC", str(text))
    value = value.translate(_TRANSLATE)
    value = _DIACRITICS.sub("", value)
    value = value.lower()
    value = _REPEATS.sub(r"\1\1", value)
    value = _SPACES.sub(" ", value).strip()
    return value


def detect_language(text: str, default: str = "en") -> str:
    """Return ``"ur"`` (Urdu script), ``"roman_ur"`` (Roman Urdu / mixed) or ``"en"``.

    Mixed English + Roman Urdu messages are treated as Roman Urdu when they contain at
    least two Roman Urdu words, because patients writing that way usually prefer replies in
    Roman Urdu. Very short messages ("ok", "yes") return *default* so a conversation keeps
    its language.
    """
    if not text or not text.strip():
        return default
    if is_arabic_script(text):
        return "ur"
    words = _WORD.findall(normalize_text(text))
    if not words:
        return default
    ru = sum(1 for w in words if w in ROMAN_URDU_WORDS)
    en = sum(1 for w in words if w in _ENGLISH_HINTS)
    if len(words) <= 2 and ru == 0 and en == 0:
        return default
    if ru >= 2 or (ru >= 1 and len(words) <= 3 and en == 0):
        return "roman_ur"
    if ru >= 1 and ru >= en:
        return "roman_ur"
    return "en"
