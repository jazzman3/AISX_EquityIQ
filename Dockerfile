FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m equity && mkdir /srv/data && chown equity:equity /srv/data
COPY app app
USER equity
ENV EQUITYIQ_DB=/srv/data/equityiq.db PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
