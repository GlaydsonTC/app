# Arquivo: app/data/ingest_adherence.py
import pandas as pd
import sqlite3
import os
import re
import sys

# Adiciona a pasta raiz ao path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from utils import db_utils

# --- Configurações ---
XLSX_FILE_PATH = os.path.join(db_utils.DATA_DIR, "capacidades_classificadas.xlsx")
SHEET_NAME = "Sheet1" 
DEFAULT_USER = "F000001"

def normalize_capacidade_name(name):
    """
    Normaliza nomes de capacidade (lidos do Excel de Aderência - Fase 2)
    para BATER com os nomes já salvos no DB (Fase 1).
    """
    
    # 1. Remove (Nível X) se existir (para limpar a base)
    # Ex: "Apoio Administrativo (Nível 2)" -> "Apoio Administrativo 2"
    name = re.sub(r'\(\s*Nível\s*(\d+)\s*\)', r' \1', name, flags=re.IGNORECASE)
    
    # 2. Se o nome NÃO terminar com um número (ex: "Apoio Administrativo"),
    #    ASSUMIMOS que é Nível 2 (com base na sua análise).
    if not re.search(r'\d+$', name):
        name = f"{name} 2" # Ex: "Apoio Administrativo" -> "Apoio Administrativo 2"
    
    # 3. Limpa espaços duplicados
    name = re.sub(r'\s+', ' ', name).strip()
    return name

def get_db_maps(conn):
    """Busca os IDs atuais das UEs e Capacidades do banco (Fase 1)."""
    print("Buscando mapas de IDs (UEs e Capacidades) do banco de dados...")
    
    ues_df = pd.read_sql_query("SELECT ue_id, nome_ue FROM ues WHERE status = 'ON'", conn)
    ue_map = pd.Series(ues_df.ue_id.values, index=ues_df.nome_ue).to_dict()
    
    cap_df = pd.read_sql_query("SELECT capacidade_id, nome_capacidade FROM capacidades WHERE status = 'ON'", conn)
    # Aplicamos a mesma normalização para garantir a correspondência
    cap_df['nome_normalizado'] = cap_df['nome_capacidade'].apply(normalize_capacidade_name)
    cap_map = pd.Series(cap_df.capacidade_id.values, index=cap_df.nome_normalizado).to_dict()

    print(f"Mapas carregados: {len(ue_map)} UEs, {len(cap_map)} Capacidades.")
    return ue_map, cap_map

def normalize_scores(df, col_name='ADERÊNCIA', new_min=0.05, new_max=1.0):
    """Aplica normalização Min-Max para a faixa [0.05, 1.0]."""
    print(f"Normalizando scores da coluna '{col_name}' para a faixa [{new_min}, {new_max}]...")
    min_val = df[col_name].min()
    max_val = df[col_name].max()
    
    if min_val == max_val:
        # Se todos os valores forem iguais, retorna o valor médio
        return df[col_name].apply(lambda x: (new_min + new_max) / 2)

    # Fórmula de normalização Min-Max
    df['normalized_score'] = new_min + (
        (df[col_name] - min_val) * (new_max - new_min) / (max_val - min_val)
    )
    print("Normalização concluída.")
    return df

def ingest_adherence_data():
    """Lê o CSV, normaliza e insere os dados de aderência."""
    
    # 1. Ler o CSV
    # Leitura direta do Excel. Se o arquivo não existir ou estiver corrompido, o script irá parar (conforme solicitado).
    df = pd.read_excel(XLSX_FILE_PATH, sheet_name=SHEET_NAME)
    # Limpa nomes das colunas
    df.columns = df.columns.str.strip().str.upper() 
    print(f"Arquivo '{XLSX_FILE_PATH}' lido com sucesso. {len(df)} linhas.")
    print("COLUNAS ENCONTRADAS APÓS LIMPEZA:", list(df.columns))

    # 2. Conectar ao DB e buscar mapas
    conn = db_utils.get_connection()
    if not conn:
        print("Não foi possível conectar ao DB. Abortando.")
        return
    ue_map, cap_map = get_db_maps(conn)
    conn.close() # Fechamos a conexão de leitura

    if not ue_map or not cap_map:
        print("ERRO: Mapas de UE ou Capacidade estão vazios. Execute a ingestão da Fase 1 primeiro.")
        return

    # 3. Aplicar Normalização (0.05 a 1.0)
    # 3. Calcular Normalização (dividir pelo máximo)
    # Garante que a coluna ADERÊNCIA é numérica
    df['ADERÊNCIA'] = pd.to_numeric(df['ADERÊNCIA'], errors='coerce').fillna(0)
    
    max_aderencia = df['ADERÊNCIA'].max()
    
    if max_aderencia > 0:
        df['adherence_ajustado'] = df['ADERÊNCIA'] / max_aderencia
    else:
        # Evita divisão por zero se todos os valores forem 0
        df['adherence_ajustado'] = 0.0

    # 4. Inserir dados
    print("Iniciando inserção/atualização de dados de aderência...")
    insert_count = 0
    update_count = 0
    error_count = 0
    skip_ue_count = 0
    skip_cap_count = 0

    # Limpa registros antigos (desativa todos)
    print("Desativando todos os registros de aderência antigos...")
    db_utils.execute_query(
        "UPDATE ue_capability_adherence SET status = 'OFF', updated_at = ? WHERE status = 'ON'",
        (db_utils.get_current_timestamp(),),
        commit=True
    )

    for index, row in df.iterrows():
        # Converte para string para evitar erro em células vazias (NaN)
        ue_name = str(row['UE']).strip()
        cap_name = str(row['CAPACIDADE']).strip()

        # Pula a linha se a UE ou a Capacidade estiverem vazias ou forem 'nan'
        if not ue_name or not cap_name or ue_name.lower() == "nan" or cap_name.lower() == "nan":
            continue

        normalized_cap_name = normalize_capacidade_name(cap_name)
        raw_score = row['ADERÊNCIA']
        adjusted_score = row['adherence_ajustado']

        # Busca IDs
        ue_id = ue_map.get(ue_name)
        cap_id = cap_map.get(normalized_cap_name)

        if not ue_id:
            if skip_ue_count == 0: print(f"AVISO: UE '{ue_name}' não encontrada no DB. Pulando...")
            skip_ue_count += 1
            continue
        if not cap_id:
            if skip_cap_count == 0: print(f"AVISO: Capacidade '{cap_name}' (Normalizado: '{normalized_cap_name}') não encontrada no DB. Pulando...")
            skip_cap_count += 1
            continue

        # Inserir novo registro (sempre 'add_record' pois desativamos todos antes)
        data = {
            'ue_id': ue_id,
            'capacidade_id': cap_id,
            'adherence_score': raw_score,       
            'adherence_ajustado': adjusted_score 
        }
        
        if db_utils.add_record('ue_capability_adherence', data, user=DEFAULT_USER):
            insert_count += 1
        else:
            print(f"ERRO ao inserir Aderência para UE {ue_name} / Cap {cap_name}.")
            error_count += 1

    print("--- Ingestão de Aderência Concluída ---")
    print(f"Registros Inseridos: {insert_count}")
    print(f"Erros: {error_count}")
    if skip_ue_count > 0: print(f"AVISO: {skip_ue_count} linhas puladas por UEs não encontradas.")
    if skip_cap_count > 0: print(f"AVISO: {skip_cap_count} linhas puladas por Capacidades não encontradas.")


# --- Execução Principal ---
if __name__ == "__main__":
    ingest_adherence_data()