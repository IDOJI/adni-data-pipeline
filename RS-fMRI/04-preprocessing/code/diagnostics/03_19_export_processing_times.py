#!/usr/bin/env python3
"""Export per-stage and overall processing times without changing a calculation."""
from importlib import import_module
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'support/workflow'))
main = import_module('support.workflow.00_12_processing_time').main

if __name__ == '__main__':
    main()
