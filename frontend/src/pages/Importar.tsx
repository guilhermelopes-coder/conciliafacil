import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, FileSpreadsheet, Save, Trash2, Upload } from "lucide-react";
import { api, ErroApi } from "../api";
import { useAuth } from "../auth";
import { AlertaErro, Botao, Cabecalho, Cartao, Selo, Vazio, useDados, useToast } from "../components/ui";
import { dataBr, dataHoraBr, moeda } from "../format";
import type { Conta } from "../types";

interface Previa {
  nome_arquivo: string;
  colunas: string[];
  total_linhas: number;
  amostra: Record<string, string | null>[];
  sugestao_mapeamento: Record<string, string | null>;
  abas: string[];
  arquivo_ja_importado: any | null;
}
interface Modelo { id: number; nome: string; tipo: string; mapeamento: Record<string, string | null>; opcoes: Record<string, any> }

const CAMPOS: { campo: string; rotulo: string; ajuda: string }[] = [
  { campo: "data", rotulo: "Data *", ajuda: "Data do lançamento" },
  { campo: "descricao", rotulo: "Descrição / histórico", ajuda: "Texto que identifica a operação" },
  { campo: "documento", rotulo: "Número do documento", ajuda: "NF, boleto, cheque..." },
  { campo: "entrada", rotulo: "Valor de entrada", ajuda: "Créditos / receitas" },
  { campo: "saida", rotulo: "Valor de saída", ajuda: "Débitos / despesas" },
  { campo: "valor", rotulo: "Valor total (com sinal)", ajuda: "Use se houver uma única coluna de valor" },
  { campo: "saldo", rotulo: "Saldo", ajuda: "Saldo após o lançamento (extratos)" },
  { campo: "tipo", rotulo: "Tipo (C/D)", ajuda: "Coluna que diz se é crédito ou débito" },
  { campo: "conta", rotulo: "Conta bancária", ajuda: "Coluna com a conta (informativo)" },
];

const OPCOES_PADRAO = { linha_cabecalho: 0, separador: "", decimal: "auto", formato_data: "", aba: "", inverter_sinal: false };

export default function Importar() {
  const { pode } = useAuth();
  const avisar = useToast();
  const contas = useDados(() => api<Conta[]>("/api/contas"), []);
  const modelos = useDados(() => api<Modelo[]>("/api/modelos-importacao"), []);
  const arquivos = useDados(() => api<any[]>("/api/arquivos"), []);

  const [tipo, setTipo] = useState<"banco" | "financeiro">("banco");
  const [contaId, setContaId] = useState<number | "">("");
  const [modeloId, setModeloId] = useState<number | "">("");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [opcoes, setOpcoes] = useState<typeof OPCOES_PADRAO>(OPCOES_PADRAO);
  const [previa, setPrevia] = useState<Previa | null>(null);
  const [mapa, setMapa] = useState<Record<string, string | null>>({});
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [confirmarRepetido, setConfirmarRepetido] = useState(false);
  const [resultado, setResultado] = useState<any | null>(null);
  const [nomeModelo, setNomeModelo] = useState("");

  useEffect(() => {
    if (!contaId && contas.dados?.length) setContaId(contas.dados[0].id);
  }, [contas.dados, contaId]);

  const modelosDoTipo = useMemo(() => (modelos.dados ?? []).filter((m) => m.tipo === tipo), [modelos.dados, tipo]);
  const modeloSel = modelosDoTipo.find((m) => m.id === modeloId);

  const opcoesLimpa = () => Object.fromEntries(Object.entries(opcoes).filter(([, v]) => v !== "" && v !== null));

  const gerarPrevia = async (f: File | null = arquivo, op = opcoes, mod = modeloSel) => {
    if (!f) return;
    setErro(null);
    setResultado(null);
    setCarregando(true);
    try {
      const fd = new FormData();
      fd.append("arquivo", f);
      fd.append("opcoes", JSON.stringify(Object.fromEntries(Object.entries(op).filter(([, v]) => v !== ""))));
      if (contaId) fd.append("conta_id", String(contaId));
      const p = await api<Previa>("/api/importacao/previa", { method: "POST", body: fd });
      setPrevia(p);
      const base = mod ? mod.mapeamento : p.sugestao_mapeamento;
      setMapa(Object.fromEntries(Object.entries(base).map(([k, v]) => [k, v && p.colunas.includes(v) ? v : null])));
      setConfirmarRepetido(false);
    } catch (e: any) {
      setPrevia(null);
      setErro(e.message);
    } finally {
      setCarregando(false);
    }
  };

  const escolherModelo = (id: number | "") => {
    setModeloId(id);
    const m = modelosDoTipo.find((x) => x.id === id);
    if (m) {
      const op = { ...OPCOES_PADRAO, ...m.opcoes };
      setOpcoes(op);
      if (arquivo) gerarPrevia(arquivo, op, m);
    }
  };

  const importar = async () => {
    if (!arquivo || !contaId) return;
    setErro(null);
    setCarregando(true);
    try {
      const fd = new FormData();
      fd.append("arquivo", arquivo);
      fd.append("tipo", tipo);
      fd.append("conta_id", String(contaId));
      fd.append("mapeamento", JSON.stringify(mapa));
      fd.append("opcoes", JSON.stringify(opcoesLimpa()));
      if (modeloId) fd.append("modelo_id", String(modeloId));
      fd.append("forcar", String(confirmarRepetido));
      const r = await api("/api/importacao", { method: "POST", body: fd });
      setResultado(r);
      setPrevia(null);
      setArquivo(null);
      arquivos.recarregar();
      avisar(`${r.qtd_importadas} lançamento(s) importado(s).`);
    } catch (e: any) {
      if (e instanceof ErroApi && e.status === 409) setConfirmarRepetido(false);
      setErro(e.message);
    } finally {
      setCarregando(false);
    }
  };

  const salvarModelo = async () => {
    try {
      await api("/api/modelos-importacao", { method: "POST", json: { nome: nomeModelo, tipo, mapeamento: mapa, opcoes: opcoesLimpa() } });
      setNomeModelo("");
      modelos.recarregar();
      avisar("Modelo de importação salvo. Ele poderá ser reutilizado nas próximas importações.");
    } catch (e: any) {
      avisar(e.message, "erro");
    }
  };

  const excluirArquivo = async (id: number) => {
    if (!confirm("Excluir esta importação e todos os seus lançamentos?")) return;
    try {
      await api(`/api/arquivos/${id}`, { method: "DELETE" });
      arquivos.recarregar();
      avisar("Importação excluída.");
    } catch (e: any) {
      avisar(e.message, "erro");
    }
  };

  const temValor = mapa.valor || mapa.entrada || mapa.saida;
  const podeImportar = !!(previa && mapa.data && temValor && contaId && (!previa.arquivo_ja_importado || confirmarRepetido));

  if (!pode("importar")) return <Vazio>Seu perfil não tem permissão para importar planilhas.</Vazio>;

  return (
    <>
      <Cabecalho titulo="Importar planilhas" subtitulo="Extratos bancários e planilhas financeiras em Excel (.xlsx, .xls) ou CSV." />
      <AlertaErro>{erro}</AlertaErro>

      {contas.dados && contas.dados.length === 0 && (
        <Vazio>Cadastre uma conta bancária em <Link className="text-marca-700 underline" to="/configuracoes">Configurações</Link> antes de importar.</Vazio>
      )}

      <Cartao titulo="1. O que você vai importar?">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <div>
            <span className="rotulo">Tipo de arquivo</span>
            <div className="grid grid-cols-2 gap-2">
              {(["banco", "financeiro"] as const).map((t) => (
                <button key={t} onClick={() => { setTipo(t); setModeloId(""); setPrevia(null); }}
                  className={`rounded-lg border px-3 py-2 text-sm font-medium ${tipo === t ? "border-marca-800 bg-blue-50 text-marca-800" : "border-slate-300 text-slate-600"}`}>
                  {t === "banco" ? "Extrato bancário" : "Planilha financeira"}
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="rotulo" htmlFor="conta">Conta bancária</label>
            <select id="conta" className="campo" value={contaId} onChange={(e) => setContaId(Number(e.target.value))}>
              {contas.dados?.map((c) => <option key={c.id} value={c.id}>{c.rotulo}</option>)}
            </select>
          </div>
          <div>
            <label className="rotulo" htmlFor="modelo">Modelo de importação</label>
            <select id="modelo" className="campo" value={modeloId} onChange={(e) => escolherModelo(e.target.value ? Number(e.target.value) : "")}>
              <option value="">Detectar colunas automaticamente</option>
              {modelosDoTipo.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
            </select>
          </div>
          <div>
            <span className="rotulo">Arquivo</span>
            <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-dashed border-marca-700 bg-blue-50 px-3 py-2 text-sm text-marca-800 hover:bg-blue-100">
              <Upload className="h-4 w-4" />
              <span className="truncate">{arquivo ? arquivo.name : "Selecionar arquivo..."}</span>
              <input type="file" className="hidden" accept=".xlsx,.xls,.xlsm,.csv,.txt"
                onChange={(e) => { const f = e.target.files?.[0] ?? null; setArquivo(f); gerarPrevia(f); e.target.value = ""; }} />
            </label>
          </div>
        </div>
      </Cartao>

      {resultado && (
        <Cartao className="mt-4" titulo={<span className="flex items-center gap-2 text-green-700"><CheckCircle2 className="h-5 w-5" />Importação concluída</span>}>
          <div className="grid grid-cols-2 gap-3 text-sm md:grid-cols-5">
            <div><span className="rotulo">Arquivo</span>{resultado.nome_arquivo}</div>
            <div><span className="rotulo">Importados</span><b className="text-green-700">{resultado.qtd_importadas}</b></div>
            <div><span className="rotulo">Já existentes</span>{resultado.qtd_repetidas}</div>
            <div><span className="rotulo">Com erro</span><b className={resultado.qtd_invalidas ? "text-red-700" : ""}>{resultado.qtd_invalidas}</b></div>
            <div><span className="rotulo">Período</span>{dataBr(resultado.periodo_inicio)} a {dataBr(resultado.periodo_fim)}</div>
          </div>
          {resultado.avisos?.map((a: string) => (
            <p key={a} className="mt-3 flex items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />{a}</p>
          ))}
          {resultado.erros?.length > 0 && (
            <div className="mt-3 overflow-x-auto">
              <table className="tabela"><thead><tr><th>Linha</th><th>Erro</th></tr></thead>
                <tbody>{resultado.erros.map((e: any) => <tr key={e.linha}><td>{e.linha}</td><td className="text-red-700">{e.erro}</td></tr>)}</tbody></table>
            </div>
          )}
          <div className="mt-4"><Link to="/conciliacao"><Botao>Ir para a conciliação</Botao></Link></div>
        </Cartao>
      )}

      {previa && (
        <>
          {previa.arquivo_ja_importado && (
            <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
              <p className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-5 w-5" />Este arquivo já foi importado</p>
              <p className="mt-1">
                O mesmo arquivo ("{previa.arquivo_ja_importado.nome_arquivo}") foi importado em {dataHoraBr(previa.arquivo_ja_importado.criado_em)}.
                Se importar novamente, lançamentos já existentes serão ignorados.
              </p>
              <label className="mt-2 flex items-center gap-2"><input type="checkbox" checked={confirmarRepetido} onChange={(e) => setConfirmarRepetido(e.target.checked)} />Entendi, quero importar mesmo assim</label>
            </div>
          )}

          <Cartao className="mt-4" titulo={`2. Mapeie as colunas de "${previa.nome_arquivo}" (${previa.total_linhas} linhas)`}>
            <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-6">
              <div>
                <label className="rotulo">Linha do cabeçalho</label>
                <input type="number" min={1} className="campo" value={opcoes.linha_cabecalho + 1}
                  onChange={(e) => setOpcoes({ ...opcoes, linha_cabecalho: Math.max(0, Number(e.target.value) - 1) })} />
              </div>
              {previa.abas.length > 1 && (
                <div>
                  <label className="rotulo">Aba</label>
                  <select className="campo" value={opcoes.aba} onChange={(e) => setOpcoes({ ...opcoes, aba: e.target.value })}>
                    <option value="">Primeira</option>{previa.abas.map((a) => <option key={a}>{a}</option>)}
                  </select>
                </div>
              )}
              <div>
                <label className="rotulo">Separador (CSV)</label>
                <select className="campo" value={opcoes.separador} onChange={(e) => setOpcoes({ ...opcoes, separador: e.target.value })}>
                  <option value="">Automático</option><option value=";">Ponto e vírgula (;)</option><option value=",">Vírgula (,)</option><option value={"\t"}>Tabulação</option>
                </select>
              </div>
              <div>
                <label className="rotulo">Decimal</label>
                <select className="campo" value={opcoes.decimal} onChange={(e) => setOpcoes({ ...opcoes, decimal: e.target.value })}>
                  <option value="auto">Automático</option><option value=",">Vírgula (1.234,56)</option><option value=".">Ponto (1,234.56)</option>
                </select>
              </div>
              <div>
                <label className="rotulo">Formato da data</label>
                <select className="campo" value={opcoes.formato_data} onChange={(e) => setOpcoes({ ...opcoes, formato_data: e.target.value })}>
                  <option value="">Automático</option><option value="%d/%m/%Y">DD/MM/AAAA</option><option value="%Y-%m-%d">AAAA-MM-DD</option><option value="%m/%d/%Y">MM/DD/AAAA</option>
                </select>
              </div>
              <div className="flex items-end gap-2">
                <Botao variante="secundario" onClick={() => gerarPrevia()} carregando={carregando}>Reler arquivo</Botao>
              </div>
            </div>
            <label className="mb-4 flex items-center gap-2 text-sm"><input type="checkbox" checked={opcoes.inverter_sinal} onChange={(e) => setOpcoes({ ...opcoes, inverter_sinal: e.target.checked })} />
              Inverter sinal dos valores (use se as saídas vierem positivas e as entradas negativas)</label>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {CAMPOS.map(({ campo, rotulo, ajuda }) => (
                <div key={campo}>
                  <label className="rotulo">{rotulo}</label>
                  <select className={`campo ${mapa[campo] ? "border-green-500" : ""}`} value={mapa[campo] ?? ""} onChange={(e) => setMapa({ ...mapa, [campo]: e.target.value || null })}>
                    <option value="">— não usar —</option>
                    {previa.colunas.map((c) => <option key={c}>{c}</option>)}
                  </select>
                  <p className="mt-0.5 text-xs text-slate-400">{ajuda}</p>
                </div>
              ))}
            </div>
            {!temValor && <p className="mt-3 text-sm text-red-700">Informe a coluna de valor total OU as colunas de entrada e saída.</p>}
            {mapa.valor && (mapa.entrada || mapa.saida) && <p className="mt-3 text-sm text-amber-700">Atenção: com "Valor total" mapeado, as colunas de entrada/saída serão ignoradas.</p>}

            <h3 className="mt-6 mb-2 flex items-center gap-2 text-sm font-semibold text-slate-600"><FileSpreadsheet className="h-4 w-4" />Prévia das primeiras linhas</h3>
            <div className="max-h-80 overflow-auto rounded-lg border border-slate-200">
              <table className="tabela">
                <thead className="sticky top-0"><tr>{previa.colunas.map((c) => (
                  <th key={c}>{c}{Object.entries(mapa).filter(([, v]) => v === c).map(([k]) => <div key={k}><Selo cor="verde">{CAMPOS.find((x) => x.campo === k)?.rotulo.replace(" *", "")}</Selo></div>)}</th>
                ))}</tr></thead>
                <tbody>{previa.amostra.map((r, i) => <tr key={i}>{previa.colunas.map((c) => <td key={c} className="whitespace-nowrap">{r[c] ?? ""}</td>)}</tr>)}</tbody>
              </table>
            </div>

            <div className="mt-5 flex flex-wrap items-end justify-between gap-3 border-t border-slate-100 pt-4">
              <div className="flex items-end gap-2">
                <div>
                  <label className="rotulo">Salvar este mapeamento como modelo</label>
                  <input className="campo w-64" placeholder="Ex.: Extrato Banco do Brasil CSV" value={nomeModelo} onChange={(e) => setNomeModelo(e.target.value)} />
                </div>
                <Botao variante="secundario" disabled={nomeModelo.trim().length < 2 || !mapa.data} onClick={salvarModelo}><Save className="h-4 w-4" />Salvar modelo</Botao>
              </div>
              <Botao onClick={importar} disabled={!podeImportar} carregando={carregando}><Upload className="h-4 w-4" />Importar lançamentos</Botao>
            </div>
          </Cartao>
        </>
      )}

      <Cartao className="mt-4" titulo="Arquivos importados">
        {!arquivos.dados?.length ? <Vazio>Nenhum arquivo importado ainda.</Vazio> : (
          <div className="overflow-x-auto">
            <table className="tabela">
              <thead><tr><th>Data</th><th>Arquivo</th><th>Tipo</th><th>Conta</th><th>Período</th><th className="text-right">Importados</th><th className="text-right">Ignorados</th><th>Saldo final</th><th></th></tr></thead>
              <tbody>
                {arquivos.dados.map((a) => (
                  <tr key={a.id}>
                    <td className="whitespace-nowrap">{dataHoraBr(a.criado_em)}</td>
                    <td>{a.nome_arquivo}{a.avisos?.length > 0 && <div className="text-xs text-amber-700">{a.avisos.join(" ")}</div>}</td>
                    <td>{a.tipo === "banco" ? <Selo cor="azul">Banco</Selo> : <Selo cor="cinza">Financeiro</Selo>}</td>
                    <td className="text-xs">{a.conta}</td>
                    <td className="whitespace-nowrap">{dataBr(a.periodo_inicio)} – {dataBr(a.periodo_fim)}</td>
                    <td className="text-right">{a.qtd_importadas}</td>
                    <td className="text-right">{a.qtd_repetidas + a.qtd_invalidas}</td>
                    <td>{moeda(a.saldo_final)}</td>
                    <td>{pode("configurar") && <button title="Excluir importação" onClick={() => excluirArquivo(a.id)} className="text-slate-400 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Cartao>
    </>
  );
}
