from __future__ import annotations

import json
from typing import List

from src.cli.prompts import SYSTEM_PROMPT
from src.cli.parsers import parse_filters_from_text, next_question_for
from src.domain.schemas import AgentExtraction, VehicleFilter
from src.llm.base import LLM, Message
from src.llm.fakes import NoneLLM
from src.settings import get_settings


class LLMExtractor:
    def __init__(self, llm: LLM):
        self.llm = llm

    async def extract(
        self,
        user_message: str,
        history: List[Message],
        *,
        current_filters: VehicleFilter | None = None,
    ) -> AgentExtraction:
        settings = get_settings()
        base_filters = current_filters or VehicleFilter()

        # Modo heurístico offline
        if settings.llm_provider == "none" and isinstance(self.llm, NoneLLM):
            parsed_filters = parse_filters_from_text(user_message)
            filters = _merge(base_filters, parsed_filters)

            nq = next_question_for(filters)
            return AgentExtraction(
                filters=filters,
                ready_to_search=nq is None and bool(filters.model_dump(exclude_none=True)),
                next_question=nq or None,
            )

        # LLM normal
        messages: List[Message] = (
            [{"role": "system", "content": SYSTEM_PROMPT}] +
            list(history) +
            [{"role": "user", "content": user_message}]
        )

        raw = await self.llm.complete(messages)

        if not raw:
            merged = base_filters
            return AgentExtraction(
                filters=merged,
                ready_to_search=False,
                next_question="Beleza! Você prefere alguma marca ou faixa de ano?",
            )

        try:
            data = json.loads(raw)
            extraction = AgentExtraction.model_validate(data)
            merged_filters = _merge(base_filters, extraction.filters)
            extraction.filters = merged_filters
            return extraction
        except Exception:
            # Fallback inteligente ao invés de pergunta genérica
            parsed_filters = parse_filters_from_text(user_message)
            filters = _merge(base_filters, parsed_filters)
            nq = next_question_for(filters)
            return AgentExtraction(
                filters=filters,
                ready_to_search=nq is None and bool(filters.model_dump(exclude_none=True)),
                next_question=nq or "Você pode detalhar marca, ano ou preço?",
            )


AgentExtractor = LLMExtractor


def _merge(old: VehicleFilter, new: VehicleFilter) -> VehicleFilter:
    """Combine filters, keeping previously inferred values."""

    data = old.model_dump()
    for k, v in new.model_dump(exclude_none=True).items():
        data[k] = v
    return VehicleFilter.model_validate(data)
