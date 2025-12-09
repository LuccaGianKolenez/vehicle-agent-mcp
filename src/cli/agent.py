from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from src.domain.schemas import AgentTurn, VehicleFilter
from src.cli.extractor import LLMExtractor
from src.cli.parsers import (
    has_vehicle_intent,
    is_skip,
    mentions_non_car_product,
    next_question_for,
)

InputFn = Callable[[str], str]

@dataclass
class AgentState:
    turns: List[AgentTurn] = field(default_factory=list)
    filters: VehicleFilter = field(default_factory=VehicleFilter)

    def history_messages(self) -> List[Dict[str, Any]]:
        msgs: List[Dict[str, Any]] = []
        for t in self.turns:
            msgs.append({"role": "user", "content": t.user_message})
            msgs.append({"role": "assistant", "content": t.agent_message})
        return msgs


class VehicleChatAgent:
    """
    Agente conversacional simples para terminal.
    """

    def __init__(
        self,
        extractor: LLMExtractor,
        *,
        max_turns: int = 8,
        input_fn: Optional[InputFn] = None,
        output_fn: Optional[Callable[[str], None]] = None,
    ):
        self.extractor = extractor
        self.max_turns = max_turns
        self.input_fn = input_fn or (lambda prompt="": input(prompt))
        self.output_fn = output_fn or print

    async def run_dialog(self) -> VehicleFilter:
        state = AgentState()
        self.output_fn(
            "Agente: Oi! Posso te ajudar a encontrar um carro. Me conta o que você procura.\n"
        )

        for _ in range(self.max_turns):
            user_msg = self.input_fn("Você: ").strip()
            if not user_msg:
                self.output_fn("Agente: Sem problemas. Quer tentar descrever o que procura?\n")
                continue
            last_q = state.turns[-1].agent_message.lower() if state.turns else ""

            if mentions_non_car_product(user_msg):
                reminder = next_question_for(state.filters) or (
                    state.turns[-1].agent_message
                    if state.turns
                    else "Pode me contar que carro você procura (marca, ano, preço)?"
                )
                agent_msg = (
                    "No momento só tenho dados de carros. "
                    f"Se puder focar em carros, {reminder}"
                )
                state.turns.append(AgentTurn(user_message=user_msg, agent_message=agent_msg))
                self.output_fn(f"\nAgente: {agent_msg}\n")
                continue

            if is_skip(user_msg) and "ano" in last_q:
                # não define ano; segue sem travar
                agent_msg = "Sem preferência de ano então. Você tem alguma marca ou faixa de preço em mente?"
                state.turns.append(AgentTurn(user_message=user_msg, agent_message=agent_msg))
                self.output_fn(f"\nAgente: {agent_msg}\n")
                continue

            previous_filters = state.filters
            extraction = await self.extractor.extract(
                user_msg,
                state.history_messages(),
                current_filters=state.filters,
            )

            state.filters = self._merge_filters(state.filters, extraction.filters)

            if (
                not self._filters_changed(previous_filters, state.filters)
                and not extraction.ready_to_search
                and not extraction.filters.model_dump(exclude_none=True)
                and not has_vehicle_intent(user_msg)
            ):
                reask = extraction.next_question or next_question_for(state.filters) or (
                    state.turns[-1].agent_message
                    if state.turns
                    else "Pode me dizer marca, ano ou faixa de preço do carro?"
                )
                agent_msg = f"Não entendi sua resposta. {reask}".strip()
                state.turns.append(AgentTurn(user_message=user_msg, agent_message=agent_msg))
                self.output_fn(f"\nAgente: {agent_msg}\n")
                continue

            stalled = (
                not self._filters_changed(previous_filters, state.filters)
                and extraction.next_question
                and state.turns
                and extraction.next_question.lower()
                in state.turns[-1].agent_message.lower()
            )

            if stalled:
                agent_msg = (
                    "Não tem problema, vou usar o que já entendi e buscar opções agora."
                )
                state.turns.append(AgentTurn(user_message=user_msg, agent_message=agent_msg))
                self.output_fn(f"\nAgente: {agent_msg}\n")
                return state.filters

            if extraction.ready_to_search:
                ack = self._acknowledge_changes(previous_filters, state.filters)
                if ack:
                    self.output_fn(f"\nAgente: {ack}\n")
                return state.filters

            agent_msg = self._craft_reply(
                previous_filters,
                state.filters,
                extraction.next_question,
            )
            state.turns.append(AgentTurn(user_message=user_msg, agent_message=agent_msg))
            self.output_fn(f"\nAgente: {agent_msg}\n")

        # fallback: retorna o que foi possível extrair
        return state.filters

    @staticmethod
    def _merge_filters(old: VehicleFilter, new: VehicleFilter) -> VehicleFilter:
        data = old.model_dump()
        new_data = new.model_dump(exclude_none=True)

        for k, v in new_data.items():
            data[k] = v

        return VehicleFilter.model_validate(data)

    @staticmethod
    def _filters_changed(old: VehicleFilter, new: VehicleFilter) -> bool:
        return old.model_dump() != new.model_dump()

    @staticmethod
    def _acknowledge_changes(old: VehicleFilter, new: VehicleFilter) -> str:
        parts: list[str] = []

        if new.brand and new.brand != old.brand:
            parts.append(f"Anotado: vamos olhar carros da {new.brand}.")

        if new.model and new.model != old.model:
            parts.append(f"Modelo em foco: {new.model}.")

        if new.color and new.color != old.color:
            parts.append(f"Preferência de cor: {new.color}.")


        year_changed = (new.year_min, new.year_max) != (old.year_min, old.year_max)
        if year_changed and (new.year_min or new.year_max):
            if new.year_min and new.year_max and new.year_min == new.year_max:
                parts.append(f"Focando no ano {new.year_min}.")
            elif new.year_min and new.year_max:
                parts.append(
                    f"Buscando modelos entre {new.year_min} e {new.year_max}."
                )
            elif new.year_min:
                parts.append(f"A partir de {new.year_min} em diante, combinado.")
            elif new.year_max:
                parts.append(f"Até o ano {new.year_max}, anotado.")

        if new.price_max and new.price_max != old.price_max:
            parts.append(f"Vou respeitar o teto de R$ {new.price_max:,.0f}.")

        if new.fuel_type and new.fuel_type != old.fuel_type:
            parts.append(f"Filtro de combustível: {new.fuel_type.value}.")

        if new.transmission and new.transmission != old.transmission:
            parts.append(f"Preferência por câmbio {new.transmission.value} anotada.")

        if new.body_type and new.body_type != old.body_type:
            parts.append(f"Tipo de carroceria {new.body_type.value} registrado.")

        if new.engine_displacement and new.engine_displacement != old.engine_displacement:
            parts.append(f"Buscando motores a partir de {new.engine_displacement:.1f}L.")

        if new.doors and new.doors != old.doors:
            parts.append(f"Configuração de {new.doors} portas salva.")

        if new.max_mileage and new.max_mileage != old.max_mileage:
            parts.append(f"Quilometragem máxima de {new.max_mileage:,} km.")

        return " ".join(parts)

    def _craft_reply(
        self,
        old_filters: VehicleFilter,
        new_filters: VehicleFilter,
        next_question: str | None,
    ) -> str:
        ack = self._acknowledge_changes(old_filters, new_filters)
        next_q = next_question or next_question_for(new_filters) or (
            "Posso usar esses filtros e buscar agora?"
            if new_filters.model_dump(exclude_none=True)
            else "Tem alguma marca, ano ou faixa de preço que você prefere?"
        )

        if ack:
            return f"{ack} {next_q}".strip()

        if new_filters.model_dump(exclude_none=True):
            return f"Legal! {next_q}"

        # nenhum filtro entendido: devolve resposta racional ao invés de repetir menu
        return (
            "Entendi. Posso te ajudar melhor se souber marca, ano aproximado ou orçamento. "
            "Alguma preferência?"
        )


VehicleAgent = VehicleChatAgent
