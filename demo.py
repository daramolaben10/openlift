"""Public demo of the OpenLift app: example data ready to run, nothing saved, no credentials.

    streamlit run demo.py
"""

import os
import runpy
from pathlib import Path

os.environ["OPENLIFT_DEMO"] = "1"
runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
