export type Perfil = "admin" | "analista" | "consulta";

export interface Usuario {
  id: number;
  nome: string;
  email: string;
  perfil: Perfil;
  ativo: boolean;
  permissoes: string[];
}

export interface Conta {
  id: number;
  empresa: string;
  banco: string;
  banco_id: number;
  agencia: string;
  numero: string;
  descricao: string | null;
  rotulo: string;
}

export interface Banco { id: number; codigo: string; nome: string }
export interface Empresa { id: number; nome: string; cnpj: string | null }

export interface Lancamento {
  id: number;
  data: string;
  descricao: string;
  documento: string | null;
  valor: number;
  saldo: number | null;
  linha_origem: number;
  arquivo_id: number;
  dados_originais: Record<string, string | null>;
}

export interface Divergencia {
  id: number;
  codigo: string;
  conciliacao_id: number;
  correspondencia_id: number | null;
  tipo: string;
  tipo_nome: string;
  gravidade: "alta" | "media" | "baixa";
  situacao: "pendente" | "resolvida" | "aprovada" | "ignorada";
  data: string | null;
  historico: string;
  valor_bancario: number | null;
  valor_financeiro: number | null;
  diferenca: number | null;
  origem: string;
  onde: string;
  explicacao: string;
  procedimento: string;
  causas_possiveis: string[];
  lancamentos_bancarios: number[];
  lancamentos_financeiros: number[];
  justificativa: string | null;
  explicacao_ia: string | null;
  conta: string | null;
  pode_aprovar: boolean;
}

export interface DivergenciaDetalhe extends Divergencia {
  bancarios: Lancamento[];
  financeiros: Lancamento[];
  correspondencia: Correspondencia | null;
}

export interface Correspondencia {
  id: number;
  nivel: "exata" | "provavel";
  situacao: "conciliada" | "pendente" | "aprovada" | "rejeitada";
  pontuacao: number;
  criterios: string[];
  bancarios: Lancamento[];
  financeiros: Lancamento[];
  divergencia?: Divergencia | null;
}

export interface Contadores {
  conciliados: number;
  pendentes: number;
  aguardando_aprovacao: number;
  divergencias_abertas: number;
  divergencias_total: number;
  percentual_conciliado: number;
}

export interface Conciliacao {
  id: number;
  conta_id: number;
  conta: string;
  periodo_inicio: string;
  periodo_fim: string;
  parametros: Record<string, any>;
  resumo: Record<string, any>;
  situacao: "ativa" | "substituida";
  resumo_ia: string | null;
  criado_em: string;
  contadores: Contadores;
}

export interface TipoDivergencia {
  codigo: string;
  nome: string;
  gravidade: string;
  resumo: string;
}
