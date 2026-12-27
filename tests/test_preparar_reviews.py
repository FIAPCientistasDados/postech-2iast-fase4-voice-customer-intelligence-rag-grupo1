import pandas as pd
import pytest
from src.preprocessing.preparar_reviews import limpar_reviews, enriquecer_reviews, criar_documento


def dados():
    reviews = pd.DataFrame({
        "review_id": ["r1", "r1", "r2", "r3"], "order_id": ["o1", "o2", "o3", "o4"],
        "review_score": [1, 1, 5, 3], "review_comment_title": ["Atrasou", "Atrasou", "Ótimo", ""],
        "review_comment_message": ["Não chegou!", "Não chegou!", None, "   "]})
    orders = pd.DataFrame({
        "order_id": ["o1", "o2", "o3", "o4"],
        "order_purchase_timestamp": ["2018-01-01"] * 4,
        "order_status": ["delivered", "delivered", "delivered", "canceled"],
        "order_delivered_customer_date": ["2018-01-15", "2018-01-10", "2018-01-08", None],
        "order_estimated_delivery_date": ["2018-01-10", "2018-01-10", "2018-01-10", "2018-01-10"]})
    items = pd.DataFrame({"order_id": ["o1", "o2", "o2", "o3"], "product_id": ["p1", "p2", "p3", "p2"]})
    products = pd.DataFrame({"product_id": ["p1", "p2", "p3"], "product_category_name": ["telefonia", "livros", "telefonia"]})
    categories = pd.DataFrame({"product_category_name": ["telefonia", "livros"], "product_category_name_english": ["telephony", "books"]})
    return reviews, orders, items, products, categories


def test_limpeza_preserva_titulo_sem_mensagem():
    r, *_ = dados()
    cleaned = limpar_reviews(r)
    assert len(cleaned) == 3
    assert cleaned.loc[cleaned.review_id.eq("r2"), "texto_limpo"].iloc[0] == "Ótimo"


def test_agrega_pedidos_e_todos_os_produtos():
    r, o, i, p, c = dados()
    df = enriquecer_reviews(limpar_reviews(r), o, i, p, c).set_index("review_id")
    assert len(df) == 2
    assert df.loc["r1", "order_ids"] == ["o1", "o2"]
    assert df.loc["r1", "product_ids"] == ["p1", "p2", "p3"]
    assert df.loc["r1", "quantidade_produtos"] == 3
    assert df.loc["r1", "categorias"] == ["livros", "telefonia"]
    assert df.loc["r1", "atraso_dias"] == 5
    assert df.loc["r1", "status_entrega"] == "atrasada"
    assert df.loc["r2", "atraso_dias"] == -2
    assert df.loc["r2", "status_entrega"] == "no prazo"
    assert "Comentário: Atrasou. Não chegou!" in criar_documento(df.loc["r1"])


def test_nao_entregue_tem_atraso_desconhecido():
    r, o, i, p, c = dados()
    r.loc[r.review_id.eq("r3"), "review_comment_message"] = "Cancelado"
    df = enriquecer_reviews(limpar_reviews(r), o, i, p, c).set_index("review_id")
    assert df.loc["r3", "status_entrega"] == "cancelada"
    assert pd.isna(df.loc["r3", "atraso_dias"])
    assert df.loc["r3", "quantidade_produtos"] == 0


def test_review_conflitante_falha():
    r, o, i, p, c = dados()
    r.loc[1, "review_score"] = 2
    with pytest.raises(ValueError, match="conflitante"):
        enriquecer_reviews(limpar_reviews(r), o, i, p, c)


def test_join_nao_aceita_chave_duplicada():
    r, o, i, p, c = dados()
    with pytest.raises(ValueError, match="chave"):
        enriquecer_reviews(limpar_reviews(r), pd.concat([o, o.iloc[[0]]]), i, p, c)
