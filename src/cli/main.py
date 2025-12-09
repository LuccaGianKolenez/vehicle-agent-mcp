from __future__ import annotations

import asyncio
import json

from src.cli.agent import VehicleChatAgent
from src.cli.extractor import LLMExtractor
from src.db.seed import ensure_seeded
from src.llm.providers import get_llm
from src.mcp_client.client import VehicleSearchClient
from src.domain.schemas import SearchResponse, VehicleFilter
from src.utils.exporters import ExportError, as_rest_payload, export_search_results

def relax_filters(filters: VehicleFilter):
    """Gera combinações de filtros cada vez mais amplas para garantir retorno."""

    yield filters

    # ampliar ano quando veio único
    if filters.year_min and filters.year_max and filters.year_min == filters.year_max:
        broader = filters.model_copy(deep=True)
        broader.year_min = max(1950, filters.year_min - 2)
        broader.year_max = min(2100, filters.year_max + 2)
        yield broader


    if filters.price_min is not None or filters.price_max is not None:
        broader = filters.model_copy(deep=True)
        broader.price_min = None
        broader.price_max = None
        yield broader

    if filters.fuel_type is not None:
        broader = filters.model_copy(deep=True)
        broader.fuel_type = None
        yield broader

    if filters.transmission is not None or filters.body_type is not None:
        broader = filters.model_copy(deep=True)
        broader.transmission = None
        broader.body_type = None
        yield broader

    if filters.model is not None:
        broader = filters.model_copy(deep=True)
        broader.model = None
        yield broader


    if filters.year_min is not None or filters.year_max is not None:
        broader = filters.model_copy(deep=True)
        broader.year_min = None
        broader.year_max = None
        yield broader

    if filters.brand is not None:
        broader = filters.model_copy(deep=True)
        broader.brand = None
        yield broader

    # Retornar qualquer coisa para não deixar o usuário sem resposta
    yield VehicleFilter(limit=filters.limit)


def _describe_filters(filters: VehicleFilter) -> str:
    resumo = []
    if filters.brand:
        resumo.append(f"marca {filters.brand}")
    if filters.model:
        resumo.append(f"modelo {filters.model}")

    if filters.year_min or filters.year_max:
        if filters.year_min and filters.year_max:
            resumo.append(f"anos {filters.year_min}-{filters.year_max}")
        elif filters.year_min:
            resumo.append(f"ano mínimo {filters.year_min}")
        elif filters.year_max:
            resumo.append(f"até o ano {filters.year_max}")
    if filters.price_max:
        resumo.append(f"teto R$ {filters.price_max:,.0f}")
    if filters.fuel_type:
        resumo.append(f"combustível {filters.fuel_type.value}")
    if filters.body_type:
        resumo.append(f"carroceria {filters.body_type.value}")
    if filters.transmission:
        resumo.append(f"câmbio {filters.transmission.value}")
    if filters.max_mileage:
        resumo.append(f"até {filters.max_mileage:,} km")

    return f" para {', '.join(resumo)}" if resumo else ""


def _print_results(result: SearchResponse, filters: VehicleFilter):
    if result.note:
        print(f"\nAgente: {result.note}\n")

    resumo_txt = _describe_filters(filters)
    print(f"\nAgente: Achei {len(result.vehicles)} opção(ões){resumo_txt}:\n")

    for v in result.vehicles:
        print(
            f"- {v.brand} {v.model} | {v.year} | {v.color} | "
            f"{v.mileage_km:,} km | R$ {v.price_brl:,.2f}"
        )


def _maybe_export(result: SearchResponse):
    while True:
        choice = (
            input(
                "\nAgente: Exportar os resultados? (csv/parquet/api/n) "
            )
            .strip()
            .lower()
        )

        if choice in {"n", "nao", "não", "no", ""}:
            break

        if choice in {"csv", "parquet"}:
            try:
                export = export_search_results(result, format=choice)  # type: ignore[arg-type]
            except ExportError as exc:
                print(f"Agente: Não consegui exportar ({exc}).")
                continue
            print(f"Agente: Exportei para {export.local_path}.")
            if export.s3_location:
                print(f"Agente: Também enviei para o S3 em {export.s3_location}.")
            break

        if choice in {"api", "rest"}:
            payload = as_rest_payload(result)
            print("Agente: Payload REST pronto (JSON):")
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            break

        print("Agente: Não entendi. Escolha csv, parquet, api ou n para pular.")


async def main():

    llm = get_llm()
    extractor = LLMExtractor(llm)
    agent = VehicleChatAgent(extractor)

    # Garante que o banco local existe antes de subir o servidor MCP.
    # A função é idempotente: se já houver dados, não duplica.
    ensure_seeded(400)

    async with VehicleSearchClient() as client:
        while True:
            agent = VehicleChatAgent(
                extractor=extractor,
                input_fn=input,
                output_fn=print,
            )

            filters: VehicleFilter = await agent.run_dialog()

            candidates = list(relax_filters(filters))
            result: SearchResponse | None = None
            tried = 0
            for candidate in candidates:
                tried += 1
                result = await client.search(candidate)
                if result.vehicles:
                    if tried > 1:
                        print(
                            "\nAgente: Não achei nada com os filtros exatos, "
                            "então relaxei um pouco para trazer opções relevantes."
                        )
                    filters = candidate
                    break

            if not result or not result.vehicles:
                print(
                    "\nAgente: Não encontrei veículos exatamente com essas especificações."
                )

                fallback = await client.search(VehicleFilter(limit=filters.limit))
                fallback_filters = fallback.applied_filters or VehicleFilter(limit=filters.limit)

                if fallback.vehicles:
                    print("Agente: Mas separei algumas opções semelhantes para você considerar.")
                    _print_results(fallback, fallback_filters)
                    again = input("\nAgente: Quer fazer outra busca? (s/n) ").strip().lower()
                    if again not in ("s", "sim", "y", "yes"):
                        print("Agente: Show! Até a próxima.")
                        break
                    print("")
                    continue

                retry = input("Agente: Quer ajustar e tentar novamente? (s/n) ").strip().lower()
                if retry not in ("s", "sim", "y", "yes"):
                    print("Agente: Beleza! Até a próxima.")
                    break
                print("")
                continue

            results = result.vehicles
            filters = result.applied_filters or filters
            _print_results(result, filters)
            _maybe_export(result)

            again = input("\nAgente: Quer fazer outra busca? (s/n) ").strip().lower()
            if again not in ("s", "sim", "y", "yes"):
                print("Agente: Show! Até a próxima.")
                break


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        print("\nAgente: Encerrando. Até a próxima.")
