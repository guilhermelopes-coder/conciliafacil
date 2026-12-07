import { useState } from "react";
import { FileSpreadsheet, FileText } from "lucide-react";
import { api, baixar, qs } from "../api";
import { Botao, Cabecalho, Cartao, Vazio, useDados, useToast } from "../components/ui";
import { dataBr, pct } from "../format";
import type { Conciliacao } from "../types";

const CONTEUDO = [
  "Resumo geral da conciliação (saldos, percentuais e parâmetros)",
  "Lançamentos conciliados (exatos e prováveis aprovados)",
  "Lançamentos pendentes",
  "Divergências encontradas, com explicação e procedimento",
  "Diferenças de valores (valor diferente, parcial e agrupado)",
  "Tarifas não identificadas",
  "Duplicidades",
];

export default function Relatorios() {
  const avisar = useToast();
  const [todas, setTodas] = useState(false);
  const [situacao, setSituacao] = useState("");
  const [baixando, setBaixando] = useState<string | null>(null);
  const concs = useDados(() => api<Conciliacao[]>(`/api/conciliacoes${qs({ incluir_substituidas: todas })}`), [todas]);

  const gerar = async (c: Conciliacao, formato: "xlsx" | "pdf") => {
    setBaixando(`${c.id}-${formato}`);
    try {
      await baixar(`/api/relatorios/${c.id}${qs({ formato, situacao })}`, `conciliacao_${c.id}.${formato}`);
    } catch (e: any) {
      avisar(e.message, "erro");
    } finally {
      setBaixando(null);
    }
  };

  return (
    <>
      <Cabecalho titulo="Relatórios" subtitulo="Relatórios completos da conciliação em Excel e PDF." />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Cartao titulo="O que o relatório contém">
          <ul className="ml-5 list-disc space-y-1 text-sm">{CONTEUDO.map((c) => <li key={c}>{c}</li>)}</ul>
          <label className="rotulo mt-4">Divergências a incluir</label>
          <select className="campo" value={situacao} onChange={(e) => setSituacao(e.target.value)}>
            <option value="">Todas</option><option value="pendente">Somente pendentes</option>
            <option value="resolvida,aprovada,ignorada">Somente tratadas</option>
          </select>
          <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={todas} onChange={(e) => setTodas(e.target.checked)} />Mostrar conciliações substituídas (histórico)</label>
        </Cartao>
        <Cartao titulo="Conciliações" className="lg:col-span-2">
          {!concs.dados?.length ? <Vazio>Nenhuma conciliação realizada.</Vazio> : (
            <div className="overflow-x-auto">
              <table className="tabela">
                <thead><tr><th>#</th><th>Conta</th><th>Período</th><th>Conciliado</th><th>Abertas</th><th>Situação</th><th>Gerar</th></tr></thead>
                <tbody>{concs.dados.map((c) => (
                  <tr key={c.id}>
                    <td>{c.id}</td><td className="text-xs">{c.conta}</td>
                    <td className="whitespace-nowrap">{dataBr(c.periodo_inicio)} – {dataBr(c.periodo_fim)}</td>
                    <td>{pct(c.contadores.percentual_conciliado)}</td><td>{c.contadores.divergencias_abertas}</td>
                    <td>{c.situacao === "ativa" ? "Ativa" : "Substituída"}</td>
                    <td><div className="flex gap-1">
                      <Botao variante="sucesso" className="px-2 py-1 text-xs" carregando={baixando === `${c.id}-xlsx`} onClick={() => gerar(c, "xlsx")}><FileSpreadsheet className="h-3.5 w-3.5" />Excel</Botao>
                      <Botao variante="perigo" className="px-2 py-1 text-xs" carregando={baixando === `${c.id}-pdf`} onClick={() => gerar(c, "pdf")}><FileText className="h-3.5 w-3.5" />PDF</Botao>
                    </div></td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          )}
          <p className="mt-3 text-xs text-slate-500">Dica: gere o resumo da IA na tela de Conciliação antes de exportar o PDF; ele será incluído no relatório.</p>
        </Cartao>
      </div>
    </>
  );
}
