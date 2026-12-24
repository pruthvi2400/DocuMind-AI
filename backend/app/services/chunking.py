from dataclasses import dataclass
from functools import lru_cache
from typing import Iterator

from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from tokenizers import Tokenizer


@dataclass(frozen=True)
class Chunk:
    page: int
    text: str


@lru_cache(maxsize=1)
def encoder() -> ONNXMiniLM_L6_V2:
    return ONNXMiniLM_L6_V2()


@lru_cache(maxsize=1)
def tokenizer() -> Tokenizer:
    # A separate copy avoids changing the encoder's truncation and padding.
    model = encoder()
    model(["warmup"])
    tokens = Tokenizer.from_str(model.tokenizer.to_str())
    tokens.no_truncation()
    tokens.no_padding()
    return tokens


def split_pages(pages: list[str]) -> Iterator[Chunk]:
    """Keep citations on one page and repeat 32 tokens across each boundary."""
    for number, page in enumerate(pages, 1):
        offsets = tokenizer().encode(page, add_special_tokens=False).offsets
        start = 0
        while start < len(offsets):
            end = min(start + 192, len(offsets))
            left = offsets[start][0] if start else 0
            right = offsets[end - 1][1] if end < len(offsets) else len(page)
            yield Chunk(number, page[left:right].strip())
            if end == len(offsets):
                break
            start = end - 32
