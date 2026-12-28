from __future__ import annotations

import ast
from pathlib import Path

import pytest

from scisum.ingestion.schemas import PaperMetadata
from scisum.summarization import prompts
from scisum.summarization.prompts import PromptStrategy, build_messages

RESEARCH_CONFIG = Path(__file__).parents[3] / "config.py"


def paper(**changes: object) -> PaperMetadata:
    fields = {
        "title": "A title",
        "abstract": "An abstract.",
        "source": "openreview",
        "url": "https://openreview.net/forum?id=x",
        "keywords": ["nlp", "summarization"],
    }
    return PaperMetadata.model_validate({**fields, **changes})


def test_wording_matches_the_research_code() -> None:
    # Parsed, not imported: importing config.py needs a .env file with tokens.
    research = {
        node.targets[0].id: node.value.value
        for node in ast.parse(RESEARCH_CONFIG.read_text(encoding="utf-8")).body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant)
    }
    assert prompts.INSTRUCTION == research["instruction"]
    assert prompts.STANDARD_TEMPLATE == research["standard_prompt"]
    assert prompts.COT_TEMPLATE == research["cot_prompt"]
    assert prompts.DSP_TEMPLATE == research["dsp_prompt"]


@pytest.mark.parametrize("strategy", list(PromptStrategy))
def test_messages_have_the_chat_shape(strategy: PromptStrategy) -> None:
    system, user = build_messages(paper(), strategy)
    assert system == {"role": "system", "content": prompts.INSTRUCTION}
    assert user["role"] == "user"
    assert "Title: A title\nAbstract: An abstract.\n" in user["content"]
    assert user["content"].endswith("One sentence summary:")


def test_only_dsp_uses_keywords() -> None:
    line = "Keywords: nlp; summarization\n"
    assert line in build_messages(paper(), PromptStrategy.DSP)[1]["content"]
    assert "Keywords:" not in build_messages(paper())[1]["content"]
    assert "Keywords:" not in build_messages(paper(), PromptStrategy.COT)[1]["content"]


def test_absent_keywords() -> None:
    without = paper(keywords=[])
    assert build_messages(without) == build_messages(paper())
    with pytest.raises(ValueError, match="needs keywords"):
        build_messages(without, PromptStrategy.DSP)


def test_braces_in_the_paper_are_kept() -> None:
    content = build_messages(paper(abstract="A set {x} and {title}."))[1]["content"]
    assert "Abstract: A set {x} and {title}.\n" in content
