import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Bot, ChevronDown, ChevronUp, HelpCircle, Play, Send, ThumbsDown, ThumbsUp } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth";
import { EntenderErro, TabelaLancamentos } from "../components/Divergencia";
import { AlertaErro, Botao, Cabecalho, Cartao, Carregando, Indicador, SeloGravidade, SeloNivel, SeloSituacao, TextoIA, Vazio, useDados, useToast } from "../components/ui";
import { dataBr, dataHoraBr, mesAnterior, moeda, pct } from "../format";
import type { Conciliacao as TConc, Conta, Correspondencia, Divergencia } from "../types";

const PARAMS_PADRAO = {
  tolerancia_dias: 3, tolerancia_valor: 0, similaridade_minima: 0.55, limite_parcial: 0.9, max_itens_agrupamento: 6,
  saldo_inicial_banco: "", saldo_inicial_financeiro: "", palavras_tarifa: "",
};

function lerPadroes() {
  try { return { ...PARAMS_PADRAO, ...JSON.parse(localStorage.getItem("cf_parametros") ?? "{}") }; } catch { return PARAMS_PADRAO; }
}

export default function Conciliacao() {
  const { id } = useParams();
  const nav = useNavigate();
  const { pode } = useAuth();
  const avisar = useToast();
  const contas = useDados(() => api<Conta[]>("/api/contas"), []);
  const concs = useDados(() => api<TConc[]>("/api/conciliacoes"), []);
  const [ini, fim] = mesAnterior();
  const [form, setForm] = useState({ conta_id: "" as number | "", periodo_inicio: ini, periodo_fim: fim });
  const [params, setParams] = useState(lerPadroes);
  const [avancado, setAvancado] = useState(false);
  const [executando, setExecutando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => { if (!form.conta_id && contas.dados?.length) setForm((f) => ({ ...f, conta_id: contas.dados![0].id })); }, [contas.dados, form.conta_id]);
  useEffect(() => { if (!id && concs.dados?.length) nav(`/conciliacao/${concs.dados[0].id}`, { replace: true }); }, [id, concs.dados, nav]);

  const executar = async () => {
    setErro(null);
    setExecutando(true);
    try {
      const p: Record<string, unknown> = { ...params };
      for (const k of ["saldo_inicial_banco", "saldo_inicial_financeiro"]) p[k] = p[k] === "" ? null : Number(p[k]);
      p.palavras_tarifa = params.palavras_tarifa ? String(params.palavras_tarifa).split(",").map((x) => x.trim()).filter(Boolean) : null;
      const r = await api<TConc>("/api/conciliacoes", { method: "POST", json: { ...form, parametros: p } });
      avisar(`Conciliação concluída: ${r.resumo.correspondencias_exatas} exatas, ${r.resumo.correspondencias_provaveis} prováveis e ${r.resumo.divergencias} divergência(s).`);
      await concs.recarregar();
      nav(`/conciliacao/${r.id}`);
    } catch (e: any) {
      setErro(e.message);
    } finally {
      setExecutando(false);
    }
  };

  const num = (k: keyof typeof PARAMS_PADRAO, passo = "1") => (
    <input type="number" step={passo} className="campo" value={params[k] as any} onChange={(e) => setParams({ ...params, [k]: e.target.value === "" ? "" : Number(e.target.value) })} />
  );

  return (
    <>
      <Cabecalho titulo="Conciliação bancária" subtitulo="Compare o extrato do banco com a planilha financeira. Correspondências prováveis só são conciliadas após sua aprovação." />
      <AlertaErro>{erro}</AlertaErro>
      {pode("conciliar") && (
        <Cartao titulo="Nova conciliação">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
            <div className="md:col-span-2">
              <label className="rotulo">Conta bancária</label>
              <select className="campo" value={form.conta_id} onChange={(e) => setForm({ ...form, conta_id: Number(e.target.value) })}>
                {contas.dados?.map((c) => <option key={c.id} value={c.id}>{c.rotulo}</option>)}
              </select>
            </div>
            <div><label className="rotulo">Início do período</label><input type="date" className="campo" value={form.periodo_inicio} onChange={(e) => setForm({ ...form, periodo_inicio: e.target.value })} /></div>
            <div><label className="rotulo">Fim do período</label><input type="date" className="campo" value={form.periodo_fim} onChange={(e) => setForm({ ...form, periodo_fim: e.target.value })} /></div>
            <div className="flex items-end"><Botao className="w-full" onClick={executar} carregando={executando} disabled={!form.conta_id}><Play className="h-4 w-4" />Conciliar</Botao></div>
            <div><label className="rotulo">Tolerância de datas (dias)</label>{num("tolerancia_dias")}</div>
            <div><label className="rotulo">Tolerância de valor (R$)</label>{num("tolerancia_valor", "0.01")}</div>
            <div className="flex items-end md:col-span-3">
              <button className="flex items-center gap-1 text-sm text-marca-700" onClick={() => setAvancado(!avancado)}>
                {avancado ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}Parâmetros avançados
              </button>
            </div>
            {avancado && <>
              <div><label className="rotulo">Similaridade mínima (0–1)</label>{num("similaridade_minima", "0.05")}</div>
              <div><label className="rotulo">Limite p/ pagamento parcial</label>{num("limite_parcial", "0.05")}</div>
              <div><label className="rotulo">Máx. itens agrupados</label>{num("max_itens_agrupamento")}</div>
              <div><label className="rotulo">Saldo inicial banco (opcional)</label>{num("saldo_inicial_banco", "0.01")}</div>
              <div><label className="rotulo">Saldo inicial financeiro (opcional)</label>{num("saldo_inicial_financeiro", "0.01")}</div>
              <div className="md:col-span-5">
                <label className="rotulo">Palavras que indicam tarifa (separadas por vírgula; vazio = padrão)</label>
                <input className="campo" value={params.palavras_tarifa} onChange={(e) => setParams({ ...params, palavras_tarifa: e.target.value })} placeholder="TARIFA, CESTA, IOF, JUROS, ENCARGO..." />
              </div>
            </>}
          </div>
          <p className="mt-3 text-xs text-slate-500">
            Exata = mesmo valor, mesma data e identificação compatível (conciliada automaticamente). Provável = valor/data dentro da tolerância, agrupamentos ou
            parciais (exige aprovação). Os parâmetros padrão podem ser definidos em Configurações.
          </p>
        </Cartao>
      )}

      <div className="mt-4 grid grid-cols-1 gap-4 xl:grid-cols-4">
        <Cartao titulo="Conciliações realizadas" className="xl:col-span-1">
          {!concs.dados?.length ? <Vazio>Nenhuma conciliação ainda.</Vazio> : (
            <ul className="space-y-2">
              {concs.dados.map((c) => (
                <li key={c.id}>
                  <Link to={`/conciliacao/${c.id}`} className={`block rounded-lg border px-3 py-2 text-sm ${String(c.id) === id ? "border-marca-800 bg-blue-50" : "border-slate-200 hover:bg-slate-50"}`}>
                    <div className="font-medium">#{c.id} • {dataBr(c.periodo_inicio)} a {dataBr(c.periodo_fim)}</div>
                    <div className="text-xs text-slate-500">{c.conta}</div>
                    <div className="mt-1 text-xs"><b className="text-green-700">{pct(c.contadores.percentual_conciliado)}</b> conciliado • <b className="text-red-700">{c.contadores.divergencias_abertas}</b> em aberto</div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Cartao>
        <div className="xl:col-span-3">{id ? <DetalheConciliacao id={Number(id)} aoMudar={() => concs.recarregar()} /> : null}</div>
      </div>
    </>
  );
}

function DetalheConciliacao({ id, aoMudar }: { id: number; aoMudar: () => void }) {
  const { pode } = useAuth();
  const avisar = useToast();
  const [aba, setAba] = useState<"provaveis" | "exatas" | "nao" | "ia">("provaveis");
  const [entender, setEntender] = useState<number | null>(null);
  const conc = useDados(() => api<TConc>(`/api/conciliacoes/${id}`), [id]);
  const corrs = useDados(() => api<Correspondencia[]>(`/api/conciliacoes/${id}/correspondencias`), [id]);
  const divs = useDados(() => api<Divergencia[]>(`/api/divergencias?conciliacao_id=${id}`), [id]);

  const recarregar = () => { conc.recarregar(); corrs.recarregar(); divs.recarregar(); aoMudar(); };

  const decidir = async (c: Correspondencia, aprovar: boolean) => {
    try {
      await api(`/api/correspondencias/${c.id}/${aprovar ? "aprovar" : "rejeitar"}`, { method: "POST", json: {} });
      avisar(aprovar ? "Conciliação aprovada." : "Correspondência rejeitada: os lançamentos continuam pendentes.");
      recarregar();
    } catch (e: any) {
      avisar(e.message, "erro");
    }
  };

  if (conc.carregando && !conc.dados) return <Carregando />;
  if (!conc.dados) return <AlertaErro>{conc.erro}</AlertaErro>;
  const c = conc.dados;
  const r = c.resumo;
  const provaveis = (corrs.dados ?? []).filter((x) => x.nivel === "provavel");
  const exatas = (corrs.dados ?? []).filter((x) => x.nivel === "exata");
  const semPar = (divs.dados ?? []).filter((d) => !d.correspondencia_id);

  return (
    <>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Indicador rotulo="Conciliado" cor="verde" valor={pct(c.contadores.percentual_conciliado)} detalhe={`${c.contadores.conciliados} lançamentos`} />
        <Indicador rotulo="Aguardando aprovação" cor="amarelo" valor={c.contadores.aguardando_aprovacao} detalhe="correspondências prováveis" />
        <Indicador rotulo="Divergências abertas" cor="vermelho" valor={c.contadores.divergencias_abertas} detalhe={`de ${c.contadores.divergencias_total}`} />
        <Indicador rotulo="Diferença de saldo" cor={Math.abs(r.diferenca_saldo) >= 0.01 ? "vermelho" : "verde"} valor={moeda(r.diferenca_saldo)}
          detalhe={`Banco ${moeda(r.saldo_final_banco)} • Fin. ${moeda(r.saldo_final_financeiro)}`} />
      </div>
      {c.situacao === "substituida" && <p className="mt-3 rounded-lg bg-slate-100 px-3 py-2 text-sm">Esta conciliação foi substituída por uma execução mais recente do mesmo período e está mantida apenas como histórico.</p>}
      <p className="mt-2 text-xs text-slate-500">Executada em {dataHoraBr(c.criado_em)} • tolerância de {c.parametros.tolerancia_dias} dia(s) e {moeda(c.parametros.tolerancia_valor)}</p>

      <div className="mt-4 flex flex-wrap gap-1 border-b border-slate-200">
        {([["provaveis", `Prováveis (${provaveis.filter((x) => x.situacao === "pendente").length} pendentes)`], ["exatas", `Exatas (${exatas.length})`],
          ["nao", `Não conciliados (${semPar.length})`], ["ia", "Resumo e perguntas (IA)"]] as const).map(([k, t]) => (
          <button key={k} onClick={() => setAba(k)} className={`-mb-px rounded-t-lg border-b-2 px-4 py-2 text-sm font-medium ${aba === k ? "border-marca-800 text-marca-800" : "border-transparent text-slate-500 hover:text-slate-700"}`}>{t}</button>
        ))}
      </div>

      <div className="mt-4 space-y-3">
        {aba === "provaveis" && (provaveis.length === 0 ? <Vazio>Nenhuma correspondência provável.</Vazio> : provaveis.map((x) => (
          <div key={x.id} className={`rounded-xl border bg-white p-4 shadow-sm ${x.situacao === "pendente" ? "border-amber-300" : "border-slate-200"}`}>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <SeloNivel n={x.nivel} s={x.situacao} />
                {x.divergencia && <><span className="text-sm font-semibold">{x.divergencia.tipo} – {x.divergencia.tipo_nome}</span><SeloGravidade g={x.divergencia.gravidade} /></>}
                <span className="text-xs text-slate-500">Confiança {Math.round(x.pontuacao * 100)}%</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {x.divergencia && <Botao variante="secundario" className="px-2 py-1 text-xs" onClick={() => setEntender(x.divergencia!.id)}><HelpCircle className="h-3.5 w-3.5" />Entender erro</Botao>}
                {pode("tratar") && x.situacao === "pendente" && <>
                  <Botao variante="sucesso" className="px-2 py-1 text-xs" onClick={() => decidir(x, true)}><ThumbsUp className="h-3.5 w-3.5" />Aprovar conciliação</Botao>
                  <Botao variante="perigo" className="px-2 py-1 text-xs" onClick={() => decidir(x, false)}><ThumbsDown className="h-3.5 w-3.5" />Rejeitar</Botao>
                </>}
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <TabelaLancamentos itens={x.bancarios} lado="banco" />
              <TabelaLancamentos itens={x.financeiros} lado="financeiro" />
            </div>
            <p className="mt-2 text-xs text-slate-500">Critérios: {x.criterios.join(" • ")}</p>
            {x.divergencia && <p className="mt-1 text-sm text-slate-700">{x.divergencia.explicacao}</p>}
          </div>
        )))}

        {aba === "exatas" && (exatas.length === 0 ? <Vazio>Nenhuma correspondência exata.</Vazio> : (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="tabela">
              <thead><tr><th>Data</th><th>Histórico no banco</th><th>Histórico no financeiro</th><th className="text-right">Valor</th><th>Critérios</th><th>Situação</th></tr></thead>
              <tbody>{exatas.map((x) => (
                <tr key={x.id}>
                  <td>{dataBr(x.bancarios[0]?.data)}</td>
                  <td>{x.bancarios.map((l) => l.descricao).join(" | ")}</td>
                  <td>{x.financeiros.map((l) => l.descricao).join(" | ")}</td>
                  <td className="text-right whitespace-nowrap">{moeda(x.bancarios[0]?.valor)}</td>
                  <td className="text-xs text-slate-500">{x.criterios.join(", ")}</td>
                  <td><SeloSituacao s={x.situacao} /></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ))}

        {aba === "nao" && (semPar.length === 0 ? <Vazio>Todos os lançamentos encontraram correspondência.</Vazio> : (
          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="tabela">
              <thead><tr><th>Código</th><th>Data</th><th>Tipo</th><th>Histórico</th><th className="text-right">Banco</th><th className="text-right">Financeiro</th><th>Situação</th><th></th></tr></thead>
              <tbody>{semPar.map((d) => (
                <tr key={d.id}>
                  <td className="font-mono text-xs">{d.codigo}</td><td>{dataBr(d.data)}</td><td>{d.tipo} – {d.tipo_nome}</td><td>{d.historico}</td>
                  <td className="text-right">{moeda(d.valor_bancario)}</td><td className="text-right">{moeda(d.valor_financeiro)}</td>
                  <td><SeloSituacao s={d.situacao} /></td>
                  <td><Botao className="px-2 py-1 text-xs" onClick={() => setEntender(d.id)}><HelpCircle className="h-3.5 w-3.5" />Entender erro</Botao></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ))}

        {aba === "ia" && <PainelIA conc={c} aoAtualizar={() => conc.recarregar()} />}
      </div>
      <EntenderErro id={entender} onFechar={() => setEntender(null)} aoAtualizar={recarregar} />
    </>
  );
}

function PainelIA({ conc, aoAtualizar }: { conc: TConc; aoAtualizar: () => void }) {
  const [gerando, setGerando] = useState(false);
  const [pergunta, setPergunta] = useState("");
  const [conversa, setConversa] = useState<{ de: "eu" | "ia"; texto: string }[]>([]);
  const [respondendo, setRespondendo] = useState(false);
  const status = useDados(() => api<{ configurada: boolean; modelo: string }>("/api/ia/status"), []);

  const gerar = async () => {
    setGerando(true);
    try { await api(`/api/conciliacoes/${conc.id}/resumo-ia`, { method: "POST" }); aoAtualizar(); } finally { setGerando(false); }
  };
  const perguntar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (pergunta.trim().length < 3) return;
    const p = pergunta.trim();
    setConversa((c) => [...c, { de: "eu", texto: p }]);
    setPergunta("");
    setRespondendo(true);
    try {
      const r = await api<{ texto: string }>(`/api/conciliacoes/${conc.id}/perguntar`, { method: "POST", json: { pergunta: p } });
      setConversa((c) => [...c, { de: "ia", texto: r.texto }]);
    } catch (err: any) {
      setConversa((c) => [...c, { de: "ia", texto: `⚠️ ${err.message}` }]);
    } finally {
      setRespondendo(false);
    }
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <Cartao titulo={<span className="flex items-center gap-2"><Bot className="h-5 w-5" />Resumo da conciliação</span>}
        acoes={<Botao variante="secundario" carregando={gerando} onClick={gerar}>{conc.resumo_ia ? "Gerar novamente" : "Gerar resumo"}</Botao>}>
        {status.dados && !status.dados.configurada && (
          <p className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">A chave da API Gemini não está configurada no servidor. O sistema usará o resumo gerado pelo motor de conciliação.</p>
        )}
        {conc.resumo_ia ? <TextoIA texto={conc.resumo_ia} /> : <Vazio>Clique em "Gerar resumo" para a IA elaborar um resumo executivo desta conciliação.</Vazio>}
      </Cartao>
      <Cartao titulo="Pergunte sobre as divergências">
        <div className="mb-3 max-h-96 space-y-3 overflow-y-auto">
          {conversa.length === 0 && <p className="text-sm text-slate-500">Exemplos: "Por que o saldo não fecha?", "Quais tarifas não foram lançadas?", "O que devo corrigir primeiro?"</p>}
          {conversa.map((m, i) => (
            <div key={i} className={`rounded-xl px-3 py-2 text-sm ${m.de === "eu" ? "ml-8 bg-marca-800 text-white" : "mr-8 bg-slate-100"}`}>
              {m.de === "eu" ? m.texto : <TextoIA texto={m.texto} />}
            </div>
          ))}
          {respondendo && <Carregando texto="A IA está analisando..." />}
        </div>
        <form onSubmit={perguntar} className="flex gap-2">
          <input className="campo" value={pergunta} onChange={(e) => setPergunta(e.target.value)} placeholder="Digite sua pergunta..." maxLength={2000} />
          <Botao type="submit" disabled={respondendo}><Send className="h-4 w-4" /></Botao>
        </form>
        <p className="mt-2 text-xs text-slate-400">A IA apenas explica: ela não altera valores, não exclui lançamentos e não aprova conciliações.</p>
      </Cartao>
    </div>
  );
}
