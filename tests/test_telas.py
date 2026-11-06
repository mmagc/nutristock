"""Testes das telas: login, permissões por perfil (CT05) e se cada página abre sem erro."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def cliente_http():
    with TestClient(app) as c:  # roda o ciclo de vida: cria tabelas e dados de exemplo
        yield c


def entrar(c, login):
    c.cookies.clear()
    r = c.post("/login", data={"login": login, "senha": f"{login}123"}, follow_redirects=False)
    assert r.status_code == 303, r.text
    return c


def test_sem_login_vai_para_tela_de_login(cliente_http):
    cliente_http.cookies.clear()
    r = cliente_http.get("/estoque", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_senha_errada(cliente_http):
    cliente_http.cookies.clear()
    r = cliente_http.post("/login", data={"login": "admin", "senha": "errada"})
    assert r.status_code == 401 and "incorretos" in r.text


@pytest.mark.parametrize("url", [
    "/", "/produtos", "/produtos/novo", "/produtos/1/editar", "/fornecedores", "/fornecedores?editar=1",
    "/clientes", "/clientes?editar=1", "/entrada", "/estoque", "/estoque?situacao=vencido&todos=1", "/lotes/1",
    "/perdas", "/pedidos", "/pedidos/novo", "/pedidos/1", "/relatorios", "/relatorios/estoque",
    "/relatorios/perdas", "/relatorios/abc", "/historico", "/usuarios",
])
def test_admin_abre_todas_as_telas(cliente_http, url):
    entrar(cliente_http, "admin")
    r = cliente_http.get(url)
    assert r.status_code == 200, url


def test_exportacao_csv(cliente_http):
    entrar(cliente_http, "admin")
    r = cliente_http.get("/relatorios/abc?formato=csv")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    assert "Classe;Código;Produto" in r.text


@pytest.mark.parametrize("perfil,url", [
    ("vendas", "/entrada"), ("vendas", "/fornecedores"), ("vendas", "/relatorios"),
    ("armazem", "/pedidos/novo"), ("armazem", "/usuarios"),
    ("diretoria", "/entrada"), ("compras", "/clientes"),
])
def test_ct05_perfil_nao_acessa_tela_de_outra_area(cliente_http, perfil, url):
    entrar(cliente_http, perfil)
    r = cliente_http.get(url)
    assert r.status_code == 403 and "Acesso negado" in r.text


def test_fluxo_pedido_pela_tela(cliente_http):
    entrar(cliente_http, "vendas")
    r = cliente_http.post("/pedidos/novo", data={"cliente_id": "1", "produto": ["P001 - Arroz Tipo 1 5 kg", ""],
                                                 "quantidade": ["2", ""]}, follow_redirects=False)
    assert r.status_code == 303
    url = r.headers["location"]
    entrar(cliente_http, "armazem")
    r = cliente_http.post(url + "/expedir")
    assert r.status_code == 200 and "expedido" in r.text.lower()


def test_entrada_pela_tela_com_codigo_de_barras(cliente_http):
    entrar(cliente_http, "armazem")
    r = cliente_http.post("/entrada", data={
        "produto": "7891000100042", "fornecedor_id": "2", "numero_lote": "TESTE-1", "nota_fiscal": "123",
        "fabricacao": "2026-01-01", "validade": "2099-01-01", "quantidade": "10", "temperatura": "12"})
    assert r.status_code == 200 and "QUARENTENA" in r.text
