import { useState } from "react";
import { api, qs } from "../api";
import { AlertaErro, Botao, Cabecalho, Cartao, Carregando, Vazio, useDados } from "../components/ui";
import { dataHoraBr } from "../format";

const ACOES: Record<string, string> = {
  login: "Entrou no sistema", login_falhou: "Tentativa de login falhou", trocar_senha: "Trocou a senha",
  criar_usuario: "Criou usuário", atualizar_usuario: "Alterou usuário", criar_empresa: "Cadastrou empresa",
  criar_banco: "Cadastrou banco", criar_conta: "Cadastrou conta bancária", criar_modelo_importacao: "Salvou modelo de importação",
  excluir_modelo_importacao: "Excluiu modelo de importação", importar_arquivo: "Importou arquivo", excluir_arquivo: "Excluiu importação",
  executar_conciliacao: "Executou conciliação", aprovar_conciliacao: "Aprovou conciliação", rejeitar_conciliacao: "Rejeitou correspondência",
  divergencia_resolvida: "Marcou divergência como resolvida", divergencia_ignorada: "Ignorou divergência", divergencia_pendente: "Reabriu divergência",
  explicacao_ia: "Pediu explicação à IA", resumo_ia: "Gerou resumo com IA", pergunta_ia: "Perguntou à IA",
  exportar_divergencias: "Exportou divergências", gerar_relatorio: "Gerou relatório",
};

function resumoDetalhes(acao: string, d: Record<string, any>): string {
  if (acao === "importar_arquivo") return `${d.arquivo} (${d.tipo}) • ${d.importados} importados, ${d.repetidos} repetidos, ${d.invalidos} com erro${d.forcado ? " • reimportação confirmada" : ""}`;
  if (acao === "executar_conciliacao") return `Conta ${d.conta_id} • ${d.periodo?.join(" a ")} • ${d.resumo?.divergencias} divergência(s)`;
  if (acao.startsWith("divergencia_")) return `${d.codigo}: ${d.de} → ${d.para}${d.justificativa ? ` • "${d.justificativa}"` : ""}`;
  if (acao === "pergunta_ia") return `"${d.pergunta}"`;
  if (acao === "login_falhou") return d.email;
  return Object.entries(d).filter(([, v]) => v !== null && typeof v !== "object").map(([k, v]) => `${k}: ${v}`).join(" • ");
}

export default function Historico() {
  const [f, setF] = useState({ acao: "", data_inicio: "", data_fim: "" });
  const [aplicado, setAplicado] = useState(f);
  const { dados, erro, carregando } = useDados(() => api<any[]>(`/api/historico${qs(aplicado)}`), [aplicado]);
  return (
    <>
      <Cabecalho titulo="Histórico" subtitulo="Trilha de auditoria: todas as alterações feitas no sistema, por quem e quando." />
      <Cartao>
        <form className="grid grid-cols-1 gap-3 md:grid-cols-4" onSubmit={(e) => { e.preventDefault(); setAplicado(f); }}>
          <div><label className="rotulo">Ação</label>
            <select className="campo" value={f.acao} onChange={(e) => setF({ ...f, acao: e.target.value })}>
              <option value="">Todas</option>{Object.entries(ACOES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select></div>
          <div><label className="rotulo">De</label><input type="date" className="campo" value={f.data_inicio} onChange={(e) => setF({ ...f, data_inicio: e.target.value })} /></div>
          <div><label className="rotulo">Até</label><input type="date" className="campo" value={f.data_fim} onChange={(e) => setF({ ...f, data_fim: e.target.value })} /></div>
          <div className="flex items-end"><Botao type="submit">Filtrar</Botao></div>
        </form>
      </Cartao>
      <AlertaErro>{erro}</AlertaErro>
      <Cartao className="mt-4">
        {carregando ? <Carregando /> : !dados?.length ? <Vazio>Nenhum registro.</Vazio> : (
          <div className="overflow-x-auto">
            <table className="tabela">
              <thead><tr><th>Data e hora</th><th>Usuário</th><th>Ação</th><th>Detalhes</th><th>IP</th></tr></thead>
              <tbody>{dados.map((h) => (
                <tr key={h.id}>
                  <td className="whitespace-nowrap">{dataHoraBr(h.criado_em)}</td>
                  <td>{h.usuario ?? "—"}</td>
                  <td className="whitespace-nowrap font-medium">{ACOES[h.acao] ?? h.acao}</td>
                  <td className="text-xs text-slate-600">{resumoDetalhes(h.acao, h.detalhes ?? {})}</td>
                  <td className="text-xs text-slate-400">{h.ip}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </Cartao>
    </>
  );
}
