FROM python:3.13-slim
RUN pip install --no-cache-dir --disable-pip-version-check websockets==17.4 \
 && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin koop \
 && mkdir /data && chown koop /data
COPY koop_server.py discord_login.py /app/
USER koop
ENV KOOP_DB=/data/koop.db PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
VOLUME /data
EXPOSE 8770
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s \
 CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8770/health', timeout=4)"]
ENTRYPOINT ["python", "/app/koop_server.py"]
