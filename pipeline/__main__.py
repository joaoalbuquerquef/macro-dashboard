"""Command line: python -m pipeline"""

import logging
import sys

from pipeline import PipelineError, run_pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")

try:
    master = run_pipeline(on_step=lambda label: logging.info(label))
except PipelineError as exc:
    logging.error("Pipeline failed — %s", exc)
    sys.exit(1)

print(master.tail(5).to_string(index=False))
