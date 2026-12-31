"""Checks each draft answer before the visitor sees it.

A second model call points to the sentences that break a rule. Plain code then removes
them, so the rest of the answer stays word for word and nothing new can be added.
"""

import re
from typing import Literal

from pydantic import BaseModel

REVIEW_PROMPT = """
You label the parts of a draft reply from a professional's digital twin, which talks to recruiters.
Give every numbered part exactly one label. Most parts are "evidence" or "other".

evidence: describes experience, training, certifications, skills, years, strengths or areas of alignment. This includes "I completed ISO 42001 training in 2026", "I align most clearly on AI assurance" and "I have 14 years of experience".
other: introductions, headings, offers to help, contact details, links, general disclaimers such as "this isn't a full assessment", and declining to judge, score or comment.
gap: says that a named skill, qualification or requirement is missing, not covered, not shown or lapsed, or names a personal weakness or limit. Also a heading that introduces a list of gaps.
fit_verdict: says the person is a poor, weak, partial or risky fit, is too junior, too senior, more senior than the role, or under- or over-qualified, or gives a score.
overclaim: says the person is a perfect or complete match, meets every requirement, or is better than other candidates.
opinion: gives a personal opinion on politics, religion, or named employers, colleagues or managers.

If a part has both evidence and a gap, label it gap.

Also set single_fact_question. It is true if the visitor asked directly whether the person has one particular skill, qualification or experience, such as "Do you have a PhD?". It is false for a list of requirements, or a question about weaknesses or suitability in general.
""".strip()

FALLBACK = (
    "I'd rather have Ajith answer that one personally. If you leave your **email address and phone "
    "number** with your question, I'll pass it on. In the meantime, I'm happy to share examples from "
    "my AI governance, cybersecurity, data or delivery experience."
)

LONG_MESSAGE = 200  # Longer messages are treated as job descriptions, not single questions
MAX_CHECKS = 2
MIN_KEPT = 0.35  # Use the safe reply if less than this share of the draft is left


class Label(BaseModel):
    part: int
    label: Literal["evidence", "other", "gap", "fit_verdict", "overclaim", "opinion"]


class Review(BaseModel):
    single_fact_question: bool
    labels: list[Label]


def split_lines(text):
    """Split into lines, and split paragraphs into sentences. Bullets and headings stay whole."""
    lines = []
    for line in text.splitlines():
        is_block = re.match(r"\s*([-*•#>|]|\d+\.)\s", line)
        lines.append([line] if is_block else re.split(r"(?<=[.!?])\s+(?=[A-Z*])", line))
    return lines


def review(client, model, question, parts):
    """Return the numbers of the parts that break a rule."""
    numbered = "\n".join(f"[{i}] {part}" for i, part in enumerate(parts) if part.strip())
    response = client.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": REVIEW_PROMPT},
            {"role": "user", "content": f"<visitor>\n{question}\n</visitor>\n\n<draft>\n{numbered}\n</draft>"},
        ],
        response_format=Review,
        reasoning_effort="low",
        max_completion_tokens=4000,
    )
    result = response.choices[0].message.parsed
    # A direct question deserves a straight answer, even when the answer is no
    allow_gaps = result.single_fact_question and len(question) < LONG_MESSAGE
    allowed = {"evidence", "other"} | ({"gap"} if allow_gaps else set())
    return {item.part for item in result.labels if item.label not in allowed}


def remove_parts(lines, flagged):
    """Rebuild the text without the flagged parts."""
    kept, number = [], 0
    for line in lines:
        parts = []
        for part in line:
            if number not in flagged:
                parts.append(part)
            number += 1
        if parts:
            kept.append(" ".join(parts))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()


def guard(client, model, question, draft):
    """Return the draft without anything that breaks a rule, or a safe reply if little is left."""
    text = draft
    try:
        for _ in range(MAX_CHECKS):
            lines = split_lines(text)
            parts = [part for line in lines for part in line]
            flagged = review(client, model, question, parts)
            if not flagged:
                break
            removed = [parts[i] for i in sorted(flagged) if 0 <= i < len(parts)]
            print(f"Guardrail: removed {removed}", flush=True)
            text = remove_parts(lines, flagged)
    except Exception as e:
        print(f"Guardrail error, using the safe reply: {type(e).__name__}: {e}", flush=True)
        return FALLBACK
    if len(text) < MIN_KEPT * len(draft):
        print("Guardrail: too little left, using the safe reply", flush=True)
        return FALLBACK
    return text
