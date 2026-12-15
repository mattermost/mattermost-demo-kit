FROM python:3.12-slim
RUN pip install --no-cache-dir xmlschema==4.3.2 aiohttp==3.14.5
WORKDIR /app
COPY guard.py /app/guard.py
COPY panel /app/panel
USER 65534
CMD ["python", "-u", "/app/guard.py"]
