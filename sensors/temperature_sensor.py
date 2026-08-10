"""
Temperature Sensor Module for Smart Greenhouse
"""
import random
import time
from datetime import datetime

class TemperatureSensor:
    def __init__(self, sensor_id="temp_001", initial_temp=25.0):
        self.sensor_id = sensor_id
        self.current_temperature = initial_temp
        self.target_temperature = initial_temp
        self.is_active = True
        self.day_temp_range = (22, 28)
        self.night_temp_range = (16, 20)
        self.last_update = datetime.now()

    def read_temperature(self, is_day=True, heater_on=False, fan_on=False):
        """
        Read current temperature with realistic, gradual fluctuations influenced by actuators.
        """
        if not self.is_active:
            return None

        # Set target temperature based on actuators and environment
        if heater_on and not fan_on:
            self.target_temperature = self.day_temp_range[1] if is_day else self.night_temp_range[1]
        elif fan_on and not heater_on:
            self.target_temperature = self.day_temp_range[0] if is_day else self.night_temp_range[0]
        else:
            self.target_temperature = random.uniform(*self.day_temp_range) if is_day else random.uniform(*self.night_temp_range)

        # Gradually move current_temperature toward target_temperature
        diff = self.target_temperature - self.current_temperature
        self.current_temperature += diff * 0.05  # Move 5% toward target per read
        # Add small random noise
        self.current_temperature += random.uniform(-0.05, 0.05)

        # Clamp the temperature to tomato cultivation range
        min_temp, max_temp = (16, 28)
        self.current_temperature = max(min_temp, min(max_temp, self.current_temperature))

        self.last_update = datetime.now()
        return round(self.current_temperature, 1)

    def calibrate(self, reference_temp):
        """Calibrate sensor with reference temperature"""
        self.current_temperature = reference_temp

        return True
    
    def get_status(self):
        """Get sensor status"""
        return {
            "sensor_id": self.sensor_id,
            "is_active": self.is_active,
            "current_temperature": self.current_temperature,
            "last_update": self.last_update.isoformat()
        }
    
    def activate(self):
        """Activate the sensor"""
        self.is_active = True
        
    def deactivate(self):
        """Deactivate the sensor"""
        self.is_active = False

if __name__ == "__main__":
    # Test the temperature sensor
    temp_sensor = TemperatureSensor()
    print(f"Initial temperature: {temp_sensor.read_temperature()}°C")
    
    # Simulate readings over time
    for i in range(120):
        temp = temp_sensor.read_temperature(is_day=True)
        print(f"Temperature reading {i+1}: {temp}°C")
        time.sleep(1)
