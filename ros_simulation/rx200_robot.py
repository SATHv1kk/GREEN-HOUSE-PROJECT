"""
RX200 Robot Simulation Module for Smart Greenhouse
Simulates the ROS interface for the RX200 robot with a task queue,
battery management and a charging dock.
"""
import itertools
import threading
import time
from datetime import datetime
from enum import Enum

import config


class RobotState(Enum):
    IDLE = "idle"
    MOVING = "moving"
    WATERING = "watering"
    APPLYING_MANURE = "applying_manure"
    APPLYING_FERTILIZER = "applying_fertilizer"
    CHARGING = "charging"


# Wall-clock seconds each simulated operation takes
OPERATION_DURATIONS = {
    "move": 0.4,
    "water": 0.6,
    "manure": 0.8,
    "fertilizer": 0.6,
}

OPERATION_STATES = {
    "water": RobotState.WATERING,
    "manure": RobotState.APPLYING_MANURE,
    "fertilizer": RobotState.APPLYING_FERTILIZER,
}


class RX200Robot:
    """Task-queue driven robot. Enqueue work with enqueue_task(); a worker
    thread executes tasks, drains the battery, and automatically returns to
    the dock to recharge when the battery runs low."""

    DOCK = "DOCK"

    def __init__(self, robot_id="rx200_001", on_task_complete=None, start_worker=True):
        self.robot_id = robot_id
        self.current_position = "A"
        self.state = RobotState.IDLE
        self.zone_coordinates = {
            "A": (10, 10),
            "B": (10, 30),
            "C": (30, 10),
            "D": (30, 30),
            self.DOCK: (20, 20),
        }
        self.battery_level = 100.0
        self.last_operation = None
        self.is_active = True
        self.on_task_complete = on_task_complete

        self._task_counter = itertools.count(1)
        self._queue = []
        self._queue_lock = threading.Lock()
        self._queue_signal = threading.Event()

        if start_worker:
            self._worker = threading.Thread(target=self._worker_loop, daemon=True)
            self._worker.start()
            self._battery_thread = threading.Thread(
                target=self._simulate_battery_drain, daemon=True)
            self._battery_thread.start()

    # ------------------------------------------------------------------ queue
    def enqueue_task(self, task_type, zone=None):
        """Queue a task. Returns (ok, message, task_id)."""
        if task_type not in ("move", "water", "manure", "fertilizer", "charge"):
            return False, f"Unknown task type: {task_type}", None
        if task_type != "charge":
            if zone not in ("A", "B", "C", "D"):
                return False, f"Invalid zone: {zone}. Valid zones are: A, B, C, D", None
        if not self.is_active:
            return False, "Robot is deactivated", None
        if (task_type != "charge"
                and self.battery_level < config.get("battery_critical_threshold")):
            return False, "Battery critically low - robot must recharge first", None

        task = {
            "id": next(self._task_counter),
            "type": task_type,
            "zone": zone,
            "status": "queued",
            "queued_at": datetime.now().isoformat(),
        }
        with self._queue_lock:
            self._queue.append(task)
        self._queue_signal.set()
        return True, f"Queued {task_type}" + (f" for zone {zone}" if zone else ""), task["id"]

    def get_queue(self):
        with self._queue_lock:
            return [dict(t) for t in self._queue]

    def clear_queue(self):
        with self._queue_lock:
            removed = len(self._queue)
            self._queue.clear()
        return removed

    # ----------------------------------------------------------------- worker
    def _next_task(self):
        with self._queue_lock:
            if self._queue:
                task = self._queue.pop(0)
                task["status"] = "running"
                return task
        return None

    def _worker_loop(self):
        while self.is_active:
            # Low battery? Recharge before doing anything else.
            if (self.battery_level < config.get("battery_low_threshold")
                    and self.state != RobotState.CHARGING):
                self._execute_charge()
                continue

            task = self._next_task()
            if task is None:
                self._queue_signal.wait(timeout=0.5)
                self._queue_signal.clear()
                continue

            try:
                if task["type"] == "charge":
                    self._execute_charge()
                else:
                    self._execute_task(task)
                task["status"] = "done"
            except Exception as exc:  # keep the worker alive no matter what
                task["status"] = "failed"
                task["error"] = str(exc)
            if self.on_task_complete:
                try:
                    self.on_task_complete(task)
                except Exception:
                    pass

    def _execute_task(self, task):
        zone = task["zone"]
        # Travel first if needed
        if self.current_position != zone:
            self.state = RobotState.MOVING
            time.sleep(OPERATION_DURATIONS["move"])
            self.current_position = zone
            self.battery_level = max(
                0.0, self.battery_level - config.get("battery_move_cost"))

        if task["type"] != "move":
            self.state = OPERATION_STATES[task["type"]]
            time.sleep(OPERATION_DURATIONS[task["type"]])
            self.battery_level = max(
                0.0, self.battery_level - config.get("battery_operation_cost"))

        self.state = RobotState.IDLE
        self.last_operation = {
            "operation": task["type"],
            "zone": zone,
            "timestamp": datetime.now().isoformat(),
        }

    def _execute_charge(self):
        # Travel to dock
        if self.current_position != self.DOCK:
            self.state = RobotState.MOVING
            time.sleep(OPERATION_DURATIONS["move"])
            self.current_position = self.DOCK
        self.state = RobotState.CHARGING
        rate = config.get("battery_charge_per_second")
        while self.is_active and self.battery_level < 100.0:
            time.sleep(0.25)
            self.battery_level = min(100.0, self.battery_level + rate * 0.25)
        self.state = RobotState.IDLE
        self.last_operation = {
            "operation": "charge",
            "zone": self.DOCK,
            "timestamp": datetime.now().isoformat(),
        }

    # ---------------------------------------------------------------- battery
    def _simulate_battery_drain(self):
        while self.is_active:
            time.sleep(10)
            if self.state == RobotState.CHARGING:
                continue
            self.battery_level = max(
                0.0,
                self.battery_level - config.get("battery_idle_drain_per_tick"))

    def charge_battery(self):
        """Queue a recharge trip to the dock."""
        return self.enqueue_task("charge")

    # ----------------------------------------------------------------- status
    def get_status(self):
        return {
            "robot_id": self.robot_id,
            "current_position": self.current_position,
            "state": self.state.value,
            "zone_coordinates": self.zone_coordinates,
            "battery_level": round(self.battery_level, 1),
            "battery_low": self.battery_level < config.get("battery_low_threshold"),
            "last_operation": self.last_operation,
            "is_active": self.is_active,
            "task_queue": self.get_queue(),
        }

    def activate(self):
        self.is_active = True

    def deactivate(self):
        self.is_active = False
        self.state = RobotState.IDLE
        self._queue_signal.set()


if __name__ == "__main__":
    robot = RX200Robot()
    print("Robot initial status:", robot.get_status())
    robot.enqueue_task("move", "B")
    robot.enqueue_task("water", "B")
    robot.enqueue_task("manure", "C")
    time.sleep(4)
    print("Status after tasks:", robot.get_status())
