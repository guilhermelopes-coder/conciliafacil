import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { CheckCircle2, Loader2, X, XCircle } from "lucide-react";

// ------------------------------------------------------------------ botões e cartões
type Variante = "primario" | "secundario" | "sucesso" | "perigo" | "aviso" | "fantasma";
const estilos: Record<Variante, string> = {
  primario: "bg-marca-800 text-white hover:bg-marca-900",
  secundario: "bg-white text-slate-700 border border-slate-300 hover:bg-slate-50",
  sucesso: "bg-green-600 text-white hover:bg-green-700",
  perigo: "bg-red-600 text-white hover:bg-red-700",
  aviso: "bg-amber-500 text-white hover:bg-amber-600",
  fantasma: "text-marca-800 hover:bg-blue-50",
};

export function Botao({ variante = "primario", carregando, children, className = "", ...p }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante; carregando?: boolean }) {
  return (
    <button
      {...p}
      disabled={p.disabled || carregando}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50 ${estilos[variante]} ${className}`}
    >
      {carregando && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
}

export function Cartao({ titulo, acoes, children, className = "" }: { titulo?: ReactNode; acoes?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {(titulo || acoes) && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
          <h2 className="font-semibold text-marca-900">{titulo}</h2>
          <div className="flex flex-wrap gap-2">{acoes}</div>
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Cabecalho({ titulo, subtitulo, acoes }: { titulo: string; subtitulo?: string; acoes?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold text-marca-900">{titulo}</h1>
        {subtitulo && <p className="mt-1 text-sm text-slate-500">{subtitulo}</p>}
      </div>
      <div className="flex flex-wrap gap-2">{acoes}</div>
    </div>
  );
}

export function Indicador({ rotulo, valor, detalhe, cor = "azul", icone }: {
  rotulo: string; valor: ReactNode; detalhe?: ReactNode; cor?: "azul" | "verde" | "amarelo" | "vermelho" | "cinza"; icone?: ReactNode;
}) {
  const cores = {
    azul: "border-l-marca-800", verde: "border-l-green-600", amarelo: "border-l-amber-500",
    vermelho: "border-l-red-600", cinza: "border-l-slate-400",
  };
  return (
    <div className={`rounded-xl border border-l-4 border-slate-200 bg-white p-4 shadow-sm ${cores[cor]}`}>
      <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-500">
        {rotulo} <span className="text-slate-400">{icone}</span>
      </div>
      <div className="mt-1 text-2xl font-bold text-slate-800">{valor}</div>
      {detalhe && <div className="mt-1 text-xs text-slate-500">{detalhe}</div>}
    </div>
  );
}

// ------------------------------------------------------------------ selos
export function Selo({ cor, children }: { cor: "verde" | "amarelo" | "vermelho" | "azul" | "cinza"; children: ReactNode }) {
  const c = {
    verde: "bg-green-100 text-green-800 ring-green-200", amarelo: "bg-amber-100 text-amber-800 ring-amber-200",
    vermelho: "bg-red-100 text-red-800 ring-red-200", azul: "bg-blue-100 text-marca-800 ring-blue-200",
    cinza: "bg-slate-100 text-slate-700 ring-slate-200",
  };
  return <span className={`inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${c[cor]}`}>{children}</span>;
}

export const SeloGravidade = ({ g }: { g: string }) =>
  g === "alta" ? <Selo cor="vermelho">Alta</Selo> : g === "media" ? <Selo cor="amarelo">Média</Selo> : <Selo cor="cinza">Baixa</Selo>;

export const SeloSituacao = ({ s }: { s: string }) => {
  const m: Record<string, [any, string]> = {
    pendente: ["vermelho", "Pendente"], resolvida: ["verde", "Resolvida"], aprovada: ["verde", "Aprovada"],
    ignorada: ["cinza", "Ignorada"], conciliada: ["verde", "Conciliada"], rejeitada: ["cinza", "Rejeitada"],
  };
  const [cor, txt] = m[s] ?? ["cinza", s];
  return <Selo cor={cor}>{txt}</Selo>;
};

export const SeloNivel = ({ n, s }: { n: string; s?: string }) =>
  n === "exata" ? <Selo cor="verde">Correspondência exata</Selo>
    : s === "aprovada" ? <Selo cor="verde">Provável • aprovada</Selo>
    : s === "rejeitada" ? <Selo cor="cinza">Provável • rejeitada</Selo>
    : <Selo cor="amarelo">Correspondência provável</Selo>;

// ------------------------------------------------------------------ modal
export function Modal({ aberto, titulo, onFechar, children, largura = "max-w-3xl", rodape }: {
  aberto: boolean; titulo: ReactNode; onFechar: () => void; children: ReactNode; largura?: string; rodape?: ReactNode;
}) {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onFechar();
    if (aberto) window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [aberto, onFechar]);
  if (!aberto) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-0 sm:items-center sm:p-4" onClick={onFechar}>
      <div className={`flex max-h-[95vh] w-full flex-col rounded-t-2xl bg-white shadow-xl sm:rounded-2xl ${largura}`} onClick={(e) => e.stopPropagation()} role="dialog">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
          <h3 className="text-lg font-semibold text-marca-900">{titulo}</h3>
          <button onClick={onFechar} className="rounded p-1 text-slate-500 hover:bg-slate-100" aria-label="Fechar"><X className="h-5 w-5" /></button>
        </div>
        <div className="overflow-y-auto px-5 py-4">{children}</div>
        {rodape && <div className="flex flex-wrap justify-end gap-2 border-t border-slate-200 px-5 py-3">{rodape}</div>}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------ estados
export const Carregando = ({ texto = "Carregando..." }: { texto?: string }) => (
  <div className="flex items-center justify-center gap-2 py-10 text-slate-500"><Loader2 className="h-5 w-5 animate-spin" /> {texto}</div>
);

export const Vazio = ({ children }: { children: ReactNode }) => (
  <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-8 text-center text-sm text-slate-500">{children}</div>
);

export const AlertaErro = ({ children }: { children: ReactNode }) =>
  children ? <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{children}</div> : null;

// ------------------------------------------------------------------ texto da IA (markdown simples)
export function TextoIA({ texto }: { texto: string }) {
  const blocos: ReactNode[] = [];
  let lista: { ordenada: boolean; itens: string[] } | null = null;
  const negrito = (t: string) =>
    t.split(/(\*\*[^*]+\*\*|_[^_]+_)/g).map((p, i) =>
      p.startsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong> : p.startsWith("_") && p.endsWith("_") && p.length > 2 ? <em key={i} className="text-slate-500">{p.slice(1, -1)}</em> : p);
  const fecharLista = () => {
    if (!lista) return;
    const L = lista;
    blocos.push(L.ordenada
      ? <ol key={blocos.length}>{L.itens.map((x, i) => <li key={i}>{negrito(x)}</li>)}</ol>
      : <ul key={blocos.length}>{L.itens.map((x, i) => <li key={i}>{negrito(x)}</li>)}</ul>);
    lista = null;
  };
  for (const bruta of texto.split("\n")) {
    const l = bruta.trim();
    const ul = /^[-*•]\s+(.*)/.exec(l);
    const ol = /^\d+[.)]\s+(.*)/.exec(l);
    if (ul || ol) {
      const ordenada = !!ol;
      if (!lista || lista.ordenada !== ordenada) { fecharLista(); lista = { ordenada, itens: [] }; }
      lista.itens.push((ul ?? ol)![1]);
      continue;
    }
    fecharLista();
    if (!l) continue;
    const titulo = /^#{1,4}\s+(.*)/.exec(l) ?? /^\*\*([^*]+)\*\*:?$/.exec(l);
    blocos.push(titulo ? <h4 key={blocos.length}>{titulo[1].replace(/\*\*/g, "")}</h4> : <p key={blocos.length}>{negrito(l)}</p>);
  }
  fecharLista();
  return <div className="texto-ia text-sm text-slate-700">{blocos}</div>;
}

// ------------------------------------------------------------------ notificações (toast)
type Toast = { id: number; tipo: "ok" | "erro"; texto: string };
const ToastCtx = createContext<(texto: string, tipo?: "ok" | "erro") => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [itens, setItens] = useState<Toast[]>([]);
  const avisar = useCallback((texto: string, tipo: "ok" | "erro" = "ok") => {
    const id = Date.now() + Math.random();
    setItens((x) => [...x, { id, tipo, texto }]);
    setTimeout(() => setItens((x) => x.filter((t) => t.id !== id)), tipo === "erro" ? 7000 : 4000);
  }, []);
  return (
    <ToastCtx.Provider value={avisar}>
      {children}
      <div className="fixed right-4 bottom-4 z-[60] flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2">
        {itens.map((t) => (
          <div key={t.id} className={`flex items-start gap-2 rounded-lg px-4 py-3 text-sm text-white shadow-lg ${t.tipo === "ok" ? "bg-green-700" : "bg-red-700"}`}>
            {t.tipo === "ok" ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0" />}
            <span>{t.texto}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export const useToast = () => useContext(ToastCtx);

// ------------------------------------------------------------------ hook de carregamento
export function useDados<T>(carregar: () => Promise<T>, deps: unknown[] = []) {
  const [dados, setDados] = useState<T | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const recarregar = useCallback(() => {
    setCarregando(true);
    setErro(null);
    return carregar()
      .then(setDados)
      .catch((e) => setErro(e.message))
      .finally(() => setCarregando(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { recarregar(); }, [recarregar]);
  return { dados, erro, carregando, recarregar, setDados };
}
