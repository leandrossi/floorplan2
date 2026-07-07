# ResPlan Attribution

This catalog contains templates derived from the ResPlan dataset:

- Project: ResPlan: A Large-Scale Vector-Graph Dataset of Residential Floor Plans
- Source: https://github.com/m-agour/ResPlan
- Dataset input for regeneration: `ResPlan.zip` from the GitHub repository
- License: MIT License

The static files in `catalog.json`, `templates/`, and `previews/` are normalized derivatives for the Floorplan2 template search flow. The GitHub `ResPlan.zip` release contains `ResPlan.pkl` and no per-plan PNG previews, so preview PNGs in this repo are rendered offline from ResPlan geometries using `import_resplan_templates.py --render-fallback`.
