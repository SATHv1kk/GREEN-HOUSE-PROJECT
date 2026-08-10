"""
Humidity Sensor Module for Smart Greenhouse
"""
import random
import time
from datetime import datetime

class HumiditySensor:
    def __init__(self, sensor_id="humid_001", initial_humidity=65.0):
        self.sensor_id = sensor_id
        self.current_humidity = initial_humidity
        self.target_humidity = initial_humidity
        self.is_active = True
        self.day_humidity_range = (60, 80)
        self.night_humidity_range = (65, 85)
        self.last_update = datetime.now()

    def read_humidity(self, is_day=True, temperature=25.0, humidifier_on=False, dehumidifier_on=False):
        """
        Read current humidity with realistic, gradual fluctuations influenced by actuators.
        """
        if not self.is_active:
            return None

        # Set target humidity based on actuators and environment
        if humidifier_on and not dehumidifier_on:
            self.target_humidity = self.night_humidity_range[1] if not is_day else self.day_humidity_range[1]
        elif dehumidifier_on and not humidifier_on:
            self.target_humidity = self.day_humidity_range[0] if is_day else self.night_humidity_range[0]
        else:
            self.target_humidity = random.uniform(*self.day_humidity_range) if is_day else random.uniform(*self.night_humidity_range)

        # Gradually move current_humidity toward target_humidity
        diff = self.target_humidity - self.current_humidity
        self.current_humidity += diff * 0.05  # Move 5% toward target per read
        # Add small random noise
        self.current_humidity += random.uniform(-0.1, 0.1)

        # Clamp the humidity to tomato cultivation range
        min_humidity, max_humidity = (60, 85)
        self.current_humidity = max(min_humidity, min(max_humidity, self.current_humidity))

        self.last_update = datetime.now()
        return round(self.current_humidity, 1)

    def calibrate(self, reference_humidity):
        """Calibrate sensor with reference humidity"""
        self.current_humidity = reference_humidity

        return True
    
    def get_status(self):
        """Get sensor status"""
        return {
            "sensor_id": self.sensor_id,
            "is_active": self.is_active,
            "current_humidity": self.current_humidity,
            "last_update": self.last_update.isoformat()
        }
    
    def activate(self):
        """Activate the sensor"""
        self.is_active = True
        
    def deactivate(self):
        """Deactivate the sensor"""
        self.is_active = False

if __name__ == "__main__":
    # Test the humidity sensor
    humid_sensor = HumiditySensor()
    print(f"Initial humidity: {humid_sensor.read_humidity()}%")
    
    # Simulate readings over time
    for i in range(120):
        humidity = humid_sensor.read_humidity(is_day=True)
        print(f"Humidity reading {i+1}: {humidity}%")
        time.sleep(1)
