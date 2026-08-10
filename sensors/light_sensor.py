"""
Light Sensor Module for Smart Greenhouse
"""
import random
from datetime import datetime

class LightSensor:
    def __init__(self, sensor_id="light_001", initial_lux=25000.0):
        self.sensor_id = sensor_id
        self.current_lux = initial_lux
        self.target_lux = initial_lux
        self.is_active = True
        self.day_lux_range = (20000, 50000)  # Lux
        self.night_lux_range = (10, 50)  # Lux
        self.last_update = datetime.now()
        
    def read_lux(self, is_day=True, lights_on=False):
        """
        Read current light intensity. The effect of grow lights is rapid, otherwise smooth.
        """
        if not self.is_active:
            return None

        # If grow lights are turned on, jump to high value immediately
        if lights_on:
            self.current_lux = 50000 + random.uniform(-100, 100)
            self.target_lux = self.current_lux
        else:
            # Otherwise, set target and move smoothly
            if is_day:
                self.target_lux = random.uniform(*self.day_lux_range)
            else:
                self.target_lux = random.uniform(*self.night_lux_range)
            diff = self.target_lux - self.current_lux
            self.current_lux += diff * 0.05  # Move 5% toward target per read
            self.current_lux += random.uniform(-10, 10)

        # Clamp the lux to a realistic absolute range
        self.current_lux = max(0, min(60000, self.current_lux))

        self.last_update = datetime.now()
        return round(self.current_lux, 1)


    
    def calibrate(self, reference_lux):
        """Calibrate sensor with reference lux"""
        self.current_lux = reference_lux
        return True
    
    def get_status(self):
        """Get sensor status"""
        return {
            "sensor_id": self.sensor_id,
            "is_active": self.is_active,
            "current_lux": self.current_lux,
            "last_update": self.last_update.isoformat()
        }
    
    def activate(self):
        """Activate the sensor"""
        self.is_active = True
        
    def deactivate(self):
        """Deactivate the sensor"""
        self.is_active = False

if __name__ == "__main__":
    # Test the light sensor
    light_sensor = LightSensor()
    print(f"Initial light level: {light_sensor.read_lux()} lux")
    
    # Simulate readings over time
    for i in range(10):
        lux = light_sensor.read_lux(is_day=True)
        print(f"Light reading {i+1}: {lux} lux")
