import pandas as pd
import numpy as np

# --- Constantes de Mapeamento ---
PRIORIZADO_COLOR_MAP = {
    'Priorizado': '#2ca02c',      # Verde (Plotly default green)
    'Não Priorizado': "#fad963",  # Roxo/Azul (Plotly default purpleish)
    'N/A': '#adb5bd'           # Cinza
}

# Mapeamento de tamanho (valores em pixels para px.scatter)
# <<<<<<< AJUSTE: Aumentando os tamanhos, mantendo a proporção >>>>>>>
SIZE_MAP = {
    'Alto': 40,  # Era 80
    'Médio': 20,   # Era 40
    'Baixo': 10,   # Era 15
    'N/A': 3    # Era 5
}

# Metas para Tabela Resumo
META_SCORE_DIRECIONADORES = 20.0
META_SCORE_CAPACIDADES = 20.0


def map_score_to_level(score):
    """Mapeia um score numérico (0-100) para Nível (Baixo, Médio, Alto)."""
    if pd.isna(score):
        return 'N/A'
    try:
        score_int = int(float(score))
    except (ValueError, TypeError):
        return 'N/A'
    if score_int < 60:
        return 'Baixo'
    elif score_int < 80:
        return 'Médio'
    else:
        return 'Alto'


# --- Cálculos para Gráfico ---
def calculate_kpi_metrics_for_plotting(all_kpis_df, all_alignments_df, dir_details_dict, cap_details_dict, ue_capability_adherence_dict, selected_ue_id):
    """
    Calcula as métricas X, Y, Tamanho e Cor para todos os KPIs em relação à UE selecionada.
    Retorna o DataFrame de KPIs enriquecido.
    """
    # Verificamos se as variáveis críticas são None e as corrigimos.
    # Isso impede o crash ('NoneType' object) que você está vendo.
    if dir_details_dict is None:
        print("WARN: dir_details_dict recebido como None. Corrigindo para dict vazio.")
        dir_details_dict = {}

    if all_kpis_df.empty:
        print("WARN: DataFrame de KPIs vazio.")
        # Retorna DF vazio com colunas esperadas se não houver KPIs
        return pd.DataFrame(columns=[
            'kpi_id', 'indicador', 'conceito', 'tema_gestor',
            'x_Capacidade', 'y_Responsabilidade', 'responsabilidade_level',
            'direcionador_score', 'size_category', 'size_mapped',
            'is_priorizado', 'color_category'
        ])

    # 1. Calcular Média Ponderada de Capacidades (Eixo X)
    cap_aligns = all_alignments_df[all_alignments_df['alignment_type'] == 'Capacidade'].copy()
    avg_pondered_scores = pd.DataFrame() # Dataframe final
    # Inicializa o DF para evitar o UnboundLocalError se o bloco 'if' for pulado
    sum_pondered_scores = pd.DataFrame(columns=['kpi_id', 'x_Capacidade'])

    # Prepara DF com nomes de capacidade para o Top 3
    cap_details_df = pd.DataFrame.from_dict(cap_details_dict, orient='index').reset_index().rename(columns={'index': 'target_id', 'nome': 'capacidade_nome'})

    if not cap_aligns.empty and ue_capability_adherence_dict:
        # Mapeia o score de aderência (peso) da UE para cada alinhamento de capacidade
        cap_aligns['adherence'] = cap_aligns.apply(
            lambda row: ue_capability_adherence_dict.get((selected_ue_id, row['target_id']), 0), 
            axis=1
        )

        # Filtra apenas capacidades que têm aderência (peso > 0) para a UE selecionada
        cap_aligns_adherent = cap_aligns[cap_aligns['adherence'] > 0].copy()

        if not cap_aligns_adherent.empty:
            cap_aligns_adherent['pondered_score'] = (cap_aligns_adherent['score'] / 100.0) * cap_aligns_adherent['adherence']
            # Calcula o score ponderado: (Score_Alinhamento / 100) * Peso_Aderencia_UE
            sum_pondered_scores = cap_aligns_adherent.groupby('kpi_id')['pondered_score'].sum()

            # Escala de volta (Soma * 100)
            sum_pondered_scores = (sum_pondered_scores * 100).reset_index(name='x_Capacidade')

            # # Escala de volta para 0-100
            # avg_pondered_scores = (avg_pondered_scores * 100).reset_index(name='x_Capacidade')

            # Junta os nomes das capacidades para o Top 3
            cap_aligns_adherent = pd.merge(
                cap_aligns_adherent, 
                cap_details_df[['target_id', 'capacidade_nome']], 
                on='target_id', 
                how='left'
            )
            cap_aligns_adherent['capacidade_nome'] = cap_aligns_adherent['capacidade_nome'].fillna('N/A')
        else:
            print("WARN: Nenhum alinhamento de capacidade encontrado com aderência > 0 para a UE selecionada.")
    else:
        print("WARN: DataFrame de alinhamentos de capacidade vazio ou dicionário de aderência vazio.")

    # Garante que o DataFrame exista mesmo se vazio, para o merge
    if sum_pondered_scores.empty:
        sum_pondered_scores = pd.DataFrame(columns=['kpi_id', 'x_Capacidade'])
        
    # 2. Obter Score de Responsabilidade (Eixo Y)
    resp_scores = all_alignments_df[
        (all_alignments_df['alignment_type'] == 'Responsabilidade') &
        (all_alignments_df['target_id'] == selected_ue_id)
    ]
    resp_scores = resp_scores[['kpi_id', 'score']].rename(columns={'score': 'y_Responsabilidade'})
    if not resp_scores.empty:
        resp_scores['responsabilidade_level'] = resp_scores['y_Responsabilidade'].apply(map_score_to_level)
    else:
        resp_scores['responsabilidade_level'] = pd.Series(dtype='object')


    # 3. Calcular Média de Direcionadores (Tamanho)
    dir_scores = all_alignments_df[all_alignments_df['alignment_type'] == 'Direcionador']
    avg_dir_scores = pd.DataFrame()
    if not dir_scores.empty:
        avg_dir_scores = dir_scores.groupby('kpi_id')['score'].mean().reset_index()
    avg_dir_scores = avg_dir_scores.rename(columns={'score': 'direcionador_score'})
    if not avg_dir_scores.empty:
        avg_dir_scores['size_category'] = avg_dir_scores['direcionador_score'].apply(map_score_to_level)
        avg_dir_scores['size_mapped'] = avg_dir_scores['size_category'].map(SIZE_MAP).fillna(SIZE_MAP['N/A'])
    else:
        avg_dir_scores['size_category'] = pd.Series(dtype='object')
        avg_dir_scores['size_mapped'] = pd.Series(dtype='float')


    # 4. Determinar Cor (Direcionador Priorizado)
    dir_aligns = all_alignments_df[all_alignments_df['alignment_type'] == 'Direcionador']
    kpi_priorizado_status = pd.DataFrame(columns=['kpi_id', 'is_priorizado', 'color_category']) # Default
    if not dir_aligns.empty and dir_details_dict:
        # Mapeia o target_id (direcionador_id) para seu status 'is_priorizado'
        # Linha 93 (aproximadamente)
        dir_aligns = all_alignments_df[all_alignments_df['alignment_type'] == 'Direcionador'].copy() # <<<< ADICIONE .copy() AQUI
        def safe_get_priorizado(target_id):
            # Etapa 1: Pega o dicionário interno
            inner_dict = dir_details_dict.get(target_id, {})
            
            # Etapa 2: Verifica se o que recebemos é realmente um dicionário
            if isinstance(inner_dict, dict):
                # Etapa 3: Pega o valor 'is_priorizado'
                # Esta é a linha que estava na sua correção de db_utils
                return inner_dict.get('is_priorizado', False)
            
            # Etapa 4: Se não for um dict, é um problema. 
            # Isso irá imprimir um aviso no seu terminal em vez de travar o app.
            print(f"WARN: Valor inesperado em dir_details_dict para target_id {target_id}. Valor: {inner_dict}")
            return False

        # Agora usamos a função segura no .map()
        dir_aligns['is_priorizado_mapped'] = dir_aligns['target_id'].map(safe_get_priorizado)
        # --- Fim da Correção ---
        # Verifica se *qualquer* direcionador linkado ao KPI é priorizado
        kpi_priorizado_status = dir_aligns.groupby('kpi_id')['is_priorizado_mapped'].any().reset_index(name='is_priorizado')
        kpi_priorizado_status['color_category'] = kpi_priorizado_status['is_priorizado'].map({True: 'Priorizado', False: 'Não Priorizado'})

    # --- AJUSTE: 4.5. Calcular Top Capacidades (para hover/coluna) ---
    cap_info_df = pd.DataFrame(columns=['kpi_id', 'max_capacidade_score', 'top_3_caps_hover', 'top_3_caps_column'])
    if 'cap_aligns_adherent' in locals() and not cap_aligns_adherent.empty:
        # Usa o helper 'get_cap_info' (que adicionaremos abaixo)
        cap_info_df = cap_aligns_adherent.groupby('kpi_id').apply(get_cap_info).reset_index()
        
    # --- AJUSTE: 5. Calcular Top Direcionadores ---
    driver_info_df = pd.DataFrame(columns=['kpi_id', 'max_direcionador_score', 'top_3_drivers_hover', 'top_3_drivers_column'])
    if not dir_aligns.empty and dir_details_dict:
        # Mapeia detalhes (mercado, texto) para os alinhamentos de direcionador
        dir_details_df = pd.DataFrame.from_dict(dir_details_dict, orient='index').reset_index().rename(columns={'index': 'target_id'})
        # Adiciona 'direcionador_texto' ao nome da coluna para evitar conflito
        dir_details_df = dir_details_df.rename(columns={'texto': 'direcionador_texto'})
        
        dir_aligns_detailed = pd.merge(dir_aligns, dir_details_df[['target_id', 'mercado', 'direcionador_texto']], on='target_id', how='left')
        
        # Agrupa por KPI e aplica a função auxiliar
        driver_info_df = dir_aligns_detailed.groupby('kpi_id').apply(get_driver_info).reset_index()
    # --- FIM DO AJUSTE ---
    
    # Juntar tudo
    df_plot = pd.merge(all_kpis_df, sum_pondered_scores, on='kpi_id', how='left')
    df_plot = pd.merge(df_plot, resp_scores, on='kpi_id', how='left')
    df_plot = pd.merge(df_plot, avg_dir_scores, on='kpi_id', how='left')
    df_plot = pd.merge(df_plot, kpi_priorizado_status, on='kpi_id', how='left')
    df_plot = pd.merge(df_plot, driver_info_df, on='kpi_id', how='left')
    df_plot = pd.merge(df_plot, cap_info_df, on='kpi_id', how='left')

    # Preencher NaNs
    df_plot['x_Capacidade'] = df_plot['x_Capacidade'].fillna(0)
    df_plot['y_Responsabilidade'] = df_plot['y_Responsabilidade'].fillna(0)
    df_plot['responsabilidade_level'] = df_plot['responsabilidade_level'].fillna('N/A')
    df_plot['direcionador_score'] = df_plot['direcionador_score'].fillna(0)
    df_plot['size_category'] = df_plot['size_category'].fillna('N/A')
    df_plot['size_mapped'] = df_plot['size_mapped'].fillna(SIZE_MAP['N/A'])
    df_plot['is_priorizado'] = df_plot['is_priorizado'].fillna(False).astype(bool)
    df_plot['color_category'] = df_plot['color_category'].fillna('N/A')
    df_plot['max_direcionador_score'] = df_plot['max_direcionador_score'].fillna(0)
    df_plot['top_3_drivers_hover'] = df_plot['top_3_drivers_hover'].fillna("Nenhum")
    df_plot['top_3_drivers_column'] = df_plot['top_3_drivers_column'].fillna("N/A")
    df_plot['max_capacidade_score'] = df_plot['max_capacidade_score'].fillna(0)
    df_plot['top_3_caps_hover'] = df_plot['top_3_caps_hover'].fillna("Nenhum")
    df_plot['top_3_caps_column'] = df_plot['top_3_caps_column'].fillna("N/A")
    
# <<<<<<< ADICIONAR JITTER PARA EVITAR SOBREPOSIÇÃO EXATA >>>>>>>
    jitter_strength = 0.5 # Ajuste pequeno (0.5% da escala total)

    # Gera ruído aleatório gaussiano (média 0, desvio padrão 1)
    x_jitter = np.random.randn(len(df_plot)) * jitter_strength
    y_jitter = np.random.randn(len(df_plot)) * jitter_strength

    # Aplica o jitter, garantindo que não saia muito dos limites 0-100
    df_plot['x_Capacidade_jittered'] = np.clip(df_plot['x_Capacidade'] + x_jitter, 0, None)
    df_plot['y_Responsabilidade_jittered'] = np.clip(df_plot['y_Responsabilidade'] + y_jitter, 0, 100)
    # <<<<<<< FIM DO BLOCO JITTER >>>>>>>

    return df_plot

# --- Cálculo para Tabela Resumo (NOVA LÓGICA) ---
def calculate_coverage(selected_kpi_ids, all_alignments_df, multiplier_dict, dir_details_dict, cap_details_dict, ue_capability_adherence_dict, selected_ue_id):
    """Calcula a cobertura ponderada (nova lógica - Meta 40)."""

    summary_scores = {"direcionadores_score": 0.0, "capacidades_score": 0.0,
                      "direcionadores_pct": 0.0, "capacidades_pct": 0.0}
    coverage_details = {'direcionadores': {}, 'capacidades': {}}

    # Inicializa os detalhes com todos os itens como "Não Coberto"
    # Isso garante que o dict coverage_details nunca esteja vazio
    for dir_id, details in dir_details_dict.items():
        item_name = f"{details['mercado']}: {details['texto']}"
        multiplier = multiplier_dict.get(('Direcionador', dir_id), 1.0)
        coverage_details['direcionadores'][item_name] = {
            'Coberto (M/A)': 'Não', 'Score (Máx)': 0.0,
            'Multiplicador': multiplier, 'Valor Ponderado': 0.0
        }
        
    for cap_id, details in cap_details_dict.items():
        item_name = details['nome']
        multiplier = multiplier_dict.get(('Capacidade', cap_id), 1.0)
        # --- AJUSTE PONTUAL ---
        # Busca o peso de aderência desta capacidade para a UE selecionada
        adherence_weight = ue_capability_adherence_dict.get((selected_ue_id, cap_id), 0.0)
        # --- FIM DO AJUSTE ---
        
        coverage_details['capacidades'][item_name] = {
            'Coberto (M/A)': 'Não', 'Score (Soma)': 0.0,
            'Peso Aderência (UE)': adherence_weight, # <<< NOVA COLUNA
            'Multiplicador': multiplier, 
            'Valor Ponderado': 0.0
        }

    # Se não houver KPIs selecionados, retorna os scores zerados mas com detalhes
    if not selected_kpi_ids or all_alignments_df.empty:
        return summary_scores, coverage_details

    # Filtrar alinhamentos apenas dos KPIs selecionados
    relevant_alignments = all_alignments_df[all_alignments_df['kpi_id'].isin(selected_kpi_ids)]

    # --- 1. Cálculo Direcionadores ---
    dir_aligns = relevant_alignments[relevant_alignments['alignment_type'] == 'Direcionador']
    dir_aligns_ma = dir_aligns[dir_aligns['score'] >= 60] # Apenas Médio/Alto
    
    total_direcionador_score = 0.0
    if not dir_aligns_ma.empty:
        max_scores_per_dir = dir_aligns_ma.groupby('target_id')['score'].max()
        
        for dir_id, score in max_scores_per_dir.items():
            if dir_id not in dir_details_dict: continue # Pula se direcionador não estiver ativo
            
            multiplier = multiplier_dict.get(('Direcionador', dir_id), 1.0)
            weighted_score = (score / 100) * multiplier
            total_direcionador_score += weighted_score
            
            details = dir_details_dict[dir_id]
            item_name = f"{details['mercado']}: {details['texto']}"
            # Atualiza o dicionário de detalhes
            coverage_details['direcionadores'][item_name] = {
                'Coberto (M/A)': 'Sim', 'Score (Máx)': score,
                'Multiplicador': multiplier, 'Valor Ponderado': weighted_score
            }

    summary_scores['direcionadores_score'] = total_direcionador_score
    summary_scores['direcionadores_pct'] = (total_direcionador_score / META_SCORE_DIRECIONADORES * 100.0) if META_SCORE_DIRECIONADORES > 0 else 0


    # --- 2. Cálculo Capacidades (Lógica Ponderada) ---
    cap_aligns = relevant_alignments[relevant_alignments['alignment_type'] == 'Capacidade']
    cap_aligns_ma = cap_aligns[cap_aligns['score'] >= 60] # Apenas Médio/Alto

    total_capacidade_score = 0.0

    if not cap_aligns_ma.empty and ue_capability_adherence_dict:
        # Mapeia o score de aderência (peso) da UE
        cap_aligns_ma['adherence'] = cap_aligns_ma.apply(
            lambda row: ue_capability_adherence_dict.get((selected_ue_id, row['target_id']), 0), 
            axis=1
        )

        # Filtra apenas aderentes
        cap_aligns_ma = cap_aligns_ma[cap_aligns_ma['adherence'] > 0]

        if not cap_aligns_ma.empty:
            # Calcula o score ponderado para CADA ALINHAMENTO individualmente
            # (Score_Alinhamento / 100) * Peso_Aderencia_UE
            cap_aligns_ma['pondered_score'] = (cap_aligns_ma['score'] / 100.0) * cap_aligns_ma['adherence']

            # Agora, SOMA os scores ponderados por Capacidade
            sum_pondered_scores_per_cap = cap_aligns_ma.groupby('target_id')['pondered_score'].sum()

            # SOMA os scores originais (para exibição)
            sum_original_scores_per_cap = cap_aligns_ma.groupby('target_id')['score'].sum()

            for cap_id, score_pondered_sum in sum_pondered_scores_per_cap.items():
                if cap_id not in cap_details_dict: continue # Pula se capacidade não estiver ativa

                # Aplica o Multiplicador (da tela de config)
                multiplier = multiplier_dict.get(('Capacidade', cap_id), 1.0)

                # O valor final é a Soma dos Ponderados * Multiplicador
                final_weighted_score = score_pondered_sum * multiplier
                total_capacidade_score += final_weighted_score

                details = cap_details_dict[cap_id]
                item_name = details['nome']
                # Atualiza o dicionário de detalhes
                coverage_details['capacidades'][item_name] = {
                    'Coberto (M/A)': 'Sim', 
                    'Score (Soma)': sum_original_scores_per_cap.get(cap_id, 0), # A soma original (M/A)
                    'Multiplicador': multiplier, 
                    'Valor Ponderado': final_weighted_score # O valor final
                }

    summary_scores['capacidades_score'] = total_capacidade_score
    summary_scores['capacidades_pct'] = (total_capacidade_score / META_SCORE_CAPACIDADES * 100.0) if META_SCORE_CAPACIDADES > 0 else 0

    # Arredondar scores para exibição
    summary_scores['direcionadores_score'] = round(summary_scores['direcionadores_score'], 1)
    summary_scores['direcionadores_pct'] = round(summary_scores['direcionadores_pct'], 1)
    summary_scores['capacidades_score'] = round(summary_scores['capacidades_score'], 1)
    summary_scores['capacidades_pct'] = round(summary_scores['capacidades_pct'], 1)

    return summary_scores, coverage_details

def get_driver_info(group):
    """
    Processa os direcionadores de um KPI para extrair
    max_score e textos formatados.
    """
    # Ordena por score descendente
    top_drivers = group.sort_values('score', ascending=False)

    # 1. Obter score máximo (para lógica de "Recomendado")
    max_score = top_drivers['score'].max() if not top_drivers.empty else 0

    # 2. Formatar Top 3
    top_3_list_hover = []
    top_3_list_column = []

    for _, row in top_drivers.head(3).iterrows():
        # Formato: "Mercado - 20 caracteres (Nota)"
        mercado = row.get('mercado', 'N/A')
        # AJUSTE: O texto do direcionador não está disponível aqui sem merge
        # Vamos usar o 'target_name' que já existe no all_alignments_df
        # Se 'target_name' não estiver disponível, precisaremos de um merge
        # Assumindo que faremos o merge na função principal.

        # Vamos refazer isso na função principal 'calculate_kpi_metrics_for_plotting'
        # onde temos acesso ao 'dir_details_dict'

        # --- Correção da lógica ---
        # Esta função auxiliar deve ser chamada *depois* do merge com detalhes

        mercado = row.get('mercado', 'N/A')
        texto = row.get('direcionador_texto', 'N/A')[:20] # Limita a 20 caracteres
        score_num = row['score']

        formatted_text = f"{mercado} - {texto} ({score_num:.0f})"

        top_3_list_hover.append(formatted_text)
        top_3_list_column.append(formatted_text)

    # Formatado para hover (com <br>)
    hover_text = "<br>".join(top_3_list_hover) if top_3_list_hover else "Nenhum"

    # Formatado para coluna (com , )
    column_text = ", ".join(top_3_list_column) if top_3_list_column else "N/A"

    return pd.Series({
        'max_direcionador_score': max_score,
        'top_3_drivers_hover': hover_text,
        'top_3_drivers_column': column_text
    })

def get_cap_info(group):
    """
    Processa as capacidades aderentes de um KPI para extrair
    max_score e textos formatados.
    'group' já deve conter 'capacidade_nome' e 'score'.
    """
    # Ordena pelo score de alinhamento original (descendente)
    top_caps = group.sort_values('score', ascending=False)

    # 1. Obter score máximo (para lógica de "Recomendado", se necessário)
    max_score = top_caps['score'].max() if not top_caps.empty else 0

    # 2. Formatar Top 3
    top_3_list_hover = []
    top_3_list_column = []

    for _, row in top_caps.head(3).iterrows():
        nome_cap = row.get('capacidade_nome', 'N/A')[:25] # Limita a 25 caracteres
        score_num = row['score']
        adherence_peso = row['adherence']

        # Formato Hover: "Nome Capacidade (Score: 90, Peso: 0.15)"
        formatted_text_hover = f"{nome_cap} (Score: {score_num:.0f}, Peso: {adherence_peso:.2f})"
        # Formato Coluna: "Nome Capacidade (Score: 90)"
        formatted_text_column = f"{nome_cap} ({score_num:.0f})"

        top_3_list_hover.append(formatted_text_hover)
        top_3_list_column.append(formatted_text_column)

    # Formatado para hover (com <br>)
    hover_text = "<br>".join(top_3_list_hover) if top_3_list_hover else "Nenhum"

    # Formatado para coluna (com , )
    column_text = ", ".join(top_3_list_column) if top_3_list_column else "N/A"

    return pd.Series({
        'max_capacidade_score': max_score,
        'top_3_caps_hover': hover_text,
        'top_3_caps_column': column_text
    })