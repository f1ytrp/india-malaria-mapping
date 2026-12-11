"""Inspect the current multi-state configuration."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import state_config as sc
print("BASE_FOLDER:", sc.BASE_FOLDER)
print("Looking for:", os.path.join(sc.BASE_FOLDER, f"{sc.STATE}_gov.xlsx"))
