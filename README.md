# Pakistan Heritage Explorer

A web app for visitors to Pakistan's heritage sites. Every answer comes from a verified record with its source link. If the records cannot answer a question, the app says so instead of guessing.

## Features

- **Home:** the front page, with a short introduction to Truth-RAG and featured sites.
- **Explore:** read about each site, see all sites on a map, filter by province and type, and sort by distance from your location.
- **Plan a day:** choose sites and get a route ordered to save travel.
- **Ask:** ask questions in plain words. Counts, single-site facts, distance from your location, and questions the records cannot answer are all handled.

## How Truth-RAG works

1. **Retrieve:** your question is cleaned (spelling, synonyms, joined site names) and matched against the verified records using TF-IDF and cosine similarity.
2. **Ground:** the answer is built only from the matching record's own text, dates and coordinates.
3. **Verify:** each answer shows the exact sentence it came from and its source link.
4. **Refuse:** questions the records do not cover, such as ticket prices, are refused. A coverage check also refuses weak matches.

## Data

- **70 sites** in `data/heritage_sites.csv`. Each row has a source link and the date it was checked.
- **Six UNESCO World Heritage Sites**, with names and dates from UNESCO's records.
- **Most other sites** come from Department of Archaeology and Museums records, linked from each row. Each record was checked against its link.
- `data_loader.py` checks each row for missing fields, duplicate IDs and coordinates outside Pakistan. It reports problems instead of dropping rows. Current result: 70 rows in, 70 rows out, no problems.

## Source notes

Some rows rely on sources other than the Department or UNESCO. These are recorded here so the report can state them.

- **PK-003 Mohenjo-daro:** the 1900 BCE end date comes from Wikipedia.
- **PK-004 Taxila:** the coordinates are for the town of Taxila, from Wikipedia, not a monument.
- **PK-005 Takht-i-Bahi:** the 700 CE end date comes from Wikipedia.
- **PK-007 Rohtas Fort:** the 1541 to 1545 dates come from secondary sources.
- **PK-025 Attock Fort:** the source is Wikipedia, not a Department record.
- **PK-040 to PK-045 and PK-064 (Taxila sub-sites):** the names come from UNESCO's nomination for the Taxila property. Their coordinates have not been checked against a UNESCO map.
- **PK-020 Mausoleum of Shamsuddin Sabzwari:** the Department's record name is "Shrine of Hazrat Shah Shams Sabzwari".
- **PK-027 Malot Temple:** the Department's page has no coordinates; the coordinates come from a separate Department record.

## Known differences in the sources

- **PK-033 Bala Hisar Fort** and **PK-052 Derawar Fort:** the Department's period labels (1857 to 1947, and 1526 to 1857) conflict with older accounts of these sites.
- **Pharwala Fort** is excluded, because its dates conflict within the source.

## Testing

- `python -m pytest -q` runs 7 unit tests.
- `evaluation_questions.py` runs 20 questions on the word-based system and the LLM version. Result: 20/20 for both.
- `eval_set_2.py` runs 20 further questions that were not used while tuning. Result: word-based 19/20, LLM 20/20.

## Run it locally

Install the libraries once, then start the app:

```
pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser at `http://localhost:8501`.

## Run the full stack with Docker Compose

The Compose file starts five services: the Streamlit app, a RabbitMQ worker, RabbitMQ, Prometheus and Grafana.

```
docker compose up --build
```

Open these addresses once the containers are running:

| Service | Address | Login |
|---|---|---|
| Heritage Explorer app | http://localhost:8501 | none |
| Worker metrics | http://localhost:8001 | none |
| Prometheus | http://localhost:9090 | none |
| Grafana | http://localhost:3000 | admin / admin (set a new password on first login) |
| RabbitMQ management | http://localhost:15672 | guest / guest |

### How a question is logged

When someone asks a question in the app, the app sends it to the `questions` queue in RabbitMQ. The worker reads the message, writes a row to `data/question_log.csv`, and only then confirms the message. If RabbitMQ is unreachable, the app writes the log row itself, so no question is lost.

The worker exposes a counter, `questions_processed_total`, labelled by outcome (`answered`, `refused`, `count` or `distance`). Prometheus scrapes it every 15 seconds.

### Grafana

Grafana loads its data source and dashboard automatically when the stack starts. No manual import is needed.

Open http://localhost:3000, log in with admin / admin, and go to Dashboards → Heritage explorer. The panel shows `questions_processed_total`, the counter the worker publishes for each answered question. The panel shows "No data" until at least one question has been answered. Ask a question at http://localhost:8501, then wait about 30 seconds for Prometheus to scrape the worker.

The provisioning files are in `grafana/provisioning/` (data source and dashboard loader). The dashboard JSON is in `grafana/dashboards/`.

### Stop the stack

```
docker compose down
```

### Known limits of the Compose setup

- The LLM version (`rag_llm.py`) is not part of the Compose stack. It still needs Ollama on your computer.
- The app writes its question log to the `data/` folder on the host, so the log survives container restarts.
- The Compose file uses unpinned image tags (`grafana/grafana`, `prom/prometheus`, `rabbitmq:3-management`). The dashboard was exported from Grafana 13, so a future image update could change behaviour.

## Known limits

- Counts describe this dataset only, not every site in Pakistan.
- Road distances come from OpenStreetMap routing and are approximate. Straight-line distances are labelled as such.
- Your location is used only for the answer you asked for, and it is not stored.
- The ranking for general questions is not perfect.
- The LLM version (`rag_llm.py`) needs Ollama on your computer. The deployed app uses the word-based system.

## Sources

- UNESCO World Heritage Centre, list entries 138, 139, 140, 143, 171 and 586, and the Taxila nomination (entry 139).
- Department of Archaeology and Museums, Pakistan, site records, linked in each row.
- Wikipedia, for the secondary sources listed above.