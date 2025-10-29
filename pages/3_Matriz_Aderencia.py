import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os
import sys
import numpy as np

# Adiciona a pasta raiz ao path para encontrar o módulo utils
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from utils import db_utils, data_processing

st.set_page_config(page_title="Matriz de Aderência", layout="wide")

st.title("📊 Matriz de Aderência")

st.markdown("""
Selecione uma Unidade Estratégica (UE) para visualizar os KPIs associados
e simular a composição final para avaliação.
""")

# --- Constantes e Variáveis ---
USER_ID = "F0000001"
QUAD_COLORS = {
    'bottom_left': 'rgba(230, 230, 230, 0.8)',  # Cinza claro
    'bottom_right': 'rgba(200, 220, 230, 0.8)', # Azul claro
    'top_left': 'rgba(230, 220, 200, 0.8)',   # Laranja claro (ou use #fff3e0 para um tom pêssego)
    'top_right': 'rgba(200, 230, 200, 0.8)'    # Verde claro
}

# --- Carregar Dados Globais (com cache) ---
@st.cache_data(ttl=600)
def load_all_data():
    """Carrega todos os dados necessários para a matriz de uma vez."""
    all_kpis_df = db_utils.get_active_kpis_df()
    all_alignments_df = db_utils.get_all_active_alignments_df()
    initial_recommendations_df = db_utils.get_initial_recommendations_df()
    ues_df = db_utils.get_active_ues_df()
    multiplier_dict = db_utils.get_multiplier_dict()
    quadrant_lines_dict = db_utils.get_quadrant_lines_dict()
    dir_details_dict = db_utils.get_direcionador_details_dict()
    cap_details_dict = db_utils.get_capacidade_details_dict()
    # <<< ADICIONE ESTA LINHA >>>
    ue_capability_adherence_dict = db_utils.get_ue_capability_adherence_dict() 

    return all_kpis_df, all_alignments_df, initial_recommendations_df, ues_df, \
        multiplier_dict, quadrant_lines_dict, dir_details_dict, cap_details_dict, \
        ue_capability_adherence_dict

try:
    all_kpis_df, all_alignments_df, initial_recommendations_df, ues_df, \
    multiplier_dict, quadrant_lines_dict, dir_details_dict, cap_details_dict, \
    ue_capability_adherence_dict = load_all_data()
except Exception as e:
    st.error(f"Erro fatal ao carregar dados iniciais: {e}")
    st.stop() 

# --- Estado da Sessão ---
if 'current_selection' not in st.session_state: st.session_state.current_selection = {}
if 'selected_ue_id' not in st.session_state: st.session_state.selected_ue_id = None
if 'selected_ue_name' not in st.session_state: st.session_state.selected_ue_name = None
if 'kpis_plot_df' not in st.session_state: st.session_state.kpis_plot_df = pd.DataFrame()
if 'sb_selected_ue' not in st.session_state: st.session_state.sb_selected_ue = "" 

# --- Filtro de UE ---
ue_name_list = [""] + sorted(ues_df['nome_ue'].tolist())
selected_ue_name_from_box = st.selectbox(
    "Selecione a Unidade Estratégica (UE):",
    options=ue_name_list,
    # Tenta manter a seleção anterior, se houver
    index=ue_name_list.index(st.session_state.selected_ue_name) if st.session_state.selected_ue_name in ue_name_list else 0,
    key="sb_selected_ue"
)

# --- Lógica Principal (Executa quando uma UE é selecionada) ---
if selected_ue_name_from_box:
    ue_changed = selected_ue_name_from_box != st.session_state.selected_ue_name

    if ue_changed:
        st.session_state.selected_ue_name = selected_ue_name_from_box
        selected_row = ues_df[ues_df['nome_ue'] == st.session_state.selected_ue_name]
        
        if not selected_row.empty:
            st.session_state.selected_ue_id = int(selected_row['ue_id'].iloc[0])

            # Calcular métricas de plotagem
            st.session_state.kpis_plot_df = data_processing.calculate_kpi_metrics_for_plotting(
                all_kpis_df.copy(),
                all_alignments_df,
                dir_details_dict,
                cap_details_dict,
                ue_capability_adherence_dict,
                st.session_state.selected_ue_id
            )

            # Tenta carregar a última simulação (prioriza parcial)
            sim_id, selection = db_utils.get_latest_simulation(st.session_state.selected_ue_id, is_final=None) # Carrega parcial ou final
            
            if selection is not None:
                st.session_state.current_selection = selection
                sim_type = "parcial" if db_utils.execute_query("SELECT is_final FROM simulations WHERE simulation_id = ?", (sim_id,), fetch_one=True)['is_final'] == 0 else "final"
                st.info(f"Carregada última simulação {sim_type} salva (ID: {sim_id}).")
            else:
                # Carrega recomendações iniciais
                initial_recs_ue = initial_recommendations_df[initial_recommendations_df['ue_id'] == st.session_state.selected_ue_id]
                selection_dict = {
                    row['kpi_id']: bool(row['initial_recommendation'])
                    for index, row in initial_recs_ue.iterrows()
                }
                all_kpi_ids_in_db = set(all_kpis_df['kpi_id'].unique())
                for kpi_id in all_kpi_ids_in_db:
                    if kpi_id not in selection_dict:
                         selection_dict[kpi_id] = False
                st.session_state.current_selection = selection_dict
                st.info("Nenhuma simulação salva encontrada. Carregando recomendações iniciais.")
        else:
            # Reseta o estado se a seleção for limpa ("")
            st.session_state.selected_ue_id = None
            st.session_state.selected_ue_name = ""
            st.session_state.current_selection = {}
            st.session_state.kpis_plot_df = pd.DataFrame()

    # --- Container Principal ---
    if st.session_state.selected_ue_id is not None and not st.session_state.kpis_plot_df.empty:
        
        # Filtrar KPIs selecionados
        selected_kpi_ids_list = [k_id for k_id, selected in st.session_state.current_selection.items() if selected]
        kpis_to_plot = st.session_state.kpis_plot_df[st.session_state.kpis_plot_df['kpi_id'].isin(selected_kpi_ids_list)]

        # --- Gráfico de Bolhas (ATUALIZADO) ---
        st.subheader(f"Matriz de Aderência ({len(kpis_to_plot)} KPIs selecionados)")
        
        # --- INÍCIO DA MODIFICAÇÃO: LIMITE X DINÂMICO / LIMITE Y FIXO ---
        # Define os limites do gráfico
        plot_max_x = 100.0
        plot_max_y = 105.0 # Fixo em 105 (100 + 5 de margem)

        if not kpis_to_plot.empty:
            # Pega o valor máximo de X e adiciona uma margem (ex: 5%)
            # Garante que o mínimo seja 100
            plot_max_x = max(100.0, kpis_to_plot['x_Capacidade_jittered'].max() * 1.05)
        
        # Arredonda para cima para garantir que a margem funcione
        plot_max_x = np.ceil(plot_max_x)
        # --- FIM DA MODIFICAÇÃO ---
        
        fig = go.Figure()

        # Adicionar Shapes dos Quadrantes
        line_x = quadrant_lines_dict.get('X', 50.0)
        line_y = quadrant_lines_dict.get('Y', 50.0)
        fig.add_shape(type="rect", xref="x", yref="y", x0=0, y0=0, x1=line_x, y1=line_y,
                      fillcolor=QUAD_COLORS['bottom_left'], layer="below", line_width=0, opacity=0.5)
        fig.add_shape(type="rect", xref="x", yref="y", x0=line_x, y0=0, x1=plot_max_x, y1=line_y,
                      fillcolor=QUAD_COLORS['bottom_right'], layer="below", line_width=0, opacity=0.5)
        fig.add_shape(type="rect", xref="x", yref="y", x0=0, y0=line_y, x1=line_x, y1=plot_max_y,
                      fillcolor=QUAD_COLORS['top_left'], layer="below", line_width=0, opacity=0.5)
        fig.add_shape(type="rect", xref="x", yref="y", x0=line_x, y0=line_y, x1=plot_max_x, y1=plot_max_y,
                      fillcolor=QUAD_COLORS['top_right'], layer="below", line_width=0, opacity=0.5)

        if not kpis_to_plot.empty:
            # Agrupar por cor para criar legenda
            for color_cat, group_df in kpis_to_plot.groupby('color_category'):
                fig.add_trace(go.Scatter(
                    x=group_df['x_Capacidade_jittered'],
                    y=group_df['y_Responsabilidade_jittered'],
                    mode='markers',
                    marker=dict(
                        size=group_df['size_mapped'], 
                        color=data_processing.PRIORIZADO_COLOR_MAP.get(color_cat),
                        opacity=0.7,
                        sizemode='diameter',
                        line=dict(width=1, color='DarkSlateGrey')
                    ),
                    name=color_cat, 
                    text=group_df['indicador'], 
                    # --- Adicionado top_3_drivers_hover ao customdata ---
                    customdata=np.stack((
                        group_df['x_Capacidade'], 
                        group_df['y_Responsabilidade'], 
                        group_df['direcionador_score'], 
                        group_df['size_category'], 
                        group_df['responsabilidade_level'],
                        group_df['top_3_drivers_hover'],
                        group_df['top_3_caps_hover'] 
                    ), axis=-1),
                    # --- Atualizado hovertemplate ---
                    hovertemplate=(
                        "<b>%{text}</b><br><br>" +
                        "Alinh. Capacidades (Eixo X): %{customdata[0]:.1f}<br>" +
                        f"Alinh. Responsabilidade (Eixo Y): %{{customdata[1]:.1f}} (Nível: %{{customdata[4]}})<br>" +
                        "Alinh. Direcionadores (Tamanho): %{customdata[2]:.1f} (Nível: %{customdata[3]})" +
                        "<br><br><b>Top Direcionadores:</b><br>%{customdata[5]}" +
                        "<br><b>Top Capacidades:</b><br>%{customdata[6]}" +
                        "<extra></extra>"
                    )
                ))
        
        # ==================================================================
        # CORREÇÃO DE INDENTAÇÃO: Bloco 'fig.add_trace' duplicado e mal indentado foi REMOVIDO daqui.
        # O erro 'unexpected indent' na linha 'else:' era causado por este bloco.
        # ==================================================================

        else:
            st.info("Nenhum KPI selecionado para exibir no gráfico.")
        
        # Adicionar linhas de quadrante
        fig.add_vline(x=line_x, line_width=1, line_dash="dash", line_color="grey")
        fig.add_hline(y=line_y, line_width=1, line_dash="dash", line_color="grey")

        # Ajustes de layout
        fig.update_layout(
            xaxis_title="Alinhamento Médio com Capacidades (Eixo X)",
            yaxis_title=f"Alinh. Responsabilidade ({st.session_state.selected_ue_name}) (Eixo Y)",
            xaxis=dict(range=[-5, None]), # Margem
            yaxis=dict(range=[-5, 105]), # Margem
            margin=dict(l=20, r=20, t=40, b=20),
            legend_title_text='Direcionador Priorizado',
            showlegend=True,
            height=600
        )
        st.plotly_chart(fig, width='stretch')
        st.caption("O *tamanho* da bolha representa o Alinhamento Médio com Direcionadores (Baixo/Médio/Alto).")

        # Adiciona legenda de tamanho aprimorada
        st.markdown("""
        **Legenda do Tamanho da Bolha (Alinhamento Médio com Direcionadores):**
        * <span style="font-size: 10px;">⚫</span> Baixo (0-59)
        * <span style="font-size: 16px;">⚫</span> Médio (60-79)
        * <span style="font-size: 22px;">⚫</span> Alto (80-100)
        """, unsafe_allow_html=True)

        st.divider()

        # --- Tabela Resumo ---
        st.subheader("Cálculo de Cobertura Estratégica")
        summary_scores, coverage_details = data_processing.calculate_coverage(
            selected_kpi_ids_list,
            all_alignments_df,
            multiplier_dict,
            dir_details_dict,
            cap_details_dict,
            ue_capability_adherence_dict,
            st.session_state.selected_ue_id
        )

        col_sum1, col_sum2 = st.columns(2)
        with col_sum1:
            st.metric(
                label=f"Score Direcionadores (Equilíbrio {data_processing.META_SCORE_DIRECIONADORES})",
                value=f"{summary_scores['direcionadores_score']}",
                delta=f"{summary_scores['direcionadores_pct']}% da Meta"
            )
        with col_sum2:
            st.metric(
                label=f"Score Capacidades (Equilíbrio {data_processing.META_SCORE_CAPACIDADES})",
                value=f"{summary_scores['capacidades_score']}",
                delta=f"{summary_scores['capacidades_pct']}% da Meta"
            )

        with st.expander("Detalhes do Cálculo de Cobertura"):
            df_details_dir = pd.DataFrame.from_dict(coverage_details['direcionadores'], orient='index')
            if not df_details_dir.empty:
                st.markdown("**Direcionadores** (Considera apenas KPIs selecionados com alinhamento M/A; usa score Máximo)")
                df_details_dir = df_details_dir.sort_values(by='Coberto (M/A)', ascending=False)
                st.dataframe(df_details_dir, width='stretch') 
            else:
                st.markdown("**Direcionadores**: Nenhum direcionador encontrado.")

            df_details_cap = pd.DataFrame.from_dict(coverage_details['capacidades'], orient='index')
            if not df_details_cap.empty:
                st.markdown("**Capacidades** (Considera apenas KPIs selecionados com alinhamento M/A; Soma os scores)")
                df_details_cap = df_details_cap.sort_values(by='Coberto (M/A)', ascending=False)
                st.dataframe(df_details_cap, width='stretch') 
            else:
                st.markdown("**Capacidades**: Nenhuma capacidade encontrada.")
                
        st.divider()

        # --- Lista Selecionável de KPIs (ATUALIZADA com filtro) ---
        st.subheader(f"Seleção de KPIs para {st.session_state.selected_ue_name}")
        st.markdown("Marque ou desmarque os KPIs para simular o impacto na matriz e na cobertura.")

        # Preparar DataFrame base para editor
        kpis_for_editor = st.session_state.kpis_plot_df[[
            'kpi_id', 'indicador', 'y_Responsabilidade', 'x_Capacidade', 'direcionador_score',
            'color_category',
            'max_direcionador_score', 'top_3_drivers_column',
            'max_capacidade_score', 'top_3_caps_column' 
        ]].copy()
        kpis_for_editor = kpis_for_editor.rename(columns={
            'y_Responsabilidade': 'Score Resp.',
            'x_Capacidade': 'Score Cap.',
            'direcionador_score': 'Score Dir. (Médio)', 
            'color_category': 'Priorizado',
            'top_3_drivers_column': 'Top Direcionadores',
            'top_3_caps_column': 'Top Capacidades' 
            })

        # Adicionar coluna de recomendação inicial
        kpis_for_editor['Recomendado'] = np.where(
            (kpis_for_editor['Score Resp.'] >= 80) & (kpis_for_editor['max_direcionador_score'] >= 80), 
            'Sim', 
            'Não'
        )
        # Adicionar coluna de seleção baseada no estado atual
        kpis_for_editor['Selecionado'] = kpis_for_editor['kpi_id'].map(lambda x: st.session_state.current_selection.get(x, False))
        
        # Mapear 'indicador' para 'kpi_id' para a lógica de atualização
        indicator_to_kpi_id_map = kpis_for_editor.set_index('indicador')['kpi_id'].to_dict()

        # Filtro (UX)
        filter_option = st.radio(
            "Filtrar KPIs:",
            ["Todos", "Apenas Recomendados", "Apenas Não Recomendados", "Apenas Selecionados"],
            index=0, horizontal=True, key=f"kpi_filter_{st.session_state.selected_ue_id}"
        )
        
        df_display_editor = kpis_for_editor.copy()
        if filter_option == "Apenas Recomendados":
            df_display_editor = df_display_editor[df_display_editor['Recomendado'] == 'Sim']
        elif filter_option == "Apenas Não Recomendados":
            df_display_editor = df_display_editor[df_display_editor['Recomendado'] == 'Não']
        elif filter_option == "Apenas Selecionados":
             df_display_editor = df_display_editor[df_display_editor['Selecionado'] == True]

        # Ordenar (depois de filtrar)
        df_display_editor = df_display_editor.sort_values(
            by=['Selecionado', 'Recomendado', 'Score Resp.'],
            ascending=[False, False, False]
        )

        editor_column_config = {
            "indicador": st.column_config.TextColumn("Indicador KPI", disabled=True, width="large"),
            "Score Resp.": st.column_config.NumberColumn("Alinh. Resp. (Y)", format="%.0f", disabled=True),
            "Score Cap.": st.column_config.NumberColumn("Alinh. Cap. (X)", format="%.0f", disabled=True),
            "Score Dir. (Médio)": st.column_config.NumberColumn("Alinh. Dir. (Tamanho)", format="%.0f", disabled=True),
            "Priorizado": st.column_config.TextColumn("Priorizado? (Cor)", disabled=True),
            "Recomendado": st.column_config.TextColumn("Recomendado?", disabled=True),
            "Top Direcionadores": st.column_config.TextColumn("Top Direcionadores", disabled=True, width="medium"), 
            "Top Capacidades": st.column_config.TextColumn("Top Capacidades", disabled=True, width="medium"), 
            "Selecionado": st.column_config.CheckboxColumn("Selecionar?", default=False)
        }

        edited_df = st.data_editor(
            df_display_editor[[ 
                'indicador', 'Score Resp.', 'Score Cap.', 'Score Dir. (Médio)', 
                'Priorizado', 'Recomendado', 'Top Direcionadores', 
                'Top Capacidades', 'Selecionado' 
            ]],
            key=f"kpi_selector_{st.session_state.selected_ue_id}",
            width='stretch',
            column_config=editor_column_config,
            disabled=['indicador', 'Score Resp.', 'Score Cap.', 'Score Dir. (Médio)', 
                'Priorizado', 'Recomendado', 'Top Direcionadores', 
                'Top Capacidades'], 
            hide_index=True
        )

        # --- Atualizar o Estado da Seleção ---
        changed = False
        for index, row in edited_df.iterrows():
            indicator_name = row['indicador']
            kpi_id = indicator_to_kpi_id_map.get(indicator_name)
            
            if kpi_id is not None:
                 current_state = st.session_state.current_selection.get(kpi_id, False)
                 new_state = bool(row['Selecionado'])
                 if current_state != new_state:
                     st.session_state.current_selection[kpi_id] = new_state
                     changed = True
            else:
                 print(f"WARN: Não foi possível encontrar kpi_id para '{indicator_name}' ao atualizar estado.")

        if changed:
            # O rerun automático do st.data_editor fará o resto
            st.rerun()

        st.divider()

        # --- Botões de Ação (Lógica de save ATUALIZADA) ---
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Salvar Simulação Parcial", key="save_partial"):
                if db_utils.save_simulation(
                    st.session_state.selected_ue_id,
                    st.session_state.current_selection,
                    is_final=False,
                    user=USER_ID
                ):
                    st.success("Simulação parcial salva com sucesso!")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error("Falha ao salvar a simulação parcial.")
        with col2:
            if st.button("Salvar Composição Final", key="save_final", type="primary"):
                 if db_utils.save_simulation(
                    st.session_state.selected_ue_id,
                    st.session_state.current_selection,
                    is_final=True,
                    user=USER_ID
                ):
                    st.success("Composição final salva com sucesso!")
                    st.balloons()
                    st.cache_data.clear()
                    # Limpa o estado da UE para forçar recarga limpa
                    st.session_state.current_selection = {}
                    st.session_state.selected_ue_id = None
                    st.session_state.selected_ue_name = ""
                    st.session_state.kpis_plot_df = pd.DataFrame()
                    st.session_state.sb_selected_ue = ""
                    st.rerun()
                 else:
                    st.error("Falha ao salvar a composição final.")

else:
    st.info("Por favor, selecione uma UE na caixa de seleção acima para começar.")
