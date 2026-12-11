"""Inspect Rajasthan government data using the shared configuration helper."""
from pathlib import Path
import sys
root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / "scripts/multi-state"))
import state_config as sc
data = sc._load_govt_from_excel("Rajasthan", str(root / "states/Rajasthan"))
print(data)
