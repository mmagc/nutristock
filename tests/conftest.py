import os
import sys
from pathlib import Path

# Os testes de tela usam um banco em memória, separado do banco real.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from datetime import date  # noqa: E402

import pytest  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import Base  # noqa: E402
from app.models import Cliente, Fornecedor, Produto  # noqa: E402

HOJE = date(2026, 12, 1)  # data fixa: os testes não dependem do dia em que rodam


@pytest.fixture
def db():
    """Banco vazio e novo para cada teste de regra de negócio."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessao = sessionmaker(bind=engine, expire_on_commit=False)()
    yield sessao
    sessao.close()


@pytest.fixture
def cadastro(db):
    iogurte = Produto(codigo="T01", nome="Iogurte", ean="7890000000017", categoria="Laticínios", unidade="UN",
                      faixa_temperatura="refrigerado", estoque_minimo=10, preco=2.0)
    arroz = Produto(codigo="T02", nome="Arroz", categoria="Grãos", unidade="PCT",
                    faixa_temperatura="seco", estoque_minimo=5, preco=20.0)
    batata = Produto(codigo="T03", nome="Batata congelada", categoria="Congelados", unidade="PCT",
                     faixa_temperatura="congelado", estoque_minimo=0, preco=15.0)
    fornecedor = Fornecedor(cnpj="11222333000181", razao_social="Fornecedor Teste")
    cliente = Cliente(documento="11222333000181", nome="Cliente Teste", tipo="varejo")
    db.add_all([iogurte, arroz, batata, fornecedor, cliente])
    db.flush()
    return {"iogurte": iogurte, "arroz": arroz, "batata": batata, "fornecedor": fornecedor, "cliente": cliente}
