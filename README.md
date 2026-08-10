# Smart Greenhouse for Elderly Farmers with ROS (VNU)

A living greenhouse simulation: four independently-simulated growing zones, a
FarmBot rover with a battery and a charging dock, real closed-loop automatic
climate control, plant growth with harvests, weather, alerts, history charts,
and a voice-driven assistant — all in a Flask app with a live dashboard. Built
as a companion project to my multispectral plant-stress thesis work.

This repository holds the application code only. The full technical report,
sensor/actuator design docs, and architecture diagrams are maintained
separately in this project's `reports/` folder (outside the repo) rather than
committed alongside the code.

## Features

### Closed-Loop Automatic Control
Every actuator runs in **AUTO** mode by default: the controller compares live
sensor averages against optimal ranges and switches the heater, cooling fan,
humidifier, dehumidifier, irrigation, grow lights, CO2 injector and nutrient
pump on/off with hysteresis. Clicking an actuator toggles it and claims it
into **MANUAL** mode; a badge on each card switches it back.

### Four Independent Zones with Crops
Each zone (A–D) has its own set of simulated sensors and its own crop
(tomato, lettuce, bell pepper, cucumber — selectable per zone). Zone health is
scored against the crop's optimal ranges, and plants grow through stages
(Seed → Sprout → Vegetative → Flowering → Fruiting → Harvest Ready). Harvest a
mature zone and it replants automatically.

### FarmBot Rover (RX200 simulation)
- Task queue: operations are queued and executed one at a time
- Battery drains with every move and operation
- Below 20% the rover automatically drives to the charging dock in the
  centre of the greenhouse and recharges
- Operations are refused when the battery is critically low

### Simulated Clock & Weather
The greenhouse runs on an accelerated clock (default: 1 real minute = 1
simulated hour) with automatic day/night transitions and drifting weather
(sunny / partly cloudy / cloudy / rainy) that affects light, temperature and
humidity. The sun/moon button fast-forwards to the next day/night boundary.

### Data History, Charts & Export
All sensor readings are logged to SQLite (`greenhouse.db`). The dashboard
charts any metric per zone over 15 minutes to 24 hours, and the full log can
be exported as CSV.

### Alerts
Out-of-range conditions (per zone, crop-aware) and low battery raise
warning/critical alerts shown in a live feed and stored in the database.

### Advisor & Assistant
A rule-based advisor continuously suggests prioritized actions ("Lettuce in
zone B is above its temperature range — turn on the cooling fan"). A small
chat assistant answers questions like "how is zone A?", "robot status",
"weather", or "give me advice".

### Voice Control 2.0
Intent-based matching (not exact phrases): "please water zone B", "send the
robot to zone C", "turn on the fan", "harvest zone A", "charge the robot".
Anything it doesn't recognise is handed to the assistant and the answer is
spoken aloud.

### Accessibility (designed for elderly farmers)
- Large-text mode and high-contrast mode (remembered between visits)
- Big buttons, spoken feedback, simple one-screen layout

### Live Updates
The dashboard receives the full greenhouse state over **Server-Sent Events**
on every controller tick, with automatic fallback to polling.

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/SATHv1kk/GREEN-HOUSE-PROJECT.git
   cd GREEN-HOUSE-PROJECT
   ```

2. Install dependencies and run:
   ```bash
   pip install -r requirements.txt
   python app.py
   ```

3. Open http://localhost:5000

### Docker

```bash
docker build -t smart-greenhouse .
docker run -p 5000:5000 smart-greenhouse
```

## Running the tests

```bash
python3 -m pytest tests/ -v
```

## API Endpoints

| Method | Endpoint | Description |
| ------ | -------- | ----------- |
| GET | `/api/data` | Full greenhouse snapshot |
| GET | `/api/stream` | Server-Sent Events stream of snapshots |
| GET | `/api/history?minutes=60&zone=A` | Sensor history for charts |
| GET | `/api/export/csv` | Download sensor log as CSV |
| GET | `/api/alerts` / `/api/events` / `/api/harvests` | Stored logs |
| POST | `/api/toggle_actuator` | Toggle an actuator (switches it to manual) |
| POST | `/api/actuator_mode` | Set actuator to `auto` or `manual` |
| POST | `/api/toggle_day_night` | Fast-forward to next day/night boundary |
| POST | `/api/move_robot` / `water_zone` / `manure_zone` / `fertilize_zone` | Queue robot tasks |
| POST | `/api/charge_robot` | Send rover to the charging dock |
| POST | `/api/clear_queue` | Clear the rover's task queue |
| POST | `/api/harvest_zone` | Harvest a mature zone |
| POST | `/api/set_crop` | Change a zone's crop |
| GET | `/api/crops` | Available crop profiles |
| GET/POST | `/api/settings` | Read / update tunable settings |
| GET | `/api/advisor` | Prioritized suggestions |
| POST | `/api/assistant` | Ask the assistant a question |

## Project Structure

```
GREEN-HOUSE-PROJECT/
├── app.py                  # Flask app + API + SSE stream
├── config.py               # Central tunable settings & crop profiles
├── database.py             # SQLite logging (history, events, alerts, harvests)
├── controllers/            # Greenhouse controller (automation, growth, weather, alerts)
├── ros_simulation/         # RX200 rover (task queue, battery, dock)
├── sensors/                # Sensor simulators (7 types, instantiated per zone)
├── actuators/              # Actuator models (8 types)
├── static/                 # css / js / svg
├── templates/              # Dashboard
├── tests/                  # pytest suite
└── Dockerfile               # Container build
```

## Browser Support

Voice recognition requires a browser with the Web Speech API (Chrome or Edge
recommended). Everything else works in any modern browser.

## What this is (and isn't)

This is a **greenhouse environmental control and robotics simulation** —
there's no physical hardware, no real ROS installation, and no multispectral
imaging or computer-vision code in this repo. This project is the
control/automation/robotics testbed a plant-health-sensing module would
eventually plug into, not a project that already performs that sensing
itself.

## License

MIT — see [LICENSE](LICENSE).
