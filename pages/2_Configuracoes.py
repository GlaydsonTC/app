import streamlit as st
import pandas as pd
import os
import sys

# Adiciona a pasta raiz ao path para encontrar o módulo utils
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from utils import db_utils

st.set_page_config(page_title="Configurações", layout="wide")

st.title("⚙️ Configurações da Matriz")

st.markdown("""
Esta página permite a configuração dos parâmetros da Matriz de Aderência.
**As alterações são versionadas:** salvar uma alteração desativa o registro
antigo e cria um novo com os valores atualizados.
""")

# --- Constantes e Variáveis ---
USER_ID = "F0000001"

# --- Funções Locais ---
@st.cache_data
def load_config_data():
    """Carrega os DataFrames necessários para a página de configuração."""
    dir_mult_df = db_utils.get_active_direcionador_multipliers_df()
    cap_mult_df = db_utils.get_active_capacidade_multipliers_df()
    quadrant_lines_df = db_utils.get_active_quadrant_lines_df()
    kpis_df = db_utils.get_active_kpis_df()
    ues_df = db_utils.get_active_ues_df() 
    return dir_mult_df, cap_mult_df, quadrant_lines_df, kpis_df, ues_df 

# --- Carregar Dados ---
# Armazena os DFs originais no session_state para comparação no save
if 'config_data_loaded' not in st.session_state:
    st.session_state.original_dir_mult_df, \
    st.session_state.original_cap_mult_df, \
    st.session_state.original_quadrant_lines_df, \
    st.session_state.original_kpis_df, \
    st.session_state.ues_df = load_config_data() 
    st.session_state.config_data_loaded = True 

# --- Seção Multiplicadores - Direcionadores (ATUALIZADA) ---
st.subheader("Configuração - Direcionadores")
st.markdown("Edite o **Multiplicador** (peso) e marque quais direcionadores são **Priorizados**.")

if 'original_dir_mult_df' in st.session_state and isinstance(st.session_state.original_dir_mult_df, pd.DataFrame) and not st.session_state.original_dir_mult_df.empty:
    
    # Define a configuração da coluna
    dir_column_config = {
        "display_name": st.column_config.TextColumn("Direcionador (Mercado: Texto)", disabled=True, width="large"),
        "Valor Multiplicador": st.column_config.NumberColumn("Multiplicador", format="%.2f", step=0.1, required=True),
        "Priorizado": st.column_config.CheckboxColumn("Priorizado?", default=False) # <<<<<<< COLUNA ADICIONADA
    }
    
    # Prepara o DataFrame para edição
    # Seleciona as colunas visíveis
    print("Colunas em original_dir_mult_df:", st.session_state.original_dir_mult_df.columns) # DEBUG PRINT
    df_to_edit_dir = st.session_state.original_dir_mult_df[['display_name', 'Valor Multiplicador', 'Priorizado']].copy()

    edited_dir_mult_df = st.data_editor(
        df_to_edit_dir,
        key="editor_dir_multiplicadores",
        width='stretch', # <<<< ALTERE AQUI
        column_config=dir_column_config, 
        hide_index=True,
        num_rows="fixed"
    )

    # ==================================================================
    # CORREÇÃO DE INDENTAÇÃO: O 'if' abaixo estava indentado um nível a mais.
    # ==================================================================
    if st.button("Salvar Configuração dos Direcionadores", key="save_dir_config"):
        try:
            # Adiciona o ID original de volta para a função de salvar
            edited_dir_mult_df_full = pd.merge(
                edited_dir_mult_df,
                st.session_state.original_dir_mult_df[['display_name', 'direcionador_id', 'multiplier_id']], # Inclui multiplier_id
                on='display_name',
                how='left'
            )
            
            if 'direcionador_id' not in edited_dir_mult_df_full.columns:
                 st.error("Erro interno: Coluna 'direcionador_id' não encontrada após merge.")
            else:
                # Chama a nova função específica para salvar direcionadores
                updates_made, success = db_utils.save_direcionador_config(
                    edited_df=edited_dir_mult_df_full,
                    original_df=st.session_state.original_dir_mult_df,
                    user=USER_ID
                )
                
                if success and updates_made:
                    # Limpa o estado para forçar recarga
                    del st.session_state.config_data_loaded
                    del st.session_state.original_dir_mult_df # Deletar chaves específicas
                    if 'original_cap_mult_df' in st.session_state: del st.session_state.original_cap_mult_df
                    if 'original_quadrant_lines_df' in st.session_state: del st.session_state.original_quadrant_lines_df
                    if 'original_kpis_df' in st.session_state: 
                        del st.session_state.original_kpis_df
                    if 'ues_df' in st.session_state: 
                        del st.session_state.ues_df 
                    st.cache_data.clear() 
                    st.rerun()
        except Exception as e:
            st.error(f"Erro durante o processo de salvar direcionadores: {e}")

    # else: # Esta parte do código não parecia estar sendo usada corretamente.
    #     st.error("Erro interno: A configuração das colunas (column_config) não é um dicionário.")
else:
    st.warning("Carregando ou nenhum direcionador encontrado para configurar.")

st.divider()

# --- Seção Multiplicadores - Capacidades (Sem mudança na lógica, mas com verificações) ---
st.subheader("Configuração - Capacidades")
st.markdown("Edite o **Multiplicador** (peso) para cada Capacidade Corporativa.")

if 'original_cap_mult_df' in st.session_state and isinstance(st.session_state.original_cap_mult_df, pd.DataFrame) and not st.session_state.original_cap_mult_df.empty:
    cap_column_config = {
        "display_name": st.column_config.TextColumn("Capacidade", disabled=True, width="large"),
        "Valor Multiplicador": st.column_config.NumberColumn("Multiplicador", format="%.2f", step=0.1, required=True)
    }
    df_to_edit_cap = st.session_state.original_cap_mult_df[['display_name', 'Valor Multiplicador']].copy()

    if isinstance(cap_column_config, dict):
        # ==================================================================
        # CORREÇÃO DE BUGS (Copiar/Colar):
        # 1. 'edited_dir_mult_df' -> 'edited_cap_mult_df'
        # 2. 'df_to_edit_dir' -> 'df_to_edit_cap'
        # 3. 'dir_column_config' -> 'cap_column_config'
        # ==================================================================
        edited_cap_mult_df = st.data_editor(
            df_to_edit_cap, # CORRIGIDO
            key="editor_cap_multiplicadores",
            width='stretch', # <<<< ALTERE AQUI
            column_config=cap_column_config, # CORRIGIDO
            hide_index=True,
            num_rows="fixed"
        )

        if st.button("Salvar Multiplicadores de Capacidades", key="save_cap_mult"):
            try:
                edited_cap_mult_df_full = pd.merge(
                    edited_cap_mult_df,
                    st.session_state.original_cap_mult_df[['display_name', 'capacidade_id', 'multiplier_id']],
                    on='display_name',
                    how='left'
                )
                if 'capacidade_id' not in edited_cap_mult_df_full.columns:
                     st.error("Erro interno: Coluna 'capacidade_id' não encontrada após merge.")
                else:
                    updates_made, success = db_utils.save_capacidade_multipliers(
                        edited_df=edited_cap_mult_df_full,
                        original_df=st.session_state.original_cap_mult_df,
                        user=USER_ID
                    )
                    
                    if success and updates_made:
                        del st.session_state.config_data_loaded
                        del st.session_state.original_cap_mult_df # Deletar chave específica
                        if 'original_dir_mult_df' in st.session_state: del st.session_state.original_dir_mult_df
                        if 'original_quadrant_lines_df' in st.session_state: del st.session_state.original_quadrant_lines_df
                        if 'original_kpis_df' in st.session_state: 
                            del st.session_state.original_kpis_df
                        if 'ues_df' in st.session_state: 
                            del st.session_state.ues_df 
                        st.cache_data.clear() 
                        st.rerun()
            except Exception as e:
                 st.error(f"Erro durante o processo de salvar capacidades: {e}")
    else:
        st.error("Erro interno: A configuração das colunas de capacidade não é um dicionário.")
else:
    st.warning("Carregando ou nenhuma capacidade encontrada para configurar.")

st.divider()

# --- Seção Aderência de Capacidades por UE (NOVA SEÇÃO) ---
st.subheader("Configuração - Aderência de Capacidades por UE")
st.markdown("""
Edite o **Índice de Aderência (Peso)** de cada Capacidade para uma UE específica.
Este valor (0.0 a 1.0) será usado como ponderador no cálculo do Eixo X na Matriz.
""")

# Garante que o ues_df foi carregado
if 'ues_df' in st.session_state and not st.session_state.ues_df.empty:
    
    # 1. Selectbox para escolher a UE
    ue_list = st.session_state.ues_df.set_index('ue_id')['nome_ue'].to_dict()
    ue_options = {0: "--- Selecione uma UE ---"}
    ue_options.update({ue_id: nome for ue_id, nome in ue_list.items()})
    
    selected_ue_id_adherence = st.selectbox(
        "Selecione a UE para editar os pesos das capacidades:",
        options=ue_options.keys(),
        format_func=lambda x: ue_options[x],
        key="sb_ue_adherence"
    )

    # 2. Se uma UE foi selecionada (e não é o "Selecione...")
    if selected_ue_id_adherence != 0:
        
        # Carrega os dados de aderência para esta UE
        # Usamos uma chave de session_state para guardar os dados originais
        ue_key = f"original_adherence_df_{selected_ue_id_adherence}"
        
        if ue_key not in st.session_state:
            st.session_state[ue_key] = db_utils.get_adherence_editor_df(selected_ue_id_adherence)
        
        original_df = st.session_state[ue_key]
        
        # Prepara o DataFrame para edição
        df_to_edit_base = original_df[['nome_capacidade', 'adherence_score']].copy()
        df_to_edit = df_to_edit_base.sort_values(by='adherence_score', ascending=False)
        
        # Define a configuração da coluna
        adherence_column_config = {
            "nome_capacidade": st.column_config.TextColumn("Capacidade", disabled=True, width="large"),
            "adherence_score": st.column_config.NumberColumn(
                "Índice de Aderência (Peso)", 
                format="%.3f", 
                step=0.01, 
                required=True, 
                min_value=0.0, 
                #max_value=1.0,
                help="Score bruto de aderência (ex: 11, 50, 100). O valor ajustado (0.0-1.0) será recalculado automaticamente." 
            )
        }

        # 3. Renderiza o editor
        edited_adherence_df = st.data_editor(
            df_to_edit,
            key=f"editor_adherence_{selected_ue_id_adherence}",
            width='stretch',
            column_config=adherence_column_config,
            hide_index=True,
            num_rows="dynamic" # Permite que todas as capacidades sejam mostradas
        )

        # 4. Botão de Salvar
        if st.button("Salvar Aderência da UE", key=f"save_adherence_{selected_ue_id_adherence}"):
            
            # --- INÍCIO DO LOGGING DE DEPURAÇÃO ---
            st.info("Iniciando salvamento... Verificando DataFrames (ver console/terminal para detalhes).")
            print("\n--- DEBUG: DADOS ANTES DE SALVAR (Aderência) ---")
            
            try:
                if 'original_df' in locals() and original_df is not None:
                    print("original_df (do session_state) - Colunas:")
                    print(original_df.columns)
                    st.write("`original_df` (do session_state) - Colunas:", original_df.columns)
                    print(original_df.head(2)) # Mostra as primeiras 2 linhas
                else:
                    print("ERRO: original_df não foi encontrado.")
                    st.error("Erro interno: `original_df` não encontrado.")

                if 'edited_adherence_df' in locals() and edited_adherence_df is not None:
                    print("edited_adherence_df (do data_editor) - Colunas:")
                    print(edited_adherence_df.columns)
                    st.write("`edited_adherence_df` (do data_editor) - Colunas:", edited_adherence_df.columns)
                    print(edited_adherence_df.head(2)) # Mostra as primeiras 2 linhas
                else:
                    print("ERRO: edited_adherence_df não foi encontrado.")
                    st.error("Erro interno: `edited_adherence_df` não encontrado.")
                
                print("--- FIM DO DEBUG ---\n")
            except Exception as e:
                st.error(f"Erro DURANTE o logging: {e}")
            # --- FIM DO LOGGING DE DEPURAÇÃO ---

            try:
                # Chama a nova função de salvamento em db_utils
                # CORREÇÃO: Passa os DataFrames "limpos" (sem .set_index())
                # A função 'save_ue_capability_adherence' agora lida com a lógica de junção.
                updates_made, success = db_utils.save_ue_capability_adherence(
                    edited_df=edited_adherence_df, 
                    original_df=original_df,
                    ue_id=selected_ue_id_adherence,
                    user=USER_ID
                )
                
                if success and updates_made:
                    # Limpa o cache desta UE e o cache global
                    del st.session_state[ue_key]
                    st.cache_data.clear()
                    st.rerun()
            
            except Exception as e:
                st.error(f"Erro durante o processo de salvar aderências: {e}")
else:
    st.warning("Carregando ou nenhuma UE encontrada para configurar.")

st.divider() # Adiciona um divisor após a nova seção

# --- Seção de Linhas dos Quadrantes (Lógica de exibição corrigida) ---
st.subheader("Linhas dos Quadrantes do Gráfico")
st.markdown("Edite os valores das linhas que definem os quadrantes (Eixo X = Capacidades, Eixo Y = Responsabilidade).")

lines_column_config = {
    "Eixo": st.column_config.TextColumn("Eixo", disabled=True, width="small"),
    "Valor": st.column_config.NumberColumn("Valor Limite (0-100)", format="%.1f", step=1.0, required=True, min_value=0, max_value=100),
    "ID": st.column_config.NumberColumn("ID (do DB)", disabled=True, width="small") # ID é 'None' se não existir
}

# 1. Garante que temos as duas linhas X e Y como base
df_linhas_base = pd.DataFrame({'Eixo': ['X', 'Y']})

# 2. Prepara os dados atuais do DB (pode estar vazio)
if 'original_quadrant_lines_df' in st.session_state and isinstance(st.session_state.original_quadrant_lines_df, pd.DataFrame) and not st.session_state.original_quadrant_lines_df.empty:
    # Se o DB tiver dados, usa-os
    df_linhas_atuais_valor = st.session_state.original_quadrant_lines_df.set_index('Eixo')['Valor']
    df_linhas_atuais_id = st.session_state.original_quadrant_lines_df.set_index('Eixo')['ID']
else:
    # Se o DB estiver vazio, cria Series vazias para o join
    df_linhas_atuais_valor = pd.Series(dtype='float64', name='Valor')
    df_linhas_atuais_id = pd.Series(dtype='object', name='ID')

# 3. Junta a base ('X', 'Y') com os valores atuais e preenche com default se faltar
df_to_edit_lines = df_linhas_base.join(df_linhas_atuais_valor, on='Eixo').fillna(50.0) # Default 50 se faltar
df_to_edit_lines = df_to_edit_lines.join(df_linhas_atuais_id, on='Eixo') # ID ficará 'None' se não existir

# 4. Renderiza o editor (agora sempre visível)
edited_lines_df = st.data_editor(
    df_to_edit_lines,
    key="editor_linhas",
    width='stretch',
    column_config=lines_column_config,
    hide_index=True,
    num_rows="fixed"
)

# 5. Lógica de salvamento (UPSERT) - (A mesma da etapa anterior, sem auditoria)
if st.button("Salvar Linhas dos Quadrantes", key="save_lines"):
    
    timestamp = db_utils.get_current_timestamp()
    error_count = 0
    success_count = 0

    # Lógica de UPSERT (INSERT OR UPDATE)
    upsert_query = """
    INSERT INTO quadrant_lines (axis, value, created_at, updated_at, updated_by, status)
    VALUES (?, ?, ?, ?, ?, 'ON')
    ON CONFLICT(axis) WHERE status = 'ON'
    DO UPDATE SET
        value = excluded.value,
        updated_at = excluded.updated_at,
        updated_by = excluded.updated_by;
    """
    
    for index, row in edited_lines_df.iterrows():
        axis = row['Eixo']
        new_value = row['Valor']

        if not axis or axis not in ['X', 'Y'] or pd.isna(new_value):
            st.warning(f"Ignorando linha {index+1} das linhas por dados inválidos.")
            continue
        
        params = (axis, new_value, timestamp, timestamp, USER_ID)
        
        result = db_utils.execute_query(upsert_query, params, commit=True)
        
        if result is None:
            st.error(f"Erro de DB ao salvar (UPSERT) a linha para o Eixo {axis}.")
            error_count += 1
        else:
            success_count += 1

    if error_count == 0:
        st.success(f"{success_count} linhas dos quadrantes salvas com sucesso!")
        
        # Limpar caches para forçar recarga dos novos valores
        if 'config_data_loaded' in st.session_state: del st.session_state.config_data_loaded
        if 'original_dir_mult_df' in st.session_state: del st.session_state.original_dir_mult_df
        if 'original_cap_mult_df' in st.session_state: del st.session_state.original_cap_mult_df
        if 'original_quadrant_lines_df' in st.session_state: del st.session_state.original_quadrant_lines_df
        if 'original_kpis_df' in st.session_state: 
            del st.session_state.original_kpis_df
        if 'ues_df' in st.session_state: 
            del st.session_state.ues_df 
        st.cache_data.clear() 
        st.rerun()
    else:
        st.error(f"Erro ao salvar {error_count} linhas. Verifique os logs.")

# O 'else' que mostrava o warning foi removido.

# st.divider()
# 
# # --- Seção de Consulta de KPIs (com width='stretch') ---
# st.subheader("Consulta de KPIs Cadastrados")
# st.markdown("Visualize os KPIs atualmente ativos no sistema.")

# if 'original_kpis_df' in st.session_state and isinstance(st.session_state.original_kpis_df, pd.DataFrame) and not st.session_state.original_kpis_df.empty:
#     filter_kpi = st.text_input("Filtrar KPI por nome:", key="filter_kpi_text")
#     if filter_kpi:
#         filtered_kpis_df = st.session_state.original_kpis_df[
#             st.session_state.original_kpis_df['indicador'].str.contains(filter_kpi, case=False, na=False)
#         ]
#     else:
#         filtered_kpis_df = st.session_state.original_kpis_df

#     st.dataframe(
#         filtered_kpis_df[['indicador', 'conceito', 'tema_gestor']],
#         width='stretch', # CORREÇÃO use_container_width
#         hide_index=True,
#          column_config={
#             "indicador": "Indicador",
#             "conceito": "Conceito",
#             "tema_gestor": "Tema Gestor"
#         }
#     )
# else:
#     st.warning("Nenhum KPI encontrado no banco de dados.")
