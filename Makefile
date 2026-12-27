# =========================
# Tech Challenge Fase 4
# =========================

.PHONY: help setup lint test requirements data base documentos index avaliacao notebooks api app clean

PY = uv run python

dados:
	$(PY) -m src.ingestion.baixar_dados

carregar:
	$(PY) -m src.preprocessing.carregar_dados

review:
	$(PY) -m src.preprocessing.preparar_reviews

vetorial:
	$(PY) -m src.indexing.baixar_vetorial


# Testes
test_review:
	$(PY) -m pytest tests/test_preparar_reviews.py -v

