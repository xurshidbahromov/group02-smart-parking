# Docker Containerization & Jenkins 6-Stage CI/CD (Group 2 Smart Parking)

## 1. Docker Packaging
- Base image: `python:3.12-slim`
- Install dependencies from `requirements.txt` with `--no-cache-dir`.
- Copy `app/` and `run.py` into `/app` and expose TCP port `5000`.
- Pass `MQTT_BROKER`, `MQTT_PORT`, `MQTT_TOPIC_PREFIX=group02`, and database variables via environment variables — never bake credentials into the image.

## 2. Jenkins Pipeline Stages (`Jenkinsfile`)
1. **Checkout:** Pull latest commit from GitHub (`pollSCM('H/2 * * * *')`).
2. **Syntax Check:** Run `python -m py_compile` across all source and test files.
3. **Automated Tests:** Execute offline `pytest -v` inside a clean Python container.
4. **Build Docker Image:** Build `group02-smart-parking:$BUILD_NUMBER`.
5. **Deploy Container:** Stop old container and start the new image only after tests pass.
6. **Verify HTTP Availability:** `curl --fail http://127.0.0.1:5005/health` and `/api/zones` without requiring live MQTT messages.
- Author: Sagdulayev Ogabek
