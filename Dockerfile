# Alternativa opcional al entorno virtual: reconstruye el entorno con un solo comando.
#   docker build -t sri-mpt .
#   docker run -p 8080:8080 -v ./data:/app/data sri-mpt
FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV SRI_HOST=0.0.0.0 SRI_PUERTO=8080 PYTHONUTF8=1
EXPOSE 8080
CMD ["python", "servir.py"]
