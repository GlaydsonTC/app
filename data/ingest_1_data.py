import pandas as pd
import sqlite3
import os
import re
import random
import streamlit as st
from datetime import datetime

# Importa funções do db_utils (assumindo que está um nível acima)
# Ajuste o path se a estrutura for diferente
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..')) # Adiciona a pasta raiz ao path
from utils import db_utils

# --- Configurações ---
EXCEL_FILE_PATH = os.path.join(db_utils.DATA_DIR, "analise_final_4_alterada.xlsx")
# Se for CSV, use: CSV_FILE_PATH = os.path.join(db_utils.DATA_DIR, "analise_final.csv")
SHEET_NAME = "Sheet1" 
DEFAULT_USER = "F0000001"
MIN_UES_PER_KPI = 5
MIN_KPIS_PER_UE = 20

# # --- Regex para Parsing ---
# RESP_PATTERN = re.compile(r"^(.*?),\s*Score:\s*(\d+)\s*%,?\s*Responsabilidade:(.*?):(.*)", re.MULTILINE)
# # Exemplo para PD, Direcionador, Capacidade: Nome Item, Confiança: XX%, Score: YY% : Justificativa
# SCORE_PATTERN = re.compile(r"^(.*?),\s*Confiança:\s*(\d+)\s*%,?\s*Score:\s*(\d+)\s*%?\s*:(.*)", re.MULTILINE)
# # Versão sem Confiança (para Capacidades, por exemplo)
# SCORE_PATTERN_NO_CONF = re.compile(r"^(.*?),\s*Score:\s*(\d+)\s*%?\s*:(.*)", re.MULTILINE)

# --- Regex para Parsing (AJUSTADO PARA ROBUSTEZ E MODO 'splitlines()') ---
# Flags para ignorar maiúsculas/minúsculas e permitir espaços flexíveis
FLAGS = re.IGNORECASE | re.DOTALL
# (Nome UE), Score: YY%, Responsabilidade: (Texto Resp): (Justificativa)
# Ajustado para ser mais flexível com espaços e 'Responsabilidade'
RESP_PATTERN = re.compile(r"(.*?),\s*Score\s*:\s*(\d+)\s*%,?\s*Responsabilidade\s*:(.*?):(.*)", FLAGS)
# (Nome Item), Confiança: XX%, Score: YY% : (Justificativa)
# Usa (?:ç|c) para 'Confiança' e permite 'Score' opcional
SCORE_PATTERN = re.compile(r"(.*?),\s*Confian(?:ç|c)a\s*:\s*(\d+)\s*%,?\s*Score\s*:\s*(\d+)\s*%?\s*:\s*(.*)", FLAGS)
# (Nome Item), Score: YY% : (Justificativa)
SCORE_PATTERN_NO_CONF = re.compile(r"(.*?),\s*Score\s*:\s*(\d+)\s*%?\s*:\s*(.*)", FLAGS)

# --- Funções Auxiliares de Parsing ---
def parse_score_block(text_block):
    """Extrai Nome, Confiança (opcional), Score e Justificativa (Processa linha a linha)."""
    items = []
    if not isinstance(text_block, str):
        return items

    # Itera linha a linha, como sugerido pela documentação 
    for line in text_block.splitlines():
        line = line.strip()
        if not line:
            continue

        match = SCORE_PATTERN.search(line) # Tenta o padrão com Confiança
        if match:
            name = match.group(1).strip()
            confianca = int(match.group(2))
            score = int(match.group(3))
            justificativa = match.group(4).strip()
            items.append({'name': name, 'confianca': confianca, 'score': score, 'justificativa': justificativa})
            continue # Linha processada, pular para a próxima

        match_no_conf = SCORE_PATTERN_NO_CONF.search(line) # Tenta o padrão sem Confiança [cite: 121]
        if match_no_conf:
            name = match_no_conf.group(1).strip()
            score = int(match_no_conf.group(2))
            justificativa = match_no_conf.group(3).strip()
            items.append({'name': name, 'confianca': None, 'score': score, 'justificativa': justificativa})
            continue # Linha processada, pular para a próxima

        # Se a linha não estava vazia mas não deu match em nada
        if line:
            print(f"WARN (parse_score_block): Linha não reconhecida pelo Regex: {line[:100]}...")
    
    # Aviso se o bloco inteiro não produziu nada
    if not items and text_block.strip():
         print(f"WARN (parse_score_block): Bloco inteiro não produziu itens. Bloco: {text_block[:100]}...")

    return items

def parse_responsabilidade_block(text_block):
    """Extrai Nome da UE, Score, Texto da Responsabilidade e Justificativa (Processa linha a linha)."""
    items = []
    if not isinstance(text_block, str):
        return items

    # Itera linha a linha 
    for line in text_block.splitlines():
        line = line.strip()
        if not line:
            continue
        
        match = RESP_PATTERN.search(line) 
        if match:
            ue_name = match.group(1).strip()
            score = int(match.group(2))
            resp_text = match.group(3).strip()
            justificativa = match.group(4).strip()
            items.append({'ue_name': ue_name, 'score': score, 'responsabilidade_texto': resp_text, 'justificativa': justificativa})
            continue # Linha processada, pular para a próxima

        # Se a linha não estava vazia mas não deu match
        if line:
            print(f"WARN (parse_responsabilidade_block): Linha não reconhecida pelo Regex: {line[:100]}...")
    
    if not items and text_block.strip():
         print(f"WARN (parse_responsabilidade_block): Bloco inteiro não produziu itens. Bloco: {text_block[:100]}...")

    return items

def parse_direcionador_block(text_block):
    """Extrai Mercado (se houver), Texto, Score e Justificativa (Processa linha a linha)."""
    items = []
    if not isinstance(text_block, str):
        return items

    # Itera linha a linha 
    for line in text_block.splitlines():
        line = line.strip()
        if not line:
            continue

        # Tenta padrão com confiança
        match_conf = SCORE_PATTERN.search(line)
        if match_conf:
            full_name = match_conf.group(1).strip()
            confianca = int(match_conf.group(2))
            score = int(match_conf.group(3))
            justificativa = match_conf.group(4).strip()
        else:
            # Tenta padrão sem confiança
            match_no_conf = SCORE_PATTERN_NO_CONF.search(line)
            if match_no_conf:
                full_name = match_no_conf.group(1).strip()
                confianca = None
                score = int(match_no_conf.group(2))
                justificativa = match_no_conf.group(3).strip()
            else:
                if line:
                    print(f"WARN (parse_direcionador_block): Linha não reconhecida pelo Regex: {line[:100]}...")
                continue # Pula esta linha

        # Lógica de extração de 'Mercado' (mantida do original)
        mercado = "N/A" # Default [cite: 130]
        direcionador_texto = full_name
        if ':' in full_name:
            parts = full_name.split(':', 1)
            # Heurística original para identificar 'Mercado:' [cite: 128]
            if len(parts[0]) < 20: 
                mercado = parts[0].strip()
                direcionador_texto = parts[1].strip()

        items.append({
            'mercado': mercado, 
            'direcionador_texto': direcionador_texto, 
            'confianca': confianca, 
            'score': score, 
            'justificativa': justificativa
        })

    if not items and text_block.strip():
         print(f"WARN (parse_direcionador_block): Bloco inteiro não produziu itens. Bloco: {text_block[:100]}...")

    return items

# --- Função Principal de Ingestão ---
def ingest_data():
    """Lê o Excel, processa e insere os dados no banco SQLite."""
    # 1. Criar tabelas se não existirem
    if not db_utils.create_tables():
        st.error("Falha ao criar tabelas do banco de dados. Abortando ingestão.")
        return

    # 2. Ler o arquivo Excel
    # Leitura direta do Excel. Se o arquivo não existir ou estiver corrompido, o script irá parar (conforme solicitado).
    df = pd.read_excel(EXCEL_FILE_PATH, sheet_name=SHEET_NAME)
    # [cite: 135] # Se fosse CSV: df = pd.read_csv(CSV_FILE_PATH, encoding='utf-8') # Ou 'latin-1'
    print(f"Arquivo '{EXCEL_FILE_PATH}' lido com sucesso. {len(df)} linhas encontradas.")

    # 3. Limpeza básica (remover espaços extras, tratar NaN se necessário)
    df = df.map(lambda x: x.strip() if isinstance(x, str) else x)
    df = df.fillna('') # Substitui NaN por string vazia para evitar erros no parsing/DB

    # Dicionários para mapear nomes para IDs (evitar buscas repetidas no DB)
    kpi_map = {}
    ue_map = {}
    capacidade_map = {}
    pd_kpi_map = {}
    direcionador_map = {} # Chave será (texto, mercado)

    # --- 4. Popular Tabelas de Dimensão (KPIs, UEs, Capacidades, etc.) ---
    print("Populando tabelas de dimensão...")
    conn = db_utils.get_connection()
    cursor = conn.cursor()

    # KPIs
    for index, row in df.iterrows():
        indicador_name = row['Indicador']
        if indicador_name and indicador_name not in kpi_map:
            kpi_data = {
                'indicador': indicador_name,
                'conceito': row.get('Conceito', ''),
                'polaridade': row.get('Polaridade', ''),
                'descricao_composicao': row.get('Descrição da Composição', ''),
                'status_analise': row.get('status_analise', ''),
                'qualidade_escrita_score': row.get('qualidade_escrita_score', None),
                'qualidade_escrita_justificativa': row.get('qualidade_escrita_justificativa', ''),
                'tema_sugerido': row.get('tema_sugerido', ''),
                'tema_gestor': row.get('tema_gestor', '')
            }
            kpi_id = db_utils.add_record('kpis', kpi_data, user=DEFAULT_USER)
            if kpi_id:
                kpi_map[indicador_name] = kpi_id
            else:
                print(f"Erro ao inserir KPI: {indicador_name}")


    # UEs (extraídas da coluna responsabilidade)
    all_ues = set()
    for text_block in df['analise_responsabilidade'].unique():
        parsed_ues = parse_responsabilidade_block(str(text_block))
        for item in parsed_ues:
            all_ues.add(item['ue_name'])

    for ue_name in sorted(list(all_ues)):
        # Verifica se já existe antes de inserir (UNIQUE constraint)
        cursor.execute("SELECT ue_id FROM ues WHERE nome_ue = ?", (ue_name,))
        exists = cursor.fetchone()
        if not exists:
            ue_id = db_utils.add_record('ues', {'nome_ue': ue_name}, user=DEFAULT_USER)
            if ue_id:
                ue_map[ue_name] = ue_id
            else:
                print(f"Erro ao inserir UE: {ue_name}")
        else:
            ue_map[ue_name] = exists['ue_id'] # Pega ID existente

    def normalize_capacidade_name(name):
        """Normaliza nomes de capacidade para evitar duplicatas."""
        # Ex: "Apoio Administrativo (Nível 2)" -> "Apoio Administrativo 2"
        name = re.sub(r'\(\s*Nível\s*(\d+)\s*\)', r' \1', name, flags=re.IGNORECASE)
        
        # Remove espaços duplicados resultantes da substituição
        name = re.sub(r'\s+', ' ', name).strip()
        return name

    # Capacidades
    all_caps = set()
    for text_block in df['analise_capacidade'].unique():
        parsed_caps = parse_score_block(str(text_block)) # Usar parser genérico
        for item in parsed_caps:
            normalized_name = normalize_capacidade_name(item['name'])
            all_caps.add(normalized_name)

    for cap_name in sorted(list(all_caps)):
        cursor.execute("SELECT capacidade_id FROM capacidades WHERE nome_capacidade = ?", (cap_name,))
        exists = cursor.fetchone()
        if not exists:
            cap_id = db_utils.add_record('capacidades', {'nome_capacidade': cap_name}, user=DEFAULT_USER)
            if cap_id:
                capacidade_map[cap_name] = cap_id
            else:
                print(f"Erro ao inserir Capacidade: {cap_name}")
        else:
            capacidade_map[cap_name] = exists['capacidade_id']


    # PD KPIs
    all_pd_kpis = set()
    for text_block in df['analise_pd'].unique():
        parsed_pd = parse_score_block(str(text_block))
        for item in parsed_pd:
            all_pd_kpis.add(item['name'])

    for pd_name in sorted(list(all_pd_kpis)):
        cursor.execute("SELECT pd_kpi_id FROM pd_kpis WHERE nome_pd_kpi = ?", (pd_name,))
        exists = cursor.fetchone()
        if not exists:
            pd_id = db_utils.add_record('pd_kpis', {'nome_pd_kpi': pd_name}, user=DEFAULT_USER)
            if pd_id:
                pd_kpi_map[pd_name] = pd_id
            else:
                print(f"Erro ao inserir PD KPI: {pd_name}")
        else:
            pd_kpi_map[pd_name] = exists['pd_kpi_id']


    # Direcionadores (Adicionar mercado e prioridade manualmente ou default)
    all_dirs = set() # Usar tupla (texto, mercado)
    for text_block in df['analise_direcionador'].unique():
        parsed_dirs = parse_direcionador_block(str(text_block))
        for item in parsed_dirs:
            # Adiciona prioridade aleatória por enquanto
            all_dirs.add((item['direcionador_texto'], item['mercado'], random.randint(1, 4)))

    for dir_text, mercado, prioridade in sorted(list(all_dirs)):
        map_key = (dir_text, mercado)
        cursor.execute("SELECT direcionador_id FROM direcionadores WHERE direcionador_texto = ? AND mercado = ?", (dir_text, mercado))
        exists = cursor.fetchone()
        if not exists:
            dir_data = {
                'direcionador_texto': dir_text,
                'mercado': mercado,
                'prioridade': prioridade # Adicionamos a prioridade aleatória
            }
            dir_id = db_utils.add_record('direcionadores', dir_data, user=DEFAULT_USER)
            if dir_id:
                direcionador_map[map_key] = dir_id
            else:
                print(f"Erro ao inserir Direcionador: {dir_text} ({mercado})")
        else:
            direcionador_map[map_key] = exists['direcionador_id']


    conn.close() # Fechar conexão usada para verificar existência
    print("Tabelas de dimensão populadas.")

    # --- 5. Popular Tabela de Alinhamentos (kpi_alignments) ---
    print("Populando tabela de alinhamentos...")
    alignment_count = 0
    error_count = 0
    for index, row in df.iterrows():
        kpi_name = row['Indicador']
        if kpi_name not in kpi_map:
            print(f"ERRO: KPI '{kpi_name}' não encontrado no mapa. Pulando alinhamentos.")
            error_count +=1
            continue
        kpi_id = kpi_map[kpi_name]

        # Processar PD
        parsed_pd_items = parse_score_block(str(row['analise_pd']))
        for item in parsed_pd_items:
            if item['name'] in pd_kpi_map:
                alignment_data = {
                    'kpi_id': kpi_id,
                    'alignment_type': 'PD',
                    'target_id': pd_kpi_map[item['name']],
                    'target_name': item['name'],
                    'score': item['score'],
                    'confianca': item['confianca'],
                    'justificativa': item['justificativa']
                }
                if db_utils.add_record('kpi_alignments', alignment_data, user=DEFAULT_USER):
                    alignment_count += 1
                else: error_count += 1
            else:
                print(f"WARN: PD KPI '{item['name']}' não encontrado no mapa para KPI '{kpi_name}'.")
                error_count +=1


        # Processar Responsabilidade
        parsed_resp_items = parse_responsabilidade_block(str(row['analise_responsabilidade']))
        for item in parsed_resp_items:
            if item['ue_name'] in ue_map:
                alignment_data = {
                    'kpi_id': kpi_id,
                    'alignment_type': 'Responsabilidade',
                    'target_id': ue_map[item['ue_name']],
                    'target_name': item['ue_name'],
                    'score': item['score'],
                    'confianca': None, # Não tem no padrão
                    'justificativa': item['justificativa'],
                    'responsabilidade_texto': item['responsabilidade_texto']
                }
                if db_utils.add_record('kpi_alignments', alignment_data, user=DEFAULT_USER):
                    alignment_count += 1
                else: error_count += 1
            else:
                print(f"WARN: UE '{item['ue_name']}' não encontrada no mapa para KPI '{kpi_name}'.")
                error_count +=1


        # Processar Direcionador
        parsed_dir_items = parse_direcionador_block(str(row['analise_direcionador']))
        for item in parsed_dir_items:
            map_key = (item['direcionador_texto'], item['mercado'])
            if map_key in direcionador_map:
                alignment_data = {
                    'kpi_id': kpi_id,
                    'alignment_type': 'Direcionador',
                    'target_id': direcionador_map[map_key],
                    'target_name': f"{item['mercado']}: {item['direcionador_texto']}", # Nome combinado
                    'score': item['score'],
                    'confianca': item['confianca'],
                    'justificativa': item['justificativa']
                }
                if db_utils.add_record('kpi_alignments', alignment_data, user=DEFAULT_USER):
                    alignment_count += 1
                else: error_count += 1
            else:
                print(f"WARN: Direcionador '{item['direcionador_texto']}' ({item['mercado']}) não encontrado no mapa para KPI '{kpi_name}'.")
                error_count +=1

        # Processar Capacidade
        parsed_cap_items = parse_score_block(str(row['analise_capacidade']))
        for item in parsed_cap_items:
            normalized_name = normalize_capacidade_name(item['name'])

            if normalized_name in capacidade_map: 
                alignment_data = {
                    'kpi_id': kpi_id,
                   'alignment_type': 'Capacidade',
                    'target_id': capacidade_map[normalized_name], 
                    'target_name': normalized_name, 
                    'score': item['score'],
                    'confianca': item['confianca'],
                    'justificativa': item['justificativa']
                }
                if db_utils.add_record('kpi_alignments', alignment_data, user=DEFAULT_USER):
                    alignment_count += 1
                else: error_count += 1
            else:
                 # Aviso aprimorado (para debug futuro)
                 print(f"WARN: Capacidade '{item['name']}' (Normalizado: '{normalized_name}') não encontrada no mapa para KPI '{kpi_name}'.")
                 error_count +=1

    print(f"Tabela de alinhamentos populada. {alignment_count} registros inseridos. {error_count} erros/avisos.")

    # --- 6. Mock Initial Recommendations ---
    print("Gerando recomendações iniciais aleatórias...")
    all_kpi_ids = list(kpi_map.values())
    all_ue_ids = list(ue_map.values())
    recommendations = [] # Lista de tuplas (ue_id, kpi_id)
    kpi_assignment_count = {kpi_id: 0 for kpi_id in all_kpi_ids}
    ue_assignment_count = {ue_id: 0 for ue_id in all_ue_ids}

    if not all_kpi_ids or not all_ue_ids:
        print("ERRO: Lista de KPIs ou UEs vazia. Não é possível gerar recomendações.")
        return

    # Garantir mínimo de UEs por KPI
    for kpi_id in all_kpi_ids:
        needed = MIN_UES_PER_KPI - kpi_assignment_count[kpi_id]
        if needed > 0:
            # Escolhe UEs aleatórias que ainda não têm esse KPI
            available_ues = [ue_id for ue_id in all_ue_ids if (ue_id, kpi_id) not in recommendations]
            count_to_assign = min(needed, len(available_ues))
            selected_ues = random.sample(available_ues, count_to_assign)
            for ue_id in selected_ues:
                recommendations.append((ue_id, kpi_id))
                kpi_assignment_count[kpi_id] += 1
                ue_assignment_count[ue_id] += 1

    # Garantir mínimo de KPIs por UE
    for ue_id in all_ue_ids:
        needed = MIN_KPIS_PER_UE - ue_assignment_count[ue_id]
        if needed > 0:
            # Escolhe KPIs aleatórios que ainda não estão atribuídos a essa UE
            available_kpis = [kpi_id for kpi_id in all_kpi_ids if (ue_id, kpi_id) not in recommendations]
            count_to_assign = min(needed, len(available_kpis))
            selected_kpis = random.sample(available_kpis, count_to_assign)
            for kpi_id in selected_kpis:
                recommendations.append((ue_id, kpi_id))
                kpi_assignment_count[kpi_id] += 1
                ue_assignment_count[ue_id] += 1

    # Inserir recomendações no DB
    rec_count = 0
    rec_error = 0
    for ue_id, kpi_id in recommendations:
        rec_data = {'ue_id': ue_id, 'kpi_id': kpi_id, 'initial_recommendation': 1}
        if db_utils.add_record('ue_kpi_recommendations', rec_data, user=DEFAULT_USER):
            rec_count += 1
        else: rec_error += 1
    print(f"Recomendações iniciais geradas e inseridas. {rec_count} registros. {rec_error} erros.")

    # --- 7. Inserir Dados Iniciais de Configuração (Multiplicadores Padrão 1.0) ---
    print("Inserindo dados iniciais de configuração (multiplicadores 1.0, linhas)...")
    config_count = 0
    config_error = 0

    # Multiplicadores Padrão (1.0) para Direcionadores
    # Usa o direcionador_map que foi populado na Etapa 4
    if direcionador_map: # Verifica se o mapa não está vazio
        for (dir_text, mercado), dir_id in direcionador_map.items():
            # Verifica se já existe um multiplicador ativo para este direcionador_id
            exists = db_utils.execute_query("SELECT 1 FROM multipliers WHERE item_category = 'Direcionador' AND item_fk_id = ? AND status='ON'", (dir_id,), fetch_one=True)
            if not exists:
                # Insere o multiplicador padrão 1.0
                mult_data = {'item_category': 'Direcionador', 'item_fk_id': dir_id, 'multiplier_value': 1.0}
                if db_utils.add_record('multipliers', mult_data, user=DEFAULT_USER): 
                    config_count += 1
                else: 
                    print(f"Erro ao inserir multiplicador para Direcionador ID {dir_id}")
                    config_error += 1
    else:
        print("WARN: Mapa de direcionadores vazio. Nenhum multiplicador de direcionador será inserido.")


    # Multiplicadores Padrão (1.0) para Capacidades
    # Usa o capacidade_map que foi populado na Etapa 4
    if capacidade_map: # Verifica se o mapa não está vazio
        for cap_name, cap_id in capacidade_map.items():
            # Verifica se já existe um multiplicador ativo para esta capacidade_id
            exists = db_utils.execute_query("SELECT 1 FROM multipliers WHERE item_category = 'Capacidade' AND item_fk_id = ? AND status='ON'", (cap_id,), fetch_one=True)
            if not exists:
                # Insere o multiplicador padrão 1.0
                mult_data = {'item_category': 'Capacidade', 'item_fk_id': cap_id, 'multiplier_value': 1.0}
                if db_utils.add_record('multipliers', mult_data, user=DEFAULT_USER): 
                    config_count += 1
                else: 
                    print(f"Erro ao inserir multiplicador para Capacidade ID {cap_id}")
                    config_error += 1
    else:
        print("WARN: Mapa de capacidades vazio. Nenhum multiplicador de capacidade será inserido.")


    # Linhas de Quadrante (Mantém a lógica original)
    initial_lines = [{'axis': 'X', 'value': 70.0}, {'axis': 'Y', 'value': 75.0}]
    for line_data in initial_lines:
        exists = db_utils.execute_query("SELECT 1 FROM quadrant_lines WHERE axis = ? AND status='ON'", (line_data['axis'],), fetch_one=True)
        if not exists:
            if db_utils.add_record('quadrant_lines', line_data, user=DEFAULT_USER): 
                config_count += 1
            else: 
                print(f"Erro ao inserir linha do quadrante para Eixo {line_data['axis']}")
                config_error += 1

    print(f"Dados de configuração inseridos/verificados. {config_count} novos registros. {config_error} erros.")
    print("--- Ingestão de dados concluída ---")

# --- Execução Principal ---
if __name__ == "__main__":
    ingest_data()
    # Adicionar aqui, se desejar, verificações simples no DB
    # Ex: db_utils.execute_query("SELECT COUNT(*) FROM kpis WHERE status='ON'", fetch_one=True)