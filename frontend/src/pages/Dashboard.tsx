import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Clock, Landmark, Percent, Scale, Wallet } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, qs } from "../api";
import { AlertaErro, Botao, Cabecalho, Cartao, Carregando, Indicador, Vazio, useDados } from "../components/ui";
import { dataBr, moeda, pct } from "../format";
import type { Conciliacao } from "../types";

// Paleta categórica validada (slot 1 azul, slot 2 laranja) – identidade das séries, não status.
const COR_ENTRADAS = "#257de0";
const COR_SAIDAS = "#f47230";

export default function Dashboard() {
  const [concId, setConcId] = useState<number | "">("");
  const [lado, setLado] = useState<"banco" | "financeiro">("banco");
  const lista = useDados(() => api<Conciliacao[]>("/api/conciliacoes"), []);
  const { dados, erro, carregando } = useDados(() => api(`/api/dashboard${qs({ conciliacao_id: concId })}`), [concId]);

  if (carregando && !dados) return <Carregando />;
  const ind = dados?.indicadores;

  return (
    <>
      <Cabecalho
        titulo="Dashboard"
        subtitulo={dados?.conciliacao ? `${dados.conciliacao.conta} • ${dataBr(dados.conciliacao.periodo_inicio)} a ${dataBr(dados.conciliacao.periodo_fim)}` : "Visão geral da conciliação"}
        acoes={
          <select className="campo w-auto min-w-64" value={concId} onChange={(e) => setConcId(e.target.value ? Number(e.target.value) : "")} aria-label="Conciliação">
            <option value="">Conciliação mais recente</option>
            {lista.dados?.map((c) => (
              <option key={c.id} value={c.id}>#{c.id} • {c.conta} • {dataBr(c.periodo_inicio)}–{dataBr(c.periodo_fim)}</option>
            ))}
          </select>
        }
      />
      <AlertaErro>{erro}</AlertaErro>
      {!dados?.conciliacao ? (
        <Vazio>
          <p className="mb-3 text-base font-medium text-slate-700">Nenhuma conciliação realizada ainda.</p>
          <p className="mb-4">Comece importando o extrato do banco e a planilha financeira do mês.</p>
          <Link to="/importar"><Botao>Importar planilhas</Botao></Link>
        </Vazio>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Indicador rotulo="Lançamentos bancários" valor={ind.total_bancarios} icone={<Landmark className="h-4 w-4" />} />
            <Indicador rotulo="Lançamentos financeiros" valor={ind.total_financeiros} icone={<Wallet className="h-4 w-4" />} />
            <Indicador rotulo="Conciliados" cor="verde" valor={ind.conciliados} icone={<CheckCircle2 className="h-4 w-4" />}
              detalhe="lançamentos (banco + financeiro)" />
            <Indicador rotulo="Pendentes" cor="amarelo" valor={ind.pendentes} icone={<Clock className="h-4 w-4" />}
              detalhe={`${ind.aguardando_aprovacao} correspondência(s) aguardando aprovação`} />
            <Indicador rotulo="Erros em aberto" cor="vermelho" valor={ind.erros} icone={<AlertTriangle className="h-4 w-4" />}
              detalhe={<Link className="text-marca-700 underline" to={`/divergencias?conciliacao=${dados.conciliacao.id}`}>{ind.erros_total} divergência(s) no total</Link>} />
            <Indicador rotulo="Saldo bancário" valor={moeda(ind.saldo_banco)} icone={<Landmark className="h-4 w-4" />} />
            <Indicador rotulo="Saldo financeiro" valor={moeda(ind.saldo_financeiro)} icone={<Wallet className="h-4 w-4" />} />
            <Indicador rotulo="Diferença entre saldos" cor={Math.abs(ind.diferenca_saldo ?? 0) >= 0.01 ? "vermelho" : "verde"}
              valor={moeda(ind.diferenca_saldo)} icone={<Scale className="h-4 w-4" />} />
          </div>

          <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Cartao titulo="Percentual de conciliação" className="lg:col-span-1">
              <div className="flex items-center gap-2 text-4xl font-bold text-marca-900">
                <Percent className="h-6 w-6 text-slate-400" />{pct(ind.percentual_conciliado)}
              </div>
              <div className="mt-3 h-3 w-full overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={ind.percentual_conciliado} aria-valuemin={0} aria-valuemax={100}>
                <div className="h-full rounded-full bg-green-600" style={{ width: `${Math.min(100, ind.percentual_conciliado)}%` }} />
              </div>
              <p className="mt-3 text-sm text-slate-500">
                Lançamentos conciliados (exatos e prováveis aprovados) sobre o total de lançamentos dos dois lados.
              </p>
              <h3 className="mt-5 mb-2 text-sm font-semibold text-slate-600">Erros em aberto por gravidade</h3>
              <ul className="space-y-1 text-sm">
                <li className="flex justify-between"><span>🔴 Alta</span><b>{dados.divergencias_abertas_por_gravidade.alta}</b></li>
                <li className="flex justify-between"><span>🟡 Média</span><b>{dados.divergencias_abertas_por_gravidade.media}</b></li>
                <li className="flex justify-between"><span>⚪ Baixa</span><b>{dados.divergencias_abertas_por_gravidade.baixa}</b></li>
              </ul>
            </Cartao>

            <Cartao
              className="lg:col-span-2"
              titulo="Entradas e saídas por dia"
              acoes={
                <div className="flex rounded-lg border border-slate-300 p-0.5 text-sm">
                  {(["banco", "financeiro"] as const).map((l) => (
                    <button key={l} onClick={() => setLado(l)} className={`rounded-md px-3 py-1 ${lado === l ? "bg-marca-800 text-white" : "text-slate-600"}`}>
                      {l === "banco" ? "Banco" : "Financeiro"}
                    </button>
                  ))}
                </div>
              }
            >
              <div className="mb-2 flex gap-4 text-xs text-slate-600">
                <span className="flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: COR_ENTRADAS }} />Entradas {moeda(lado === "banco" ? ind.entradas_banco : ind.entradas_financeiro)}</span>
                <span className="flex items-center gap-1.5"><i className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: COR_SAIDAS }} />Saídas {moeda(lado === "banco" ? ind.saidas_banco : ind.saidas_financeiro)}</span>
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dados.grafico_diario} barGap={2} margin={{ left: 8, right: 8 }}>
                    <CartesianGrid vertical={false} stroke="#eef2f7" />
                    <XAxis dataKey="data" tickFormatter={(d) => dataBr(d).slice(0, 5)} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} />
                    <YAxis tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toLocaleString("pt-BR")} mil` : String(v))} tick={{ fontSize: 11, fill: "#64748b" }} axisLine={false} tickLine={false} width={68} />
                    <Tooltip cursor={{ fill: "#f1f5f9" }} formatter={(v) => moeda(Number(v))} labelFormatter={(d) => dataBr(String(d))} />
                    <Bar dataKey={`entradas_${lado}`} name="Entradas" fill={COR_ENTRADAS} radius={[4, 4, 0, 0]} maxBarSize={22} />
                    <Bar dataKey={`saidas_${lado}`} name="Saídas" fill={COR_SAIDAS} radius={[4, 4, 0, 0]} maxBarSize={22} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Cartao>
          </div>

          <Cartao className="mt-4" titulo="Divergências por tipo">
            {dados.divergencias_por_tipo.length === 0 ? (
              <Vazio>Nenhuma divergência. Parabéns, tudo conciliado! 🎉</Vazio>
            ) : (
              <div className="overflow-x-auto">
                <table className="tabela">
                  <thead><tr><th>Tipo</th><th>Descrição</th><th className="text-right">Total</th><th className="text-right">Em aberto</th><th className="w-1/3">Proporção</th></tr></thead>
                  <tbody>
                    {dados.divergencias_por_tipo.map((t: any) => (
                      <tr key={t.tipo}>
                        <td className="font-mono text-xs">{t.tipo}</td>
                        <td><Link className="text-marca-700 hover:underline" to={`/divergencias?tipo=${t.tipo}&conciliacao=${dados.conciliacao.id}`}>{t.nome}</Link></td>
                        <td className="text-right">{t.total}</td>
                        <td className="text-right font-semibold">{t.abertas}</td>
                        <td>
                          <div className="h-2.5 rounded-full bg-slate-100">
                            <div className="h-full rounded-full" style={{ background: COR_ENTRADAS, width: `${(100 * t.total) / Math.max(...dados.divergencias_por_tipo.map((x: any) => x.total))}%` }} />
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Cartao>
        </>
      )}
    </>
  );
}
