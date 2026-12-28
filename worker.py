import csv
import json
import os
import time
from pathlib import Path

import pika
from prometheus_client import Counter, start_http_server

RABBIT_HOST = os.environ.get("RABBITMQ_HOST", "localhost")
LOG = Path("data/question_log.csv")

PROCESSED = Counter("questions_processed_total", "Questions written to the log", ["outcome"])


def write_row(event):
    LOG.parent.mkdir(exist_ok=True)
    is_new = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(["time", "question", "outcome", "site"])
        w.writerow([event["time"], event["question"], event["outcome"], event["site"]])


def callback(ch, method, props, body):
    event = json.loads(body)
    write_row(event)
    PROCESSED.labels(outcome=event["outcome"]).inc()
    ch.basic_ack(delivery_tag=method.delivery_tag)  # confirm only after the write succeeds


def main():
    start_http_server(8001)  # metrics page for Prometheus
    while True:
        try:
            conn = pika.BlockingConnection(pika.ConnectionParameters(RABBIT_HOST))
            ch = conn.channel()
            ch.queue_declare(queue="questions", durable=True)
            ch.basic_qos(prefetch_count=1)
            ch.basic_consume(queue="questions", on_message_callback=callback)
            print("Worker waiting for questions. Press Ctrl+C to stop.")
            ch.start_consuming()
        except pika.exceptions.AMQPConnectionError:
            print("RabbitMQ not reachable, retrying in 3 seconds...")
            time.sleep(3)


if __name__ == "__main__":
    main()