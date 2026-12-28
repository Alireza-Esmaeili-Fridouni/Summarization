"""Builds chat messages from paper metadata.

The wording is copied exactly from the research code (``config.py``), including the trailing
space and line break in the first sentence, so that new results stay comparable with the
stored ones. A unit test compares the two.
"""

from __future__ import annotations

from enum import StrEnum

from scisum.ingestion.schemas import PaperMetadata

INSTRUCTION = "You are an advanced model specializing in one sentence summary generation."

STANDARD_TEMPLATE = """Generate a short summary from the title and abstract of a paper as content into a concise single sentence of no 
more than 30 words. Follow these instructions:
- Ensure the output is a single cohesive sentence without title and abstract.
- Focus solely on the essential information from the title and abstract, ensuring clarity and precision.
- Do not include unnecessary details or additional information or exceed the specified word count of 30 words.
Title: {title}
Abstract: {abstract}
One sentence summary:"""

COT_TEMPLATE = """Generate a short summary from the title and abstract of a paper as content into a concise single sentence of no 
more than 30 words. Follow these instructions:
  - Ensure the output is a single cohesive sentence without title and abstract.
  - Focus solely on the essential information from the title and abstract, ensuring clarity and precision.
  - Do not include unnecessary details or additional information or exceed the specified word count of 30.
  Step-by-step approach to obtain a short summary (one sentence summary):
  First, identify the main topic based on the title and abstract.
  Next, extract the key findings and contributions from the abstract.
  Finally, combine this information into a single, concise sentence that reflects the essence of the paper.
Title: {title}
Abstract: {abstract}
One sentence summary:"""

DSP_TEMPLATE = """Generate a short summary from the title and abstract of a paper as content into a concise single sentence of no 
more than 30 words. Follow these instructions:
- Ensure the output is a single cohesive sentence without title and abstract.
- Focus solely on the essential information from the title and abstract, ensuring clarity and precision.
- Do not include unnecessary details or additional information or exceed the specified word count of 30 words.
To generate the one sentence summary, you are allowed to use the keywords that have been provided to you.
Title: {title}
Abstract: {abstract}
Keywords: {keywords}
One sentence summary:"""


class PromptStrategy(StrEnum):
    STANDARD = "standard"
    COT = "cot"  # zero-shot chain of thought
    DSP = "dsp"  # directional stimulus prompting: adds the paper's keywords


TEMPLATES = {
    PromptStrategy.STANDARD: STANDARD_TEMPLATE,
    PromptStrategy.COT: COT_TEMPLATE,
    PromptStrategy.DSP: DSP_TEMPLATE,
}


def build_messages(
    paper: PaperMetadata, strategy: PromptStrategy = PromptStrategy.STANDARD
) -> list[dict[str, str]]:
    """The system and user messages, ready for a tokenizer's chat template.

    Raises ``ValueError`` for ``DSP`` when the paper has no keywords. Falling back silently would
    label standard results as DSP, so the caller has to choose another strategy.
    """
    strategy = PromptStrategy(strategy)
    if strategy is PromptStrategy.DSP and not paper.keywords:
        raise ValueError("The dsp prompt needs keywords, and this paper has none")
    prompt = TEMPLATES[strategy].format(
        title=paper.title, abstract=paper.abstract, keywords="; ".join(paper.keywords)
    )
    return [
        {"role": "system", "content": INSTRUCTION},
        {"role": "user", "content": prompt},
    ]
