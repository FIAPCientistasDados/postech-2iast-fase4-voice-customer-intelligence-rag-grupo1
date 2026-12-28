import time
import pandas as pd

from src.indexing.baixar_vetorial import buscar


PERGUNTAS = [
    "Quais clientes reclamaram de atraso na entrega?",
    "Quais avaliações mencionam produtos defeituosos?",
    "Quais clientes elogiaram a entrega rápida?",
    "Quais consumidores receberam produtos diferentes?",
    "Quais avaliações demonstram satisfação com a compra?"
]

TOP_K = [3, 5, 10]


def comparar():

    registros = []

    for pergunta in PERGUNTAS:

        for k in TOP_K:

            inicio = time.perf_counter()

            resultados = buscar(
                pergunta=pergunta,
                k=k
            )

            duracao = time.perf_counter() - inicio

            for posicao, resultado in enumerate(resultados, 1):

                registros.append({
                    "pergunta": pergunta,
                    "top_k": k,
                    "posicao": posicao,
                    "review_id": resultado["review_id"],
                    "distancia": resultado["distancia"],
                    "tempo_segundos": duracao,
                    "documento": resultado["documento"]
                })

    df = pd.DataFrame(registros)

    df.to_csv(
        "data/processed/comparacao_topk.csv",
        index=False
    )

    resumo = (
        df.groupby(["pergunta", "top_k"])
        .agg(
            tempo_segundos=("tempo_segundos", "first"),
            distancia_media=("distancia", "mean"),
            documentos=("review_id", "count")
        )
        .reset_index()
    )

    print(resumo.to_string(index=False))


if __name__ == "__main__":
    comparar()
