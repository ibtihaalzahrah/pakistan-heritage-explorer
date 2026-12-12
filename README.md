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
3. **Verify:** each answer shows the exact sentence it came from and its official source link.
4. **Refuse:** questions the records do not cover, such as ticket prices, are refused. A coverage check also refuses weak matches.

## Data

- 31 sites in `data/heritage_sites.csv`. Each row has a source link and the date it was checked.
- Six UNESCO World Heritage Sites. The rest come from Department of Archaeology and Museums records, with a few dates from Wikipedia. Each source is recorded in its row.
- `data_loader.py` rejects missing fields, duplicate IDs and coordinates outside Pakistan.
- Pharwala Fort is excluded because its dates conflict in the source.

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

## Known limits

- Counts describe this dataset only, not every site in Pakistan.
- Road distances come from OpenStreetMap routing and are approximate. Straight-line distances are labelled as such.
- Your location is used only for the answer you asked for, and it is not stored.
- The ranking for general questions is not perfect.
- The LLM version (`rag_llm.py`) needs Ollama on your computer. The deployed app uses the word-based system.

## Sources

- UNESCO World Heritage Centre, list entries 138, 139, 140, 143, 171, 389 and 586.
- Department of Archaeology and Museums, Pakistan, site records.