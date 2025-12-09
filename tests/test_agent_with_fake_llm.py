import asyncio
import json

from src.cli.extractor import LLMExtractor
from src.cli.agent import VehicleChatAgent
from src.domain.enums import FuelType
from src.llm.fakes import FakeLLM
from src.domain.schemas import VehicleFilter


class InputFeeder:
    def __init__(self, inputs):
        self.inputs = inputs
        self.i = 0

    def __call__(self, prompt=""):
        if self.i >= len(self.inputs):
            return ""
        v = self.inputs[self.i]
        self.i += 1
        return v


def test_agent_extracts_filters_from_scripted_llm():
    print("\n[AGENT TEST] Starting scripted LLM dialog")

    scripted = [
        json.dumps({
            "filters": {"brand": "Honda"},
            "ready_to_search": False,
            "next_question": "Qual a faixa de ano?",
        }),
        json.dumps({
            "filters": {"year_min": 2019, "year_max": 2022, "fuel_type": "flex"},
            "ready_to_search": True,
            "next_question": None,
        }),
    ]

    print("[AGENT TEST] Scripted LLM outputs:")
    for i, s in enumerate(scripted, 1):
        print(f"  step {i}: {s}")

    llm = FakeLLM(scripted)
    extractor = LLMExtractor(llm)

    feeder = InputFeeder(["Quero um Honda", "Entre 2019 e 2022 flex"])
    print("[AGENT TEST] User inputs:", feeder.inputs)

    agent = VehicleChatAgent(
        extractor,
        max_turns=4,
        input_fn=feeder,
        output_fn=lambda *_: None
    )

    filters = asyncio.run(agent.run_dialog())
    print("[AGENT TEST] Final filters:", filters.model_dump())

    assert isinstance(filters, VehicleFilter)
    assert filters.brand == "Honda"
    assert filters.year_min == 2019
    assert filters.year_max == 2022
    assert filters.fuel_type == FuelType.FLEX

    scripted = [
        json.dumps(
            {
                "filters": {"brand": "Honda"},
                "ready_to_search": False,
                "next_question": "Qual a faixa de ano?",
            }
        ),
        json.dumps(
            {
                "filters": {"year_min": 2019, "year_max": 2022, "fuel_type": "flex"},
                "ready_to_search": True,
                "next_question": None,
            }
        ),
    ]

    llm = FakeLLM(scripted)
    extractor = LLMExtractor(llm)

    feeder = InputFeeder(["Quero um Honda", "Entre 2019 e 2022 flex"])
    agent = VehicleChatAgent(extractor, max_turns=4, input_fn=feeder, output_fn=lambda *_: None)

    filters = asyncio.run(agent.run_dialog())

    assert isinstance(filters, VehicleFilter)
    assert filters.brand == "Honda"
    assert filters.year_min == 2019
    assert filters.year_max == 2022
    assert filters.fuel_type == FuelType.FLEX
