# Paho-MQTT Communication Guide (Python — Group 2 Smart Parking)

## 1. Client Setup (Paho-MQTT v2.x)
Use `mqtt.CallbackAPIVersion.VERSION2` to avoid deprecation errors in Paho-MQTT 2.x:
```python
import os
import paho.mqtt.client as mqtt

client = mqtt.Client(
    callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
    client_id=f"group02-smart-parking-{os.getpid()}",
)
```

## 2. Configurable Broker & Credentials
Never hardcode broker credentials in Git. Read connection settings from environment variables:
- `MQTT_BROKER` (host IP)
- `MQTT_PORT` (default `1883`)
- `MQTT_USERNAME` / `MQTT_PASSWORD` (optional via `client.username_pw_set(...)`)
- `MQTT_TOPIC_PREFIX` (default `group02`, subscribe to `group02/#`)

## 3. Topic Subscription & Automatic Reconnect
Subscribe inside `on_connect` so subscriptions are restored automatically after temporary network interruptions:
```python
def on_connect(client, userdata, flags, reason_code, properties):
    if not reason_code.is_failure:
        client.subscribe("group02/#", qos=1)
```
Use `client.reconnect_delay_set(min_delay=1, max_delay=5)` and `client.connect_async(...)` + `client.loop_start()` so the Flask web server remains operational even when the broker is temporarily unreachable.

## 4. Payload Handling & Topic Filtering
- Ignore any topic outside `group02/parking/<device_id>`.
- Always decode `message.payload` using UTF-8 inside a `try/except` block before `json.loads()`.
- Never allow malformed JSON or unexpected types to crash the MQTT callback thread.
