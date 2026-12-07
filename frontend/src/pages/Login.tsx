import { useState } from "react";
import { Lock, Mail } from "lucide-react";
import { useAuth } from "../auth";
import { AlertaErro, Botao } from "../components/ui";

export default function Login() {
  const { entrar } = useAuth();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await entrar(email.trim(), senha);
    } catch (err: any) {
      setErro(err.message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-marca-950 via-marca-900 to-marca-800 p-4">
      <div className="w-full max-w-md">
        <div className="mb-6 flex flex-col items-center text-center text-white">
          <img src="/logo.svg" alt="" className="mb-3 h-14 w-14" />
          <h1 className="text-3xl font-bold">ConciliaFácil</h1>
          <p className="text-blue-200">Inteligência em Conciliação Bancária</p>
        </div>
        <form onSubmit={enviar} className="rounded-2xl bg-white p-6 shadow-2xl sm:p-8">
          <h2 className="mb-1 text-xl font-semibold text-marca-900">Entrar</h2>
          <p className="mb-5 text-sm text-slate-500">Use seu e-mail e senha cadastrados.</p>
          <AlertaErro>{erro}</AlertaErro>
          <label className="rotulo" htmlFor="email">E-mail</label>
          <div className="relative mb-4">
            <Mail className="absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <input id="email" type="email" required autoComplete="username" className="campo pl-9" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <label className="rotulo" htmlFor="senha">Senha</label>
          <div className="relative mb-6">
            <Lock className="absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <input id="senha" type="password" required autoComplete="current-password" className="campo pl-9" value={senha} onChange={(e) => setSenha(e.target.value)} />
          </div>
          <Botao type="submit" carregando={enviando} className="w-full py-2.5">Entrar</Botao>
        </form>
      </div>
    </div>
  );
}
