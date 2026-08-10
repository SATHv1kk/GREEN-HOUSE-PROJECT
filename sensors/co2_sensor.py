"""
CO2 Sensor Module for Smart Greenhouse
"""
import random
from datetime import datetime

class CO2Sensor:
    def __init__(self, sensor_id="co2_001", initial_ppm=400.0):
        self.sensor_id = sensor_id
        self.current_ppm = initial_ppm
        self.target_ppm = initial_ppm
        self.is_active = True
        self.day_co2_range = (350, 800)
        self.night_co2_range = (300, 500)
        self.last_update = datetime.now()

    def read_co2(self, is_day=True, lights_on=False, co2_injector_on=False):
        """
        Read current CO2 level with realistic, gradual fluctuations influenced by plant cycle and actuators.
        """
        if not self.is_active:
            return None

        # Set target CO2 based on actuators and environment
        if co2_injector_on:
            self.target_ppm = self.day_co2_range[1] if is_day else self.night_co2_range[1]
        else:
            self.target_ppm = random.uniform(*self.day_co2_range) if is_day or lights_on else random.uniform(*self.night_co2_range)

        # Gradually move current_ppm toward target_ppm
        diff = self.target_ppm - self.current_ppm
        self.current_ppm += diff * 0.05  # Move 5% toward target per read
        # Add small random noise
        self.current_ppm += random.uniform(-0.5, 0.5)

        # Clamp the CO2 level to tomato cultivation range
        min_co2, max_co2 = (300, 800)
        self.current_ppm = max(min_co2, min(max_co2, self.current_ppm))

        self.last_update = datetime.now()
        return round(self.current_ppm, 1)

    
    def calibrate(self, reference_ppm):
        """Calibrate sensor with reference CO2 level"""
        self.current_ppm = reference_ppm
        return True
    
    def get_status(self):
        """Get sensor status"""
        return {
            "sensor_id": self.sensor_id,
            "is_active": self.is_active,
            "current_ppm": self.current_ppm,
            "last_update": self.last_update.isoformat()
        }
    
    def activate(self):
        """Activate the sensor"""
        self.is_active = True
        
    def deactivate(self):
        """Deactivate the sensor"""
        self.is_active = False

if __name__ == "__main__":
    # Test the CO2 sensor
    co2_sensor = CO2Sensor()
    print(f"Initial CO2 level: {co2_sensor.read_co2()} ppm")
    
    # Simulate readings over time
    for i in range(10):
        ppm = co2_sensor.read_co2(is_day=True)
        print(f"CO2 reading {i+1}: {ppm} ppm")
