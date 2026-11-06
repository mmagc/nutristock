"""Testes das regras de negócio. Os nomes CTxx seguem o plano de testes do item 3.i."""
from datetime import timedelta

import pytest

from app import services as s
from conftest import HOJE


def dia(n):
    return HOJE + timedelta(days=n)


def entrada(db, cad, produto="iogurte", lote="L1", validade=30, qtd=10, temp=4.0):
    return s.registrar_entrada(db, produto=cad[produto], fornecedor=cad["fornecedor"], numero_lote=lote,
                               nota_fiscal="NF1", fabricacao=dia(-5), validade=dia(validade),
                               quantidade=qtd, temperatura=temp, usuario=None, data_ref=HOJE)


# ---------------------------------------------------------------- FEFO

def test_ct01_pedido_reserva_do_lote_que_vence_primeiro(db, cadastro):
    lote_b = entrada(db, cadastro, lote="B", validade=19)
    lote_a = entrada(db, cadastro, lote="A", validade=9)
    pedido = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 5)],
                            usuario=None, data_ref=HOJE)
    assert [(i.lote.numero, i.quantidade) for i in pedido.itens] == [("A", 5)]
    assert lote_a.reservado == 5 and lote_b.reservado == 0


def test_fefo_divide_entre_lotes_quando_o_primeiro_nao_basta(db, cadastro):
    entrada(db, cadastro, lote="A", validade=5, qtd=3)
    entrada(db, cadastro, lote="B", validade=20, qtd=10)
    pedido = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 7)],
                            usuario=None, data_ref=HOJE)
    assert [(i.lote.numero, i.quantidade) for i in pedido.itens] == [("A", 3), ("B", 4)]


# ---------------------------------------------------------------- validade

def test_ct02_lote_vencido_nao_pode_ser_vendido(db, cadastro):
    lote = entrada(db, cadastro, validade=10)
    lote.validade = dia(-1)  # venceu ontem
    with pytest.raises(s.RegraNegocioError, match="insuficiente"):
        s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 1)],
                       usuario=None, data_ref=HOJE)


def test_produto_vencido_nao_entra_no_estoque(db, cadastro):
    with pytest.raises(s.RegraNegocioError, match="vencido"):
        entrada(db, cadastro, validade=-1)


def test_validade_deve_ser_depois_da_fabricacao(db, cadastro):
    with pytest.raises(s.RegraNegocioError, match="posterior"):
        entrada(db, cadastro, validade=-10)


def test_lote_e_obrigatorio(db, cadastro):
    with pytest.raises(s.RegraNegocioError, match="RD01"):
        entrada(db, cadastro, lote="  ")


def test_expedir_falha_se_lote_venceu_depois_da_reserva(db, cadastro):
    entrada(db, cadastro, validade=2)
    pedido = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 2)],
                            usuario=None, data_ref=HOJE)
    with pytest.raises(s.RegraNegocioError, match="venceu"):
        s.expedir_pedido(db, pedido, None, data_ref=dia(3))


# ---------------------------------------------------------------- temperatura

def test_ct03_refrigerado_acima_de_8_graus_vai_para_quarentena(db, cadastro):
    lote = entrada(db, cadastro, temp=12.0)
    assert lote.status == "quarentena"
    assert s.saldo_disponivel(db, cadastro["iogurte"].id, HOJE) == 0


@pytest.mark.parametrize("faixa,temp,esperado", [
    ("refrigerado", 0, True), ("refrigerado", 8, True), ("refrigerado", 8.1, False), ("refrigerado", -1, False),
    ("congelado", -18, True), ("congelado", -25, True), ("congelado", -17.9, False), ("seco", None, True),
])
def test_faixas_de_temperatura(faixa, temp, esperado):
    assert s.temperatura_ok(faixa, temp) is esperado


def test_refrigerado_exige_temperatura(db, cadastro):
    with pytest.raises(s.RegraNegocioError, match="temperatura"):
        entrada(db, cadastro, temp=None)


def test_qualidade_libera_lote_da_quarentena(db, cadastro):
    lote = entrada(db, cadastro, temp=12.0, qtd=6)
    s.liberar_lote(db, lote, None)
    assert s.saldo_disponivel(db, cadastro["iogurte"].id, HOJE) == 6


# ---------------------------------------------------------------- alertas

def test_ct04_alerta_de_estoque_abaixo_do_minimo(db, cadastro):
    entrada(db, cadastro, qtd=12)  # mínimo do iogurte = 10
    assert not any(a["produto"].codigo == "T01" for a in s.alertas(db, HOJE)["estoque_baixo"])
    pedido = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 5)],
                            usuario=None, data_ref=HOJE)
    s.expedir_pedido(db, pedido, None, data_ref=HOJE)
    baixo = {a["produto"].codigo: a["disponivel"] for a in s.alertas(db, HOJE)["estoque_baixo"]}
    assert baixo["T01"] == 7


def test_alertas_de_vencimento_por_faixa_de_dias(db, cadastro):
    entrada(db, cadastro, lote="7d", validade=7)
    entrada(db, cadastro, lote="15d", validade=15)
    entrada(db, cadastro, lote="30d", validade=30)
    entrada(db, cadastro, lote="60d", validade=60)
    niveis = {a["lote"].numero: a["nivel"] for a in s.alertas(db, HOJE)["vencendo"]}
    assert niveis == {"7d": "critico", "15d": "atencao", "30d": "aviso"}


# ---------------------------------------------------------------- pedidos, bloqueio, perdas

def test_estoque_insuficiente_nao_reserva_nada(db, cadastro):
    lote_iogurte = entrada(db, cadastro, qtd=10)
    entrada(db, cadastro, produto="arroz", lote="AR", qtd=2, temp=None)
    with pytest.raises(s.RegraNegocioError, match="Arroz"):
        s.criar_pedido(db, cliente=cadastro["cliente"],
                       itens=[(cadastro["iogurte"], 5), (cadastro["arroz"], 3)], usuario=None, data_ref=HOJE)
    assert lote_iogurte.reservado == 0


def test_expedir_baixa_estoque_e_cancelar_libera_reserva(db, cadastro):
    lote = entrada(db, cadastro, qtd=10)
    p1 = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 4)], usuario=None, data_ref=HOJE)
    s.expedir_pedido(db, p1, None, data_ref=HOJE)
    assert (lote.quantidade, lote.reservado) == (6, 0)
    p2 = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 3)], usuario=None, data_ref=HOJE)
    assert lote.reservado == 3
    s.cancelar_pedido(db, p2, None)
    assert (lote.quantidade, lote.reservado, p2.status) == (6, 0, "cancelado")


def test_lote_bloqueado_nao_vende_nem_expede(db, cadastro):
    lote = entrada(db, cadastro, qtd=10)
    pedido = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 2)], usuario=None, data_ref=HOJE)
    s.bloquear_lote(db, lote, "Recall do fornecedor", None)
    assert s.saldo_disponivel(db, cadastro["iogurte"].id, HOJE) == 0
    with pytest.raises(s.RegraNegocioError, match="bloqueado"):
        s.expedir_pedido(db, pedido, None, data_ref=HOJE)


def test_rastreio_mostra_clientes_do_lote(db, cadastro):
    lote = entrada(db, cadastro, qtd=10)
    p = s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 2)], usuario=None, data_ref=HOJE)
    destinos = s.rastrear_lote(db, lote)
    assert [(d.pedido.id, d.pedido.cliente.nome, d.quantidade) for d in destinos] == [(p.id, "Cliente Teste", 2)]


def test_perda_nao_pode_usar_quantidade_reservada(db, cadastro):
    lote = entrada(db, cadastro, qtd=10)
    s.criar_pedido(db, cliente=cadastro["cliente"], itens=[(cadastro["iogurte"], 8)], usuario=None, data_ref=HOJE)
    with pytest.raises(s.RegraNegocioError, match="saldo livre"):
        s.registrar_perda(db, lote, 3, "avaria", "", None)
    s.registrar_perda(db, lote, 2, "avaria", "", None)
    assert lote.quantidade == 8


def test_inventario_ajusta_saldo(db, cadastro):
    lote = entrada(db, cadastro, qtd=10)
    assert s.registrar_inventario(db, lote, 8, None) == -2
    assert lote.quantidade == 8


def test_curva_abc(db, cadastro):
    from datetime import datetime
    entrada(db, cadastro, produto="arroz", lote="AR", qtd=100, temp=None)
    entrada(db, cadastro, produto="iogurte", lote="IO", qtd=100)
    entrada(db, cadastro, produto="batata", lote="BA", qtd=100, temp=-20)
    # arroz 40 x 20 = 800; batata 10 x 15 = 150; iogurte 25 x 2 = 50  → total 1000
    p = s.criar_pedido(db, cliente=cadastro["cliente"], usuario=None, data_ref=HOJE,
                       itens=[(cadastro["arroz"], 40), (cadastro["batata"], 10), (cadastro["iogurte"], 25)])
    s.expedir_pedido(db, p, None, data_ref=HOJE)
    p.data_expedicao = datetime.combine(HOJE, datetime.min.time())
    classes = {l["produto"].codigo: l["classe"] for l in s.curva_abc(db, dia(-1), dia(1))}
    assert classes == {"T02": "A", "T03": "B", "T01": "C"}


# ---------------------------------------------------------------- CPF / CNPJ

@pytest.mark.parametrize("doc,valido", [
    ("111.444.777-35", True), ("111.444.777-36", False), ("111.111.111-11", False),
    ("11.222.333/0001-81", True), ("11.222.333/0001-82", False), ("123", False),
])
def test_ct06_validacao_cpf_cnpj(doc, valido):
    if valido:
        assert s.validar_documento(doc) == s.so_digitos(doc)
    else:
        with pytest.raises(s.RegraNegocioError):
            s.validar_documento(doc)
