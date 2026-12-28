from src.rag.geracao import construir_contexto, preparar_rag


def test_construir_contexto():

    documentos = [
        {
            "review_id": "123",
            "documento": "Produto entregue com atraso."
        }
    ]

    contexto = construir_contexto(documentos)

    assert "Produto entregue com atraso" in contexto
    assert "123" in contexto


def test_preparar_rag(monkeypatch):

    documentos = [
        {
            "review_id": "456",
            "documento": "Entrega muito rápida."
        }
    ]

    monkeypatch.setattr(
        "src.rag.geracao.buscar",
        lambda pergunta, k, filtros=None: documentos
    )

    resultado = preparar_rag(
        "A entrega foi rápida?",
        k=5
    )

    assert resultado["pergunta"] == "A entrega foi rápida?"
    assert "Entrega muito rápida" in resultado["prompt"]
    assert "456" in resultado["prompt"]
    assert len(resultado["fontes"]) == 1
