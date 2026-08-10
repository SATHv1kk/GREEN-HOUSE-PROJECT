"""
Main Controller for Smart Greenhouse Simulation

Integrates per-zone sensors, greenhouse-wide actuators, the RX200 robot,
a simulated clock/weather system, plant growth, closed-loop automatic
control, alerting and data logging.
"""
import json
import queue
import random
import threading
import time
from datetime import datetime, timedelta

import config
import database

# Import sensor modules
from sensors.temperature_sensor import TemperatureSensor
from sensors.humidity_sensor import HumiditySensor
from sensors.soil_moisture_sensor import SoilMoistureSensor
from sensors.light_sensor import LightSensor
from sensors.co2_sensor import CO2Sensor
from sensors.ph_sensor import PHSensor
from sensors.nutrient_sensor import NutrientSensor

# Import actuator modules
from actuators.heater import Heater
from actuators.cooling_fan import CoolingFan
from actuators.humidifier import Humidifier
from actuators.dehumidifier import Dehumidifier
from actuators.irrigation import IrrigationSystem
from actuators.lights import GrowLights
from actuators.co2_injector import CO2Injector
from actuators.nutrient_pump import NutrientPump

# Import ROS simulation
from ros_simulation.rx200_robot import RX200Robot

ZONES = ["A", "B", "C", "D"]

WEATHER_STATES = {
    "sunny": {"label": "Sunny", "icon": "☀️",
              "light_factor": 1.0, "temp_offset": 0.5, "humidity_offset": -2.0},
    "partly_cloudy": {"label": "Partly Cloudy", "icon": "⛅",
                      "light_factor": 0.75, "temp_offset": 0.0, "humidity_offset": 0.0},
    "cloudy": {"label": "Cloudy", "icon": "☁️",
               "light_factor": 0.45, "temp_offset": -0.8, "humidity_offset": 2.0},
    "rainy": {"label": "Rainy", "icon": "\U0001F327️",
              "light_factor": 0.25, "temp_offset": -1.5, "humidity_offset": 5.0},
}
WEATHER_TRANSITIONS = {
    "sunny": ["sunny", "sunny", "partly_cloudy"],
    "partly_cloudy": ["sunny", "partly_cloudy", "cloudy"],
    "cloudy": ["partly_cloudy", "cloudy", "rainy"],
    "rainy": ["rainy", "cloudy", "partly_cloudy"],
}

# Zone-effect decay in points per real second
EFFECT_DECAY_PER_SECOND = 0.5

# Metrics evaluated for zone health / alerts, mapped to crop-profile range keys
HEALTH_METRICS = {
    "temperature": "temp_day_range",
    "humidity": "humidity_day_range",
    "soil_moisture": "soil_moisture_range",
    "ph_level": "ph_range",
    "nutrient_level": "nutrient_range",
}

METRIC_LABELS = {
    "temperature": "Temperature",
    "humidity": "Humidity",
    "soil_moisture": "Soil moisture",
    "ph_level": "pH",
    "nutrient_level": "Nutrient level",
    "co2_level": "CO2",
    "battery": "Robot battery",
}


def _make_zone_sensors(zone):
    suffix = zone.lower()
    return {
        "temperature": TemperatureSensor(sensor_id=f"temp_{suffix}"),
        "humidity": HumiditySensor(sensor_id=f"humid_{suffix}"),
        "soil_moisture": SoilMoistureSensor(sensor_id=f"soil_{suffix}"),
        "light": LightSensor(sensor_id=f"light_{suffix}"),
        "co2": CO2Sensor(sensor_id=f"co2_{suffix}"),
        "ph": PHSensor(sensor_id=f"ph_{suffix}"),
        "nutrient": NutrientSensor(),
    }


class GreenhouseController:
    def __init__(self, start_threads=True):
        self._state_lock = threading.Lock()

        # Per-zone sensors
        self.zone_sensors = {zone: _make_zone_sensors(zone) for zone in ZONES}

        # Greenhouse-wide actuators
        self.heater = Heater()
        self.cooling_fan = CoolingFan()
        self.humidifier = Humidifier()
        self.dehumidifier = Dehumidifier()
        self.irrigation = IrrigationSystem()
        self.lights = GrowLights()
        self.co2_injector = CO2Injector()
        self.nutrient_pump = NutrientPump()

        self.actuators = {
            "heater": self.heater,
            "cooling_fan": self.cooling_fan,
            "humidifier": self.humidifier,
            "dehumidifier": self.dehumidifier,
            "irrigation": self.irrigation,
            "lights": self.lights,
            "co2_injector": self.co2_injector,
            "nutrient_pump": self.nutrient_pump,
        }
        # Every actuator starts under automatic control; a manual toggle
        # switches it to manual mode until the user hands it back.
        self.actuator_modes = {name: "auto" for name in self.actuators}

        # Robot with task-completion callback so zone effects apply when the
        # robot actually finishes the job.
        self.robot = RX200Robot(on_task_complete=self._on_robot_task_complete,
                                start_worker=start_threads)

        # Simulated clock. Starts at 08:00 on day 1.
        self.sim_time = datetime(2026, 1, 1, 8, 0, 0)
        self.is_day = True

        # Weather
        self.weather = "sunny"
        self._sim_seconds_since_weather_change = 0.0

        # Zone state
        self.zone_effects = {
            zone: {"watering": 0.0, "manure": 0.0, "fertilizer": 0.0}
            for zone in ZONES
        }
        self.plants = {
            zone: {
                "crop": config.ZONE_CROPS[zone],
                "progress": random.uniform(5, 25),
                "health": 1.0,
                "harvest_count": 0,
            }
            for zone in ZONES
        }
        self.zone_readings = {zone: {} for zone in ZONES}
        self.average_readings = {}

        # Alerts
        self.recent_alerts = []
        self._alert_last_fired = {}

        # SSE subscribers
        self._subscribers = []
        self._subscribers_lock = threading.Lock()

        self._last_db_log = 0.0
        self._running = True

        database.init()
        database.log_event("system", "Greenhouse controller started")

        # Prime one tick so status is available immediately
        self._tick(first=True)

        if start_threads:
            self._loop_thread = threading.Thread(target=self._main_loop, daemon=True)
            self._loop_thread.start()

    # ------------------------------------------------------------- main loop
    def _main_loop(self):
        while self._running:
            interval = config.get("tick_interval")
            time.sleep(interval)
            try:
                self._tick()
            except Exception as exc:
                print(f"[controller] tick error: {exc}")

    def _tick(self, first=False):
        interval = config.get("tick_interval")
        sim_step = interval * config.get("sim_seconds_per_real_second")

        with self._state_lock:
            # 1. Advance simulated clock and day/night
            self.sim_time += timedelta(seconds=sim_step)
            previous_is_day = self.is_day
            hour = self.sim_time.hour
            self.is_day = config.get("day_start_hour") <= hour < config.get("day_end_hour")
            if self.is_day != previous_is_day and not first:
                database.log_event(
                    "clock", f"Switched to {'day' if self.is_day else 'night'} mode")

            # 2. Weather transitions (roughly every 2 simulated hours)
            self._sim_seconds_since_weather_change += sim_step
            if self._sim_seconds_since_weather_change > 7200:
                self._sim_seconds_since_weather_change = 0.0
                new_weather = random.choice(WEATHER_TRANSITIONS[self.weather])
                if new_weather != self.weather:
                    self.weather = new_weather
                    database.log_event(
                        "weather", f"Weather changed to {WEATHER_STATES[new_weather]['label']}")

            # 3. Read all zone sensors
            for zone in ZONES:
                self.zone_readings[zone] = self._read_zone(zone)

            # 4. Averages for the dashboard and auto-control
            self.average_readings = self._compute_averages()

            # 5. Closed-loop automatic control
            self._auto_control(self.average_readings)

            # 6. Decay zone effects
            decay = EFFECT_DECAY_PER_SECOND * interval
            for zone in ZONES:
                for effect in self.zone_effects[zone]:
                    self.zone_effects[zone][effect] = max(
                        0.0, self.zone_effects[zone][effect] - decay)

            # 7. Plant growth
            self._update_growth(sim_step)

            # 8. Alerts
            self._check_alerts()

            snapshot = self._build_status_locked()

        # 9. Periodic DB logging (outside the lock)
        now = time.time()
        if now - self._last_db_log >= config.get("db_log_interval"):
            self._last_db_log = now
            for zone in ZONES:
                readings = snapshot["zones"][zone]["sensors"]
                database.log_sensors(zone, readings, ts=now)

        # 10. Publish to SSE subscribers
        self._publish(snapshot)

    # ----------------------------------------------------------- zone sensing
    def _read_zone(self, zone):
        sensors = self.zone_sensors[zone]
        weather = WEATHER_STATES[self.weather]

        temperature = sensors["temperature"].read_temperature(
            self.is_day, self.heater.is_on, self.cooling_fan.is_on)
        temperature = round(temperature + weather["temp_offset"] * 0.3, 1)

        humidity = sensors["humidity"].read_humidity(
            self.is_day, temperature, self.humidifier.is_on, self.dehumidifier.is_on)
        humidity = round(min(95.0, humidity + weather["humidity_offset"] * 0.3), 1)

        moisture = sensors["soil_moisture"].read_moisture(
            irrigation_active=self.irrigation.is_on)

        lux = sensors["light"].read_lux(self.is_day, self.lights.is_on)
        if not self.lights.is_on:
            lux = round(lux * weather["light_factor"], 1)

        co2 = sensors["co2"].read_co2(
            self.is_day, self.lights.is_on, self.co2_injector.is_on)

        ph = sensors["ph"].read_ph()
        nutrient = sensors["nutrient"].read_nutrient_level(
            fertilizer_effect=self.nutrient_pump.is_on * 5)

        effects = self.zone_effects[zone]
        if effects["watering"] > 0:
            moisture = min(60.0, moisture + (effects["watering"] / 100.0) * 20)
        if effects["fertilizer"] > 0 or effects["manure"] > 0:
            boost = (effects["fertilizer"] / 100.0) * 20 + (effects["manure"] / 100.0) * 15
            nutrient = min(95.0, nutrient + boost)
        if effects["manure"] > 0:
            ph = max(6.0, min(6.8, ph + (effects["manure"] / 100.0) * 0.8))

        return {
            "temperature": round(temperature, 1),
            "humidity": round(humidity, 1),
            "soil_moisture": round(moisture, 1),
            "light_lux": round(lux, 1),
            "light_intensity": self._get_light_category(lux),
            "co2_level": round(co2, 1),
            "ph_level": round(ph, 2),
            "nutrient_level": round(nutrient, 2),
        }

    def _compute_averages(self):
        keys = ["temperature", "humidity", "soil_moisture", "light_lux",
                "co2_level", "ph_level", "nutrient_level"]
        averages = {}
        for key in keys:
            values = [self.zone_readings[z][key] for z in ZONES]
            averages[key] = round(sum(values) / len(values), 2)
        averages["light_intensity"] = self._get_light_category(averages["light_lux"])
        return averages

    @staticmethod
    def _get_light_category(lux):
        if lux < 10000:
            return "Low"
        elif lux <= 40000:
            return "Medium"
        return "High"

    # ------------------------------------------------------------ automation
    def _auto_control(self, avg):
        """Hysteresis-based closed-loop control for actuators in auto mode."""
        day = self.is_day

        temp_lo, temp_hi = config.get("temp_day_range" if day else "temp_night_range")
        t_h = config.get("temp_hysteresis")
        self._drive("heater", on=avg["temperature"] < temp_lo,
                    off=avg["temperature"] > temp_lo + t_h)
        self._drive("cooling_fan", on=avg["temperature"] > temp_hi,
                    off=avg["temperature"] < temp_hi - t_h)

        hum_lo, hum_hi = config.get(
            "humidity_day_range" if day else "humidity_night_range")
        h_h = config.get("humidity_hysteresis")
        self._drive("humidifier", on=avg["humidity"] < hum_lo,
                    off=avg["humidity"] > hum_lo + h_h)
        self._drive("dehumidifier", on=avg["humidity"] > hum_hi,
                    off=avg["humidity"] < hum_hi - h_h)

        moist_lo, moist_hi = config.get("soil_moisture_range")
        midpoint = (moist_lo + moist_hi) / 2
        self._drive("irrigation", on=avg["soil_moisture"] < moist_lo,
                    off=avg["soil_moisture"] > midpoint)

        # Grow lights: supplement during dim days, always off at night
        light_lo = config.get("light_day_range")[0]
        if day:
            self._drive("lights", on=avg["light_lux"] < light_lo * 0.9,
                        off=avg["light_lux"] > light_lo * 1.15)
        else:
            self._drive("lights", on=False, off=True)

        co2_lo = config.get("co2_day_range" if day else "co2_night_range")[0]
        c_h = config.get("co2_hysteresis")
        self._drive("co2_injector", on=avg["co2_level"] < co2_lo,
                    off=avg["co2_level"] > co2_lo + c_h)

        nut_lo = config.get("nutrient_range")[0]
        n_h = config.get("nutrient_hysteresis")
        self._drive("nutrient_pump", on=avg["nutrient_level"] < nut_lo,
                    off=avg["nutrient_level"] > nut_lo + n_h)

    def _drive(self, name, on, off):
        """Apply an on/off decision to an actuator if it is in auto mode."""
        if self.actuator_modes[name] != "auto":
            return
        actuator = self.actuators[name]
        if on and not actuator.is_on:
            actuator.turn_on()
            database.log_event("auto", f"AUTO turned on {name}")
        elif off and actuator.is_on:
            actuator.turn_off()
            database.log_event("auto", f"AUTO turned off {name}")

    # ---------------------------------------------------------------- plants
    def _zone_health(self, zone):
        """Fraction of tracked metrics inside the zone crop's optimal range."""
        profile = config.CROP_PROFILES[self.plants[zone]["crop"]]
        readings = self.zone_readings[zone]
        in_range = 0
        for metric, range_key in HEALTH_METRICS.items():
            lo, hi = profile[range_key]
            if lo <= readings[metric] <= hi:
                in_range += 1
        return in_range / len(HEALTH_METRICS)

    def _update_growth(self, sim_step_seconds):
        sim_hours = sim_step_seconds / 3600.0
        rate = config.get("growth_rate_per_sim_hour")
        for zone in ZONES:
            plant = self.plants[zone]
            health = self._zone_health(zone)
            plant["health"] = round(health, 2)
            if plant["progress"] < 100.0:
                # Poor conditions slow growth sharply
                plant["progress"] = min(
                    100.0, plant["progress"] + rate * sim_hours * (health ** 1.5))

    @staticmethod
    def _growth_stage(progress):
        stage = config.GROWTH_STAGES[0]
        for threshold, name, icon in config.GROWTH_STAGES:
            if progress >= threshold:
                stage = (threshold, name, icon)
        return {"name": stage[1], "icon": stage[2]}

    def harvest_zone(self, zone):
        if zone not in ZONES:
            return False, f"Invalid zone: {zone}"
        with self._state_lock:
            plant = self.plants[zone]
            if plant["progress"] < 85.0:
                return False, (f"Zone {zone} is not ready to harvest yet "
                               f"({plant['progress']:.0f}% grown, needs 85%)")
            crop = config.CROP_PROFILES[plant["crop"]]["name"]
            health = plant["health"]
            plant["progress"] = 0.0
            plant["harvest_count"] += 1
        database.log_harvest(zone, crop, health)
        database.log_event("harvest", f"Harvested {crop} from zone {zone}")
        return True, f"Harvested {crop} from zone {zone}! Replanting seeds."

    def set_zone_crop(self, zone, crop):
        if zone not in ZONES:
            return False, f"Invalid zone: {zone}"
        if crop not in config.CROP_PROFILES:
            return False, (f"Unknown crop: {crop}. "
                           f"Options: {', '.join(config.CROP_PROFILES)}")
        with self._state_lock:
            self.plants[zone] = {
                "crop": crop, "progress": 0.0, "health": 1.0,
                "harvest_count": self.plants[zone]["harvest_count"],
            }
        name = config.CROP_PROFILES[crop]["name"]
        database.log_event("planting", f"Planted {name} in zone {zone}")
        return True, f"Planted {name} in zone {zone}"

    # ---------------------------------------------------------------- alerts
    def _fire_alert(self, zone, severity, metric, message):
        key = (zone, metric, severity)
        now = time.time()
        last = self._alert_last_fired.get(key, 0)
        if now - last < config.get("alert_cooldown_seconds"):
            return
        self._alert_last_fired[key] = now
        alert = {"ts": now, "zone": zone, "severity": severity,
                 "metric": metric, "message": message}
        self.recent_alerts.insert(0, alert)
        del self.recent_alerts[50:]
        database.log_alert(zone, severity, metric, message)

    def _check_alerts(self):
        margin_frac = config.get("alert_margin_fraction")
        for zone in ZONES:
            profile = config.CROP_PROFILES[self.plants[zone]["crop"]]
            readings = self.zone_readings[zone]
            for metric, range_key in HEALTH_METRICS.items():
                lo, hi = profile[range_key]
                margin = (hi - lo) * margin_frac
                value = readings[metric]
                label = METRIC_LABELS[metric]
                if value < lo - 2 * margin or value > hi + 2 * margin:
                    direction = "critically low" if value < lo else "critically high"
                    self._fire_alert(zone, "critical", metric,
                                     f"{label} in zone {zone} is {direction}: {value}")
                elif value < lo - margin or value > hi + margin:
                    direction = "low" if value < lo else "high"
                    self._fire_alert(zone, "warning", metric,
                                     f"{label} in zone {zone} is {direction}: {value}")

        battery = self.robot.battery_level
        if battery < config.get("battery_critical_threshold"):
            self._fire_alert(None, "critical", "battery",
                             f"Robot battery critically low ({battery:.0f}%)")
        elif battery < config.get("battery_low_threshold"):
            self._fire_alert(None, "warning", "battery",
                             f"Robot battery low ({battery:.0f}%), returning to dock")

    # ----------------------------------------------------------------- robot
    def _on_robot_task_complete(self, task):
        if task["status"] != "done":
            return
        zone = task.get("zone")
        boosts = {"water": ("watering", 20), "manure": ("manure", 15),
                  "fertilizer": ("fertilizer", 25)}
        if task["type"] in boosts and zone in ZONES:
            effect, amount = boosts[task["type"]]
            with self._state_lock:
                self.zone_effects[zone][effect] = min(
                    100.0, self.zone_effects[zone][effect] + amount)
        database.log_event("robot", f"Robot completed {task['type']}"
                                    + (f" in zone {zone}" if zone else ""))

    def move_robot_to_zone(self, zone):
        ok, message, _ = self.robot.enqueue_task("move", zone)
        return ok, message

    def water_zone(self, zone):
        ok, message, _ = self.robot.enqueue_task("water", zone)
        return ok, message

    def apply_manure_to_zone(self, zone):
        ok, message, _ = self.robot.enqueue_task("manure", zone)
        return ok, message

    def apply_fertilizer_to_zone(self, zone):
        ok, message, _ = self.robot.enqueue_task("fertilizer", zone)
        return ok, message

    def charge_robot(self):
        ok, message, _ = self.robot.enqueue_task("charge")
        return ok, message

    # ------------------------------------------------------------- actuators
    def toggle_actuator(self, actuator_name, state=None):
        """Toggle or set an actuator. A manual command claims the actuator
        from auto control until the mode is switched back."""
        if actuator_name not in self.actuators:
            return False, f"Invalid actuator: {actuator_name}"
        actuator = self.actuators[actuator_name]
        if state is None:
            state = not actuator.is_on
        if state:
            actuator.turn_on()
        else:
            actuator.turn_off()
        self.actuator_modes[actuator_name] = "manual"
        action = "turned on" if actuator.is_on else "turned off"
        database.log_event("manual", f"User {action} {actuator_name}")
        return True, f"{actuator_name} {action} (manual mode)"

    def set_actuator_mode(self, actuator_name, mode):
        if actuator_name not in self.actuators:
            return False, f"Invalid actuator: {actuator_name}"
        if mode not in ("auto", "manual"):
            return False, "Mode must be 'auto' or 'manual'"
        self.actuator_modes[actuator_name] = mode
        database.log_event("mode", f"{actuator_name} set to {mode} mode")
        return True, f"{actuator_name} now in {mode} mode"

    def get_all_actuator_status(self):
        return {
            name: {**actuator.get_status(), "mode": self.actuator_modes[name]}
            for name, actuator in self.actuators.items()
        }

    # ------------------------------------------------------------- day/night
    def toggle_day_night(self):
        """Jump the simulated clock to the next day/night boundary."""
        with self._state_lock:
            day_start = int(config.get("day_start_hour"))
            day_end = int(config.get("day_end_hour"))
            target_hour = day_end if self.is_day else day_start
            new_time = self.sim_time.replace(
                hour=target_hour % 24, minute=0, second=0)
            if new_time <= self.sim_time:
                new_time += timedelta(days=1)
            self.sim_time = new_time
            self.is_day = not self.is_day
        mode = "day" if self.is_day else "night"
        database.log_event("clock", f"User skipped clock to {mode} time")
        return self.is_day, f"Fast-forwarded to {mode} time"

    # ---------------------------------------------------------------- advisor
    def get_advice(self):
        """Rule-based greenhouse advisor: prioritized, actionable suggestions."""
        suggestions = []
        with self._state_lock:
            for zone in ZONES:
                plant = self.plants[zone]
                profile = config.CROP_PROFILES[plant["crop"]]
                readings = self.zone_readings[zone]
                crop_name = profile["name"]
                if plant["progress"] >= 85:
                    suggestions.append({
                        "priority": "high",
                        "text": (f"{crop_name} in zone {zone} is ready to harvest "
                                 f"({plant['progress']:.0f}% grown)."),
                    })
                for metric, range_key in HEALTH_METRICS.items():
                    lo, hi = profile[range_key]
                    value = readings[metric]
                    label = METRIC_LABELS[metric]
                    if value < lo:
                        fix = {
                            "temperature": "turn on the heater",
                            "humidity": "turn on the humidifier",
                            "soil_moisture": f"water zone {zone}",
                            "ph_level": f"apply manure to zone {zone}",
                            "nutrient_level": f"fertilize zone {zone}",
                        }[metric]
                        suggestions.append({
                            "priority": "medium",
                            "text": (f"{label} in zone {zone} is below the {crop_name}"
                                     f" range ({value} < {lo}) - {fix}."),
                        })
                    elif value > hi:
                        fix = {
                            "temperature": "turn on the cooling fan",
                            "humidity": "turn on the dehumidifier",
                            "soil_moisture": "hold off watering for a while",
                            "ph_level": "hold off on manure",
                            "nutrient_level": "pause the nutrient pump",
                        }[metric]
                        suggestions.append({
                            "priority": "medium",
                            "text": (f"{label} in zone {zone} is above the {crop_name}"
                                     f" range ({value} > {hi}) - {fix}."),
                        })
            battery = self.robot.battery_level
            if battery < config.get("battery_low_threshold"):
                suggestions.append({
                    "priority": "high",
                    "text": f"Robot battery is at {battery:.0f}% - it will recharge at the dock.",
                })
        if not suggestions:
            suggestions.append({
                "priority": "info",
                "text": "Everything looks great! All zones are within optimal ranges.",
            })
        return suggestions

    def ask_assistant(self, message):
        """Very small intent-based assistant for natural-language questions."""
        text = (message or "").lower()
        status = self.get_complete_status()

        if any(word in text for word in ("advice", "suggest", "recommend", "what should")):
            tips = self.get_advice()
            return "Here's my advice:\n" + "\n".join(f"- {t['text']}" for t in tips[:6])

        for zone in ZONES:
            if f"zone {zone.lower()}" in text:
                z = status["zones"][zone]
                plant = z["plant"]
                s = z["sensors"]
                return (f"Zone {zone} is growing {plant['crop_name']} "
                        f"({plant['stage']['name']}, {plant['progress']:.0f}% grown, "
                        f"health {plant['health'] * 100:.0f}%). "
                        f"Temperature {s['temperature']} degC, humidity {s['humidity']}%, "
                        f"soil moisture {s['soil_moisture']}%, pH {s['ph_level']}, "
                        f"nutrients {s['nutrient_level']}%.")

        if "battery" in text or "robot" in text:
            robot = status["robot"]
            return (f"The robot is {robot['state']} at position "
                    f"{robot['current_position']} with {robot['battery_level']}% "
                    f"battery and {len(robot['task_queue'])} queued task(s).")

        if "weather" in text:
            w = status["weather"]
            return f"The weather is {w['label']} {w['icon']}."

        if "temperature" in text or "temp" in text:
            return (f"Average greenhouse temperature is "
                    f"{status['sensors']['temperature']} degC.")

        if "humidity" in text:
            return f"Average humidity is {status['sensors']['humidity']}%."

        if any(word in text for word in ("status", "overview", "how", "doing")):
            s = status["sensors"]
            ready = [z for z in ZONES if status["zones"][z]["plant"]["progress"] >= 85]
            summary = (f"Greenhouse summary: {status['clock']['time_of_day']}, "
                       f"{status['weather']['label']}. Avg temperature {s['temperature']} degC, "
                       f"humidity {s['humidity']}%, soil moisture {s['soil_moisture']}%.")
            if ready:
                summary += f" Zones ready to harvest: {', '.join(ready)}."
            return summary

        return ("I can answer questions like: 'how is zone A?', 'what's the "
                "temperature?', 'robot status', 'weather', or ask me for 'advice'.")

    # ----------------------------------------------------------------- status
    def _build_status_locked(self):
        """Build the full status payload. Caller must hold _state_lock."""
        zones = {}
        for zone in ZONES:
            plant = self.plants[zone]
            profile = config.CROP_PROFILES[plant["crop"]]
            zones[zone] = {
                "sensors": dict(self.zone_readings[zone]),
                "effects": {k: round(v, 1) for k, v in self.zone_effects[zone].items()},
                "plant": {
                    "crop": plant["crop"],
                    "crop_name": profile["name"],
                    "crop_icon": profile["icon"],
                    "progress": round(plant["progress"], 1),
                    "health": plant["health"],
                    "harvest_count": plant["harvest_count"],
                    "stage": self._growth_stage(plant["progress"]),
                    "ready": plant["progress"] >= 85.0,
                },
            }
        weather = WEATHER_STATES[self.weather]
        return {
            "sensors": dict(self.average_readings),
            "zones": zones,
            "actuators": self.get_all_actuator_status(),
            "robot": self.robot.get_status(),
            "weather": {"state": self.weather, "label": weather["label"],
                        "icon": weather["icon"]},
            "clock": {
                "sim_time": self.sim_time.strftime("%H:%M"),
                "sim_day": (self.sim_time - datetime(2026, 1, 1)).days + 1,
                "is_day": self.is_day,
                "time_of_day": "daytime" if self.is_day else "nighttime",
            },
            "alerts": list(self.recent_alerts[:20]),
            "settings": {
                "is_day": self.is_day,
                "day_start": config.get("day_start_hour"),
                "day_end": config.get("day_end_hour"),
            },
            "zone_effects": {z: {k: round(v, 1) for k, v in e.items()}
                             for z, e in self.zone_effects.items()},
        }

    def get_complete_status(self):
        with self._state_lock:
            return self._build_status_locked()

    # -------------------------------------------------------------------- SSE
    def subscribe(self):
        q = queue.Queue(maxsize=5)
        with self._subscribers_lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q):
        with self._subscribers_lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _publish(self, snapshot):
        payload = json.dumps(snapshot)
        with self._subscribers_lock:
            subscribers = list(self._subscribers)
        for q in subscribers:
            try:
                q.put_nowait(payload)
            except queue.Full:
                pass  # slow client; it will pick up the next snapshot

    def shutdown(self):
        self._running = False
        self.robot.deactivate()


if __name__ == "__main__":
    controller = GreenhouseController()
    print("Greenhouse Controller initialized")
    print(json.dumps(controller.get_complete_status(), indent=2))
    time.sleep(5)
    print("Advice:", controller.get_advice())
