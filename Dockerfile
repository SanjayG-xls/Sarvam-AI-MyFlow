FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY myflow myflow
RUN useradd --system --uid 10001 myflow && mkdir data && chown myflow data
USER myflow
ENV MYFLOW_DB=/app/data/myflow.sqlite
EXPOSE 8000
ENV PORT=8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/health', timeout=3).close()"]
CMD ["sh", "-c", "exec python -m uvicorn myflow.app:app --host 0.0.0.0 --port \"${PORT}\" --no-proxy-headers"]
