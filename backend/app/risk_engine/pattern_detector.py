
import re


SUSPICIOUS_PATTERNS = {
    "payment_required": [
        r"\bregistration fee\b",
        r"\bprocessing fee\b",
        r"\btraining fee\b",
        r"\bapplication fee\b",
        r"\bjoining fee\b",
        r"\bsecurity deposit\b",
        r"\bupfront payment\b",
        r"\bpay(?:ment)?\s+(?:a\s+)?fee\b",
        r"\bpay.*before joining\b",
        r"\bmandatory payment\b",
        r"\bdeposit money\b",
        r"\bpay.*registration amount\b"
    ],

    "guaranteed_job": [
        r"\bguaranteed job\b",
        r"\bjob\s+is\s+guaranteed\b",
        r"\bguaranteed a job\b",
        r"\b100%\s*placement\b",
        r"\bguaranteed placement\b",
        r"\bjob guaranteed\b",
        r"\bguaranteed.*placement\b"
    ],

    "urgency_pressure": [
        r"\blimited seats\b",
        r"\bapply immediately\b",
        r"\burgent hiring\b",
        r"\bact now\b",
        r"\brespond immediately\b",
        r"\bonly a few positions\b",
        r"\bapply today\b",
        r"\bimmediate joining\b",
        r"\bonly \d+ (?:seats|positions|vacancies)\b"
    ],

    "personal_information": [
        r"\bsend.*aadhaar\b",
        r"\bsend.*pan card\b",
        r"\bshare.*bank details\b",
        r"\bshare.*otp\b",
        r"\bprovide.*bank details\b"
    ]
}


NEGATION_PATTERN = re.compile(
    r"\b(no|not|without|never|does not|do not|"
    r"doesn't|don't|not required|not needed)\b"
)


def is_negated(sentence: str, match_start: int) -> bool:
    """
    Check for negation immediately before a suspicious phrase.
    """

    context = sentence[:match_start]

    # Consider only the words immediately before the match.
    recent_context = " ".join(context.split()[-10:])

    return bool(NEGATION_PATTERN.search(recent_context))


def detect_suspicious_patterns(description: str):
    text = description.lower()

    # Split description into individual sentences.
    sentences = re.split(r"[.!?;\n]+", text)

    detected_patterns = []

    for category, patterns in SUSPICIOUS_PATTERNS.items():

        for sentence in sentences:

            for pattern in patterns:

                for match in re.finditer(pattern, sentence):

                    if is_negated(sentence, match.start()):
                        continue

                    detected_patterns.append(category)
                    break

                if category in detected_patterns:
                    break

            if category in detected_patterns:
                break

    return {
        "suspicious_patterns": detected_patterns,
        "pattern_count": len(detected_patterns)
    }
