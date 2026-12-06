from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class AnalysisInput:
    id: int
    title: str
    content: str


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    id: int
    sentiment: Literal["negative", "neutral", "positive"]
    age_rating: Literal[0, 6, 12, 16, 18]
