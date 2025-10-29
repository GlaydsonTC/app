import os
import sqlite3

def list_files(startpath, output_file):
    """
    Gera uma representação em árvore da estrutura de diretórios e o conteúdo
    dos arquivos, incluindo o schema e dados de bancos de dados SQLite.
    """
    tree_structure = []
    file_contents = []

    for root, dirs, files in os.walk(startpath):
        # Excluir diretórios não relevantes para a análise do código
        exclude_dirs = {'.venv', '.idea', '__pycache__', 'venv', '.git'}
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        
        level = root.replace(startpath, '').count(os.sep)
        indent = ' ' * 4 * level
        
        # Adiciona o diretório atual à estrutura da árvore
        # Apenas se não for o diretório raiz (que já é implícito)
        if level > 0:
            tree_structure.append(f"{indent}{os.path.basename(root)}/")
        
        subindent = ' ' * 4 * (level + 1)

        for file in sorted(files): # Ordena os arquivos para consistência
            # Filtra os arquivos que queremos analisar
            if file.endswith(('.py', '.txt', '.html', '.ipynb')) and not file.startswith('TREE'):
                tree_structure.append(f"{subindent}{file}")
                filepath = os.path.join(root, file)

                # --- Lógica para ler arquivos de texto ---
                if file.endswith(('.py', '.txt', '.html', '.db', '.ipynb')):
                # if file.endswith(('.py', '.txt', '.html')):
                    file_contents.append(f"\n--- Conteúdo de: {filepath} ---\n")
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            content = f.read()
                            file_contents.append(content)
                    except Exception as e:
                        file_contents.append(f"Erro ao ler o arquivo: {e}")
                
                # --- Lógica CORRIGIDA para ler arquivos .db ---
                elif file.endswith('.db'):
                    file_contents.append(f"\n--- Conteúdo do Banco de Dados: {filepath} ---\n")
                    try:
                        conn = sqlite3.connect(filepath)
                        cursor = conn.cursor()

                        # Pega o nome de todas as tabelas
                        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
                        tables = cursor.fetchall()

                        if not tables:
                            file_contents.append("O banco de dados está vazio (sem tabelas).\n")
                        else:
                            for table in tables:
                                table_name = table[0]
                                file_contents.append(f"Tabela: {table_name}")
                                try:
                                    # Pega as colunas
                                    cursor.execute(f'PRAGMA table_info("{table_name}");')
                                    column_info = cursor.fetchall()
                                    column_names = [info[1] for info in column_info]
                                    file_contents.append(f"  Colunas: {', '.join(column_names)}")

                                    # Pega as primeiras 10 linhas
                                    cursor.execute(f'SELECT * FROM "{table_name}" LIMIT 10;')
                                    rows = cursor.fetchall()
                                    
                                    if not rows:
                                        file_contents.append("  (A tabela está vazia)\n")
                                    else:
                                        file_contents.append("  Dados (amostra):")
                                        for row in rows:
                                            file_contents.append(f"    {row}")
                                        file_contents.append("") # Linha em branco para separar

                                except Exception as e:
                                    file_contents.append(f"  Erro ao ler dados da tabela {table_name}: {e}\n")
                        conn.close()
                    except Exception as e:
                        file_contents.append(f"Erro ao processar o arquivo .db: {e}\n")

    # Escreve o resultado final no arquivo de saída
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("--- Estrutura do Projeto ---\n\n")
        f.write(f"{os.path.basename(os.path.abspath(startpath))}/\n")
        for line in tree_structure:
            f.write(f"{line}\n")
        
        f.write("\n\n--- Conteúdo dos Arquivos ---\n")
        for content_part in file_contents:
            f.write(f"{content_part}\n")

# --- Execução do Script ---
start_directory = '.'
output_file = 'TREE.txt'
list_files(start_directory, output_file)

print(f"A árvore do diretório e o conteúdo dos arquivos foram salvos em {output_file}")
