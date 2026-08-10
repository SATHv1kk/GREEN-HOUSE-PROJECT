# Contributing

Thanks for your interest in this project.

## What this repository is

A companion/testbed simulation project linked to my multispectral plant-stress thesis work —
see [`PROJECT_TECHNICAL_REPORT.md`](PROJECT_TECHNICAL_REPORT.md) for the full picture, including
Section 17, which documents a real gap between what the project's design docs claim (automatic
closed-loop control) and what the code actually does (every actuator responds to explicit
human/voice commands only).

## Where contributions are most useful

1. **Closing the closed-loop control gap** (`PROJECT_TECHNICAL_REPORT.md` §17, §21, §22) — this
   is the single highest-value next step: implementing the threshold-comparison-and-actuate logic
   that the `_update_sensors_continuously` background thread currently leaves as an empty `pass`.
2. **Reconciling README/code drift** — e.g. the light sensor's day-mode range differs between the
   README and the actual sensor code (§20 item 5 in the technical report).
3. **A real automated test suite** — currently the only testing is manual `if __name__ ==
   "__main__":` self-test blocks per module; a `pytest` suite would be a genuine improvement.
4. **The multispectral integration roadmap** (§21) — adding a `sensors/multispectral_camera.py`
   module, extending the robot with an imaging action, and surfacing a derived health/stress
   index.

## Ground rules

- Read the technical report before proposing a design change — it documents *why* several things
  work the way they do (e.g. the zone-effect blending math), not just *what* they do.
- Keep the "what's actually implemented vs. documented" honesty intact. If you fix a
  documentation/code mismatch, update both sides so they agree, and don't quietly drop the
  distinction the technical report draws between design intent and implementation.

## Development setup

```bash
cd VNU_Project/VNU
pip install -r requirements.txt
python app.py
```

Then open `http://localhost:5000`. There's no test suite to run yet (see above).

## Pull requests

1. Fork and branch from `master`
2. Keep the change focused — one concern per PR
3. Note in the PR description whether you verified the change by actually running the app

## Licensing

This project is licensed under the **MIT License**. By contributing, you agree that your
contributions will be licensed under the same terms.

## Code of Conduct

Participation is governed by the [Code of Conduct](CODE_OF_CONDUCT.md).
