FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY frontend frontend
COPY data/movies.csv data/movies.csv
RUN useradd --create-home app && mkdir /storage && chown app /storage
USER app
ENV HOST=0.0.0.0 PORT=8060 DATABASE_PATH=/storage/app.db PYTHONUNBUFFERED=1
VOLUME /storage
EXPOSE 8060
HEALTHCHECK --start-period=30s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8060/api/health')"]
CMD ["python", "-m", "backend"]
