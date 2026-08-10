# Smart Greenhouse for Elderly Farmers with ROS (VNU)

A software simulation of a smart greenhouse — a Flask web app driving a Python "digital twin" of
seven environmental sensors and eight actuators, a simulated ROS-style robotic arm working across
a four-zone spatial model, and a voice command interface (Web Speech API) — built as a companion
project to my multispectral plant-stress thesis work.

This repository holds the application code only. The full technical report, sensor/actuator
design docs, and architecture diagrams are maintained separately in this project's `reports/`
folder (outside the repo) rather than committed alongside the code.

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/SATHv1kk/GREEN-HOUSE-PROJECT.git
   cd GREEN-HOUSE-PROJECT
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:
   ```bash
   python app.py
   ```

4. Access the application at `http://localhost:5000`

## Features

### Realistic Sensor Simulation
- **Temperature**: 22-28°C (day) / 16-20°C (night)
- **Humidity**: 60-80% (day) / 65-85% (night)
- **Soil Moisture**: 40-60% (day) / 35-55% (night)
- **Light Intensity**: 20000-50000 lux (day) / 10-50 lux (night)
- **CO2 Level**: 350-800 ppm (day) / 300-500 ppm (night)
- **pH Level**: 6.0-6.8
- **Nutrient Level**: 70-90% (day) / 65-85% (night)

### Actuator Controls
- Heater
- Cooling Fan
- Humidifier
- Dehumidifier
- Irrigation System
- Grow Lights
- CO2 Injector
- Nutrient Pump

### Voice Command System
- Web Speech API integration for voice recognition
- Text-to-speech feedback for system responses
- Visual feedback display for voice commands

### Robot Control (RX200 Simulation)
- Zone-based navigation (A, B, C, D)
- Animated robot movement between zones
- Watering, fertilizing, and manure application

### Day/Night Cycle
- Toggle between day and night modes
- Automatic sensor value adjustments
- Visual theme changes

## Usage

### Web Interface
- **Left Sidebar**: Live sensor values with optimal ranges
- **Center Panel**: Robot status and greenhouse layout with animated robot
- **Right Sidebar**: Actuator controls with toggle buttons
- **Top Bar**: Green title bar with tomato emoji and day/night toggle

### Voice Commands
Click the microphone icon to activate voice control, then say commands like:
- "Move to zone A"
- "Water zone B"
- "Apply manure to zone C"
- "Fertilize zone D"
- "Toggle day night"
- "Turn on heater"
- "Turn off lights"

## Technical Implementation

### Backend (Flask)
- Real-time sensor simulation with realistic value ranges
- Actuator state management
- Robot position tracking
- SQLite-backed history via `database.py`
- RESTful API endpoints

### Frontend (JavaScript/HTML/CSS)
- Dynamic sensor value updates
- Animated robot movement between zones
- Web Speech API integration
- Responsive design with day/night themes
- Visual feedback for all interactions

### ROS Integration
- RX200 robot simulation
- Zone-based navigation system
- Task execution for watering, fertilizing, and manure application

## API Endpoints

- `GET /api/data` - Retrieve current sensor, actuator, and robot data
- `POST /api/toggle_actuator` - Toggle actuator state
- `POST /api/toggle_day_night` - Toggle day/night mode
- `POST /api/move_robot` - Move robot to specified zone
- `POST /api/water_zone` - Water specified zone
- `POST /api/manure_zone` - Apply manure to specified zone
- `POST /api/fertilize_zone` - Fertilize specified zone

## Browser Support

Voice recognition features require a modern browser that supports the Web Speech API:
- Google Chrome (recommended)
- Microsoft Edge
- Safari (limited support)

## Project Structure

```
GREEN-HOUSE-PROJECT/
├── app.py              # Flask application
├── config.py           # Configuration and tunables
├── database.py         # SQLite persistence layer
├── requirements.txt    # Python dependencies
├── Dockerfile           # Container build
├── actuators/           # Actuator classes
├── controllers/         # Controller classes
├── ros_simulation/      # ROS simulation classes
├── sensors/              # Sensor classes
├── static/
│   ├── css/            # Stylesheets
│   ├── js/              # JavaScript files
│   └── svg/              # Icons/artwork
├── templates/            # HTML templates
└── tests/                 # Automated tests
```

### Customization
- Adjust sensor ranges in `config.py`
- Modify actuator behavior in respective actuator files
- Update UI styling in `static/css/style.css`
- Extend voice commands in `static/js/app.js`

## What this is (and isn't)

This is a **greenhouse environmental control and robotics simulation** — there's no physical
hardware, no real ROS installation, and no multispectral imaging or computer-vision code in this
repo. This project is the control/automation/robotics testbed a plant-health-sensing module would
eventually plug into, not a project that already performs that sensing itself.

## License

MIT — see [LICENSE](LICENSE).
