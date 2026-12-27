"""Indexa documentos Olist com BGE-M3 no ChromaDB.

Execute: python -m src.indexing.baixar_vetorial
"""
from functools import lru_cache
from pathlib import Path
import json
import math
import pandas as pd

MODELO = "BAAI/bge-m3"
COLECAO = "olist_reviews_bge_m3"
RAIZ = Path(__file__).resolve().parents[2]
PARQUET = RAIZ / "data/processed/documentos_rag.parquet"
BANCO = RAIZ / "data/chromadb"
LOTE = 32


@lru_cache(maxsize=1)
def modelo():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODELO)


def colecao():
    import chromadb
    BANCO.mkdir(parents=True, exist_ok=True)
    cliente = chromadb.PersistentClient(path=str(BANCO))
    return cliente.get_or_create_collection(
        name=COLECAO,
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"modelo": MODELO},
    )


def metadados(linha):
    """Metadados escalares; valores ausentes são omitidos, nunca zerados."""
    resultado = {}
    inteiros = ("review_score", "ano_compra", "quantidade_pedidos", "quantidade_produtos")
    for chave in inteiros:
        valor = linha.get(chave)
        if valor is not None and not pd.isna(valor):
            resultado[chave] = int(valor)
    atraso = linha.get("atraso_dias")
    if atraso is not None and not pd.isna(atraso):
        resultado["atraso_dias"] = float(atraso)
    for chave in ("order_status", "status_entrega"):
        valor = linha.get(chave)
        if isinstance(valor, str) and valor.strip():
            resultado[chave] = valor.strip()
    for chave in ("order_ids", "product_ids", "categorias", "categorias_ingles"):
        valor = linha.get(chave)
        if isinstance(valor, (list, tuple)):
            resultado[chave] = json.dumps(list(valor), ensure_ascii=False)
        elif isinstance(valor, str) and valor.strip():
            resultado[chave] = valor
    return resultado


def indexar(caminho=PARQUET, tamanho_lote=LOTE):
    df = pd.read_parquet(caminho)
    if df.empty:
        raise ValueError("Dataset vazio")
    if df["review_id"].isna().any() or df["review_id"].duplicated().any():
        raise ValueError("review_id ausente ou duplicado")
    if df["document"].fillna("").astype(str).str.strip().eq("").any():
        raise ValueError("Documento vazio")

    col = colecao()
    # Reindexação incremental: registros já presentes não são recalculados.
    for inicio in range(0, len(df), tamanho_lote):
        bloco = df.iloc[inicio:inicio + tamanho_lote]
        ids = bloco["review_id"].astype(str).tolist()
        existentes = set(col.get(ids=ids, include=[])["ids"])
        pendentes = bloco.loc[~bloco["review_id"].astype(str).isin(existentes)]
        if pendentes.empty:
            continue
        textos = pendentes["document"].astype(str).tolist()
        vetores = modelo().encode(
            textos, batch_size=min(tamanho_lote, 16),
            normalize_embeddings=True, convert_to_numpy=True,
            show_progress_bar=False,
        )
        if vetores.shape[1] != 1024:
            raise ValueError(f"Dimensão inesperada: {vetores.shape[1]}")
        col.upsert(
            ids=pendentes["review_id"].astype(str).tolist(),
            documents=textos,
            embeddings=vetores.tolist(),
            metadatas=[metadados(linha) for _, linha in pendentes.iterrows()],
        )
        print(f"Processados {min(inicio + tamanho_lote, len(df))}/{len(df)}")
    print(f"Total na coleção: {col.count()}")
    return col


def buscar(pergunta, k=5, filtros=None):
    col = colecao()
    if col.count() == 0:
        return []
    vetor = modelo().encode([pergunta], normalize_embeddings=True)[0].tolist()
    resposta = col.query(
        query_embeddings=[vetor], n_results=min(k, col.count()),
        where=filtros, include=["documents", "metadatas", "distances"],
    )
    return [
        {"review_id": id_, "documento": texto, "metadados": meta, "distancia": dist}
        for id_, texto, meta, dist in zip(
            resposta["ids"][0], resposta["documents"][0],
            resposta["metadatas"][0], resposta["distances"][0]
        )
    ]


if __name__ == "__main__":
    indexar()
