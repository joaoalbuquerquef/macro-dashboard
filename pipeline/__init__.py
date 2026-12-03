"""
Data pipeline: fetches FRED, BLS and BCB series and builds the master table.

It has no dependency on Flask, so the same code can run inside the web app,
from the command line (`python -m pipeline`) or in a notebook (e.g. Microsoft Fabric).
"""

from pipeline.run import PipelineError, run_pipeline

__all__ = ["PipelineError", "run_pipeline"]
