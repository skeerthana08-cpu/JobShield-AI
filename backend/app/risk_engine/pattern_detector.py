
import re


SUSPICIOUS_PATTERNS = {
    "payment_required": [
        r"registration fee",
        r"processing fee",
        r"pay.*fee",
        r"training fee",
        r"upfront payment",
        r"security deposit",
        r"pay.*before joining"
    ],

    "guaranteed_job": [
        r"guaranteed job",
        r"guaranteed a job",
        r"100% placement",
        r"guaranteed placement",
        r"job guaranteed",
        r"guaranteed.*placement"
    ],

    "urgency_pressure": [
        r"limited seats",
        r"apply immediately",
        r"urgent hiring",
        r"act now",
        r"respond immediately",
        r"only a few positions",
        r"positions are available"
    ],

    "personal_information": [
        r"send.*aadhaar",
        r"send.*pan card",
        r"share.*bank details",
        r"share.*otp"
    ]
}


def detect_suspicious_patterns(description: str):
    text = description.lower()
    detected_patterns = []

    negation_words = re.compile(
        r"\b(no|not|without|never|isn't|aren't|doesn't|don't)\b"
    )

    for category, patterns in SUSPICIOUS_PATTERNS.items():
        for pattern in patterns:
            matches = re.finditer(pattern, text)

            for match in matches:
                # Check the words immediately before the match
                context = text[max(0, match.start() - 60):match.start()]

                # Consider only the current sentence
                context = re.split(r"[.!?;\n]", context)[-1]

                # Check the last five words
                recent_words = context.split()[-5:]
                recent_context = " ".join(recent_words)

                if negation_words.search(recent_context):
                    continue

                detected_patterns.append(category)
                break

            if category in detected_patterns:
                break

    return {
        "suspicious_patterns": detected_patterns,
        "pattern_count": len(detected_patterns)
    }
