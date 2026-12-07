// Cliente HTTP da API. O token JWT fica no localStorage; a chave do Gemini NUNCA chega ao navegador.
const BASE = import.meta.env.VITE_API_URL ?? "";

export class ErroApi extends Error {
  status: number;
  dados: unknown;
  constructor(status: number, mensagem: string, dados?: unknown) {
    super(mensagem);
    this.status = status;
    this.dados = dados;
  }
}

export const token = {
  get: () => localStorage.getItem("cf_token"),
  set: (t: string | null) => (t ? localStorage.setItem("cf_token", t) : localStorage.removeItem("cf_token")),
};

function mensagemDe(dados: any, status: number): string {
  const d = dados?.detail;
  if (typeof d === "string") return d;
  if (d?.mensagem) return d.mensagem;
  if (Array.isArray(d)) return d.map((x: any) => x.msg).join("; ");
  if (status === 0) return "Não foi possível conectar ao servidor.";
  return `Erro ${status} ao comunicar com o servidor.`;
}

export async function api<T = any>(caminho: string, opcoes: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers = new Headers(opcoes.headers);
  const t = token.get();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  let body = opcoes.body;
  if (opcoes.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(opcoes.json);
  }
  let resp: Response;
  try {
    resp = await fetch(BASE + caminho, { ...opcoes, headers, body });
  } catch {
    throw new ErroApi(0, "Não foi possível conectar ao servidor. Verifique se o backend está em execução.");
  }
  if (resp.status === 401 && !caminho.includes("/auth/login")) {
    token.set(null);
    window.dispatchEvent(new Event("cf:sair"));
  }
  const tipo = resp.headers.get("content-type") ?? "";
  const dados = tipo.includes("application/json") ? await resp.json() : null;
  if (!resp.ok) throw new ErroApi(resp.status, mensagemDe(dados, resp.status), dados);
  return dados as T;
}

export function qs(params: Record<string, unknown>): string {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  });
  const s = p.toString();
  return s ? `?${s}` : "";
}

export async function baixar(caminho: string, nomePadrao: string) {
  const resp = await fetch(BASE + caminho, { headers: { Authorization: `Bearer ${token.get()}` } });
  if (!resp.ok) {
    const dados = await resp.json().catch(() => null);
    throw new ErroApi(resp.status, mensagemDe(dados, resp.status));
  }
  const nome = /filename="([^"]+)"/.exec(resp.headers.get("content-disposition") ?? "")?.[1] ?? nomePadrao;
  const url = URL.createObjectURL(await resp.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
