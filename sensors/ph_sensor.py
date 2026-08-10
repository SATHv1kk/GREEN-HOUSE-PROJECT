"""
pH Sensor Module for Smart Greenhouse
"""
import random
from datetime import datetime

class PHSensor:
    def __init__(self, sensor_id="ph_001", initial_ph=6.5):
        self.sensor_id = sensor_id
        self.current_ph = initial_ph
        self.target_ph = initial_ph
        self.is_active = True
        self.ph_range = (6.0, 6.8)  # Tomato optimal range
        self.last_update = datetime.now()
        
    def read_ph(self, manure_effect=0):
        """Read current pH level with realistic, gradual fluctuations and manure effect"""
        if not self.is_active:
            return None

        # Set target pH based on manure effect
        self.target_ph = self.ph_range[0] + manure_effect if manure_effect > 0 else random.uniform(*self.ph_range)

        # Gradually move current_ph toward target_ph
        diff = self.target_ph - self.current_ph
        self.current_ph += diff * 0.05  # Move 5% toward target per read
        # Add small random noise
        self.current_ph += random.uniform(-0.01, 0.01)

        # Clamp pH to tomato optimal range
        min_ph, max_ph = self.ph_range
        self.current_ph = max(min_ph, min(max_ph, self.current_ph))

        self.last_update = datetime.now()
        return round(self.current_ph, 2)

    
    def calibrate(self, reference_ph):
        """Calibrate sensor with reference pH level"""
        self.current_ph = reference_ph
        return True
    
    def get_status(self):
        """Get sensor status"""
        return {
            "sensor_id": self.sensor_id,
            "is_active": self.is_active,
            "current_ph": self.current_ph,
            "last_update": self.last_update.isoformat()
        }
    
    def activate(self):
        """Activate the sensor"""
        self.is_active = True
        
    def deactivate(self):
        """Deactivate the sensor"""
        self.is_active = False

if __name__ == "__main__":
    # Test the pH sensor
    ph_sensor = PHSensor()
    print(f"Initial pH level: {ph_sensor.read_ph()}")
    
    # Simulate readings over time
    for i in range(10):
        ph_value = ph_sensor.read_ph()
        print(f"pH reading {i+1}: {ph_value}")
