#!/usr/bin/env python3
"""Train and save the washer stage and anomaly models."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from AI.model_training import train

if __name__ == "__main__":
    train('washer')
