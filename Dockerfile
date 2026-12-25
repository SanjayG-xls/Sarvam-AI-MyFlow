FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY myflow myflow
RUN useradd --system --uid 10001 myflow && mkdir data && chown myflow data
USER myflow
ENV MYFLOW_DB=/app/data/myflow.sqlite
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "myflow.app:app", "--host", "0.0.0.0", "--port", "8000"]
