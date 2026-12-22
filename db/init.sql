-- Group 2: Smart Parking Management — MySQL Database Initialization Script
-- Author: Xurshidbek Bahromov (Team Leader)

CREATE DATABASE IF NOT EXISTS smart_parking_g2;
USE smart_parking_g2;

CREATE TABLE IF NOT EXISTS parking_readings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    topic VARCHAR(120) NOT NULL,
    device_id VARCHAR(64) NOT NULL,
    run_id VARCHAR(64) NOT NULL,
    sequence_number BIGINT NOT NULL,
    synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    recorded_at VARCHAR(40) NOT NULL,
    received_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    capacity INT NOT NULL,
    occupied_spaces INT NOT NULL,
    free_spaces INT NOT NULL,
    occupancy_pct DECIMAL(6, 2) NOT NULL,
    gate_status VARCHAR(16) NOT NULL,
    waiting_vehicles INT NOT NULL,
    entry_count INT NOT NULL,
    exit_count INT NOT NULL,
    avg_wait_time_sec DECIMAL(8, 2) NOT NULL,
    telemetry_json JSON NOT NULL,
    UNIQUE KEY uq_topic_run_seq (topic, run_id, sequence_number),
    INDEX idx_device_received (device_id, received_at)
);

CREATE TABLE IF NOT EXISTS parking_events (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id VARCHAR(64) NOT NULL,
    topic VARCHAR(120) NOT NULL,
    event_type VARCHAR(48) NOT NULL,
    severity VARCHAR(16) NOT NULL,
    message VARCHAR(255) NOT NULL,
    metric_value VARCHAR(64) NOT NULL,
    threshold_value VARCHAR(64) NOT NULL,
    recorded_at VARCHAR(40) NOT NULL,
    run_id VARCHAR(64) NOT NULL,
    sequence_number BIGINT NOT NULL,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    INDEX idx_event_device_created (device_id, created_at)
);
