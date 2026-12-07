import { useState } from "react";
import { Bot, Trash2 } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth";
import { Botao, Cabecalho, Cartao, Selo, Vazio, useDados, useToast } from "../components/ui";
import type { Banco, Conta, Empresa, Usuario } from "../types";

type Aba = "contas" | "usuarios" | "modelos" | "parametros" | "conta";

export default function Configuracoes() {
  const { pode } = useAuth();
  const [aba, setAba] = useState<Aba>(pode("configurar") ? "contas" : "conta");
  const abas: [Aba, string, boolean][] = [
    ["contas", "Empresas e contas", pode("configurar")], ["usuarios", "Usuários e permissões", pode("usuarios")],
    ["modelos", "Modelos de importação", pode("importar")], ["parametros", "Parâmetros de conciliação", true], ["conta", "Minha conta", true],
  ];
  return (
    <>
      <Cabecalho titulo="Configurações" />
      <div className="mb-4 flex flex-wrap gap-1 border-b border-slate-200">
        {abas.filter(([, , ok]) => ok).map(([k, t]) => (
          <button key={k} onClick={() => setAba(k)} className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${aba === k ? "border-marca-800 text-marca-800" : "border-transparent text-slate-500"}`}>{t}</button>
        ))}
      </div>
      {aba === "contas" && <Contas />}
      {aba === "usuarios" && <Usuarios />}
      {aba === "modelos" && <Modelos />}
      {aba === "parametros" && <Parametros />}
      {aba === "conta" && <MinhaConta />}
    </>
  );
}

function useEnviar() {
  const avisar = useToast();
  return async (fn: () => Promise<unknown>, ok: string) => {
    try { await fn(); avisar(ok); return true; } catch (e: any) { avisar(e.message, "erro"); return false; }
  };
}

function Contas() {
  const enviar = useEnviar();
  const empresas = useDados(() => api<Empresa[]>("/api/empresas"), []);
  const bancos = useDados(() => api<Banco[]>("/api/bancos"), []);
  const contas = useDados(() => api<Conta[]>("/api/contas"), []);
  const [emp, setEmp] = useState({ nome: "", cnpj: "" });
  const [bco, setBco] = useState({ codigo: "", nome: "" });
  const [cta, setCta] = useState({ empresa_id: "", banco_id: "", agencia: "", numero: "", descricao: "" });

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <Cartao titulo="Contas bancárias" className="lg:col-span-2">
        {!contas.dados?.length ? <Vazio>Nenhuma conta cadastrada.</Vazio> : (
          <table className="tabela mb-4"><thead><tr><th>Empresa</th><th>Banco</th><th>Agência</th><th>Conta</th><th>Descrição</th></tr></thead>
            <tbody>{contas.dados.map((c) => <tr key={c.id}><td>{c.empresa}</td><td>{c.banco}</td><td>{c.agencia}</td><td>{c.numero}</td><td>{c.descricao}</td></tr>)}</tbody></table>
        )}
        <form className="grid grid-cols-1 gap-2 md:grid-cols-6" onSubmit={async (e) => {
          e.preventDefault();
          if (await enviar(() => api("/api/contas", { method: "POST", json: { ...cta, empresa_id: Number(cta.empresa_id), banco_id: Number(cta.banco_id) } }), "Conta cadastrada.")) {
            setCta({ ...cta, agencia: "", numero: "", descricao: "" }); contas.recarregar();
          }
        }}>
          <select required className="campo md:col-span-2" value={cta.empresa_id} onChange={(e) => setCta({ ...cta, empresa_id: e.target.value })}>
            <option value="">Empresa...</option>{empresas.dados?.map((x) => <option key={x.id} value={x.id}>{x.nome}</option>)}</select>
          <select required className="campo md:col-span-2" value={cta.banco_id} onChange={(e) => setCta({ ...cta, banco_id: e.target.value })}>
            <option value="">Banco...</option>{bancos.dados?.map((x) => <option key={x.id} value={x.id}>{x.codigo} – {x.nome}</option>)}</select>
          <input required className="campo" placeholder="Agência" value={cta.agencia} onChange={(e) => setCta({ ...cta, agencia: e.target.value })} />
          <input required className="campo" placeholder="Conta" value={cta.numero} onChange={(e) => setCta({ ...cta, numero: e.target.value })} />
          <input className="campo md:col-span-4" placeholder="Descrição (opcional)" value={cta.descricao} onChange={(e) => setCta({ ...cta, descricao: e.target.value })} />
          <Botao type="submit" className="md:col-span-2">Adicionar conta</Botao>
        </form>
      </Cartao>
      <div className="space-y-4">
        <Cartao titulo="Empresas">
          <ul className="mb-3 space-y-1 text-sm">{empresas.dados?.map((x) => <li key={x.id}>{x.nome} <span className="text-slate-400">{x.cnpj}</span></li>)}</ul>
          <form className="space-y-2" onSubmit={async (e) => {
            e.preventDefault();
            if (await enviar(() => api("/api/empresas", { method: "POST", json: { nome: emp.nome, cnpj: emp.cnpj || null } }), "Empresa cadastrada.")) { setEmp({ nome: "", cnpj: "" }); empresas.recarregar(); }
          }}>
            <input required className="campo" placeholder="Nome da empresa" value={emp.nome} onChange={(e) => setEmp({ ...emp, nome: e.target.value })} />
            <input className="campo" placeholder="CNPJ (opcional)" value={emp.cnpj} onChange={(e) => setEmp({ ...emp, cnpj: e.target.value })} />
            <Botao type="submit" variante="secundario" className="w-full">Adicionar empresa</Botao>
          </form>
        </Cartao>
        <Cartao titulo="Bancos">
          <p className="mb-2 text-xs text-slate-500">{bancos.dados?.length} bancos cadastrados. Adicione outro se precisar:</p>
          <form className="flex gap-2" onSubmit={async (e) => {
            e.preventDefault();
            if (await enviar(() => api("/api/bancos", { method: "POST", json: bco }), "Banco cadastrado.")) { setBco({ codigo: "", nome: "" }); bancos.recarregar(); }
          }}>
            <input required className="campo w-20" placeholder="Cód." value={bco.codigo} onChange={(e) => setBco({ ...bco, codigo: e.target.value })} />
            <input required className="campo" placeholder="Nome" value={bco.nome} onChange={(e) => setBco({ ...bco, nome: e.target.value })} />
            <Botao type="submit" variante="secundario">+</Botao>
          </form>
        </Cartao>
      </div>
    </div>
  );
}

const PERFIS = { admin: "Administrador (tudo)", analista: "Analista (importa, concilia e trata)", consulta: "Consulta (somente leitura)" };

function Usuarios() {
  const enviar = useEnviar();
  const { usuario } = useAuth();
  const lista = useDados(() => api<Usuario[]>("/api/usuarios"), []);
  const [novo, setNovo] = useState({ nome: "", email: "", senha: "", perfil: "analista" });
  const alterar = (u: Usuario, dados: Partial<Usuario>) => enviar(() => api(`/api/usuarios/${u.id}`, { method: "PATCH", json: dados }), "Usuário atualizado.").then(() => lista.recarregar());
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <Cartao titulo="Usuários" className="lg:col-span-2">
        <div className="overflow-x-auto">
          <table className="tabela"><thead><tr><th>Nome</th><th>E-mail</th><th>Perfil</th><th>Situação</th></tr></thead>
            <tbody>{lista.dados?.map((u) => (
              <tr key={u.id}>
                <td>{u.nome}</td><td>{u.email}</td>
                <td><select className="campo py-1" disabled={u.id === usuario?.id} value={u.perfil} onChange={(e) => alterar(u, { perfil: e.target.value as any })}>
                  {Object.entries(PERFIS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
                <td>{u.id === usuario?.id ? <Selo cor="azul">Você</Selo> : (
                  <button onClick={() => alterar(u, { ativo: !u.ativo })}>{u.ativo ? <Selo cor="verde">Ativo</Selo> : <Selo cor="cinza">Inativo</Selo>}</button>)}</td>
              </tr>
            ))}</tbody></table>
        </div>
      </Cartao>
      <Cartao titulo="Novo usuário">
        <form className="space-y-2" onSubmit={async (e) => {
          e.preventDefault();
          if (await enviar(() => api("/api/usuarios", { method: "POST", json: novo }), "Usuário criado.")) { setNovo({ nome: "", email: "", senha: "", perfil: "analista" }); lista.recarregar(); }
        }}>
          <input required className="campo" placeholder="Nome" value={novo.nome} onChange={(e) => setNovo({ ...novo, nome: e.target.value })} />
          <input required type="email" className="campo" placeholder="E-mail" value={novo.email} onChange={(e) => setNovo({ ...novo, email: e.target.value })} />
          <input required type="password" minLength={8} className="campo" placeholder="Senha inicial (mín. 8, letras e números)" value={novo.senha} onChange={(e) => setNovo({ ...novo, senha: e.target.value })} />
          <select className="campo" value={novo.perfil} onChange={(e) => setNovo({ ...novo, perfil: e.target.value })}>
            {Object.entries(PERFIS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          <Botao type="submit" className="w-full">Criar usuário</Botao>
        </form>
      </Cartao>
    </div>
  );
}

function Modelos() {
  const enviar = useEnviar();
  const lista = useDados(() => api<any[]>("/api/modelos-importacao"), []);
  return (
    <Cartao titulo="Modelos de importação salvos">
      <p className="mb-3 text-sm text-slate-500">Modelos são criados na tela "Importar planilhas", depois de mapear as colunas de um arquivo.</p>
      {!lista.dados?.length ? <Vazio>Nenhum modelo salvo.</Vazio> : (
        <table className="tabela"><thead><tr><th>Nome</th><th>Tipo</th><th>Mapeamento</th><th></th></tr></thead>
          <tbody>{lista.dados.map((m) => (
            <tr key={m.id}>
              <td className="font-medium">{m.nome}</td><td>{m.tipo === "banco" ? "Extrato bancário" : "Planilha financeira"}</td>
              <td className="text-xs text-slate-600">{Object.entries(m.mapeamento).filter(([, v]) => v).map(([k, v]) => `${k} ← "${v}"`).join(" • ")}</td>
              <td><button className="text-slate-400 hover:text-red-600" onClick={() => confirm("Excluir este modelo?") && enviar(() => api(`/api/modelos-importacao/${m.id}`, { method: "DELETE" }), "Modelo excluído.").then(() => lista.recarregar())}><Trash2 className="h-4 w-4" /></button></td>
            </tr>
          ))}</tbody></table>
      )}
    </Cartao>
  );
}

function Parametros() {
  const avisar = useToast();
  const ia = useDados(() => api<{ configurada: boolean; modelo: string }>("/api/ia/status"), []);
  const [p, setP] = useState(() => ({ tolerancia_dias: 3, tolerancia_valor: 0, similaridade_minima: 0.55, limite_parcial: 0.9, max_itens_agrupamento: 6, ...JSON.parse(localStorage.getItem("cf_parametros") ?? "{}") }));
  const campo = (k: string, rotulo: string, ajuda: string, passo = "1") => (
    <div><label className="rotulo">{rotulo}</label><input type="number" step={passo} className="campo" value={p[k]} onChange={(e) => setP({ ...p, [k]: Number(e.target.value) })} /><p className="mt-0.5 text-xs text-slate-400">{ajuda}</p></div>
  );
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <Cartao titulo="Parâmetros padrão da conciliação" className="lg:col-span-2">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {campo("tolerancia_dias", "Tolerância de datas (dias)", "Diferença máxima de dias para sugerir uma correspondência provável.")}
          {campo("tolerancia_valor", "Tolerância de valor (R$)", "Diferenças até este valor são sugeridas como prováveis (ex.: centavos).", "0.01")}
          {campo("similaridade_minima", "Similaridade mínima de históricos (0 a 1)", "Quanto maior, mais parecidos os históricos precisam ser.", "0.05")}
          {campo("limite_parcial", "Limite para pagamento parcial (0 a 1)", "0,90 = banco com até 90% do valor do financeiro é tratado como parcial.", "0.05")}
          {campo("max_itens_agrupamento", "Máximo de lançamentos em um agrupamento", "Para detectar pagamentos agrupados (lote).")}
        </div>
        <Botao className="mt-4" onClick={() => { localStorage.setItem("cf_parametros", JSON.stringify(p)); avisar("Parâmetros salvos neste navegador."); }}>Salvar parâmetros</Botao>
      </Cartao>
      <Cartao titulo={<span className="flex items-center gap-2"><Bot className="h-5 w-5" />Inteligência artificial</span>}>
        {ia.dados && (ia.dados.configurada
          ? <p className="text-sm"><Selo cor="verde">Gemini ativo</Selo><br /><span className="text-slate-500">Modelo: {ia.dados.modelo}</span></p>
          : <p className="text-sm"><Selo cor="amarelo">Gemini não configurado</Selo><br /><span className="text-slate-500">Defina a variável <code>GEMINI_API_KEY</code> no arquivo <code>.env</code> do servidor. A chave nunca é enviada ao navegador. Sem ela, o sistema usa as explicações do motor.</span></p>)}
      </Cartao>
    </div>
  );
}

function MinhaConta() {
  const enviar = useEnviar();
  const [s, setS] = useState({ senha_atual: "", nova_senha: "" });
  return (
    <Cartao titulo="Trocar senha" className="max-w-md">
      <form className="space-y-2" onSubmit={async (e) => {
        e.preventDefault();
        if (await enviar(() => api("/api/auth/trocar-senha", { method: "POST", json: s }), "Senha alterada.")) setS({ senha_atual: "", nova_senha: "" });
      }}>
        <input required type="password" className="campo" placeholder="Senha atual" value={s.senha_atual} onChange={(e) => setS({ ...s, senha_atual: e.target.value })} />
        <input required type="password" minLength={8} className="campo" placeholder="Nova senha (mín. 8, letras e números)" value={s.nova_senha} onChange={(e) => setS({ ...s, nova_senha: e.target.value })} />
        <Botao type="submit">Alterar senha</Botao>
      </form>
    </Cartao>
  );
}
