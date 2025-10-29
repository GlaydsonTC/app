# Arquivo: utils/db_utils.py
import sqlite3
import streamlit as st
import os
import pandas as pd
from datetime import datetime
import re # Import regex for parsing later if needed here

# --- Configurações ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) # Raiz do projeto (matriz_conexao)
DATA_DIR = os.path.join(BASE_DIR, "data")
DATABASE_NAME = os.path.join(DATA_DIR, "matriz_aderencia.db")
DEFAULT_USER = "F0000001"

# Garante que o diretório 'data' exista
os.makedirs(DATA_DIR, exist_ok=True)

# --- Funções Básicas de Conexão e Execução ---
# @st.cache_resource
def get_connection():
    """Retorna uma conexão com o banco de dados SQLite."""
    try:
        conn = sqlite3.connect(DATABASE_NAME)
        conn.row_factory = sqlite3.Row # Retorna resultados como dicionários
        return conn
    except sqlite3.Error as e:
        st.error(f"Erro ao conectar ao banco de dados: {e}")
        return None

def execute_query(query, params=(), fetch_one=False, fetch_all=False, commit=False):
    """
    Executa uma query SQL genérica.
    Retorna: rowcount (UPDATE/DELETE com commit),
             lastrowid (INSERT com commit),
             uma linha (fetchone),
             todas as linhas (fetchall),
             ou None.
    """
    conn = get_connection()
    if conn is None:
        return None
    cursor = conn.cursor()
    try:
        cursor.execute(query, params)
        if commit:
            conn.commit()
            # CORREÇÃO: Retorna rowcount para UPDATE/DELETE e lastrowid para INSERT
            query_upper = query.strip().upper()
            if query_upper.startswith("INSERT"):
                return cursor.lastrowid
            else:
                return cursor.rowcount # Retorna o número de linhas afetadas
        elif fetch_one:
            return cursor.fetchone()
        elif fetch_all:
            return cursor.fetchall()
        else:
            return None
    except sqlite3.Error as e:
        st.error(f"Erro no banco de dados ao executar query: {e}\nQuery: {query[:200]}...") # Log mais detalhado
        try:
            conn.rollback()
        except sqlite3.Error as rb_e:
             st.error(f"Erro durante o rollback: {rb_e}")
        return None # Retorna None em caso de erro
    finally:
        conn.close()

def get_current_timestamp():
    """Retorna o timestamp atual formatado para SQLite."""
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

# --- Funções de Criação das Tabelas ---
def create_tables():
    """Cria todas as tabelas no banco de dados se não existirem."""
    print(f"Tentando criar/verificar tabelas em: {DATABASE_NAME}")
    
    # Comandos de criação de tabela (SEM constraints UNIQUE de status)
    table_commands = [
        """
        CREATE TABLE IF NOT EXISTS multipliers (
            multiplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_category TEXT NOT NULL, -- 'Direcionador' ou 'Capacidade'
            item_fk_id INTEGER NOT NULL, -- FK para direcionador_id ou capacidade_id
            multiplier_value REAL NOT NULL DEFAULT 1.0,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON'
            -- FOREIGN KEYs omitidas para flexibilidade, integridade garantida pela aplicação
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS kpis (
            kpi_id INTEGER PRIMARY KEY AUTOINCREMENT,
            indicador TEXT NOT NULL,
            conceito TEXT,
            polaridade TEXT,
            descricao_composicao TEXT,
            status_analise TEXT,
            qualidade_escrita_score INTEGER,
            qualidade_escrita_justificativa TEXT,
            tema_sugerido TEXT,
            tema_gestor TEXT,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON'
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS ues (
            ue_id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_ue TEXT NOT NULL, -- Removido UNIQUE daqui
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON'
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS direcionadores (
            direcionador_id INTEGER PRIMARY KEY AUTOINCREMENT,
            mercado TEXT,
            direcionador_texto TEXT NOT NULL,
            is_priorizado INTEGER DEFAULT 0, -- Adicionado 'is_priorizado' que faltava na v2
            prioridade INTEGER,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON'
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS capacidades (
            capacidade_id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_capacidade TEXT NOT NULL, -- Removido UNIQUE daqui
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON'
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS pd_kpis (
            pd_kpi_id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome_pd_kpi TEXT NOT NULL, -- Removido UNIQUE daqui
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON'
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS kpi_alignments (
            alignment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            kpi_id INTEGER NOT NULL,
            alignment_type TEXT NOT NULL, -- 'Direcionador', 'Capacidade', 'PD', 'Responsabilidade'
            target_id INTEGER NOT NULL, -- FK para direcionador_id, capacidade_id, pd_kpi_id, ou ue_id
            target_name TEXT NOT NULL,
            score INTEGER,
            confianca INTEGER,
            justificativa TEXT,
            responsabilidade_texto TEXT,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON',
            FOREIGN KEY (kpi_id) REFERENCES kpis (kpi_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS ue_kpi_recommendations (
            recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ue_id INTEGER NOT NULL,
            kpi_id INTEGER NOT NULL,
            initial_recommendation INTEGER DEFAULT 0,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON',
            FOREIGN KEY (ue_id) REFERENCES ues (ue_id),
            FOREIGN KEY (kpi_id) REFERENCES kpis (kpi_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS quadrant_lines (
            line_id INTEGER PRIMARY KEY AUTOINCREMENT,
            axis TEXT NOT NULL, -- 'X', 'Y'
            value REAL NOT NULL,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON'
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS simulations (
            simulation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ue_id INTEGER NOT NULL,
            simulation_name TEXT,
            is_final INTEGER DEFAULT 0,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON',
            FOREIGN KEY (ue_id) REFERENCES ues (ue_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS simulation_kpis (
            sim_kpi_id INTEGER PRIMARY KEY AUTOINCREMENT,
            simulation_id INTEGER NOT NULL,
            kpi_id INTEGER NOT NULL,
            is_selected INTEGER NOT NULL,
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON',
            FOREIGN KEY (simulation_id) REFERENCES simulations (simulation_id),
            FOREIGN KEY (kpi_id) REFERENCES kpis (kpi_id),
            UNIQUE(simulation_id, kpi_id)
        );
        """,
        """
        CREATE TABLE IF NOT EXISTS ue_capability_adherence (
            adherence_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ue_id INTEGER NOT NULL,
            capacidade_id INTEGER NOT NULL,
            adherence_score REAL NOT NULL DEFAULT 0.0, -- Valor BRUTO da coluna ADERÊNCIA do XLSX
            adherence_ajustado REAL NOT NULL DEFAULT 0.0, -- Valor normalizado (score / max(score))
            created_at TEXT,
            updated_at TEXT,
            updated_by TEXT,
            status TEXT DEFAULT 'ON',
            FOREIGN KEY (ue_id) REFERENCES ues (ue_id),
            FOREIGN KEY (capacidade_id) REFERENCES capacidades (capacidade_id)
        );
        """
    ]
    
    # Comandos de ÍNDICE (A SOLUÇÃO CORRETA)
    # Cria índices únicos PARCIAIS (apenas onde status='ON')
    index_commands = [
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_multiplier ON multipliers(item_category, item_fk_id) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_kpi ON kpis(indicador) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_ue ON ues(nome_ue) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_direcionador ON direcionadores(direcionador_texto, mercado) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_capacidade ON capacidades(nome_capacidade) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_pdkpi ON pd_kpis(nome_pd_kpi) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_alignment ON kpi_alignments(kpi_id, alignment_type, target_id) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_recommendation ON ue_kpi_recommendations(ue_id, kpi_id) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_quadrant_line ON quadrant_lines(axis) WHERE status = 'ON'",
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_active_adherence ON ue_capability_adherence(ue_id, capacidade_id) WHERE status = 'ON'"
    ]

    conn = get_connection()
    if conn is None:
        print("Falha ao obter conexão com o banco de dados.")
        return False
    cursor = conn.cursor()
    try:
        # Executa criação das tabelas
        for command in table_commands:
            cursor.execute(command)
        
        # Executa criação dos índices
        for command in index_commands:
            cursor.execute(command)
            
        conn.commit()
        print("Tabelas e índices parciais criados/verificados com sucesso.")
        return True
    except sqlite3.Error as e:
        print(f"Erro ao criar tabelas ou índices: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

# --- Funções CRUD Genéricas com Auditoria ---

def _deactivate_record(table_name, record_id_col, record_id, user=DEFAULT_USER):
    """Função interna para marcar um registro como 'OFF'."""
    timestamp = get_current_timestamp()
    query = f"UPDATE {table_name} SET status = 'OFF', updated_at = ?, updated_by = ? WHERE {record_id_col} = ? AND status = 'ON'"
    return execute_query(query, (timestamp, user, record_id), commit=True)

def add_record(table_name, data_dict, user=DEFAULT_USER):
    """Adiciona um novo registro a uma tabela, incluindo campos de auditoria."""
    timestamp = get_current_timestamp()
    data_dict['created_at'] = timestamp
    data_dict['updated_at'] = timestamp
    data_dict['updated_by'] = user
    data_dict['status'] = 'ON'

    columns = ', '.join(data_dict.keys())
    placeholders = ', '.join(['?'] * len(data_dict))
    values = tuple(data_dict.values())

    query = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
    return execute_query(query, values, commit=True)

def update_record(table_name, record_id_col, record_id, update_data_dict, user=DEFAULT_USER):
    """Atualiza um registro: desativa o antigo e cria um novo."""
    # 1. Buscar o registro original ATIVO para copiar campos imutáveis (como created_at)
    query_select = f"SELECT * FROM {table_name} WHERE {record_id_col} = ? AND status = 'ON'"
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(query_select, (record_id,))
    original_record = cursor.fetchone()
    conn.close()

    if not original_record:
        st.error(f"Registro ativo não encontrado para {record_id_col}={record_id} na tabela {table_name}.")
        return None

    # 2. Desativar o registro original
    deactivate_success = _deactivate_record(table_name, record_id_col, record_id, user)
    if not deactivate_success:
         st.error(f"Falha ao desativar registro antigo {record_id_col}={record_id} na tabela {table_name}.")
         return None # Impede a criação do novo registro se a desativação falhar

    # 3. Preparar e inserir o novo registro ATIVO
    new_record_data = dict(original_record) # Copia todos os campos do original
    new_record_data.update(update_data_dict) # Sobrescreve com os dados atualizados

    # Remove o ID original para permitir autoincremento ou nova inserção
    #del new_record_data[record_id_col] # Comentado - Se o ID for lógico, não deve ser removido

    # Atualiza campos de auditoria e status
    timestamp = get_current_timestamp()
    new_record_data['updated_at'] = timestamp
    new_record_data['updated_by'] = user
    new_record_data['status'] = 'ON'
    # Manter o 'created_at' original
    # Remover o ID primário se for autoincremento (assumindo que é para a maioria)
    if record_id_col.endswith('_id') and record_id_col != 'kpi_id' and record_id_col != 'ue_id': # Ajustar conforme necessidade
        if record_id_col in new_record_data:
            del new_record_data[record_id_col]


    columns = ', '.join(new_record_data.keys())
    placeholders = ', '.join(['?'] * len(new_record_data))
    values = tuple(new_record_data.values())

    query_insert = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
    new_id = execute_query(query_insert, values, commit=True)
    return new_id


# --- Funções Específicas (Exemplos - Expandir conforme necessário) ---

@st.cache_data(ttl=600) # Cache por 10 minutos
def get_active_ues_df():
    """Busca UEs ativas e retorna como DataFrame."""
    query = "SELECT ue_id, nome_ue FROM ues WHERE status = 'ON' ORDER BY nome_ue"
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            return df
        except Exception as e:
            st.error(f"Erro ao buscar UEs: {e}")
            return pd.DataFrame(columns=['ue_id', 'nome_ue'])
        finally:
            conn.close()
    return pd.DataFrame(columns=['ue_id', 'nome_ue'])

@st.cache_data(ttl=600)
def get_active_multipliers_df():
    """Busca Multiplicadores ativos e retorna como DataFrame."""
    query = "SELECT multiplier_id, item_category, multiplier_value FROM multipliers WHERE status = 'ON' ORDER BY item_category"
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            # Renomear colunas para exibição amigável no data_editor
            df = df.rename(columns={'multiplier_id': 'ID', 'item_category': 'Tipo Item', 'multiplier_value': 'Valor Multiplicador'})
            return df
        except Exception as e:
            st.error(f"Erro ao buscar Multiplicadores: {e}")
            return pd.DataFrame(columns=['ID', 'Tipo Item', 'Valor Multiplicador'])
        finally:
            conn.close()
    return pd.DataFrame(columns=['ID', 'Tipo Item', 'Valor Multiplicador'])

@st.cache_data(ttl=600)
def get_active_quadrant_lines_df():
    """Busca Linhas dos Quadrantes ativas e retorna como DataFrame."""
    query = "SELECT line_id, axis, value FROM quadrant_lines WHERE status = 'ON' ORDER BY axis"
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            df = df.rename(columns={'line_id': 'ID', 'axis': 'Eixo', 'value': 'Valor'})
            return df
        except Exception as e:
            st.error(f"Erro ao buscar Linhas dos Quadrantes: {e}")
            return pd.DataFrame(columns=['ID', 'Eixo', 'Valor'])
        finally:
            conn.close()
    return pd.DataFrame(columns=['ID', 'Eixo', 'Valor'])

@st.cache_data(ttl=600)
def get_active_kpis_df():
    """Busca KPIs ativos e retorna como DataFrame."""
    query = "SELECT kpi_id, indicador, conceito, tema_gestor FROM kpis WHERE status = 'ON' ORDER BY indicador"
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            return df
        except Exception as e:
            st.error(f"Erro ao buscar KPIs: {e}")
            return pd.DataFrame(columns=['kpi_id', 'indicador', 'conceito', 'tema_gestor'])
        finally:
            conn.close()
    return pd.DataFrame(columns=['kpi_id', 'indicador', 'conceito', 'tema_gestor'])

# Adicionar estas funções em db_utils.py
@st.cache_data(ttl=600)
def get_active_direcionador_multipliers_df():
    """Busca direcionadores ativos com seus multiplicadores e status priorizado."""
    query = """
    SELECT
        d.direcionador_id,
        d.mercado,
        d.direcionador_texto,
        d.is_priorizado, 
        COALESCE(m.multiplier_value, 1.0) AS multiplier_value,
        m.multiplier_id
    FROM direcionadores d
    LEFT JOIN multipliers m ON d.direcionador_id = m.item_fk_id
                           AND m.item_category = 'Direcionador'
                           AND m.status = 'ON'
    WHERE d.status = 'ON'
    ORDER BY d.mercado, d.direcionador_texto;
    """
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            df['display_name'] = df['mercado'] + ': ' + df['direcionador_texto']
            df = df.rename(columns={
                'multiplier_value': 'Valor Multiplicador',
                'is_priorizado': 'Priorizado' # <<<<<< GARANTA QUE O RENOMEAR ESTÁ CORRETO
            })
            df['Priorizado'] = df['Priorizado'].astype(bool)
            # <<<<<< GARANTA QUE 'Priorizado' ESTÁ INCLUÍDO NO RETURN >>>>>
            return df[['direcionador_id', 'display_name', 'Valor Multiplicador', 'Priorizado', 'multiplier_id']]
        except Exception as e:
            print(f"Erro ao buscar multiplicadores de direcionadores: {e}")
            if 'st' in globals(): st.error(f"Erro ao buscar multiplicadores de direcionadores: {e}")
            # Retorna DF vazio com todas as colunas esperadas em caso de erro
            return pd.DataFrame(columns=['direcionador_id', 'display_name', 'Valor Multiplicador', 'Priorizado', 'multiplier_id'])
        finally:
            conn.close()
    # Retorna DF vazio com todas as colunas esperadas se conexão falhar
    return pd.DataFrame(columns=['direcionador_id', 'display_name', 'Valor Multiplicador', 'Priorizado', 'multiplier_id'])

@st.cache_data(ttl=600)
def get_active_capacidade_multipliers_df():
    """Busca capacidades ativas com seus multiplicadores atuais."""
    query = """
    SELECT
        c.capacidade_id,
        c.nome_capacidade,
        COALESCE(m.multiplier_value, 1.0) AS multiplier_value,
        m.multiplier_id
    FROM capacidades c
    LEFT JOIN multipliers m ON c.capacidade_id = m.item_fk_id
                           AND m.item_category = 'Capacidade'
                           AND m.status = 'ON'
    WHERE c.status = 'ON'
    ORDER BY c.nome_capacidade;
    """
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            # Renomear colunas
            df = df.rename(columns={'nome_capacidade': 'display_name', 'multiplier_value': 'Valor Multiplicador'})
            return df[['capacidade_id', 'display_name', 'Valor Multiplicador', 'multiplier_id']]
        except Exception as e:
            st.error(f"Erro ao buscar multiplicadores de capacidades: {e}")
            return pd.DataFrame(columns=['capacidade_id', 'display_name', 'Valor Multiplicador', 'multiplier_id'])
        finally:
            conn.close()
    return pd.DataFrame(columns=['capacidade_id', 'display_name', 'Valor Multiplicador', 'multiplier_id'])

def save_multipliers(edited_df, original_df, item_category, id_column_name, user=DEFAULT_USER):
    """
    Salva as alterações dos multiplicadores, comparando os DataFrames.
    Implementa a lógica de versionamento (desativa antigo, cria novo).
    Retorna (updates_made, success)
    """
    updates_made = 0
    errors = 0
    original_multipliers = original_df.set_index(id_column_name).to_dict('index') # {item_id: {'Valor Multiplicador': val, 'multiplier_id': mid}}

    for index, row in edited_df.iterrows():
        item_id = row[id_column_name]
        new_value = row['Valor Multiplicador']

        # Validação básica
        try:
            new_value_float = float(new_value)
            if pd.isna(new_value_float):
                 raise ValueError("Valor nulo")
        except (ValueError, TypeError):
            st.warning(f"Valor inválido '{new_value}' para '{row['display_name']}'. Ignorando alteração.")
            errors += 1
            continue

        original_data = original_multipliers.get(item_id)

        if original_data:
            original_value = original_data['Valor Multiplicador']
            original_multiplier_id = original_data.get('multiplier_id') # Pode ser None se veio do COALESCE(..., 1.0)

            # Verifica se houve mudança e se não é apenas uma mudança de tipo (ex: 1.0 vs 1)
            if new_value_float != original_value:
                 print(f"Atualizando multiplicador para {item_category} ID {item_id}: {original_value} -> {new_value_float}")
                 # Se existia um registro específico (não era o default 1.0), desativa
                 if original_multiplier_id and not pd.isna(original_multiplier_id):
                     
                     # CORREÇÃO: Verificar rowcount (retornado por _deactivate_record)
                     rowcount = _deactivate_record('multipliers', 'multiplier_id', int(original_multiplier_id), user)
                     
                     # Se rowcount é None (erro) ou 0 (não encontrou/desativou)
                     if rowcount is None:
                         st.error(f"Erro de DB ao desativar multiplicador antigo ID {original_multiplier_id}.")
                         errors += 1
                         continue # Pula a inserção se desativação falhou
                     elif rowcount == 0:
                         st.warning(f"Não foi possível encontrar o multiplicador antigo (ID {original_multiplier_id}) para desativar. Pode já ter sido alterado.")
                         # Não continuamos, pois o registro 'ON' pode não existir mais.
                         # A inserção de um novo 'ON' deve ser segura.
                     
                 # Adiciona o novo registro (mesmo que o valor seja 1.0, cria o registro explícito)
                 new_data = {
                     'item_category': item_category,
                     'item_fk_id': item_id,
                     'multiplier_value': new_value_float
                 }
                 if add_record('multipliers', new_data, user):
                     updates_made += 1
                 else:
                     st.error(f"Erro ao inserir novo multiplicador para {item_category} ID {item_id}.")
                     errors += 1
        else:
             # Isso não deveria ocorrer se carregamos todos os itens
            print(f"WARN: Item ID {item_id} ({item_category}) não encontrado no DataFrame original durante o salvamento.")
            errors += 1


    if errors > 0:
        st.error(f"Ocorreram {errors} erros ao salvar multiplicadores.")
    if updates_made > 0:
        st.success(f"{updates_made} multiplicadores atualizados com sucesso!")
    elif errors == 0:
         st.info("Nenhuma alteração detectada nos multiplicadores.")

    # CORREÇÃO: Retorna 2 valores para corrigir o erro 'cannot unpack'
    return updates_made, errors == 0

@st.cache_data(ttl=600)
def get_all_active_alignments_df():
    """Busca TODOS os alinhamentos ativos para todos os KPIs."""
    query = """
    SELECT
        kpi_id, alignment_type, target_id, target_name, score, confianca, justificativa, responsabilidade_texto
    FROM kpi_alignments
    WHERE status = 'ON';
    """
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            print(f"Loaded {len(df)} active alignments.") # Log
            return df
        except Exception as e:
            st.error(f"Erro ao buscar todos os alinhamentos: {e}")
            return pd.DataFrame()
        finally:
            conn.close()
    return pd.DataFrame()

@st.cache_data(ttl=600)
def get_initial_recommendations_df():
    """Busca todas as recomendações iniciais ativas."""
    query = """
    SELECT ue_id, kpi_id, initial_recommendation
    FROM ue_kpi_recommendations
    WHERE status = 'ON';
    """
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn)
            print(f"Loaded {len(df)} initial recommendations.") # Log
            return df
        except Exception as e:
            st.error(f"Erro ao buscar recomendações iniciais: {e}")
            return pd.DataFrame()
        finally:
            conn.close()
    return pd.DataFrame()


def get_latest_simulation(ue_id, is_final=None):
    """
    Busca a simulação mais recente para uma UE.
    Se is_final=True, busca a última final.
    Se is_final=False, busca a última parcial (não final).
    Se is_final=None, busca a mais recente de qualquer tipo.
    Retorna o simulation_id e os KPIs selecionados (dict {kpi_id: is_selected}) ou None.
    """
    query_sim = """
    SELECT simulation_id
    FROM simulations
    WHERE ue_id = ? AND status = 'ON'
    """
    params_sim = [ue_id]

    if is_final is True:
        query_sim += " AND is_final = 1"
    elif is_final is False:
        query_sim += " AND is_final = 0"

    query_sim += " ORDER BY updated_at DESC LIMIT 1" # Mais recente

    simulation_row = execute_query(query_sim, params_sim, fetch_one=True)

    if not simulation_row:
        return None, None # Nenhuma simulação encontrada

    simulation_id = simulation_row['simulation_id']

    query_kpis = """
    SELECT kpi_id, is_selected
    FROM simulation_kpis
    WHERE simulation_id = ? AND status = 'ON'
    """
    kpi_rows = execute_query(query_kpis, (simulation_id,), fetch_all=True)

    selection_state = {row['kpi_id']: bool(row['is_selected']) for row in kpi_rows}
    print(f"Loaded simulation {simulation_id} for UE {ue_id} with {len(selection_state)} KPIs.") # Log
    return simulation_id, selection_state


def save_simulation(ue_id, selection_state, is_final=False, user=DEFAULT_USER):
    """
    Salva o estado atual da seleção como uma nova simulação (parcial ou final).
    Desativa simulações parciais anteriores da mesma UE se is_final=True.
    """
    timestamp = get_current_timestamp()
    simulation_name = f"Simulação {'Final' if is_final else 'Parcial'} {timestamp}"

    # Se for final, desativar simulações PARCIAIS anteriores da mesma UE
    if is_final:
        query_deactivate_partial = """
        UPDATE simulations SET status = 'OFF', updated_at = ?, updated_by = ?
        WHERE ue_id = ? AND is_final = 0 AND status = 'ON'
        """
        execute_query(query_deactivate_partial, (timestamp, user, ue_id), commit=True)
        # Poderia também desativar a FINAL anterior, se a regra for ter só uma final ativa
        query_deactivate_final = """
        UPDATE simulations SET status = 'OFF', updated_at = ?, updated_by = ?
        WHERE ue_id = ? AND is_final = 1 AND status = 'ON'
        """
        execute_query(query_deactivate_final, (timestamp, user, ue_id), commit=True)


    # Insere o novo registro da simulação
    sim_data = {
        'ue_id': ue_id,
        'simulation_name': simulation_name,
        'is_final': 1 if is_final else 0,
        'created_at': timestamp,
        'updated_at': timestamp,
        'updated_by': user,
        'status': 'ON'
    }
    columns_sim = ', '.join(sim_data.keys())
    placeholders_sim = ', '.join(['?'] * len(sim_data))
    values_sim = tuple(sim_data.values())
    query_insert_sim = f"INSERT INTO simulations ({columns_sim}) VALUES ({placeholders_sim})"
    simulation_id = execute_query(query_insert_sim, values_sim, commit=True)

    if not simulation_id:
        st.error("Falha ao criar o registro da simulação.")
        return False

    # Insere os KPIs selecionados para esta simulação
    kpi_insert_count = 0
    kpi_error_count = 0
    query_insert_kpi = """
    INSERT INTO simulation_kpis
    (simulation_id, kpi_id, is_selected, created_at, updated_at, updated_by, status)
    VALUES (?, ?, ?, ?, ?, ?, 'ON')
    """
    for kpi_id, is_selected in selection_state.items():
        kpi_values = (
            simulation_id, kpi_id, 1 if is_selected else 0,
            timestamp, timestamp, user
        )
        if execute_query(query_insert_kpi, kpi_values, commit=True):
            kpi_insert_count += 1
        else:
            kpi_error_count += 1

    if kpi_error_count > 0:
        st.warning(f"Erro ao salvar o estado de {kpi_error_count} KPIs para a simulação.")
        # Considerar rollback da simulação?
        return False
    else:
        print(f"Salva simulação {simulation_id} para UE {ue_id} com {kpi_insert_count} KPIs.") # Log
        return True

@st.cache_data(ttl=3600)
def get_multiplier_dict():
     """ Retorna um dicionário com os multiplicadores ativos {('Categoria', item_fk_id): valor} """
     query = "SELECT item_category, item_fk_id, multiplier_value FROM multipliers WHERE status = 'ON'"
     rows = execute_query(query, fetch_all=True)
     return {(row['item_category'], row['item_fk_id']): row['multiplier_value'] for row in rows} if rows else {}

@st.cache_data(ttl=3600)
def get_quadrant_lines_dict():
    """ Retorna um dicionário com as linhas dos quadrantes {'X': valor, 'Y': valor} """
    query = "SELECT axis, value FROM quadrant_lines WHERE status = 'ON'"
    rows = execute_query(query, fetch_all=True)
    return {row['axis']: row['value'] for row in rows} if rows else {'X': 50.0, 'Y': 50.0} # Default

@st.cache_data(ttl=3600)
def get_direcionador_details_dict():
    """ Retorna um dicionário mapeando direcionador_id para (texto, mercado, prioridade) """
    query = "SELECT direcionador_id, direcionador_texto, mercado, prioridade, is_priorizado FROM direcionadores WHERE status = 'ON'"
    rows = execute_query(query, fetch_all=True)
    return {row['direcionador_id']: {'texto': row['direcionador_texto'], 'mercado': row['mercado'], 'prioridade': row['prioridade'], 'is_priorizado': bool(row['is_priorizado'])} for row in rows} if rows else {}

@st.cache_data(ttl=3600)
def get_capacidade_details_dict():
    """ Retorna um dicionário mapeando capacidade_id para nome """
    query = "SELECT capacidade_id, nome_capacidade FROM capacidades WHERE status = 'ON'"
    rows = execute_query(query, fetch_all=True)
    return {row['capacidade_id']: {'nome': row['nome_capacidade']} for row in rows} if rows else {}

def save_capacidade_multipliers(edited_df, original_df, user=DEFAULT_USER):
    """
    Função wrapper específica para salvar multiplicadores de capacidade.
    Chama a função genérica save_multipliers com os parâmetros corretos.
    """
    print("Chamando save_capacidade_multipliers...")
    # Chama a função genérica 
    return save_multipliers(
        edited_df=edited_df,
        original_df=original_df,
        item_category='Capacidade',
        id_column_name='capacidade_id',
        user=user
    )

def save_direcionador_config(edited_df, original_df, user=DEFAULT_USER):
    """
    Salva as alterações de configuração dos direcionadores (Multiplicador E Priorizado).
    Implementa a lógica de versionamento em cascata.
    Retorna (updates_made, success)
    """
    print("Chamando save_direcionador_config...")
    updates_made_mult = 0
    updates_made_dir = 0
    errors = 0
    timestamp = get_current_timestamp()
    
    original_config = original_df.set_index('direcionador_id').to_dict('index')

    for index, row in edited_df.iterrows():
        dir_id = int(row['direcionador_id']) # ID Antigo
        new_mult_value = row['Valor Multiplicador']
        new_priorizado_value = bool(row['Priorizado']) 

        try:
            new_mult_value_float = float(new_mult_value)
            if pd.isna(new_mult_value_float): raise ValueError("Valor nulo")
        except (ValueError, TypeError):
            st.warning(f"Valor de multiplicador inválido '{new_mult_value}' para '{row['display_name']}'. Ignorando alteração.")
            errors += 1
            continue 

        original_data = original_config.get(dir_id)
        
        if not original_data:
            print(f"WARN: Direcionador ID {dir_id} não encontrado no DataFrame original.")
            errors += 1
            continue

        original_mult_value = original_data['Valor Multiplicador']
        original_priorizado_value = bool(original_data['Priorizado'])
        original_multiplier_id = original_data.get('multiplier_id')

        # --- 1. Verificar Mudança no Multiplicador (Tabela 'multipliers') ---
        # Esta lógica é simples: desativa o multiplicador antigo e cria um novo
        # apontando para o MESMO direcionador_id.
        if new_mult_value_float != original_mult_value:
            print(f"Atualizando multiplicador para Direcionador ID {dir_id}: {original_mult_value} -> {new_mult_value_float}")
            
            if original_multiplier_id and not pd.isna(original_multiplier_id):
                rowcount = _deactivate_record('multipliers', 'multiplier_id', int(original_multiplier_id), user)
                if rowcount is None:
                    st.error(f"Erro de DB ao desativar multiplicador antigo ID {original_multiplier_id}.")
                    errors += 1
                    continue
            
            new_mult_data = {
                'item_category': 'Direcionador',
                'item_fk_id': dir_id, # Aponta para o ID existente
                'multiplier_value': new_mult_value_float
            }
            if add_record('multipliers', new_mult_data, user):
                updates_made_mult += 1
            else:
                st.error(f"Erro ao inserir novo multiplicador para Direcionador ID {dir_id}.")
                errors += 1

        # --- 2. Verificar Mudança no Status 'Priorizado' (Tabela 'direcionadores') ---
        # Esta é a lógica complexa: cria um NOVO direcionador_id e migra os filhos.
        if new_priorizado_value != original_priorizado_value:
            print(f"Atualizando 'Priorizado' para Direcionador ID {dir_id}: {original_priorizado_value} -> {new_priorizado_value}")
            
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM direcionadores WHERE direcionador_id = ? AND status = 'ON'", (dir_id,))
            original_dir_record = cursor.fetchone()
            
            if not original_dir_record:
                st.error(f"Erro: Direcionador ativo ID {dir_id} não encontrado no DB para atualizar 'Priorizado'.")
                errors += 1
                conn.close()
                continue

            # 2a. Desativar o direcionador original
            rowcount = _deactivate_record('direcionadores', 'direcionador_id', dir_id, user)
            if rowcount is None or rowcount == 0:
                 st.error(f"Falha ao desativar direcionador antigo ID {dir_id} (não encontrado ou erro).")
                 errors += 1
                 conn.close()
                 continue
                
            # 2b. Preparar e inserir o NOVO registro (sem o ID antigo)
            new_dir_data = dict(original_dir_record)
            del new_dir_data['direcionador_id'] # <<< CORREÇÃO CRÍTICA
            
            new_dir_data['is_priorizado'] = 1 if new_priorizado_value else 0
            new_dir_data['updated_at'] = timestamp
            new_dir_data['updated_by'] = user
            new_dir_data['status'] = 'ON'
            # 'created_at' é mantido do original
            
            # Precisamos usar 'add_record' que é uma função separada e não pode usar o cursor/conn atual
            conn.close() # Fechar a conexão de leitura
            
            new_dir_id = add_record('direcionadores', new_dir_data, user=user)
            
            if not new_dir_id:
                st.error(f"Erro ao inserir nova versão do direcionador para ID antigo {dir_id}.")
                errors += 1
                continue
            else:
                print(f"Direcionador ID {dir_id} versionado para NOVO ID {new_dir_id}.")
                # 2c. Migrar (versionar) filhos (Multiplicadores e Alinhamentos)
                
                # Reabrir conexão para migração
                conn_migrate = get_connection()
                cursor_migrate = conn_migrate.cursor()

                # Migrar Multiplier
                cursor_migrate.execute("SELECT * FROM multipliers WHERE item_fk_id = ? AND item_category = 'Direcionador' AND status = 'ON'", (dir_id,))
                old_mult_record = cursor_migrate.fetchone()
                
                if old_mult_record:
                    if _deactivate_record('multipliers', 'multiplier_id', old_mult_record['multiplier_id'], user):
                        new_mult_data = dict(old_mult_record)
                        del new_mult_data['multiplier_id']
                        new_mult_data['item_fk_id'] = new_dir_id # Aponta para o NOVO ID
                        new_mult_data['updated_at'] = timestamp
                        new_mult_data['updated_by'] = user
                        new_mult_data['status'] = 'ON'
                        add_record('multipliers', new_mult_data, user)
                        print(f"Multiplicador ID {old_mult_record['multiplier_id']} migrado para apontar para NOVO ID {new_dir_id}.")

                # Migrar Alignments
                cursor_migrate.execute("SELECT * FROM kpi_alignments WHERE target_id = ? AND alignment_type = 'Direcionador' AND status = 'ON'", (dir_id,))
                old_align_records = cursor_migrate.fetchall()
                
                migrated_align_count = 0
                for old_align in old_align_records:
                    if _deactivate_record('kpi_alignments', 'alignment_id', old_align['alignment_id'], user):
                        new_align_data = dict(old_align)
                        del new_align_data['alignment_id']
                        new_align_data['target_id'] = new_dir_id # Aponta para o NOVO ID
                        new_align_data['updated_at'] = timestamp
                        new_align_data['updated_by'] = user
                        new_align_data['status'] = 'ON'
                        add_record('kpi_alignments', new_align_data, user)
                        migrated_align_count += 1
                
                print(f"{migrated_align_count} alinhamentos migrados para apontar para NOVO ID {new_dir_id}.")
                conn_migrate.close()
                updates_made_dir += 1

    # --- Resumo Final ---
    updates_made = updates_made_mult > 0 or updates_made_dir > 0
    success = errors == 0

    if errors > 0:
        st.error(f"Ocorreram {errors} erros ao salvar configurações dos direcionadores.")
    if updates_made:
        st.success(f"{updates_made_mult} multiplicadores e {updates_made_dir} status 'Priorizado' atualizados!")
    elif errors == 0:
         st.info("Nenhuma alteração detectada nas configurações dos direcionadores.")
    
    return updates_made, success

@st.cache_data(ttl=3600)
def get_ue_capability_adherence_dict():
    """ 
    Retorna um dicionário com a aderência (relativizada) de cada capacidade por UE.
    Formato: {(ue_id, capacidade_id): adherence_score} 
    """
    query = "SELECT ue_id, capacidade_id, adherence_ajustado AS adherence_score FROM ue_capability_adherence WHERE status = 'ON'"
    rows = execute_query(query, fetch_all=True)
    return {(row['ue_id'], row['capacidade_id']): row['adherence_score'] for row in rows} if rows else {}

# Bloco 1: Nova função de LEITURA para o editor
@st.cache_data(ttl=600)
def get_adherence_editor_df(ue_id):
    """
    Busca TODAS as capacidades ativas, fazendo um LEFT JOIN com os scores
    de aderência da UE selecionada.
    """
    if not ue_id:
        return pd.DataFrame(columns=['capacidade_id', 'nome_capacidade', 'adherence_id', 'adherence_score'])

    query = """
    SELECT
        c.capacidade_id,
        c.nome_capacidade,
        a.adherence_id,
        COALESCE(a.adherence_score, 0.0) AS adherence_score
    FROM capacidades c
    LEFT JOIN ue_capability_adherence a 
        ON c.capacidade_id = a.capacidade_id
        AND a.ue_id = ?
        AND a.status = 'ON' -- Pega apenas a aderência ativa
    WHERE c.status = 'ON' -- Pega apenas capacidades ativas
    ORDER BY c.nome_capacidade;
    """
    conn = get_connection()
    if conn:
        try:
            df = pd.read_sql_query(query, conn, params=(ue_id,))
            return df
        except Exception as e:
            st.error(f"Erro ao buscar dados de aderência para UE {ue_id}: {e}")
        finally:
            conn.close()
    return pd.DataFrame(columns=['capacidade_id', 'nome_capacidade', 'adherence_id', 'adherence_score'])

# Bloco 2: Nova função de SALVAMENTO
# def save_ue_capability_adherence(edited_df, original_df, ue_id, user=DEFAULT_USER):
#     """
#     Salva as alterações dos scores de aderência de capacidade para uma UE.
#     Implementa a lógica de versionamento (desativa antigo, cria novo).
#     Retorna (updates_made, success)
#     """
#     updates_made = 0
#     errors = 0

#     # Junta os DFs pelo índice para garantir a comparação correta
#     # Prepara os DFs para junção usando 'nome_capacidade' como chave
#     original_indexed = original_df.set_index('nome_capacidade')
#     edited_indexed = edited_df.set_index('nome_capacidade')

#     # Junta os DFs usando a chave 'nome_capacidade'
#     comparison_df = original_indexed.join(edited_indexed, lsuffix='_orig', rsuffix='_edit')

#     for index, row in comparison_df.iterrows():
#         # 'index' agora é o 'nome_capacidade'
#         capacidade_id = row['capacidade_id'] # ID da capacidade (do DF original)
#         adherence_id = row['adherence_id'] # ID da linha de aderência (do DF original)

#         # Pega o score original e o adherence_id (pode ser None)
#         original_score = float(row['adherence_score_orig'])

#         # Pega o novo score do editor
#         new_score = float(row['adherence_score_edit'])

#         # Validação
#         if pd.isna(new_score) or not (0.0 <= new_score <= 1.0):
#             st.warning(f"Valor inválido '{new_score}' para '{index}'. Deve ser entre 0.0 e 1.0. Ignorando.") # 'index' é o nome_capacidade
#             continue 

#         # Arredonda para evitar problemas com float (ex: 0.1 vs 0.10000001)
#         if round(original_score, 5) != round(new_score, 5):
#             print(f"Atualizando aderência para UE {ue_id}, Cap {capacidade_id}: {original_score} -> {new_score}")
#             updates_made += 1

#             # 1. Desativa o registro antigo, se ele existia (adherence_id não é nulo)
#             if pd.notna(adherence_id):
#                 rowcount = _deactivate_record('ue_capability_adherence', 'adherence_id', int(adherence_id), user)
#                 if rowcount is None:
#                     st.error(f"Erro de DB ao desativar aderência antiga ID {adherence_id}.")
#                     errors += 1
#                     continue # Pula a inserção se desativação falhou

#             # 2. Adiciona o novo registro (mesmo que seja 0.0, cria o registro explícito)
#             new_data = {
#                 'ue_id': ue_id,
#                 'capacidade_id': capacidade_id,
#                 'adherence_score': new_score
#             }
#             if not add_record('ue_capability_adherence', new_data, user):
#                 st.error(f"Erro ao inserir nova aderência para UE {ue_id}, Cap {capacidade_id}.")
#                 errors += 1

#     if errors > 0:
#         st.error(f"Ocorreram {errors} erros ao salvar aderências.")
#     if updates_made > 0:
#         st.success(f"{updates_made} scores de aderência atualizados com sucesso!")
#     elif errors == 0:
#         st.info("Nenhuma alteração detectada nos scores de aderência.")

#     return updates_made, errors == 0

def save_ue_capability_adherence(edited_df, original_df, ue_id, user=DEFAULT_USER):
    """
    Salva as alterações dos scores de aderência de capacidade para uma UE.
    Implementa a lógica de versionamento E recalcula o 'adherence_ajustado'.
    Retorna (updates_made, success)
    """
    updates_made = 0
    errors = 0
    conn = None # Definir conn aqui para uso no finally
    
    try:
        # --- 1. PREPARAR DADOS PARA COMPARAÇÃO (Resolvendo o KeyError) ---
        
        # 'original_df' tem: ['capacidade_id', 'nome_capacidade', 'adherence_id', 'adherence_score']
        # 'edited_df' tem: ['nome_capacidade', 'adherence_score'] (e índice embaralhado)

        # Seleciona colunas-chave do original e renomeia
        original_map = original_df[['nome_capacidade', 'capacidade_id', 'adherence_id', 'adherence_score']].copy()
        original_map = original_map.rename(columns={'adherence_score': 'adherence_score_orig'})

        # Renomeia a coluna do editado para o merge
        edited_data = edited_df[['nome_capacidade', 'adherence_score']].copy()
        edited_data = edited_data.rename(columns={'adherence_score': 'adherence_score_edit'})

        # Faz o merge usando 'nome_capacidade' como chave. Isso é robusto à ordenação.
        comparison_df = pd.merge(original_map, edited_data, on='nome_capacidade', how='left')

        # --- 2. APLICAR MUDANÇAS (Salvando o score bruto) ---
        for index, row in comparison_df.iterrows():
            # Validação NaN (se o merge falhar, pode dar NaN)
            if pd.isna(row['adherence_score_edit']):
                st.warning(f"Ignorando '{row['nome_capacidade']}' devido a erro de merge interno.")
                continue

            capacidade_id = row['capacidade_id']
            adherence_id = row['adherence_id'] # Pode ser NaN se não existia
            original_score = float(row['adherence_score_orig'])
            new_score = float(row['adherence_score_edit']) # O novo score BRUTO

            # Se o score mudou, versiona o registro
            if round(original_score, 5) != round(new_score, 5):
                print(f"Atualizando aderência (bruta) para UE {ue_id}, Cap {capacidade_id}: {original_score} -> {new_score}")
                updates_made += 1

                # 2a. Desativa o registro antigo, se ele existia
                if pd.notna(adherence_id):
                    rowcount = _deactivate_record('ue_capability_adherence', 'adherence_id', int(adherence_id), user)
                    if rowcount is None:
                        st.error(f"Erro de DB ao desativar aderência antiga ID {adherence_id}.")
                        errors += 1
                        continue # Pula a inserção se desativação falhou

                # 2b. Adiciona o novo registro (com score bruto)
                # O 'adherence_ajustado' será calculado no Passo 3
                new_data = {
                    'ue_id': ue_id,
                    'capacidade_id': capacidade_id,
                    'adherence_score': new_score, # Salva o novo score bruto
                    'adherence_ajustado': 0.0 # Valor temporário
                }
                if not add_record('ue_capability_adherence', new_data, user):
                    st.error(f"Erro ao inserir nova aderência para UE {ue_id}, Cap {capacidade_id}.")
                    errors += 1

        if errors > 0:
            raise Exception("Ocorreram erros ao salvar os scores brutos.")

        # --- 3. RECALCULAR NORMALIZAÇÃO (Resolvendo o Bug Funcional) ---
        # Se alguma mudança foi feita, precisamos recalcular o 'adherence_ajustado'
        # A normalização é baseada no MAX de *toda a tabela*, não apenas da UE.
        
        conn = get_connection()
        if conn is None:
            raise Exception("Não foi possível conectar ao DB para recálculo.")
            
        # 3a. Pega o MAX(score_bruto) de toda a tabela ativa
        max_score_query = "SELECT MAX(adherence_score) as max_val FROM ue_capability_adherence WHERE status = 'ON'"
        max_score_result = pd.read_sql_query(max_score_query, conn)
        max_aderencia = max_score_result['max_val'].iloc[0]

        if max_aderencia is None or max_aderencia == 0:
            print("AVISO: Max aderência é 0. Não é possível normalizar.")
            return updates_made, errors == 0 # Sai se não pode normalizar

        # 3b. Atualiza TODOS os registros de 'adherence_ajustado' (ativos)
        # O SQLite não permite update com 'FROM' facilmente, então fazemos em duas queries
        
        # Pega todos os IDs e scores brutos ativos
        all_active_query = "SELECT adherence_id, adherence_score FROM ue_capability_adherence WHERE status = 'ON'"
        all_active_df = pd.read_sql_query(all_active_query, conn)
        
        # Calcula o novo valor ajustado
        all_active_df['adherence_ajustado_novo'] = all_active_df['adherence_score'] / max_aderencia
        
        # Atualiza o banco (em batch)
        update_query = "UPDATE ue_capability_adherence SET adherence_ajustado = ? WHERE adherence_id = ?"
        params = [(row['adherence_ajustado_novo'], row['adherence_id']) for index, row in all_active_df.iterrows()]
        
        cursor = conn.cursor()
        cursor.executemany(update_query, params)
        conn.commit()
        print(f"Recálculo de 'adherence_ajustado' concluído para {len(params)} registros. Max Bruto: {max_aderencia}")

    except Exception as e:
        st.error(f"Erro no processo de salvar aderência: {e}")
        errors += 1
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

    if errors > 0:
        st.error(f"Ocorreram {errors} erros ao salvar aderências.")
    if updates_made > 0:
        st.success(f"{updates_made} scores de aderência atualizados e normalização recalculada!")
    elif errors == 0:
        st.info("Nenhuma alteração detectada nos scores de aderência.")

    return updates_made, errors == 0