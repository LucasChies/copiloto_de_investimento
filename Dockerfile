FROM python:3.11-slim

WORKDIR /app

# Evita geração de arquivos .pyc e ativa logs em tempo real no Azure
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

EXPOSE 8000

CMD ["uvicorn", "src.agente_copiloto:app", "--host", "0.0.0.0", "--port", "8000"]
