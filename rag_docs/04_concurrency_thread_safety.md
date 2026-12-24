# Concurrent Execution & Thread Safety in Python IoT Apps

## 1. Concurrency Model
Our Smart Parking dashboard runs multiple concurrent threads:
- **Paho-MQTT network loop thread** (`client.loop_start()`) writing live zone readings and alert events.
- **Flask request worker threads** (`threaded=True`) reading snapshots for `/api/zones`, `/api/events`, and rendering Matplotlib charts.

## 2. Protecting Shared State with `threading.Lock`
- Wrap every read and write to `ParkingState` (`self.zones`, `self._seen_keys`, `self._events`, counters) in `with self._lock:`.
- Return shallow/deep copies (`to_dict()`) from snapshot getters so Flask JSON serialization never iterates over a dict being mutated by MQTT.
- Wrap MySQL/SQLite cursor execution in `ParkingDatabase._lock` to avoid concurrent socket corruption on a shared DB connection.
- Wrap Matplotlib `pyplot` calls in `_PLOT_LOCK` and always call `plt.close(fig)` to prevent memory leaks and cross-thread figure corruption.

## 3. Stale Data Detection
Record `time.monotonic()` on every accepted message. Compare `time.monotonic() - last_received_monotonic > stale_after_seconds` so system clock jumps never break staleness checks.
