FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 FUNDIQ_DATA_DIR=/data
WORKDIR /app
COPY pyproject.toml README.md LICENSE NOTICE ./
COPY fundiq ./fundiq
RUN pip install --no-cache-dir . && useradd -m fundiq && mkdir /data && chown fundiq /data
USER fundiq
VOLUME /data
EXPOSE 8787
# Inside a container we must listen on 0.0.0.0, so an access token is mandatory.
CMD ["fundiq", "serve", "--host", "0.0.0.0", "--port", "8787"]
