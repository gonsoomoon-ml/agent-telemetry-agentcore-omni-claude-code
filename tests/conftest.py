"""Run the tests with the defaults, whatever `source .env` exported in this shell.

The variables are removed before any test module imports telemetry_demo.config, which reads them at import.
"""
import os

for _name in ("DEMO_REGION", "DEMO_MODEL_ID", "OMNI_SPACE_ID", "OMNI_PROFILE_ID"):
    os.environ.pop(_name, None)
