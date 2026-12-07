import { useEffect, useState } from "react";
import { Ban, Bot, CheckCircle2, Landmark, ThumbsUp, Undo2, Wallet } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth";
import { dataBr, moeda } from "../format";
import type { Divergencia, DivergenciaDetalhe, Lancamento } from "../types";
import { Botao, Carregando, Modal, SeloGravidade, SeloSituacao, TextoIA, useToast } from "./ui";

export function TabelaLancamentos({ itens, lado }: { itens: Lancamento[]; lado: "banco" | "financeiro" }) {
  const Icone = lado === "banco" ? Landmark : Wallet;
  return (
    <div className={`rounded-xl border p-3 ${lado === "banco" ? "border-blue-200 bg-blue-50/50" : "border-slate-200 bg-slate-50"}`}>
      <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold text-marca-900">
        <Icone className="h-4 w-4" /> {lado === "banco" ? "Extrato bancário" : "Planilha financeira"}
      </h4>
      {itens.length === 0 ? (
        <p className="rounded-lg border border-dashed border-red-300 bg-white px-3 py-4 text-center text-sm text-red-700">
          Nenhum lançamento correspondente {lado === "banco" ? "no banco" : "no financeiro"}.
        </p>
      ) : (
        <div className="space-y-2">
          {itens.map((l) => (
            <div key={l.id} className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
              <div className="flex items-start justify-between gap-2">
                <span className="font-medium">{l.descricao || "(sem histórico)"}</span>
                <span className={`font-semibold whitespace-nowrap ${l.valor < 0 ? "text-red-700" : "text-green-700"}`}>{moeda(l.valor)}</span>
              </div>
              <div className="mt-1 flex flex-wrap gap-x-4 text-xs text-slate-500">
                <span>Data: <b>{dataBr(l.data)}</b></span>
                <span>Documento: <b>{l.documento ?? "—"}</b></span>
                <span>Linha no arquivo: <b>{l.linha_origem}</b></span>
                {l.saldo !== null && <span>Saldo: <b>{moeda(l.saldo)}</b></span>}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/** Ações sobre uma divergência: aprovar, resolver, ignorar com justificativa, reabrir. */
export function useAcoesDivergencia(aoAtualizar: () => void) {
  const avisar = useToast();
  const [ignorando, setIgnorando] = useState<Divergencia | null>(null);
  const [justificativa, setJustificativa] = useState("");
  const [enviando, setEnviando] = useState(false);

  const acao = async (d: Divergencia, tipo: "aprovar" | "resolver" | "reabrir" | "ignorar", corpo?: unknown) => {
    setEnviando(true);
    try {
      await api(`/api/divergencias/${d.id}/${tipo}`, { method: "POST", json: corpo ?? {} });
      const msg = { aprovar: "Conciliação aprovada.", resolver: "Divergência marcada como resolvida.", reabrir: "Divergência reaberta.", ignorar: "Divergência ignorada com justificativa." };
      avisar(`${d.codigo}: ${msg[tipo]}`);
      aoAtualizar();
      return true;
    } catch (e: any) {
      avisar(e.message, "erro");
      return false;
    } finally {
      setEnviando(false);
    }
  };

  const modalIgnorar = (
    <Modal aberto={!!ignorando} titulo={`Ignorar ${ignorando?.codigo}`} onFechar={() => setIgnorando(null)} largura="max-w-lg"
      rodape={<>
        <Botao variante="secundario" onClick={() => setIgnorando(null)}>Cancelar</Botao>
        <Botao variante="aviso" carregando={enviando} disabled={justificativa.trim().length < 10}
          onClick={async () => { if (await acao(ignorando!, "ignorar", { justificativa })) { setIgnorando(null); setJustificativa(""); } }}>
          Ignorar divergência
        </Botao>
      </>}>
      <p className="mb-3 text-sm text-slate-600">Explique por que esta divergência pode ser ignorada. A justificativa fica registrada no histórico de auditoria.</p>
      <textarea className="campo min-h-28" value={justificativa} onChange={(e) => setJustificativa(e.target.value)} placeholder="Ex.: valor já regularizado no mês seguinte conforme e-mail do banco de 05/12." />
      <p className="mt-1 text-xs text-slate-400">Mínimo de 10 caracteres.</p>
    </Modal>
  );

  return { acao, enviando, pedirIgnorar: (d: Divergencia) => { setJustificativa(""); setIgnorando(d); }, modalIgnorar };
}

export function BotoesAcao({ d, acoes, compacto = false }: { d: Divergencia; acoes: ReturnType<typeof useAcoesDivergencia>; compacto?: boolean }) {
  const { pode } = useAuth();
  if (!pode("tratar")) return null;
  // No modo compacto (tabela) os botões mostram só o ícone; o nome aparece no tooltip e para leitores de tela.
  const B = ({ titulo, icone, ...p }: { titulo: string; icone: React.ReactNode } & React.ComponentProps<typeof Botao>) => (
    <Botao {...p} title={titulo} aria-label={titulo} className={compacto ? "px-2 py-1 text-xs" : ""}>
      {icone}{!compacto && titulo}
    </Botao>
  );
  if (d.situacao !== "pendente")
    return <B titulo="Reabrir" variante="secundario" icone={<Undo2 className="h-3.5 w-3.5" />} onClick={() => acoes.acao(d, "reabrir")} />;
  return (
    <>
      {d.pode_aprovar && <B titulo="Aprovar conciliação" variante="sucesso" icone={<ThumbsUp className="h-3.5 w-3.5" />} onClick={() => acoes.acao(d, "aprovar")} />}
      <B titulo="Marcar como resolvido" variante="primario" icone={<CheckCircle2 className="h-3.5 w-3.5" />} onClick={() => acoes.acao(d, "resolver")} />
      <B titulo="Ignorar com justificativa" variante="secundario" icone={<Ban className="h-3.5 w-3.5" />} onClick={() => acoes.pedirIgnorar(d)} />
    </>
  );
}

/** Modal "Entender erro": mostra os dois lados, a explicação didática e permite pedir a explicação da IA. */
export function EntenderErro({ id, onFechar, aoAtualizar }: { id: number | null; onFechar: () => void; aoAtualizar: () => void }) {
  const [d, setD] = useState<DivergenciaDetalhe | null>(null);
  const [ia, setIa] = useState<{ texto: string; gerado_por_ia: boolean } | null>(null);
  const [carregandoIa, setCarregandoIa] = useState(false);
  const carregar = () => id && api<DivergenciaDetalhe>(`/api/divergencias/${id}`).then(setD);
  const acoes = useAcoesDivergencia(() => { carregar(); aoAtualizar(); });

  useEffect(() => {
    setD(null);
    setIa(null);
    if (id) carregar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const pedirIa = async () => {
    setCarregandoIa(true);
    try {
      setIa(await api(`/api/divergencias/${id}/explicar-ia`, { method: "POST" }));
    } catch (e: any) {
      setIa({ texto: e.message, gerado_por_ia: false });
    } finally {
      setCarregandoIa(false);
    }
  };

  return (
    <>
      <Modal aberto={id !== null} onFechar={onFechar} largura="max-w-5xl"
        titulo={d ? <span>Entender erro • {d.codigo} • {d.tipo} – {d.tipo_nome}</span> : "Entender erro"}
        rodape={d && <BotoesAcao d={d} acoes={acoes} />}>
        {!d ? <Carregando /> : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <SeloGravidade g={d.gravidade} /> <SeloSituacao s={d.situacao} />
              <span className="text-slate-500">Data: <b>{dataBr(d.data)}</b></span>
              <span className="text-slate-500">Conta: <b>{d.conta}</b></span>
            </div>
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="rounded-lg bg-blue-50 p-3"><div className="rotulo">Valor bancário</div><div className="text-lg font-bold">{moeda(d.valor_bancario)}</div></div>
              <div className="rounded-lg bg-slate-50 p-3"><div className="rotulo">Valor financeiro</div><div className="text-lg font-bold">{moeda(d.valor_financeiro)}</div></div>
              <div className={`rounded-lg p-3 ${Math.abs(d.diferenca ?? 0) >= 0.01 ? "bg-red-50" : "bg-green-50"}`}><div className="rotulo">Diferença</div><div className="text-lg font-bold">{moeda(d.diferenca)}</div></div>
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <TabelaLancamentos itens={d.bancarios} lado="banco" />
              <TabelaLancamentos itens={d.financeiros} lado="financeiro" />
            </div>

            <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">
              <h4 className="mb-1 font-semibold text-amber-900">📍 Onde está a divergência</h4>
              <p className="text-amber-900">{d.onde}</p>
            </div>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-4 text-sm">
                <h4 className="mb-1 font-semibold text-marca-900">💡 O que aconteceu (em linguagem simples)</h4>
                <p className="leading-relaxed">{d.explicacao}</p>
                <h4 className="mt-3 mb-1 font-semibold text-marca-900">🔎 Origem provável do problema</h4>
                <p>{d.origem}</p>
                <h4 className="mt-3 mb-1 font-semibold text-marca-900">Causas possíveis</h4>
                <ul className="ml-5 list-disc space-y-0.5">{d.causas_possiveis.map((c) => <li key={c}>{c}</li>)}</ul>
              </div>
              <div className="rounded-xl border border-green-200 bg-green-50 p-4 text-sm">
                <h4 className="mb-1 font-semibold text-green-900">✅ Procedimento recomendado</h4>
                <ol className="ml-5 list-decimal space-y-1 text-green-950">
                  {d.procedimento.split(/\s?\d\)\s/).filter((x) => x.trim()).map((p, i) => <li key={i}>{p.trim()}</li>)}
                </ol>
              </div>
            </div>
            {d.justificativa && <p className="rounded-lg bg-slate-100 px-3 py-2 text-sm"><b>Justificativa registrada:</b> {d.justificativa}</p>}
            {d.correspondencia && (
              <p className="text-xs text-slate-500">Critérios da correspondência sugerida: {d.correspondencia.criterios.join(" • ")}</p>
            )}

            <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-4">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <h4 className="flex items-center gap-2 font-semibold text-marca-900"><Bot className="h-5 w-5" />Explicação da IA (Gemini)</h4>
                <Botao variante="secundario" carregando={carregandoIa} onClick={pedirIa}>{ia || d.explicacao_ia ? "Explicar novamente" : "Pedir explicação à IA"}</Botao>
              </div>
              {ia ? <TextoIA texto={ia.texto} /> : d.explicacao_ia ? <TextoIA texto={d.explicacao_ia} /> : (
                <p className="text-sm text-slate-500">A IA analisa os dois lançamentos e explica, passo a passo, o que está errado e como corrigir. Ela não altera nenhum dado.</p>
              )}
            </div>
          </div>
        )}
      </Modal>
      {acoes.modalIgnorar}
    </>
  );
}

/** Modal para visualizar apenas o lançamento bancário ou financeiro, com os dados originais da planilha. */
export function VerLancamento({ div, lado, onFechar }: { div: Divergencia | null; lado: "banco" | "financeiro"; onFechar: () => void }) {
  const [d, setD] = useState<DivergenciaDetalhe | null>(null);
  useEffect(() => {
    setD(null);
    if (div) api<DivergenciaDetalhe>(`/api/divergencias/${div.id}`).then(setD);
  }, [div]);
  const itens = d ? (lado === "banco" ? d.bancarios : d.financeiros) : [];
  return (
    <Modal aberto={!!div} onFechar={onFechar} largura="max-w-2xl" titulo={`${lado === "banco" ? "Lançamento bancário" : "Lançamento financeiro"} • ${div?.codigo ?? ""}`}>
      {!d ? <Carregando /> : (
        <>
          <TabelaLancamentos itens={itens} lado={lado} />
          {itens.map((l) => (
            <div key={l.id} className="mt-3">
              <h4 className="mb-1 text-xs font-semibold text-slate-500 uppercase">Dados originais da linha {l.linha_origem}</h4>
              <table className="tabela rounded border border-slate-200"><tbody>
                {Object.entries(l.dados_originais).map(([k, v]) => <tr key={k}><td className="w-1/3 font-medium text-slate-500">{k}</td><td>{v ?? ""}</td></tr>)}
              </tbody></table>
            </div>
          ))}
        </>
      )}
    </Modal>
  );
}
