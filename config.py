"""
Central configuration for the Smart Greenhouse.
All values are runtime-tunable through the /api/settings endpoint.
"""
import threading

_lock = threading.Lock()

# Optimal ranges and control setpoints. Auto-control uses these with hysteresis.
SETTINGS = {
    # Simulation clock: how many simulated seconds pass per real second.
    # 60 => 1 real minute = 1 simulated hour.
    "sim_seconds_per_real_second": 60,
    "day_start_hour": 6,
    "day_end_hour": 18,

    # Main loop cadence (real seconds)
    "tick_interval": 2.0,
    # How often a sensor snapshot is written to the database (real seconds)
    "db_log_interval": 6.0,

    # Temperature (deg C)
    "temp_day_range": [22.0, 28.0],
    "temp_night_range": [16.0, 20.0],
    "temp_hysteresis": 0.8,

    # Humidity (%)
    "humidity_day_range": [60.0, 80.0],
    "humidity_night_range": [65.0, 85.0],
    "humidity_hysteresis": 2.0,

    # Soil moisture (%)
    "soil_moisture_range": [40.0, 60.0],
    "soil_moisture_hysteresis": 2.0,

    # Light (lux) - grow lights kick in below the minimum during day hours
    "light_day_range": [20000.0, 50000.0],

    # CO2 (ppm)
    "co2_day_range": [350.0, 800.0],
    "co2_night_range": [300.0, 500.0],
    "co2_hysteresis": 20.0,

    # Nutrients (%)
    "nutrient_range": [70.0, 90.0],
    "nutrient_hysteresis": 2.0,

    # pH
    "ph_range": [6.0, 6.8],

    # Alert thresholds: how far outside the optimal range a value must drift
    # (as a fraction of the range width) before an alert fires.
    "alert_margin_fraction": 0.10,
    # Minimum sim-independent real seconds between repeated identical alerts
    "alert_cooldown_seconds": 60.0,

    # Robot battery
    "battery_low_threshold": 20.0,
    "battery_critical_threshold": 8.0,
    "battery_idle_drain_per_tick": 0.05,
    "battery_move_cost": 1.0,
    "battery_operation_cost": 2.5,
    "battery_charge_per_second": 8.0,

    # Plant growth: base percent progress per simulated hour at perfect health
    "growth_rate_per_sim_hour": 1.2,
}

# Crop profiles assigned to zones. Ranges override the greenhouse-wide
# defaults when evaluating zone health and alerts.
CROP_PROFILES = {
    "tomato": {
        "name": "Tomato",
        "icon": "\U0001F345",
        "temp_day_range": [22.0, 28.0],
        "humidity_day_range": [60.0, 80.0],
        "soil_moisture_range": [40.0, 60.0],
        "ph_range": [6.0, 6.8],
        "nutrient_range": [70.0, 90.0],
    },
    "lettuce": {
        "name": "Lettuce",
        "icon": "\U0001F96C",
        "temp_day_range": [16.0, 22.0],
        "humidity_day_range": [55.0, 70.0],
        "soil_moisture_range": [50.0, 70.0],
        "ph_range": [6.0, 7.0],
        "nutrient_range": [60.0, 85.0],
    },
    "pepper": {
        "name": "Bell Pepper",
        "icon": "\U0001FAD1",
        "temp_day_range": [21.0, 29.0],
        "humidity_day_range": [60.0, 75.0],
        "soil_moisture_range": [40.0, 60.0],
        "ph_range": [5.8, 6.8],
        "nutrient_range": [70.0, 90.0],
    },
    "cucumber": {
        "name": "Cucumber",
        "icon": "\U0001F952",
        "temp_day_range": [23.0, 29.0],
        "humidity_day_range": [65.0, 85.0],
        "soil_moisture_range": [45.0, 65.0],
        "ph_range": [5.8, 6.5],
        "nutrient_range": [70.0, 90.0],
    },
}

# Default crop per zone
ZONE_CROPS = {"A": "tomato", "B": "lettuce", "C": "pepper", "D": "cucumber"}

GROWTH_STAGES = [
    (0, "Seed", "\U0001F331"),
    (15, "Sprout", "\U0001F331"),
    (35, "Vegetative", "\U0001F33F"),
    (60, "Flowering", "\U0001F33C"),
    (85, "Fruiting", "\U0001F345"),
    (100, "Harvest Ready", "\U0001F9FA"),
]

# Editable settings exposed through the settings API (key -> label, type)
EDITABLE_SETTINGS = {
    "sim_seconds_per_real_second": {"label": "Sim speed (sim sec / real sec)", "type": "number", "min": 1, "max": 3600},
    "day_start_hour": {"label": "Day starts (hour)", "type": "number", "min": 0, "max": 23},
    "day_end_hour": {"label": "Day ends (hour)", "type": "number", "min": 1, "max": 24},
    "temp_day_range": {"label": "Temperature day range (deg C)", "type": "range"},
    "temp_night_range": {"label": "Temperature night range (deg C)", "type": "range"},
    "humidity_day_range": {"label": "Humidity day range (%)", "type": "range"},
    "humidity_night_range": {"label": "Humidity night range (%)", "type": "range"},
    "soil_moisture_range": {"label": "Soil moisture range (%)", "type": "range"},
    "co2_day_range": {"label": "CO2 day range (ppm)", "type": "range"},
    "co2_night_range": {"label": "CO2 night range (ppm)", "type": "range"},
    "nutrient_range": {"label": "Nutrient range (%)", "type": "range"},
    "battery_low_threshold": {"label": "Battery low threshold (%)", "type": "number", "min": 5, "max": 60},
    "growth_rate_per_sim_hour": {"label": "Growth rate (%/sim hour)", "type": "number", "min": 0.1, "max": 20},
}


def get(key):
    with _lock:
        return SETTINGS[key]


def get_all():
    with _lock:
        return dict(SETTINGS)


def update(values):
    """Update settings; returns (ok, message). Validates editable keys only."""
    errors = []
    cleaned = {}
    for key, value in values.items():
        if key not in EDITABLE_SETTINGS:
            errors.append(f"'{key}' is not an editable setting")
            continue
        spec = EDITABLE_SETTINGS[key]
        if spec["type"] == "number":
            try:
                value = float(value)
            except (TypeError, ValueError):
                errors.append(f"'{key}' must be a number")
                continue
            if "min" in spec and value < spec["min"]:
                errors.append(f"'{key}' must be >= {spec['min']}")
                continue
            if "max" in spec and value > spec["max"]:
                errors.append(f"'{key}' must be <= {spec['max']}")
                continue
        elif spec["type"] == "range":
            if (not isinstance(value, (list, tuple)) or len(value) != 2):
                errors.append(f"'{key}' must be a [min, max] pair")
                continue
            try:
                value = [float(value[0]), float(value[1])]
            except (TypeError, ValueError):
                errors.append(f"'{key}' values must be numbers")
                continue
            if value[0] >= value[1]:
                errors.append(f"'{key}' min must be below max")
                continue
        cleaned[key] = value

    if errors:
        return False, "; ".join(errors)

    with _lock:
        SETTINGS.update(cleaned)
    return True, f"Updated {len(cleaned)} setting(s)"
