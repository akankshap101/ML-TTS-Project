"""Rule-based checker for medication-instruction transcripts.

The checker compares a transcript with the labeled dose, unit, and optional
frequency. It normalizes common spoken number and unit forms, but it does not
verify medication identity, route, strength-per-tablet, or clinical safety.
Ambiguous or unsupported cases are flagged for human review.
"""

import re
from decimal import Decimal, InvalidOperation


_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_DIGITS = {name: value for name, value in _ONES.items() if value < 10}
_NUMBER_TOKEN = r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)"
_NUMBER_SEQUENCE = rf"{_NUMBER_TOKEN}(?:(?:[ -]+)(?:and[ -]+)?{_NUMBER_TOKEN})*"


def _word_number_value(phrase):
    """Convert a short English whole-number phrase (0–999) to an integer."""
    tokens = [t for t in re.findall(r"[a-z]+", phrase.lower()) if t != "and"]

    def under_one_hundred(parts):
        if len(parts) == 1:
            token = parts[0]
            if token in _ONES:
                return _ONES[token]
            if token in _TENS:
                return _TENS[token]
        elif len(parts) == 2 and parts[0] in _TENS and parts[1] in _DIGITS:
            return _TENS[parts[0]] + _DIGITS[parts[1]]
        raise ValueError(f"Malformed number phrase: {phrase}")

    if "hundred" not in tokens:
        return under_one_hundred(tokens)
    if tokens.count("hundred") != 1:
        raise ValueError(f"Malformed number phrase: {phrase}")
    hundred_index = tokens.index("hundred")
    if hundred_index != 1 or tokens[0] not in _DIGITS or tokens[0] == "zero":
        raise ValueError(f"Malformed number phrase: {phrase}")
    remainder = tokens[2:]
    return _DIGITS[tokens[0]] * 100 + (under_one_hundred(remainder) if remainder else 0)


def _normalize_spoken_numbers(text):
    """Normalize common number words, halves, and spoken decimal digits."""
    # Mixed numbers are handled before ordinary number words are converted.
    base = rf"(?:\d+(?:\.\d+)?|{_NUMBER_SEQUENCE})"

    def mixed_half_value(match):
        whole = match.group("whole")
        try:
            value = Decimal(whole) if whole[0].isdigit() else Decimal(_word_number_value(whole))
        except (InvalidOperation, ValueError):
            return match.group(0)
        return format(value + Decimal("0.5"), "f")

    mixed_half_pattern = re.compile(
        rf"(?<![\w.])(?P<whole>{base})\s+and\s+(?:a\s+)?half\b"
    )
    text = mixed_half_pattern.sub(mixed_half_value, text)

    # "one-half", "one half", and 1/2 mean 0.5; they are not 1.5.
    text = re.sub(r"\b(?:one\s*-\s*half|one\s+half|1\s*/\s*2)\b", "0.5", text)
    text = re.sub(r"\b(?:a\s+)?half\b", "0.5", text)

    # Convert spoken decimal forms such as "zero point two five" to 0.25.
    digit_words = "|".join(_DIGITS)
    decimal_pattern = re.compile(
        rf"(?<![\w.])(?:(?P<whole>{_NUMBER_SEQUENCE})\s+)?point\s+"
        rf"(?P<digits>(?:{digit_words})(?:\s+(?:{digit_words}))*)\b"
    )

    def spoken_decimal(match):
        try:
            whole = _word_number_value(match.group("whole")) if match.group("whole") else 0
        except ValueError:
            return match.group(0)
        digits = "".join(str(_DIGITS[w]) for w in match.group("digits").split())
        return f"{whole}.{digits}"

    text = decimal_pattern.sub(spoken_decimal, text)

    # Convert whole-number word sequences. "once" is deliberately not changed.
    def integer_value(match):
        try:
            return str(_word_number_value(match.group(0)))
        except ValueError:
            return match.group(0)

    return re.sub(rf"(?<![\w.]){_NUMBER_SEQUENCE}\b", integer_value, text)


_UNIT_REPLACEMENTS = (
    (r"\bmilligrams?\b", "mg"),
    (r"\bmicrograms?\b", "mcg"),
    (r"\b(?:µg|μg)\b", "mcg"),
    (r"\bgrams?\b", "g"),
    (r"\bmillilit(?:er|re)s?\b", "ml"),
    (r"\btablets?\b", "tablet"),
    (r"\bcapsules?\b", "capsule"),
    (r"\bdrops?\b", "drop"),
    (r"\bpuffs?\b", "puff"),
    (r"\bsprays?\b", "spray"),
)
_SUPPORTED_UNITS = {"mg", "mcg", "g", "ml", "tablet", "capsule", "drop", "puff", "spray"}


def normalize_transcript(sentence):
    """Normalize supported spoken numbers and equivalent unit spellings."""
    text = str(sentence).lower()
    text = _normalize_spoken_numbers(text)
    for pattern, replacement in _UNIT_REPLACEMENTS:
        text = re.sub(pattern, replacement, text)
    return text


_FREQUENCY_PATTERNS = {
    "once_daily": (
        r"\b(?:once\s+(?:a|per|each)\s+day|once\s+daily|"
        r"1\s+time\s+(?:a|per|each)\s+day|every\s+day|each\s+day)\b"
    ),
    "twice_daily": (
        r"\b(?:twice\s+(?:a|per|each)\s+day|twice\s+daily|"
        r"2\s+times?\s+(?:a|per|each)\s+day|2\s+times?\s+daily|"
        r"2\s*x\s*daily|bid)\b"
    ),
    "three_times_daily": (
        r"\b(?:three\s+times?\s+(?:a|per|each)\s+day|three\s+times?\s+daily|"
        r"3\s*(?:x|times?)\s+(?:(?:a|per|each)\s+day|daily)|tid|thrice\s+daily)\b"
    ),
    "every_morning": r"\b(?:every|each)\s+morning\b",
    "at_bedtime": r"\b(?:at\s+bed\s*time|before\s+bed|at\s+night)\b",
    "every_6_hours": r"\bevery\s+6\s*(?:hours?|h)\b|\bq\s*6\s*h\b",
    "every_8_hours": r"\bevery\s+8\s*(?:hours?|h)\b|\bq\s*8\s*h\b",
    "every_12_hours": r"\bevery\s+12\s*(?:hours?|h)\b|\bq\s*12\s*h\b",
    "every_evening": r"\b(?:every|each)\s+evening\b|\bnightly\b",
    "daily_before_breakfast": (
        r"\b(?:before\s+breakfast\s+(?:(?:each|every)\s+day|daily)|"
        r"daily\s+before\s+breakfast|each\s+morning\s+before\s+breakfast)\b"
    ),
    "weekly_monday": r"\b(?:every\s+monday|(?:on\s+)?monday\s+(?:each|every)\s+week)\b",
}


def extract_frequencies(sentence):
    """Return recognized schedule labels in text order, preserving duplicates."""
    text = normalize_transcript(sentence)
    found = []
    for label, pattern in _FREQUENCY_PATTERNS.items():
        for match in re.finditer(pattern, text):
            found.append((match.start(), label))
    # A bare "daily" means once daily, but the word also appears in "twice
    # daily" and "three times daily"; do not count those as a second schedule.
    for match in re.finditer(r"\bdaily\b", text):
        prefix = text[max(0, match.start() - 32):match.start()]
        if not re.search(
            r"\b(?:once|twice|1\s+time|2\s+times?|three\s+times?|3\s*(?:x|times?))\s*$",
            prefix,
        ):
            found.append((match.start(), "once_daily"))
    found.sort()
    return [label for _, label in found]


def check_instruction(sentence, expected_dose, expected_unit, expected_frequency=None):
    """Return PASS only when dose, unit, and optional frequency match.

    Dose and unit must occur together exactly once. If expected_frequency is
    supplied, exactly one recognized schedule must match it. Unknown or
    ambiguous cases are flagged rather than guessed.
    """
    text = normalize_transcript(sentence)
    expected_unit = str(expected_unit).strip().lower()
    if expected_unit not in _SUPPORTED_UNITS:
        return "FLAG", f"Unsupported unit: {expected_unit}."

    matches = re.findall(
        rf"(?<![\w.])(\d+(?:\.\d+)?)\s*{re.escape(expected_unit)}\b",
        text,
    )
    if len(matches) != 1:
        return "FLAG", f"Could not identify exactly one supported numeric {expected_unit} dose."

    try:
        dose_matches = Decimal(matches[0]) == Decimal(str(expected_dose))
    except InvalidOperation:
        return "FLAG", "Expected dose is not a valid number."
    if not dose_matches:
        return "FLAG", "The dose is different."

    if expected_frequency:
        recognized = extract_frequencies(sentence)
        expected = str(expected_frequency).strip().lower()
        if len(recognized) != 1:
            return "FLAG", "Could not identify exactly one supported schedule."
        if recognized[0] != expected:
            return "FLAG", "The schedule does not match the expected frequency."
        return "PASS", "Dose, unit, and schedule match."

    return "PASS", "Dose and unit match. Schedule was not checked."
