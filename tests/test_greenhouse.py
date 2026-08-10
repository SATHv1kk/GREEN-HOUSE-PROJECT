"""
Test suite for the Smart Greenhouse.

Run with:  python3 -m pytest tests/ -v
"""
import copy
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
import database


@pytest.fixture(scope="session", autouse=True)
def temp_database(tmp_path_factory):
    """Point the shared database at a throwaway file before anything runs."""
    db_path = tmp_path_factory.mktemp("db") / "test_greenhouse.db"
    database.init(str(db_path))
    yield


@pytest.fixture(autouse=True)
def restore_settings():
    """Snapshot config so tests that tweak settings don't leak."""
    snapshot = copy.deepcopy(config.SETTINGS)
    yield
    with config._lock:
        config.SETTINGS.clear()
        config.SETTINGS.update(snapshot)


@pytest.fixture()
def controller():
    from controllers.greenhouse_controller import GreenhouseController
    ctrl = GreenhouseController(start_threads=False)
    yield ctrl
    ctrl.shutdown()


# ------------------------------------------------------------------ config
class TestConfig:
    def test_rejects_unknown_key(self):
        ok, message = config.update({"not_a_setting": 5})
        assert not ok
        assert "not an editable setting" in message

    def test_rejects_bad_range(self):
        ok, _ = config.update({"temp_day_range": [30, 20]})
        assert not ok
        ok, _ = config.update({"temp_day_range": "hot"})
        assert not ok

    def test_accepts_valid_update(self):
        ok, _ = config.update({"temp_day_range": [20, 26],
                               "day_start_hour": 7})
        assert ok
        assert config.get("temp_day_range") == [20.0, 26.0]
        assert config.get("day_start_hour") == 7.0

    def test_number_bounds_enforced(self):
        ok, _ = config.update({"day_start_hour": 99})
        assert not ok


# -------------------------------------------------------------- automation
class TestAutoControl:
    def _averages(self, **overrides):
        base = {"temperature": 25.0, "humidity": 70.0, "soil_moisture": 50.0,
                "light_lux": 30000.0, "co2_level": 500.0, "ph_level": 6.5,
                "nutrient_level": 80.0}
        base.update(overrides)
        return base

    def test_cold_turns_heater_on(self, controller):
        controller.is_day = True
        controller.heater.turn_off()
        controller._auto_control(self._averages(temperature=18.0))
        assert controller.heater.is_on
        assert not controller.cooling_fan.is_on

    def test_hot_turns_fan_on(self, controller):
        controller.is_day = True
        controller._auto_control(self._averages(temperature=31.0))
        assert controller.cooling_fan.is_on
        assert not controller.heater.is_on

    def test_in_range_turns_both_off(self, controller):
        controller.is_day = True
        controller.heater.turn_on()
        controller.cooling_fan.turn_on()
        controller._auto_control(self._averages(temperature=25.0))
        assert not controller.heater.is_on
        assert not controller.cooling_fan.is_on

    def test_dry_soil_starts_irrigation(self, controller):
        controller._auto_control(self._averages(soil_moisture=35.0))
        assert controller.irrigation.is_on

    def test_low_co2_starts_injector(self, controller):
        controller.is_day = True
        controller._auto_control(self._averages(co2_level=300.0))
        assert controller.co2_injector.is_on

    def test_lights_off_at_night(self, controller):
        controller.is_day = False
        controller.lights.turn_on()
        controller._auto_control(self._averages(light_lux=10.0))
        assert not controller.lights.is_on

    def test_manual_mode_is_respected(self, controller):
        controller.actuator_modes["heater"] = "manual"
        controller.heater.turn_off()
        controller._auto_control(self._averages(temperature=15.0))
        assert not controller.heater.is_on  # auto must not touch a manual actuator

    def test_manual_toggle_claims_actuator(self, controller):
        assert controller.actuator_modes["heater"] == "auto"
        ok, message = controller.toggle_actuator("heater")
        assert ok
        assert controller.actuator_modes["heater"] == "manual"
        assert "manual" in message

    def test_mode_switch_validation(self, controller):
        ok, _ = controller.set_actuator_mode("heater", "chaotic")
        assert not ok
        ok, _ = controller.set_actuator_mode("nope", "auto")
        assert not ok
        ok, _ = controller.set_actuator_mode("heater", "manual")
        assert ok


# ------------------------------------------------------------------ plants
class TestPlants:
    def test_harvest_requires_maturity(self, controller):
        controller.plants["A"]["progress"] = 50.0
        ok, message = controller.harvest_zone("A")
        assert not ok
        assert "not ready" in message

    def test_harvest_resets_progress(self, controller):
        controller.plants["A"]["progress"] = 92.0
        before = controller.plants["A"]["harvest_count"]
        ok, _ = controller.harvest_zone("A")
        assert ok
        assert controller.plants["A"]["progress"] == 0.0
        assert controller.plants["A"]["harvest_count"] == before + 1

    def test_set_crop(self, controller):
        ok, _ = controller.set_zone_crop("B", "cucumber")
        assert ok
        assert controller.plants["B"]["crop"] == "cucumber"
        assert controller.plants["B"]["progress"] == 0.0

    def test_set_crop_validation(self, controller):
        ok, _ = controller.set_zone_crop("B", "durian")
        assert not ok
        ok, _ = controller.set_zone_crop("Z", "tomato")
        assert not ok

    def test_health_perfect_when_in_range(self, controller):
        profile = config.CROP_PROFILES[controller.plants["A"]["crop"]]
        controller.zone_readings["A"] = {
            "temperature": sum(profile["temp_day_range"]) / 2,
            "humidity": sum(profile["humidity_day_range"]) / 2,
            "soil_moisture": sum(profile["soil_moisture_range"]) / 2,
            "ph_level": sum(profile["ph_range"]) / 2,
            "nutrient_level": sum(profile["nutrient_range"]) / 2,
        }
        assert controller._zone_health("A") == 1.0

    def test_growth_advances_with_time(self, controller):
        controller.plants["A"]["progress"] = 10.0
        controller.zone_readings["A"] = {
            "temperature": 25.0, "humidity": 70.0, "soil_moisture": 50.0,
            "ph_level": 6.4, "nutrient_level": 80.0,
        }
        controller._update_growth(sim_step_seconds=3600)  # one sim hour
        assert controller.plants["A"]["progress"] > 10.0


# ------------------------------------------------------------------ alerts
class TestAlerts:
    def test_out_of_range_fires_alert(self, controller):
        controller.zone_readings["A"]["temperature"] = 45.0
        controller.recent_alerts.clear()
        controller._alert_last_fired.clear()
        controller._check_alerts()
        messages = [a["message"] for a in controller.recent_alerts]
        assert any("Temperature in zone A" in m for m in messages)

    def test_alert_cooldown(self, controller):
        controller.zone_readings["A"]["temperature"] = 45.0
        controller.recent_alerts.clear()
        controller._alert_last_fired.clear()
        controller._check_alerts()
        first_count = len(controller.recent_alerts)
        controller._check_alerts()  # immediately again
        assert len(controller.recent_alerts) == first_count


# ------------------------------------------------------------------- robot
class TestRobot:
    def test_invalid_zone_rejected(self):
        from ros_simulation.rx200_robot import RX200Robot
        robot = RX200Robot(start_worker=False)
        ok, message, _ = robot.enqueue_task("water", "Z")
        assert not ok
        assert "Invalid zone" in message

    def test_unknown_task_rejected(self):
        from ros_simulation.rx200_robot import RX200Robot
        robot = RX200Robot(start_worker=False)
        ok, _, _ = robot.enqueue_task("paint", "A")
        assert not ok

    def test_critical_battery_blocks_operations(self):
        from ros_simulation.rx200_robot import RX200Robot
        robot = RX200Robot(start_worker=False)
        robot.battery_level = 5.0
        ok, message, _ = robot.enqueue_task("water", "A")
        assert not ok
        assert "recharge" in message.lower()
        ok, _, _ = robot.enqueue_task("charge")
        assert ok  # charging is always allowed

    def test_worker_executes_and_drains_battery(self):
        from ros_simulation.rx200_robot import RX200Robot
        completed = []
        robot = RX200Robot(on_task_complete=completed.append, start_worker=True)
        start_battery = robot.battery_level
        robot.enqueue_task("water", "B")
        deadline = time.time() + 6
        while time.time() < deadline and not completed:
            time.sleep(0.1)
        robot.deactivate()
        assert completed, "task never completed"
        assert completed[0]["status"] == "done"
        assert robot.current_position == "B"
        assert robot.battery_level < start_battery

    def test_zone_effect_applied_on_completion(self, controller):
        task = {"id": 1, "type": "water", "zone": "C", "status": "done"}
        before = controller.zone_effects["C"]["watering"]
        controller._on_robot_task_complete(task)
        assert controller.zone_effects["C"]["watering"] == min(100.0, before + 20)

    def test_failed_task_applies_no_effect(self, controller):
        task = {"id": 1, "type": "water", "zone": "C", "status": "failed"}
        before = controller.zone_effects["C"]["watering"]
        controller._on_robot_task_complete(task)
        assert controller.zone_effects["C"]["watering"] == before


# -------------------------------------------------------------------- clock
class TestClock:
    def test_toggle_day_night_jumps_clock(self, controller):
        was_day = controller.is_day
        is_day, _ = controller.toggle_day_night()
        assert is_day != was_day
        # Sim time must sit exactly on a boundary hour
        boundary_hours = {int(config.get("day_start_hour")),
                          int(config.get("day_end_hour")) % 24}
        assert controller.sim_time.hour in boundary_hours

    def test_tick_advances_sim_time(self, controller):
        before = controller.sim_time
        controller._tick()
        assert controller.sim_time > before


# --------------------------------------------------------------- assistant
class TestAssistant:
    def test_zone_question(self, controller):
        reply = controller.ask_assistant("how is zone A doing?")
        assert "Zone A" in reply

    def test_advice_intent(self, controller):
        reply = controller.ask_assistant("give me some advice")
        assert "advice" in reply.lower()

    def test_fallback_help(self, controller):
        reply = controller.ask_assistant("blorp")
        assert "zone A" in reply or "questions" in reply

    def test_advisor_returns_suggestions(self, controller):
        suggestions = controller.get_advice()
        assert isinstance(suggestions, list) and suggestions
        assert all("text" in s and "priority" in s for s in suggestions)


# --------------------------------------------------------------------- API
@pytest.fixture(scope="module")
def client():
    # Flask 2.3's test client reads werkzeug.__version__, which newer
    # werkzeug releases removed. Shim it so the two can work together.
    import werkzeug
    if not hasattr(werkzeug, "__version__"):
        werkzeug.__version__ = "3.x"
    import app as app_module
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as test_client:
        yield test_client


class TestAPI:
    def test_data_endpoint(self, client):
        response = client.get("/api/data")
        assert response.status_code == 200
        data = response.get_json()
        for key in ("sensors", "zones", "actuators", "robot", "clock",
                    "weather", "alerts"):
            assert key in data

    def test_index_page(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert b"Smart Greenhouse" in response.data

    def test_toggle_actuator(self, client):
        response = client.post("/api/toggle_actuator", json={"actuator": "heater"})
        assert response.status_code == 200
        assert response.get_json()["success"]

    def test_toggle_actuator_requires_name(self, client):
        response = client.post("/api/toggle_actuator", json={})
        assert response.status_code == 400

    def test_actuator_mode(self, client):
        response = client.post("/api/actuator_mode",
                               json={"actuator": "heater", "mode": "auto"})
        assert response.get_json()["success"]

    def test_zone_endpoints_require_zone(self, client):
        for url in ("/api/water_zone", "/api/manure_zone",
                    "/api/fertilize_zone", "/api/move_robot",
                    "/api/harvest_zone"):
            response = client.post(url, json={})
            assert response.status_code == 400, url

    def test_water_zone(self, client):
        response = client.post("/api/water_zone", json={"zone": "b"})
        data = response.get_json()
        assert data["success"]
        assert data["zone"] == "B"  # lower-case input is normalised

    def test_crops_endpoint(self, client):
        data = client.get("/api/crops").get_json()
        assert "tomato" in data["crops"]

    def test_settings_roundtrip(self, client):
        data = client.get("/api/settings").get_json()
        assert "temp_day_range" in data["settings"]
        response = client.post("/api/settings", json={"day_start_hour": 5})
        assert response.get_json()["success"]
        updated = client.get("/api/settings").get_json()
        assert updated["settings"]["day_start_hour"] == 5.0

    def test_settings_rejects_garbage(self, client):
        response = client.post("/api/settings", json={"hack": True})
        assert not response.get_json()["success"]

    def test_history_endpoint(self, client):
        response = client.get("/api/history?minutes=60")
        assert response.status_code == 200
        assert "history" in response.get_json()

    def test_alerts_endpoint(self, client):
        assert "alerts" in client.get("/api/alerts").get_json()

    def test_advisor_endpoint(self, client):
        data = client.get("/api/advisor").get_json()
        assert isinstance(data["suggestions"], list)

    def test_assistant_endpoint(self, client):
        response = client.post("/api/assistant", json={"message": "status"})
        assert response.get_json()["reply"]

    def test_csv_export(self, client):
        response = client.get("/api/export/csv")
        assert response.status_code == 200
        assert response.data.startswith(b"timestamp,zone")
