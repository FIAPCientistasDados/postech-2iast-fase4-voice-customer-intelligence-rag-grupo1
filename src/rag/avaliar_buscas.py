import time
import json
from pathlib import Path

from src.indexing.baixar_vetorial import buscar


PERGUNTAS = [
    "Quais clientes reclamaram de atraso na entrega?",
    "Quais avaliações mencionam produtos defeituosos?",
    "Quais clientes elogiaram a entrega rápida?",
    "Quais consumidores receberam produtos diferentes?",
    "Quais clientes reclamaram da qualidade do produto?",
    "Quais avaliações demonstram satisfação com a compra?",
    "Quais clientes tiveram problemas com o transporte?",
    "Quais avaliações mencionam produtos que não chegaram?"
]


def avaliar_buscas():

    resultados_gerais = []

    for pergunta in PERGUNTAS:

        print("\n" + "=" * 80)
        print(f"PERGUNTA: {pergunta}")
        print("=" * 80)

        inicio = time.perf_counter()

        resultados = buscar(
            pergunta=pergunta,
            k=5
        )

        tempo = time.perf_counter() - inicio

        print(f"Tempo: {tempo:.3f}s")

        for posicao, resultado in enumerate(resultados, 1):

            print(f"\nRESULTADO {posicao}")
            print(f"ID: {resultado['review_id']}")
            print(f"Distância: {resultado['distancia']:.4f}")
            print(resultado["documento"])

        resultados_gerais.append({
            "pergunta": pergunta,
            "tempo_segundos": tempo,
            "resultados": resultados
        })

    destino = Path("data/processed/avaliacao_buscas.json")

    destino.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    destino.write_text(
        json.dumps(
            resultados_gerais,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(f"\nResultados salvos em: {destino}")


if __name__ == "__main__":
    avaliar_buscas()

