# 1. Pega uma máquina limpa já com o Miniconda instalado
FROM continuumio/miniconda3

# 2. Define a pasta de trabalho lá no servidor
WORKDIR /app

# 3. Copia a nossa lista de peças e instala o ambiente cad_env
COPY environment.yml .
RUN conda env create -f environment.yml

# 4. Copia o nosso código de simulação (app.py) para o servidor
COPY . .

# 5. Abre a porta 8501 (a porta oficial do Streamlit)
EXPOSE 8501

# 6. Liga a máquina, ativando o ambiente e rodando a simulação
CMD ["conda", "run", "--no-capture-output", "-n", "cad_env", "streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]