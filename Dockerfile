FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src src
COPY web web
COPY data/sections data/sections
# Ollama runs outside the container. On Linux also pass --add-host=host.docker.internal:host-gateway
ENV OLLAMA_URL=http://host.docker.internal:11434
RUN useradd --create-home app && mkdir -p data/cache && chown app data/cache
USER app
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "legal_ai.api:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
