"""Teste de ponta a ponta da API: login → importação → conciliação → tratamento → relatórios → auditoria."""
import importlib.util
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def cliente(tmp_path_factory):
    from app.main import app

    spec = importlib.util.spec_from_file_location("gerar", RAIZ / "scripts" / "gerar_exemplos.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pasta = tmp_path_factory.mktemp("ex")
    mod.gerar(pasta)
    with TestClient(app) as c:
        r = c.post("/api/auth/login", data={"username": "admin@conciliafacil.com.br", "password": "Admin@123"})
        assert r.status_code == 200, r.text
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        c.pasta = pasta
        yield c


def _importar(c, nome, tipo, conta_id=1, forcar=False):
    conteudo = (c.pasta / nome).read_bytes()
    prev = c.post("/api/importacao/previa", files={"arquivo": (nome, conteudo)}, data={"conta_id": conta_id})
    assert prev.status_code == 200, prev.text
    mp = prev.json()["sugestao_mapeamento"]
    return c.post("/api/importacao", files={"arquivo": (nome, conteudo)},
                  data={"tipo": tipo, "conta_id": conta_id, "mapeamento": json.dumps(mp), "forcar": str(forcar).lower()})


def test_login_invalido(cliente):
    with TestClient(cliente.app) as c2:
        r = c2.post("/api/auth/login", data={"username": "admin@conciliafacil.com.br", "password": "errada"})
        assert r.status_code == 401
        assert c2.get("/api/dashboard").status_code == 401


def test_fluxo_completo(cliente):
    c = cliente
    r = _importar(c, "extrato_banco_2026-11.csv", "banco")
    assert r.status_code == 201, r.text
    assert r.json()["qtd_importadas"] == 19 and r.json()["saldo_inicial"] == 25000.0
    r = _importar(c, "financeiro_2026-11.xlsx", "financeiro")
    assert r.status_code == 201, r.text
    assert r.json()["qtd_importadas"] == 20
    assert any("repetidos dentro do arquivo" in a for a in r.json()["avisos"])

    # mesmo arquivo de novo: alerta
    r = _importar(c, "financeiro_2026-11.xlsx", "financeiro")
    assert r.status_code == 409 and "já foi importado" in r.json()["detail"]["mensagem"]
    # forçando: nenhum lançamento duplicado é criado
    r = _importar(c, "financeiro_2026-11.xlsx", "financeiro", forcar=True)
    assert r.status_code == 201 and r.json()["qtd_importadas"] == 0 and r.json()["qtd_repetidas"] == 20

    r = c.post("/api/conciliacoes", json={"conta_id": 1, "periodo_inicio": "2026-11-01", "periodo_fim": "2026-11-30",
                                          "parametros": {"tolerancia_dias": 3, "tolerancia_valor": 0}})
    assert r.status_code == 201, r.text
    conc = r.json()
    assert conc["resumo"]["divergencias"] == 12
    assert conc["resumo"]["divergencias_por_tipo"]["E09"] == 2
    cid = conc["id"]

    divs = c.get("/api/divergencias", params={"conciliacao_id": cid}).json()
    assert len(divs) == 12
    assert len(c.get("/api/divergencias", params={"tipo": "E09"}).json()) == 2
    assert len(c.get("/api/divergencias", params={"gravidade": "alta", "conciliacao_id": cid}).json()) >= 5
    assert len(c.get("/api/divergencias", params={"valor_min": 5000, "conciliacao_id": cid}).json()) >= 2
    assert len(c.get("/api/divergencias", params={"banco_id": 1, "data_inicio": "2026-11-29"}).json()) == 3  # 2 tarifas + saldo

    e05 = next(d for d in divs if d["tipo"] == "E05")
    det = c.get(f"/api/divergencias/{e05['id']}").json()
    assert det["bancarios"][0]["valor"] == 8000 and det["financeiros"][0]["data"] == "2026-11-16"

    # aprovar a correspondência provável
    r = c.post(f"/api/divergencias/{e05['id']}/aprovar")
    assert r.status_code == 200 and r.json()["situacao"] == "aprovada"
    # não é possível aprovar uma divergência sem correspondência
    e02 = next(d for d in divs if d["tipo"] == "E02")
    assert c.post(f"/api/divergencias/{e02['id']}/aprovar").status_code == 409
    # ignorar exige justificativa
    assert c.post(f"/api/divergencias/{e02['id']}/ignorar", json={"justificativa": ""}).status_code == 422
    r = c.post(f"/api/divergencias/{e02['id']}/ignorar", json={"justificativa": "Recebimento avulso já lançado em dezembro."})
    assert r.json()["situacao"] == "ignorada"
    e09 = next(d for d in divs if d["tipo"] == "E09")
    assert c.post(f"/api/divergencias/{e09['id']}/resolver").json()["situacao"] == "resolvida"

    # IA sem chave: devolve explicação local (sem alterar dados)
    r = c.post(f"/api/divergencias/{e02['id']}/explicar-ia").json()
    assert r["gerado_por_ia"] is False and "Como resolver" in r["texto"]
    r = c.post(f"/api/conciliacoes/{cid}/resumo-ia").json()
    assert "Situação geral" in r["texto"]
    r = c.post(f"/api/conciliacoes/{cid}/perguntar", json={"pergunta": "Por que o saldo não fecha?"})
    assert r.status_code == 200

    dash = c.get("/api/dashboard").json()
    assert dash["indicadores"]["total_bancarios"] == 19
    assert dash["indicadores"]["conciliados"] == 24  # 22 exatos + 2 da aprovação
    assert dash["indicadores"]["erros"] == 9
    assert dash["grafico_diario"]

    for fmt, assinatura in (("xlsx", b"PK"), ("pdf", b"%PDF")):
        r = c.get(f"/api/relatorios/{cid}", params={"formato": fmt})
        assert r.status_code == 200 and r.content[:4].startswith(assinatura)
    r = c.get("/api/divergencias/exportar", params={"conciliacao_id": cid, "formato": "csv"})
    assert r.status_code == 200 and "Código" in r.content.decode("utf-8-sig")

    acoes = {h["acao"] for h in c.get("/api/historico").json()}
    assert {"importar_arquivo", "executar_conciliacao", "aprovar_conciliacao", "divergencia_ignorada",
            "divergencia_resolvida", "gerar_relatorio"} <= acoes

    # nova execução mantém a anterior no histórico como "substituída"
    r = c.post("/api/conciliacoes", json={"conta_id": 1, "periodo_inicio": "2026-11-01", "periodo_fim": "2026-11-30"})
    assert r.status_code == 201
    todas = c.get("/api/conciliacoes", params={"incluir_substituidas": True}).json()
    assert [x["situacao"] for x in todas] == ["ativa", "substituida"]

    # arquivo usado em conciliação não pode ser excluído
    arq = c.get("/api/arquivos").json()[0]
    assert c.delete(f"/api/arquivos/{arq['id']}").status_code == 409


def test_permissoes(cliente):
    c = cliente
    r = c.post("/api/usuarios", json={"nome": "Leitor", "email": "leitor@exemplo.com", "senha": "Leitura123",
                                      "perfil": "consulta"})
    assert r.status_code == 201, r.text
    assert c.post("/api/usuarios", json={"nome": "X", "email": "x@exemplo.com", "senha": "fraca",
                                         "perfil": "consulta"}).status_code == 422
    with TestClient(c.app) as c2:
        tok = c2.post("/api/auth/login", data={"username": "leitor@exemplo.com", "password": "Leitura123"}).json()
        c2.headers["Authorization"] = f"Bearer {tok['access_token']}"
        assert c2.get("/api/dashboard").status_code == 200
        assert c2.post("/api/conciliacoes", json={"conta_id": 1, "periodo_inicio": "2026-11-01",
                                                  "periodo_fim": "2026-11-30"}).status_code == 403
        assert c2.get("/api/usuarios").status_code == 403


def test_validacoes(cliente):
    c = cliente
    r = c.post("/api/conciliacoes", json={"conta_id": 1, "periodo_inicio": "2026-11-30", "periodo_fim": "2026-11-01"})
    assert r.status_code == 422
    r = c.post("/api/empresas", json={"nome": "Teste", "cnpj": "11.111.111/1111-11"})
    assert r.status_code == 422
    r = c.post("/api/importacao/previa", files={"arquivo": ("a.pdf", b"x")})
    assert r.status_code == 415
