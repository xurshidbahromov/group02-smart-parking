# MySQL Database Integration & Matplotlib Data Visualization

## 1. MySQL Deduplication Strategy
To prevent duplicate telemetry rows when MQTT QoS 1 redelivers a message or a collector reconnects, enforce a composite UNIQUE constraint:
```sql
UNIQUE KEY uq_topic_run_seq (topic, run_id, sequence_number)
```
When inserting with `mysql-connector-python`:
- Use `%s` parameterized queries (never string formatting).
- Call `connection.commit()` after `INSERT` / `executemany()`.
- Catch `mysql.connector.IntegrityError`, call `connection.rollback()`, and return `False` cleanly without crashing.

## 2. Isolated Test Database
`ParkingDatabase` supports `DB_BACKEND=sqlite` with `SQLITE_PATH=:memory:` (using the same `UNIQUE(topic, run_id, sequence_number)` constraint) so Pytest validates storage, retrieval, time-range filtering, and duplicate rejection without requiring a live MySQL server.

## 3. Headless Matplotlib Charts
- Always set `matplotlib.use("Agg")` before importing `matplotlib.pyplot` so charts render inside Docker containers without a display server.
- Save figures to an `io.BytesIO()` PNG buffer and return Flask `Response(png_bytes, mimetype="image/png")`.
- Provide device (`all`, `zone01`, `zone02`, `zone03`) and time-range (`5`, `15`, `60`, `all` minutes) query filters.
- Handle empty query results by rendering an informative placeholder chart instead of raising an error.
