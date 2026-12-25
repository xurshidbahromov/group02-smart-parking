pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        skipDefaultCheckout()
    }

    triggers {
        pollSCM('H/2 * * * *')
    }

    environment {
        DOCKER_CLI = '/Applications/Docker.app/Contents/Resources/bin/docker'
        IMAGE_NAME = 'group02-smart-parking'
        CONTAINER_NAME = 'group02-smart-parking-app'
        HOST_PORT = '5006'
        MQTT_BROKER = 'mqtt.digi2t.uz'
        MQTT_PORT = '8883'
        MQTT_USE_TLS = 'true'
        MQTT_TOPIC_PREFIX = 'group02'
    }

    stages {
        stage('1. Checkout') {
            steps {
                checkout scm
            }
        }

        stage('2. Syntax Check') {
            steps {
                sh '''
                    "$DOCKER_CLI" run --rm \
                      -v "$WORKSPACE:/app:ro" \
                      -w /app \
                      python:3.12-slim \
                      sh -c '
                        PYTHONPYCACHEPREFIX=/tmp/pycache python -m py_compile \
                          run.py agent.py \
                          app/__init__.py app/schema.py app/config.py app/models.py \
                          app/analytics.py app/database.py app/mqtt_client.py \
                          app/plots.py app/web.py app/rag_stats.py \
                          tests/conftest.py tests/test_mqtt.py tests/test_analytics.py tests/test_web.py
                      '
                '''
            }
        }

        stage('3. Automated Tests') {
            steps {
                sh '''
                    "$DOCKER_CLI" run --rm \
                      -v "$WORKSPACE:/app:ro" \
                      -w /app \
                      python:3.12-slim \
                      sh -c '
                        pip install --no-cache-dir -r requirements.txt &&
                        PYTHONPATH=/app python -m pytest -v -p no:cacheprovider
                      '
                '''
            }
        }

        stage('4. Build Docker Image') {
            steps {
                sh '''
                    "$DOCKER_CLI" build -t "$IMAGE_NAME:$BUILD_NUMBER" .
                '''
            }
        }

        stage('5. Deploy Container') {
            steps {
                sh '''
                    "$DOCKER_CLI" rm -f "$CONTAINER_NAME" || true

                    "$DOCKER_CLI" run -d \
                      --name "$CONTAINER_NAME" \
                      -p "127.0.0.1:$HOST_PORT:5000" \
                      -e "MQTT_BROKER=$MQTT_BROKER" \
                      -e "MQTT_PORT=$MQTT_PORT" \
                      -e "MQTT_USE_TLS=$MQTT_USE_TLS" \
                      -e "MQTT_TOPIC_PREFIX=$MQTT_TOPIC_PREFIX" \
                      -e "DB_BACKEND=sqlite" \
                      -e "SQLITE_PATH=/tmp/smart_parking_g2.db" \
                      "$IMAGE_NAME:$BUILD_NUMBER"
                '''
            }
        }

        stage('6. Verify HTTP Availability') {
            steps {
                sh '''
                    sleep 3

                    curl --fail \
                      --retry 10 \
                      --retry-delay 2 \
                      --retry-all-errors \
                      --connect-timeout 5 \
                      --max-time 10 \
                      "http://127.0.0.1:$HOST_PORT/health"

                    curl --fail \
                      --retry 5 \
                      --retry-delay 2 \
                      --retry-all-errors \
                      --connect-timeout 5 \
                      --max-time 10 \
                      "http://127.0.0.1:$HOST_PORT/api/zones"
                '''
            }
        }
    }

    post {
        success {
            echo 'Group 2 Smart Parking Management deployed and verified successfully.'
        }
        failure {
            echo 'Pipeline failed. Inspecting container logs...'
            sh '''
                "$DOCKER_CLI" ps -a --filter "name=$CONTAINER_NAME" || true
                "$DOCKER_CLI" logs --tail 50 "$CONTAINER_NAME" || true
            '''
        }
    }
}
