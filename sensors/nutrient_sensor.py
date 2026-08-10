"""
Nutrient Sensor Module for Smart Greenhouse
"""
import time
import random

class NutrientSensor:
    def __init__(self, initial_level=75.0):
        # Nutrient level is represented as a percentage
        self.nutrient_level = initial_level
        self.target_nutrient = initial_level
        self.last_update_time = time.time()

    def read_nutrient_level(self, fertilizer_effect=0):
        """
        Read the nutrient level, which gradually moves toward a target and responds to fertilizer.
        """
        current_time = time.time()
        elapsed_time = current_time - self.last_update_time

        # Set target nutrient based on fertilizer effect
        if fertilizer_effect > 0:
            self.target_nutrient = min(90, self.nutrient_level + fertilizer_effect)
        else:
            # Gradual natural degradation
            self.target_nutrient = max(70, self.nutrient_level - (elapsed_time * (1 / 60.0)))

        # Gradually move nutrient_level toward target_nutrient
        diff = self.target_nutrient - self.nutrient_level
        self.nutrient_level += diff * 0.05  # Move 5% toward target per read

        # Clamp the nutrient level to tomato optimal range
        self.nutrient_level = max(70, min(90, self.nutrient_level))

        # Update the last update time
        self.last_update_time = current_time

        return round(self.nutrient_level, 2)


    def get_status(self):
        """Get sensor status"""
        return {
            "current_level": self.read_nutrient_level(),
            "last_update": time.ctime(self.last_update_time)
        }

if __name__ == "__main__":
    # Test the nutrient sensor
    nutrient_sensor = NutrientSensor()
    print(f"Initial nutrient level: {nutrient_sensor.read_nutrient_level()}%")
    
    # Simulate readings over time
    for i in range(10):
        time.sleep(5)
        level = nutrient_sensor.read_nutrient_level()
        print(f"Nutrient level reading {i+1}: {level}%")
