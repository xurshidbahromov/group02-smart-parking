from app.config import AppConfig
from app.database import ParkingDatabase
from app.web import create_app


def test_dashboard_routes_and_plots(tmp_path):
    config = AppConfig(
        db_backend="sqlite",
        sqlite_path=str(tmp_path / "test.db"),
    )
    database = ParkingDatabase(config)
    app = create_app(config=config, start_mqtt=False, db=database)
    client = app.test_client()

    assert client.get("/").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.get("/api/status").status_code == 200
    assert client.get("/api/zones").status_code == 200
    assert client.get("/api/events").status_code == 200
    assert client.get("/api/history").status_code == 200
    assert client.get("/api/plots/occupancy.png").mimetype == "image/png"
    assert client.get("/api/plots/queue_flow.png").mimetype == "image/png"

    database.close()
