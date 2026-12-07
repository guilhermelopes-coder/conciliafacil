import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { AlertTriangle, FileBarChart2, GitCompareArrows, History, LayoutDashboard, LogOut, Menu, Settings, Upload, X } from "lucide-react";
import { useAuth } from "../auth";

const MENU = [
  { para: "/", rotulo: "Dashboard", icone: LayoutDashboard },
  { para: "/importar", rotulo: "Importar planilhas", icone: Upload },
  { para: "/conciliacao", rotulo: "Conciliação bancária", icone: GitCompareArrows },
  { para: "/divergencias", rotulo: "Divergências", icone: AlertTriangle },
  { para: "/relatorios", rotulo: "Relatórios", icone: FileBarChart2 },
  { para: "/historico", rotulo: "Histórico", icone: History },
  { para: "/configuracoes", rotulo: "Configurações", icone: Settings },
];

const PERFIL: Record<string, string> = { admin: "Administrador", analista: "Analista", consulta: "Consulta" };

export default function Layout() {
  const { usuario, sair } = useAuth();
  const [aberto, setAberto] = useState(false);

  const menu = (
    <nav className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-5 py-5">
        <img src="/logo.svg" alt="" className="h-9 w-9" />
        <div>
          <div className="text-lg font-bold leading-tight text-white">ConciliaFácil</div>
          <div className="text-[11px] leading-tight text-blue-200">Inteligência em Conciliação Bancária</div>
        </div>
      </div>
      <ul className="flex-1 space-y-1 px-3">
        {MENU.map(({ para, rotulo, icone: Icone }, i) => (
          <li key={para}>
            <NavLink
              to={para}
              end={para === "/"}
              onClick={() => setAberto(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${isActive ? "bg-white/15 text-white" : "text-blue-100 hover:bg-white/10 hover:text-white"}`}
            >
              <span className="w-4 text-xs text-blue-300">{i + 1}.</span>
              <Icone className="h-4 w-4" /> {rotulo}
            </NavLink>
          </li>
        ))}
      </ul>
      <div className="border-t border-white/10 p-4">
        <div className="text-sm font-medium text-white">{usuario?.nome}</div>
        <div className="text-xs text-blue-200">{PERFIL[usuario?.perfil ?? ""]} • {usuario?.email}</div>
        <button onClick={sair} className="mt-3 flex items-center gap-2 text-sm text-blue-100 hover:text-white">
          <LogOut className="h-4 w-4" /> Sair
        </button>
      </div>
    </nav>
  );

  return (
    <div className="min-h-screen lg:flex">
      <aside className="hidden w-64 shrink-0 bg-marca-900 lg:fixed lg:inset-y-0 lg:block">{menu}</aside>
      {aberto && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setAberto(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-marca-900 shadow-xl">
            <button className="absolute top-4 right-3 text-blue-100" onClick={() => setAberto(false)} aria-label="Fechar menu"><X /></button>
            {menu}
          </aside>
        </div>
      )}
      <div className="min-w-0 flex-1 lg:pl-64">
        <header className="sticky top-0 z-30 flex items-center gap-3 bg-marca-900 px-4 py-3 text-white lg:hidden">
          <button onClick={() => setAberto(true)} aria-label="Abrir menu"><Menu /></button>
          <img src="/logo.svg" alt="" className="h-7 w-7" />
          <span className="font-semibold">ConciliaFácil</span>
        </header>
        <main className="mx-auto max-w-7xl p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
