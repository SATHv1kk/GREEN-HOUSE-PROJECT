"""
Smart Greenhouse Flask application.

Serves the dashboard and a JSON API, plus a Server-Sent Events stream that
pushes the full greenhouse state on every controller tick.
"""
import os
import queue

from flask import Flask, Response, jsonify, render_template, request

import config
import database
from controllers.greenhouse_controller import GreenhouseController

basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(basedir, "templates"),
    static_folder=os.path.join(basedir, "static"),
    static_url_path="/static",
)

controller = GreenhouseController()


def _json_body():
    return request.get_json(silent=True) or {}


def _require_zone(data):
    zone = data.get("zone")
    if not zone:
        return None, (jsonify({"success": False, "error": "Zone required"}), 400)
    return str(zone).upper(), None


@app.route("/")
def index():
    return render_template("index.html")


# ------------------------------------------------------------------ state
@app.route("/api/data")
def get_data():
    """Complete greenhouse snapshot (polling fallback for the SSE stream)."""
    try:
        return jsonify(controller.get_complete_status())
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/stream")
def stream():
    """Server-Sent Events: pushes the full state every controller tick."""
    def generate():
        q = controller.subscribe()
        try:
            # Send current state immediately so the client renders at once
            import json as _json
            yield f"data: {_json.dumps(controller.get_complete_status())}\n\n"
            while True:
                try:
                    payload = q.get(timeout=15)
                    yield f"data: {payload}\n\n"
                except queue.Empty:
                    yield ": keepalive\n\n"
        finally:
            controller.unsubscribe(q)

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------- history
@app.route("/api/history")
def history():
    try:
        minutes = min(int(request.args.get("minutes", 60)), 7 * 24 * 60)
        zone = request.args.get("zone")
        return jsonify({"history": database.get_history(minutes=minutes, zone=zone)})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/api/export/csv")
def export_csv():
    minutes = min(int(request.args.get("minutes", 1440)), 30 * 24 * 60)
    return Response(
        database.export_csv_rows(minutes=minutes),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=greenhouse_history.csv"},
    )


@app.route("/api/alerts")
def alerts():
    return jsonify({"alerts": database.get_alerts(limit=50)})


@app.route("/api/events")
def events():
    return jsonify({"events": database.get_events(limit=50)})


@app.route("/api/harvests")
def harvests():
    return jsonify({"harvests": database.get_harvests(limit=50)})


# -------------------------------------------------------------- actuators
@app.route("/api/toggle_actuator", methods=["POST"])
def toggle_actuator():
    data = _json_body()
    actuator = data.get("actuator")
    if not actuator:
        return jsonify({"success": False, "error": "Actuator name required"}), 400
    success, message = controller.toggle_actuator(actuator, state=data.get("state"))
    return jsonify({"success": success, "message": message})


@app.route("/api/actuator_mode", methods=["POST"])
def actuator_mode():
    data = _json_body()
    actuator = data.get("actuator")
    mode = data.get("mode")
    if not actuator or not mode:
        return jsonify({"success": False,
                        "error": "'actuator' and 'mode' required"}), 400
    success, message = controller.set_actuator_mode(actuator, mode)
    return jsonify({"success": success, "message": message})


# ------------------------------------------------------------------ clock
@app.route("/api/toggle_day_night", methods=["POST"])
def toggle_day_night():
    try:
        is_day, message = controller.toggle_day_night()
        return jsonify({"success": True, "is_day": is_day, "message": message})
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 500


# ------------------------------------------------------------------ robot
@app.route("/api/move_robot", methods=["POST"])
def move_robot():
    zone, error = _require_zone(_json_body())
    if error:
        return error
    success, message = controller.move_robot_to_zone(zone)
    return jsonify({"success": success, "message": message})


@app.route("/api/water_zone", methods=["POST"])
def water_zone():
    zone, error = _require_zone(_json_body())
    if error:
        return error
    success, message = controller.water_zone(zone)
    return jsonify({"success": success, "message": message, "zone": zone})


@app.route("/api/manure_zone", methods=["POST"])
def manure_zone():
    zone, error = _require_zone(_json_body())
    if error:
        return error
    success, message = controller.apply_manure_to_zone(zone)
    return jsonify({"success": success, "message": message, "zone": zone})


@app.route("/api/fertilize_zone", methods=["POST"])
def fertilize_zone():
    zone, error = _require_zone(_json_body())
    if error:
        return error
    success, message = controller.apply_fertilizer_to_zone(zone)
    return jsonify({"success": success, "message": message, "zone": zone})


@app.route("/api/charge_robot", methods=["POST"])
def charge_robot():
    success, message = controller.charge_robot()
    return jsonify({"success": success, "message": message})


@app.route("/api/clear_queue", methods=["POST"])
def clear_queue():
    removed = controller.robot.clear_queue()
    return jsonify({"success": True, "message": f"Cleared {removed} queued task(s)"})


# ----------------------------------------------------------------- plants
@app.route("/api/harvest_zone", methods=["POST"])
def harvest_zone():
    zone, error = _require_zone(_json_body())
    if error:
        return error
    success, message = controller.harvest_zone(zone)
    return jsonify({"success": success, "message": message, "zone": zone})


@app.route("/api/set_crop", methods=["POST"])
def set_crop():
    data = _json_body()
    zone, error = _require_zone(data)
    if error:
        return error
    crop = data.get("crop")
    if not crop:
        return jsonify({"success": False, "error": "Crop required"}), 400
    success, message = controller.set_zone_crop(zone, str(crop).lower())
    return jsonify({"success": success, "message": message})


@app.route("/api/crops")
def crops():
    return jsonify({"crops": {
        key: {"name": profile["name"], "icon": profile["icon"]}
        for key, profile in config.CROP_PROFILES.items()
    }})


# --------------------------------------------------------------- settings
@app.route("/api/settings", methods=["GET"])
def get_settings():
    all_settings = config.get_all()
    return jsonify({
        "settings": {key: all_settings[key] for key in config.EDITABLE_SETTINGS},
        "schema": config.EDITABLE_SETTINGS,
    })


@app.route("/api/settings", methods=["POST"])
def update_settings():
    data = _json_body()
    success, message = config.update(data)
    if success:
        database.log_event("settings", message)
    return jsonify({"success": success, "message": message})


# --------------------------------------------------------------- assistant
@app.route("/api/advisor")
def advisor():
    return jsonify({"suggestions": controller.get_advice()})


@app.route("/api/assistant", methods=["POST"])
def assistant():
    data = _json_body()
    message = data.get("message", "")
    return jsonify({"success": True, "reply": controller.ask_assistant(message)})


if __name__ == "__main__":
    # threaded=True keeps SSE streams from starving other requests;
    # use_reloader=False avoids double controller threads in debug mode.
    app.run(debug=True, host="0.0.0.0", port=5000,
            threaded=True, use_reloader=False)
