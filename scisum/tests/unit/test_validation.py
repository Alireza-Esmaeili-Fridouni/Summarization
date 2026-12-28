from __future__ import annotations

import pytest

from scisum.summarization.validation import SummaryIssue, count_sentences, validate_summary


def test_valid_summary() -> None:
    result = validate_summary("  We propose a state-of-the-art method.\n")
    assert result.is_valid
    assert result.text == "We propose a state-of-the-art method."
    assert (result.word_count, result.sentence_count) == (5, 1)


def test_word_limit_is_30_and_nothing_is_cut() -> None:
    assert validate_summary(" ".join(["word"] * 30)).is_valid
    text = " ".join(["word"] * 31)
    result = validate_summary(text)
    assert result.issues == (SummaryIssue.TOO_MANY_WORDS,)
    assert result.text == text


@pytest.mark.parametrize("text", ["", "  \n", "...", '""'])
def test_text_without_words_is_empty(text: str) -> None:
    assert SummaryIssue.EMPTY in validate_summary(text).issues


@pytest.mark.parametrize(
    "text",
    [
        "No final punctuation",
        "Accuracy rises by 3.5 points.",
        "Large models, e.g. GPT and BERT, are compared.",
        "We extend Smith et al. 2020 to graphs.",
        "The method of J. Smith is extended.",
        "Speed vs. Accuracy is studied (see Fig. 2).",
        "Does it scale?",
    ],
)
def test_one_sentence(text: str) -> None:
    assert validate_summary(text).is_valid


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("One thing. Another thing.", 2),
        ("Is it fast? Yes! 10 times faster.", 3),
        ('They call it "new." It works.', 2),
        ("We test it (briefly.) \u201cGood\u201d results follow.", 2),
        ("", 0),
    ],
)
def test_sentence_count(text: str, count: int) -> None:
    assert count_sentences(text) == count


def test_several_sentences_are_rejected() -> None:
    issues = validate_summary("One thing. Another thing.").issues
    assert issues == (SummaryIssue.MULTIPLE_SENTENCES,)


def test_leaked_chat_header_is_rejected() -> None:
    # Stored Llama 3.2 outputs look like this.
    issues = validate_summary("assistant\r\n\r\nA method is proposed.").issues
    assert issues == (SummaryIssue.MULTIPLE_LINES,)


def test_all_issues_are_reported() -> None:
    text = "One thing.\nAnother " + "word " * 30
    assert validate_summary(text).issues == (
        SummaryIssue.TOO_MANY_WORDS,
        SummaryIssue.MULTIPLE_SENTENCES,
        SummaryIssue.MULTIPLE_LINES,
    )
