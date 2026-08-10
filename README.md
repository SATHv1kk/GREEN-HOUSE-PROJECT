# Smart Greenhouse for Elderly Farmers with ROS (VNU)

A software simulation of a smart greenhouse — a Flask web app driving a Python "digital twin" of
seven environmental sensors and eight actuators, a simulated ROS-style robotic arm working across
a four-zone spatial model, and a voice command interface (Web Speech API) — built as a companion
project to my multispectral plant-stress thesis work.

**The actual application lives in [`VNU_Project/VNU/`](VNU_Project/VNU/)** — see its own
[README](VNU_Project/VNU/README.md) for setup and usage.

## Start here

| If you want... | Go to |
|---|---|
| To run the app | [`VNU_Project/VNU/README.md`](VNU_Project/VNU/README.md) |
| A deep technical breakdown of every module, an honest audit of what's actually implemented vs. documented, and how this relates to the multispectral thesis | [`PROJECT_TECHNICAL_REPORT.md`](PROJECT_TECHNICAL_REPORT.md) |
| The sensor/actuator design intent | [`VNU_Project/VNU/SENSOR_ACTUATOR_RELATIONSHIPS.md`](VNU_Project/VNU/SENSOR_ACTUATOR_RELATIONSHIPS.md) |
| Architecture diagrams | [`VNU_Project/VNU/System_Architecture_Diagram.md`](VNU_Project/VNU/System_Architecture_Diagram.md), [`VNU_Project/VNU/Temperature_Control_Loop_Diagram.md`](VNU_Project/VNU/Temperature_Control_Loop_Diagram.md) |

## What this is (and isn't)

This is a **greenhouse environmental control and robotics simulation** — there's no physical
hardware, no real ROS installation, and no multispectral imaging or computer-vision code in this
folder. If you're arriving here from the multispectral thesis work, `PROJECT_TECHNICAL_REPORT.md`
Section 11 lays out exactly how the two projects relate: this one is the control/automation/
robotics testbed a plant-health-sensing module would eventually plug into, not a project that
already performs that sensing itself.

The technical report is also unusually candid about a real gap between what the project's design
docs claim (closed-loop autonomous control) and what the code actually does (every actuator
responds to explicit human/voice commands only) — see Section 17 there if you want the details.

## License

MIT — see [LICENSE](LICENSE).
