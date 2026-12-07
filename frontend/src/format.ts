const fmtMoeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export const moeda = (v: number | null | undefined) => (v === null || v === undefined ? "—" : fmtMoeda.format(v));

export const dataBr = (iso: string | null | undefined) => {
  if (!iso) return "—";
  const [a, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${a}`;
};

export const dataHoraBr = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "—";

export const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${v.toLocaleString("pt-BR")}%`);

export const hojeIso = () => new Date().toISOString().slice(0, 10);

export function mesAnterior(): [string, string] {
  const h = new Date();
  const ini = new Date(h.getFullYear(), h.getMonth() - 1, 1);
  const fim = new Date(h.getFullYear(), h.getMonth(), 0);
  const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  return [iso(ini), iso(fim)];
}
