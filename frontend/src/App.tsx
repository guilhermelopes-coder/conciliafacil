import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { Carregando } from "./components/ui";
import Conciliacao from "./pages/Conciliacao";
import Configuracoes from "./pages/Configuracoes";
import Dashboard from "./pages/Dashboard";
import Divergencias from "./pages/Divergencias";
import Historico from "./pages/Historico";
import Importar from "./pages/Importar";
import Login from "./pages/Login";
import Relatorios from "./pages/Relatorios";

export default function App() {
  const { usuario, carregando } = useAuth();
  if (carregando) return <Carregando texto="Iniciando o ConciliaFácil..." />;
  if (!usuario) return <Login />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="importar" element={<Importar />} />
        <Route path="conciliacao" element={<Conciliacao />} />
        <Route path="conciliacao/:id" element={<Conciliacao />} />
        <Route path="divergencias" element={<Divergencias />} />
        <Route path="relatorios" element={<Relatorios />} />
        <Route path="historico" element={<Historico />} />
        <Route path="configuracoes" element={<Configuracoes />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
