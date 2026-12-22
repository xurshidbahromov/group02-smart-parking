FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/
COPY run.py ./

ENV MQTT_BROKER=127.0.0.1
ENV MQTT_PORT=1883
ENV MQTT_TOPIC_PREFIX=group02
ENV DB_BACKEND=sqlite
ENV SQLITE_PATH=/tmp/smart_parking_g2.db
ENV FLASK_HOST=0.0.0.0
ENV FLASK_PORT=5000

EXPOSE 5000

CMD ["python", "run.py"]
