import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, Filter, HelpCircle, Landmark, RotateCcw, Wallet } from "lucide-react";
import { api, baixar, qs } from "../api";
import { BotoesAcao, EntenderErro, useAcoesDivergencia, VerLancamento } from "../components/Divergencia";
import { AlertaErro, Botao, Cabecalho, Cartao, Carregando, SeloGravidade, SeloSituacao, Vazio, useDados, useToast } from "../components/ui";
import { dataBr, moeda } from "../format";
import type { Banco, Conciliacao, Divergencia, TipoDivergencia } from "../types";

const FILTRO_VAZIO = { data_inicio: "", data_fim: "", banco_id: "", tipo: "", valor_min: "", valor_max: "", situacao: "pendente", gravidade: "", busca: "", conciliacao_id: "" };

export default function Divergencias() {
  const [params] = useSearchParams();
  const avisar = useToast();
  const [filtros, setFiltros] = useState({ ...FILTRO_VAZIO, tipo: params.get("tipo") ?? "", conciliacao_id: params.get("conciliacao") ?? "", situacao: params.get("tipo") ? "" : "pendente" });
  const [aplicados, setAplicados] = useState(filtros);
  const [entender, setEntender] = useState<number | null>(null);
  const [ver, setVer] = useState<{ d: Divergencia; lado: "banco" | "financeiro" } | null>(null);

  const bancos = useDados(() => api<Banco[]>("/api/bancos"), []);
  const tipos = useDados(() => api<TipoDivergencia[]>("/api/tipos-divergencia"), []);
  const concs = useDados(() => api<Conciliacao[]>("/api/conciliacoes"), []);
  const lista = useDados(() => api<Divergencia[]>(`/api/divergencias${qs(aplicados)}`), [aplicados]);
  const acoes = useAcoesDivergencia(() => lista.recarregar());

  const totais = useMemo(() => {
    const l = lista.dados ?? [];
    return { qtd: l.length, diferenca: l.reduce((s, d) => s + Math.abs(d.diferenca ?? 0), 0) };
  }, [lista.dados]);

  const set = (k: keyof typeof FILTRO_VAZIO) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setFiltros({ ...filtros, [k]: e.target.value });

  const exportar = async (formato: "xlsx" | "csv") => {
    try {
      await baixar(`/api/divergencias/exportar${qs({ ...aplicados, formato })}`, `divergencias.${formato}`);
    } catch (e: any) {
      avisar(e.message, "erro");
    }
  };

  return (
    <>
      <Cabecalho titulo="Divergências" subtitulo="Cada diferença entre o banco e o financeiro, com explicação e procedimento de correção."
        acoes={<>
          <Botao variante="secundario" onClick={() => exportar("csv")}><Download className="h-4 w-4" />CSV</Botao>
          <Botao variante="secundario" onClick={() => exportar("xlsx")}><Download className="h-4 w-4" />Exportar divergências</Botao>
        </>} />

      <Cartao titulo={<span className="flex items-center gap-2"><Filter className="h-4 w-4" />Filtros</span>}>
        <form className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8" onSubmit={(e) => { e.preventDefault(); setAplicados(filtros); }}>
          <div className="col-span-2">
            <label className="rotulo">Conciliação</label>
            <select className="campo" value={filtros.conciliacao_id} onChange={set("conciliacao_id")}>
              <option value="">Todas as ativas</option>
              {concs.dados?.map((c) => <option key={c.id} value={c.id}>#{c.id} • {c.conta} • {dataBr(c.periodo_inicio)}</option>)}
            </select>
          </div>
          <div><label className="rotulo">Data inicial</label><input type="date" className="campo" value={filtros.data_inicio} onChange={set("data_inicio")} /></div>
          <div><label className="rotulo">Data final</label><input type="date" className="campo" value={filtros.data_fim} onChange={set("data_fim")} /></div>
          <div>
            <label className="rotulo">Banco</label>
            <select className="campo" value={filtros.banco_id} onChange={set("banco_id")}>
              <option value="">Todos</option>{bancos.dados?.map((b) => <option key={b.id} value={b.id}>{b.codigo} – {b.nome}</option>)}
            </select>
          </div>
          <div>
            <label className="rotulo">Tipo de erro</label>
            <select className="campo" value={filtros.tipo} onChange={set("tipo")}>
              <option value="">Todos</option>{tipos.dados?.map((t) => <option key={t.codigo} value={t.codigo}>{t.codigo} – {t.nome}</option>)}
            </select>
          </div>
          <div>
            <label className="rotulo">Situação</label>
            <select className="campo" value={filtros.situacao} onChange={set("situacao")}>
              <option value="">Todas</option><option value="pendente">Pendente</option><option value="resolvida">Resolvida</option>
              <option value="aprovada">Aprovada</option><option value="ignorada">Ignorada</option>
            </select>
          </div>
          <div>
            <label className="rotulo">Gravidade</label>
            <select className="campo" value={filtros.gravidade} onChange={set("gravidade")}>
              <option value="">Todas</option><option value="alta">Alta</option><option value="media">Média</option><option value="baixa">Baixa</option>
            </select>
          </div>
          <div><label className="rotulo">Valor mínimo (R$)</label><input type="number" min="0" step="0.01" className="campo" value={filtros.valor_min} onChange={set("valor_min")} /></div>
          <div><label className="rotulo">Valor máximo (R$)</label><input type="number" min="0" step="0.01" className="campo" value={filtros.valor_max} onChange={set("valor_max")} /></div>
          <div className="col-span-2"><label className="rotulo">Buscar histórico ou código</label><input className="campo" value={filtros.busca} onChange={set("busca")} placeholder="Ex.: tarifa, DIV-00001" /></div>
          <div className="col-span-2 flex items-end gap-2 xl:col-span-4 xl:justify-end">
            <Botao type="button" variante="fantasma" onClick={() => { const v = { ...FILTRO_VAZIO, situacao: "" }; setFiltros(v); setAplicados(v); }}><RotateCcw className="h-4 w-4" />Limpar</Botao>
            <Botao type="submit">Aplicar filtros</Botao>
          </div>
        </form>
      </Cartao>

      <AlertaErro>{lista.erro}</AlertaErro>
      <Cartao className="mt-4" titulo={`${totais.qtd} divergência(s) • impacto total ${moeda(totais.diferenca)}`}>
        {lista.carregando ? <Carregando /> : !lista.dados?.length ? <Vazio>Nenhuma divergência encontrada com estes filtros.</Vazio> : (
          <>
            {/* tabela (computador e tablet) */}
            <div className="hidden overflow-x-auto md:block">
              <table className="tabela [&_td]:px-2 [&_th]:px-2">
                <thead><tr><th>Data</th><th>Divergência</th><th>Histórico</th><th className="text-right">Banco</th><th className="text-right">Financeiro</th><th className="text-right">Diferença</th><th>Status</th><th>Ações</th></tr></thead>
                <tbody>
                  {lista.dados.map((d) => (
                    <tr key={d.id} className="hover:bg-slate-50">
                      <td className="whitespace-nowrap">{dataBr(d.data)}</td>
                      <td className="min-w-40"><div className="font-mono text-[11px] text-slate-400">{d.codigo} • {d.tipo}</div>{d.tipo_nome}</td>
                      <td className="max-w-40 truncate" title={d.historico}>{d.historico}</td>
                      <td className="text-right whitespace-nowrap">{moeda(d.valor_bancario)}</td>
                      <td className="text-right whitespace-nowrap">{moeda(d.valor_financeiro)}</td>
                      <td className="text-right font-semibold whitespace-nowrap">{moeda(d.diferenca)}</td>
                      <td><div className="flex flex-col items-start gap-1"><SeloGravidade g={d.gravidade} /><SeloSituacao s={d.situacao} /></div></td>
                      <td className="whitespace-nowrap">
                        <Botao className="mb-1 w-full px-2 py-1 text-xs" onClick={() => setEntender(d.id)}><HelpCircle className="h-3.5 w-3.5" />Entender erro</Botao>
                        <div className="flex gap-1">
                          {d.lancamentos_bancarios.length > 0 && <Botao title="Visualizar lançamento bancário" aria-label="Visualizar lançamento bancário" className="px-2 py-1 text-xs" variante="secundario" onClick={() => setVer({ d, lado: "banco" })}><Landmark className="h-3.5 w-3.5" /></Botao>}
                          {d.lancamentos_financeiros.length > 0 && <Botao title="Visualizar lançamento financeiro" aria-label="Visualizar lançamento financeiro" className="px-2 py-1 text-xs" variante="secundario" onClick={() => setVer({ d, lado: "financeiro" })}><Wallet className="h-3.5 w-3.5" /></Botao>}
                          <BotoesAcao d={d} acoes={acoes} compacto />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {/* cartões (celular) */}
            <div className="space-y-3 md:hidden">
              {lista.dados.map((d) => (
                <div key={d.id} className="rounded-xl border border-slate-200 p-3">
                  <div className="flex items-center justify-between"><span className="font-mono text-xs">{d.codigo}</span><SeloGravidade g={d.gravidade} /></div>
                  <div className="mt-1 font-semibold">{d.tipo} – {d.tipo_nome}</div>
                  <div className="text-sm text-slate-600">{dataBr(d.data)} • {d.historico}</div>
                  <div className="mt-2 grid grid-cols-3 gap-1 text-xs">
                    <div><span className="text-slate-400">Banco</span><br />{moeda(d.valor_bancario)}</div>
                    <div><span className="text-slate-400">Financeiro</span><br />{moeda(d.valor_financeiro)}</div>
                    <div><span className="text-slate-400">Diferença</span><br /><b>{moeda(d.diferenca)}</b></div>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1"><SeloSituacao s={d.situacao} /></div>
                  <div className="mt-2 flex flex-wrap gap-1">
                    <Botao className="px-2 py-1 text-xs" onClick={() => setEntender(d.id)}><HelpCircle className="h-3.5 w-3.5" />Entender erro</Botao>
                    <BotoesAcao d={d} acoes={acoes} compacto />
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </Cartao>

      <EntenderErro id={entender} onFechar={() => setEntender(null)} aoAtualizar={() => lista.recarregar()} />
      <VerLancamento div={ver?.d ?? null} lado={ver?.lado ?? "banco"} onFechar={() => setVer(null)} />
      {acoes.modalIgnorar}
    </>
  );
}
