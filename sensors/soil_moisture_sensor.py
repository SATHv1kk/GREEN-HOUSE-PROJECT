"""
Soil Moisture Sensor Module for Smart Greenhouse
"""
import random
from datetime import datetime

class SoilMoistureSensor:
    def __init__(self, sensor_id="soil_001", initial_moisture=45.0):
        self.sensor_id = sensor_id
        self.current_moisture = initial_moisture
        self.target_moisture = initial_moisture
        self.is_active = True
        self.moisture_range = (40, 60)  # Tomato optimal range
        self.last_update = datetime.now()
        
    def read_moisture(self, irrigation_active=False):
        """
        Read current soil moisture with realistic, gradual fluctuations influenced by irrigation.
        """
        if not self.is_active:
            return None

        # Set target moisture based on actuator
        if irrigation_active:
            self.target_moisture = self.moisture_range[1]
        else:
            self.target_moisture = random.uniform(*self.moisture_range)

        # Gradually move current_moisture toward target_moisture
        diff = self.target_moisture - self.current_moisture
        self.current_moisture += diff * 0.05  # Move 5% toward target per read
        # Add small random noise
        self.current_moisture += random.uniform(-0.05, 0.05)

        # Clamp the moisture to tomato optimal range
        min_moisture, max_moisture = self.moisture_range
        self.current_moisture = max(min_moisture, min(max_moisture, self.current_moisture))

        self.last_update = datetime.now()
        return round(self.current_moisture, 1)

    
    def calibrate(self, reference_moisture):
        """Calibrate sensor with reference moisture"""
        self.current_moisture = reference_moisture
        return True
    
    def get_status(self):
        """Get sensor status"""
        return {
            "sensor_id": self.sensor_id,
            "is_active": self.is_active,
            "current_moisture": self.current_moisture,
            "last_update": self.last_update.isoformat()
        }
    
    def activate(self):
        """Activate the sensor"""
        self.is_active = True
        
    def deactivate(self):
        """Deactivate the sensor"""
        self.is_active = False

if __name__ == "__main__":
    # Test the soil moisture sensor
    soil_sensor = SoilMoistureSensor()
    print(f"Initial soil moisture: {soil_sensor.read_moisture()}%")
    
    # Simulate readings over time
    for i in range(10):
        moisture = soil_sensor.read_moisture()
        print(f"Soil moisture reading {i+1}: {moisture}%")
