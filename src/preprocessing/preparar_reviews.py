"""
Prepara as avaliações da Olist para utilização no RAG.

- Carrega e valida os datasets.
- Limpa os comentários e remove textos vazios.
- Agrega pedidos e produtos por review_id, evitando duplicações.
- Enriquece as avaliações com notas, categorias e informações de entrega.
- Calcula atrasos e organiza os metadados.
- Cria um documento textual por avaliação.
- Salva os documentos em Parquet para indexação no ChromaDB.

Execução:
    python -m src.preprocessing.preparar_reviews
"""

import pandas as pd
from src import config
from src.preprocessing.carregar_dados import carregar_dados

REQUIRED = {
    "reviews": ["review_id", "order_id", "review_score", "review_comment_title", "review_comment_message"],
    "orders": ["order_id", "order_purchase_timestamp", "order_status", "order_delivered_customer_date", "order_estimated_delivery_date"],
    "order_items": ["order_id", "product_id"],
    "products": ["product_id", "product_category_name"],
    "categories": ["product_category_name", "product_category_name_english"],
}


def validar_colunas(dados):
    for nome, cols in REQUIRED.items():
        missing = sorted(set(cols) - set(dados[nome].columns))
        if missing:
            raise ValueError(f"{nome}: colunas ausentes: {missing}")


def limpar_reviews(reviews):
    df = reviews.copy()
    for col in ("review_comment_title", "review_comment_message"):
        df[col] = df[col].fillna("").astype(str)
    df["texto_original"] = [
        (t.strip() + (". " if t.strip() and m.strip() and not t.strip().endswith((".", "!", "?")) else " ") + m.strip()).strip()
        for t, m in zip(df["review_comment_title"], df["review_comment_message"])
    ]
    df["texto_limpo"] = df["texto_original"].str.replace(r"\s+", " ", regex=True).str.strip()
    return df[df["texto_limpo"].str.contains(r"[A-Za-zÀ-ÿ]", regex=True)].copy()


def _first_non_null(series):
    valid = series.dropna()
    return valid.iloc[0] if len(valid) else pd.NA


def _list_unique(series):
    return sorted({str(v) for v in series.dropna() if str(v).strip()})


def enriquecer_reviews(reviews, orders, order_items, products, categories):
    """Uma linha por review_id; agrega TODOS os pedidos e produtos relacionados."""
    for nome, df, key in (("orders", orders, "order_id"), ("products", products, "product_id"),
                          ("categories", categories, "product_category_name")):
        if df[key].duplicated().any():
            raise ValueError(f"{nome}: chave {key} não é única")
    # Repetição do mesmo review_id em pedidos diferentes é permitida; conteúdo conflitante não.
    attrs = ["review_score", "review_comment_title", "review_comment_message", "texto_limpo"]
    for col in attrs:
        if reviews.groupby("review_id", dropna=False)[col].nunique(dropna=False).gt(1).any():
            raise ValueError(f"review_id com {col} conflitante")
    if reviews[["review_id", "order_id"]].isna().any().any():
        raise ValueError("review_id/order_id ausente")
    pairs = reviews[["review_id", "order_id"]].drop_duplicates()
    if not pairs["order_id"].isin(orders["order_id"]).all():
        raise ValueError("Há avaliações com pedidos inexistentes")
    order_cols = ["order_id", "order_purchase_timestamp", "order_status", "order_delivered_customer_date", "order_estimated_delivery_date"]
    po = pairs.merge(orders[order_cols], on="order_id", how="left", validate="many_to_one")
    for col in ("order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"):
        po[col] = pd.to_datetime(po[col], errors="coerce")
    po["dias_delta"] = (po["order_delivered_customer_date"].dt.normalize() - po["order_estimated_delivery_date"].dt.normalize()).dt.days
    po["entregue"] = po["order_delivered_customer_date"].notna()
    po["cancelado"] = po["order_status"].isin(["canceled", "unavailable"])
    po["atrasado"] = po["entregue"] & po["dias_delta"].gt(0)
    # Quando há vários pedidos, não ocultar um pedido não entregue.
    def resumo_pedidos(g):
        status = "cancelada" if g["cancelado"].any() else ("não entregue" if (~g["entregue"]).any() else ("atrasada" if g["atrasado"].any() else "no prazo"))
        atraso = g["dias_delta"].max() if g["entregue"].all() else float("nan")
        return pd.Series({"order_ids": _list_unique(g["order_id"]), "quantidade_pedidos": g["order_id"].nunique(),
                          "ano_compra": g["order_purchase_timestamp"].min().year if g["order_purchase_timestamp"].notna().any() else pd.NA,
                          "status_entrega": status, "atraso_dias": atraso,
                          "order_status": ", ".join(_list_unique(g["order_status"]))})
    pedidos = po.groupby("review_id", sort=False).apply(resumo_pedidos, include_groups=False).reset_index()
    itens = order_items.merge(products[["product_id", "product_category_name"]], on="product_id", how="left", validate="many_to_one")
    itens = itens.merge(categories, on="product_category_name", how="left", validate="many_to_one")
    pi = pairs.merge(itens, on="order_id", how="left", validate="many_to_many")
    prod = pi.groupby("review_id").agg(
        product_ids=("product_id", _list_unique),
        categorias=("product_category_name", _list_unique),
        categorias_ingles=("product_category_name_english", _list_unique),
        quantidade_produtos=("product_id", "count"),
    ).reset_index()
    base = reviews.drop_duplicates("review_id")[["review_id", "review_score", "texto_original", "texto_limpo"]]
    result = base.merge(pedidos, on="review_id", validate="one_to_one").merge(prod, on="review_id", how="left", validate="one_to_one")
    for col in ("product_ids", "categorias", "categorias_ingles"):
        result[col] = result[col].map(lambda v: v if isinstance(v, list) else [])
    result["quantidade_produtos"] = result["quantidade_produtos"].fillna(0).astype(int)
    assert result["review_id"].is_unique
    return result


def criar_documento(row):
    atraso = row["atraso_dias"]
    atraso_txt = "não informado" if pd.isna(atraso) else f"{int(atraso)}"
    ano = "não informado" if pd.isna(row["ano_compra"]) else str(int(row["ano_compra"]))
    return (f"Nota: {row['review_score']}\n"
            f"Categorias: {', '.join(row['categorias']) or 'não informadas'}\n"
            f"Ano da compra: {ano}\n"
            f"Entrega: {row['status_entrega']}\n"
            f"Diferença entrega-prevista (dias): {atraso_txt}\n"
            f"Comentário: {row['texto_limpo']}")


def preparar():
    dados = carregar_dados()
    validar_colunas(dados)
    reviews = limpar_reviews(dados["reviews"])
    df = enriquecer_reviews(reviews, dados["orders"], dados["order_items"], dados["products"], dados["categories"])
    df["document"] = df.apply(criar_documento, axis=1)
    config.DADOS_PROCESSADOS.mkdir(parents=True, exist_ok=True)
    destino = config.DOCUMENTOS_RAG
    df.to_parquet(destino, index=False)
    print(f"{len(df)} avaliações indexáveis -> {destino}")
    return df


if __name__ == "__main__":
    preparar()
