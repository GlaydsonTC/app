import streamlit as st

st.set_page_config(
    page_title="Matriz de Aderência - Conexão",
    page_icon="🎯",
    layout="wide", # Usa a largura total da página
    initial_sidebar_state="expanded" # Mantém a barra lateral aberta por padrão
)

st.title("🎯 Matriz de Aderência - Conexão")

st.markdown("""
Bem-vindo à ferramenta Matriz de Aderência - Conexão!

Esta aplicação permite a análise e definição de KPIs (Indicadores Chave de Desempenho)
para as Unidades Estratégicas (UEs) do Banco, visualizando o alinhamento com
Direcionadores Estratégicos, Capacidades Corporativas e Responsabilidades da UE.

**Funcionalidades Principais:**

* **Visualização da Matriz:** Gráfico interativo que posiciona os KPIs com base em seus alinhamentos.
* **Simulação:** Selecione ou desmarque KPIs para visualizar o impacto na cobertura estratégica.
* **Configuração:** Ajuste multiplicadores e linhas dos quadrantes.
* **Auditoria:** Rastreabilidade das alterações e seleções.

**Navegue pelas páginas na barra lateral à esquerda para começar.**
""")

st.sidebar.success("Selecione uma página acima.")

st.info("Utilize a barra lateral para navegar entre as seções da aplicação.")