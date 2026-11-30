"""Generic form config. A new form (e.g. RTI) = one new config file, no new agent code."""
from dataclasses import dataclass, field
from typing import Optional, Type

from pydantic import BaseModel


@dataclass(frozen=True)
class FieldSpec:
    name: str                          # must match a field on the Pydantic model
    label_hi: str                      # shown on the checklist
    label_en: str
    ask_priority: Optional[int] = None  # lower = asked first. None = never asked aloud
    question_hi: str = ""              # spoken follow-up question
    example_hi: str = ""               # example used when the answer was unclear


@dataclass(frozen=True)
class FormConfig:
    key: str
    title_hi: str
    title_en: str
    model: Type[BaseModel]             # the complaint data
    extraction_model: Type[BaseModel]  # what the LLM returns (data + scope flag)
    fields: tuple                      # tuple of FieldSpec
    aliases: dict = field(default_factory=dict)  # field name -> words a user may say

    def spec(self, name: str) -> FieldSpec:
        for f in self.fields:
            if f.name == name:
                return f
        raise KeyError(name)

    def field_names(self) -> list:
        return [f.name for f in self.fields]

    def empty_data(self) -> dict:
        return {f.name: None for f in self.fields}

    def askable(self) -> list:
        """Fields we may ask about, in the order we ask them."""
        return sorted(
            (f for f in self.fields if f.ask_priority is not None),
            key=lambda f: f.ask_priority,
        )

    def missing(self, data: dict, skipped=()) -> list:
        """Askable fields that are still empty and were not skipped by the user."""
        return [
            f for f in self.askable()
            if data.get(f.name) in (None, "") and f.name not in skipped
        ]

    def find_field(self, text: str):
        """Which field is the user talking about? ('amount galat hai' -> 'amount_paid')"""
        t = text.lower()
        for spec in self.askable():
            if any(w in t for w in self.aliases.get(spec.name, ())):
                return spec.name
        return None

    def filled_count(self, data: dict) -> int:
        return sum(1 for f in self.fields if data.get(f.name) not in (None, ""))


def merge_data(existing: dict, new: dict) -> dict:
    """Fill empty fields from `new`. Never overwrite a value we already have."""
    merged = dict(existing)
    for key, value in new.items():
        if value not in (None, "") and merged.get(key) in (None, ""):
            merged[key] = value
    return merged
