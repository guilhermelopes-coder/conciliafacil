import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, token } from "./api";
import type { Usuario } from "./types";

interface Ctx {
  usuario: Usuario | null;
  carregando: boolean;
  entrar: (email: string, senha: string) => Promise<void>;
  sair: () => void;
  pode: (permissao: string) => boolean;
}

const AuthCtx = createContext<Ctx>(null!);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    if (!token.get()) return setCarregando(false);
    api<Usuario>("/api/auth/me")
      .then(setUsuario)
      .catch(() => token.set(null))
      .finally(() => setCarregando(false));
  }, []);

  const sair = useCallback(() => {
    token.set(null);
    setUsuario(null);
  }, []);

  useEffect(() => {
    window.addEventListener("cf:sair", sair);
    return () => window.removeEventListener("cf:sair", sair);
  }, [sair]);

  const entrar = async (email: string, senha: string) => {
    const corpo = new URLSearchParams({ username: email, password: senha });
    const r = await api<{ access_token: string; usuario: Usuario }>("/api/auth/login", {
      method: "POST",
      body: corpo,
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    token.set(r.access_token);
    setUsuario(r.usuario);
  };

  const pode = (p: string) => !!usuario?.permissoes.includes(p);
  return <AuthCtx.Provider value={{ usuario, carregando, entrar, sair, pode }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
