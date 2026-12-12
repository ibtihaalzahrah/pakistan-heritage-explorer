# To fix later

1. Ranking: some good matches fall below weaker ones (e.g., Shah Chiragh and Jahangir's Tomb miss the top 5 for "Mughal forts in Punjab").
2. Thresholds: 0.10 score and 0.6 coverage are provisional. Tune with the evaluation set.
3. Dates from non-UNESCO sources: note each source in the README.
4. Coordinates from non-UNESCO sources: Taxila's main coordinates are from Wikipedia. Rohtas Fort's Department coordinates differ from UNESCO's by about 1.5 km; we kept UNESCO's values.
5. Pharwala Fort: left out because its dates conflict. Recheck if time allows.
6. Route distance is straight-line, not road distance. The app must say so.
7. Dataset: 31 records. Add more later if needed, then rerun the checker.
8. Tests: only 6 so far. Add tests for the Ask page and route output.
9. Evaluation: not done yet. Main part of the report.
10. Security: delete the Databricks token that appeared in earlier screenshots and create a new one.