# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

There are no tagged releases yet, so this tracks the repository's history rather than versioned
releases.

## [Unreleased]

Nothing yet.

---

## Repository history

### Documentation pass — 2026-07-16

- `PROJECT_TECHNICAL_REPORT.md` written: a full technical report derived from reading every
  source file in `VNU_Project/VNU/`, including the critical finding (§17) that the documented
  "closed-loop autonomous control" is not actually implemented in code
- Report rewritten in first person for its intro, the §17 finding, the conclusion, and the
  closing provenance note

### Initial commit

- `VNU_Project/VNU/` — Flask web app, 7 simulated sensors, 8 simulated actuators, a simulated
  RX200 robotic arm over a 4-zone spatial model, and a voice command interface (Web Speech API)
- Existing project documentation: `README.md`, `SENSOR_ACTUATOR_RELATIONSHIPS.md`,
  `System_Architecture_Diagram.md`, `Temperature_Control_Loop_Diagram.md`, `Project_Report.tex`
