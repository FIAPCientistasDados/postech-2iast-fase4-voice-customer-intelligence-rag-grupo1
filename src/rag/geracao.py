from src.indexing.baixar_vetorial import buscar


def construir_contexto(resultados):

    partes = []

    for i, resultado in enumerate(resultados, 1):

        partes.append(
            f"""
[FONTE {i}]
Review ID: {resultado['review_id']}
Documento:
{resultado['documento']}
"""
        )

    return "\n".join(partes)


def preparar_rag(pergunta, k=5, filtros=None):

    resultados = buscar(
        pergunta=pergunta,
        k=k,
        filtros=filtros
    )

    contexto = construir_contexto(resultados)

    prompt = f"""
Você é um especialista em experiência do cliente
e análise de avaliações de comércio eletrônico.

Responda utilizando exclusivamente os documentos
recuperados do banco vetorial.

REGRAS:
1. Não invente informações.
2. Utilize apenas os documentos fornecidos.
3. Cite os IDs das avaliações utilizadas.
4. Não generalize conclusões para toda a base.
5. Se não houver evidências suficientes, informe isso.
6. Responda em português brasileiro.

CONTEXTO:
{contexto}

PERGUNTA:
{pergunta}

RESPOSTA:
"""

    return {
        "pergunta": pergunta,
        "prompt": prompt,
        "fontes": resultados
    }
