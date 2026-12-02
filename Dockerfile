FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 GELAND_DATA=/data PORT=8080
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home geland && mkdir /data && chown geland:geland /data
COPY geland ./geland
COPY component-registry.json .
USER geland
EXPOSE 8080
VOLUME ["/data"]
CMD ["python", "-m", "geland.server"]
