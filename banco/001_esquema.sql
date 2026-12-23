-- Banco dos clientes. Cada "-- passo" é um comando (a Data API aceita um por vez).
-- Toda tabela de cliente tem empresa_id e regra de linha: sem usuário válido, nada aparece.
-- passo
CREATE SCHEMA IF NOT EXISTS izap
-- passo
CREATE TABLE izap.empresa (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nome text NOT NULL CHECK (length(nome) BETWEEN 1 AND 200),
  setor text NOT NULL DEFAULT '',
  regime text NOT NULL CHECK (regime IN ('simples_tradicional', 'simples_hibrido', 'lucro_presumido', 'lucro_real')),
  saldo_inicial numeric(14,2) NOT NULL DEFAULT 0,
  compras_pct numeric(5,4) NOT NULL DEFAULT 0 CHECK (compras_pct BETWEEN 0 AND 1),
  aliquota numeric(6,5) NOT NULL DEFAULT 0 CHECK (aliquota BETWEEN 0 AND 1),
  data_referencia date,                         -- vazio = hoje; preenchido só na demonstração
  demonstracao boolean NOT NULL DEFAULT false,  -- marca dados fictícios nas respostas
  criado_em timestamptz NOT NULL DEFAULT now()
)
-- passo
CREATE TABLE izap.acesso (                      -- quem do login (Cognito) enxerga qual empresa
  usuario text PRIMARY KEY,
  empresa_id uuid NOT NULL REFERENCES izap.empresa ON DELETE CASCADE,
  criado_em timestamptz NOT NULL DEFAULT now()
)
-- passo
CREATE TABLE izap.comprador (                   -- cliente do lojista; dado pessoal quando tipo = PF
  id bigint GENERATED ALWAYS AS IDENTITY,
  empresa_id uuid NOT NULL REFERENCES izap.empresa ON DELETE CASCADE,
  nome text NOT NULL CHECK (length(nome) BETWEEN 1 AND 200),
  tipo text NOT NULL CHECK (tipo IN ('PF', 'PJ')),
  PRIMARY KEY (empresa_id, id),
  UNIQUE (empresa_id, nome, tipo)
)
-- passo
CREATE TABLE izap.venda (
  empresa_id uuid NOT NULL REFERENCES izap.empresa ON DELETE CASCADE,
  codigo text NOT NULL,
  comprador_id bigint NOT NULL,
  data date NOT NULL,
  valor numeric(14,2) NOT NULL CHECK (valor > 0),
  meio text NOT NULL CHECK (meio IN ('Pix', 'Boleto', 'Cartão')),
  vencimento date NOT NULL,
  pago_em date,
  mensagem text NOT NULL DEFAULT '' CHECK (length(mensagem) <= 1000),
  PRIMARY KEY (empresa_id, codigo),
  FOREIGN KEY (empresa_id, comprador_id) REFERENCES izap.comprador (empresa_id, id),  -- impede misturar empresas
  CHECK (vencimento >= data AND (pago_em IS NULL OR pago_em >= data))
)
-- passo
CREATE INDEX venda_por_data ON izap.venda (empresa_id, data)
-- passo
CREATE INDEX venda_em_aberto ON izap.venda (empresa_id, vencimento) WHERE pago_em IS NULL
-- passo
CREATE TABLE izap.conta_a_pagar (
  id bigint GENERATED ALWAYS AS IDENTITY,
  empresa_id uuid NOT NULL REFERENCES izap.empresa ON DELETE CASCADE,
  descricao text NOT NULL CHECK (length(descricao) BETWEEN 1 AND 200),
  vencimento date NOT NULL,
  valor numeric(14,2) NOT NULL CHECK (valor > 0),
  PRIMARY KEY (empresa_id, id)
)
-- passo
CREATE INDEX conta_por_vencimento ON izap.conta_a_pagar (empresa_id, vencimento)
-- passo
CREATE FUNCTION izap.empresa_atual() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS
  $$ SELECT empresa_id FROM izap.acesso WHERE usuario = current_setting('izap.usuario', true) $$
-- passo
ALTER TABLE izap.empresa ENABLE ROW LEVEL SECURITY
-- passo
ALTER TABLE izap.acesso ENABLE ROW LEVEL SECURITY
-- passo
ALTER TABLE izap.comprador ENABLE ROW LEVEL SECURITY
-- passo
ALTER TABLE izap.venda ENABLE ROW LEVEL SECURITY
-- passo
ALTER TABLE izap.conta_a_pagar ENABLE ROW LEVEL SECURITY
-- passo
CREATE POLICY da_empresa ON izap.empresa FOR SELECT TO izap_app USING (id = (SELECT izap.empresa_atual()))
-- passo
CREATE POLICY da_empresa ON izap.comprador FOR SELECT TO izap_app USING (empresa_id = (SELECT izap.empresa_atual()))
-- passo
CREATE POLICY da_empresa ON izap.venda FOR SELECT TO izap_app USING (empresa_id = (SELECT izap.empresa_atual()))
-- passo
CREATE POLICY da_empresa ON izap.conta_a_pagar FOR SELECT TO izap_app USING (empresa_id = (SELECT izap.empresa_atual()))
-- passo
REVOKE ALL ON FUNCTION izap.empresa_atual() FROM PUBLIC
-- passo
GRANT USAGE ON SCHEMA izap TO izap_app
-- passo
GRANT EXECUTE ON FUNCTION izap.empresa_atual() TO izap_app
-- passo
GRANT SELECT ON izap.empresa, izap.comprador, izap.venda, izap.conta_a_pagar TO izap_app
