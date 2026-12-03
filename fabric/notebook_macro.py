# Fabric notebook (Python, no Spark): build the macro master table from data already in the Lakehouse.
#
# Setup (once):
#   1. Attach the Lakehouse where the data pipelines land the raw series as the default Lakehouse.
#   2. Put the `pipeline/` folder of this repo in the notebook's Resources (builtin/) or in an
#      Environment, and copy fabric/lakehouse_sources.example.json to builtin/lakehouse_sources.json
#      with the real paths.
#   3. Schedule it right after the copy activities in the same data pipeline (notebook activity).
#
# Cells are separated by "# %%"; paste each one into a notebook cell.

# %%
import logging
import sys

sys.path.insert(0, "builtin")  # where the repo's pipeline/ folder was uploaded
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")

from pipeline import PipelineError, run_pipeline
from pipeline.sources.lakehouse import load_sources
from pipeline.storage import DeltaStore

# %%
sources = load_sources("builtin/lakehouse_sources.json")
store = DeltaStore(tables_path="/lakehouse/default/Tables", master_table="macro_master")

# %%
try:
    master = run_pipeline(store=store, sources=sources, on_step=logging.info)
except PipelineError as exc:
    # Fail the notebook so the data pipeline run shows as failed (and alerts, if configured).
    logging.error("Macro master not updated — %s", exc)
    raise

master.tail(6)
