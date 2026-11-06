# NutriStock

Sistema web de controle de estoque por lote e validade e de pedidos de venda da **NutriDistri Distribuidora de Alimentos** (empresa fictícia). Trabalho de Laboratório de Engenharia de Software, FATEC São Paulo, 2026.

Feito em **Python 3.13 + FastAPI**, com SQLAlchemy (banco), Jinja2 (telas) e bcrypt (senhas). Funciona no computador, no tablet e no celular.

![Painel do NutriStock](docs/telas/02-painel.jpg)

Mais telas na pasta [docs/telas](docs/telas).

## Como executar

Pré-requisito: Python 3.11 ou mais novo instalado.

```bash
cd nutristock
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload
```

No Linux ou macOS, troque `.venv\Scripts\python` por `.venv/bin/python`.

Abra **http://localhost:8000** no navegador. Na primeira execução o sistema cria o banco `nutristock.db` e o preenche com dados de exemplo. Para começar do zero, apague esse arquivo e inicie de novo.

### Usuários de teste

| Login | Senha | Perfil |
| --- | --- | --- |
| admin | admin123 | Administrador (acessa tudo) |
| compras | compras123 | Compras |
| armazem | armazem123 | Armazém |
| vendas | vendas123 | Vendas |
| qualidade | qualidade123 | Qualidade |
| diretoria | diretoria123 | Diretoria |

## Como rodar os testes

```bash
.venv\Scripts\python -m pytest -v
```

## O que cada perfil acessa (RNF06)

| Perfil | Telas |
| --- | --- |
| Compras | Produtos, Fornecedores, Entrada, Estoque, Relatórios |
| Armazém | Entrada, Estoque, Expedição de pedidos, Perdas, Inventário |
| Vendas | Clientes, Pedidos, Estoque (consulta) |
| Qualidade | Estoque, bloquear e liberar lotes, Perdas, Relatórios, Histórico |
| Diretoria | Estoque (consulta), Relatórios, Histórico |
| Administrador | Tudo, mais o cadastro de usuários |

## Onde está cada requisito

| Requisito | Onde |
| --- | --- |
| RF01 Login e perfis | `app/auth.py`, rotas `/login` em `app/main.py` |
| RF02 Produtos | `/produtos` |
| RF03 Fornecedores e clientes | `/fornecedores`, `/clientes` |
| RF04 Entrada por lote | `/entrada`, `services.registrar_entrada` |
| RF05 a RF07 Pedido, FEFO, baixa | `/pedidos`, `services.criar_pedido` e `expedir_pedido` |
| RF08 e RF09 Alertas | Painel `/`, `services.alertas` |
| RF10 Perdas | `/perdas`, `services.registrar_perda` |
| RF11 Rastreabilidade | Tela do lote `/lotes/{id}` |
| RF12 Bloqueio de lote | Tela do lote (perfil Qualidade) |
| RF13 Relatórios (Excel/PDF) | `/relatorios` (CSV para Excel; PDF pelo botão Imprimir) |
| RF14 Inventário | Tela do lote (perfil Armazém) |
| RF15 Histórico | `/historico` e histórico de cada lote |
| RD01 a RD04 Lote, validade, FEFO, temperatura | `app/services.py` |
| RD05 Rastreio para trás e para frente | Tela do lote: fornecedor e clientes |
| RD06 CPF/CNPJ | `services.validar_documento` |

## Estrutura

```
nutristock/
  app/
    main.py        rotas e telas
    services.py    regras de negócio (testáveis sem o navegador)
    models.py      tabelas do banco
    database.py    conexão (SQLite por padrão; PostgreSQL via DATABASE_URL)
    auth.py        senhas e permissões
    seed.py        dados de exemplo
    templates/     telas HTML (Jinja2)
    static/        CSS
  tests/           testes automatizados (pytest)
```

## Usar PostgreSQL

Instale o driver (`pip install "psycopg[binary]"`) e defina a variável antes de iniciar:

```bash
set DATABASE_URL=postgresql+psycopg://usuario:senha@localhost:5432/nutristock
```

Em produção, defina também `NUTRISTOCK_SECRET` com uma chave longa e aleatória.
