"""State registry (CODE-01).

One place that says which states the project knows, where each boundary comes
from, and which products exist for each disease and year.

Three kinds of product:
  model        environmental suitability run (scripts/run_baseline.py)
  observation  reported-case layers built from the checked observation table
  pilot_model  suitability pilot from raw Earth Engine exports, with a held-out
               evaluation (scripts/pilot/; JH-MODEL)

A state can have more than one kind. A model product needs raster inputs for the
year. Today only the six states below have them, for malaria 2023, so
run_baseline.py keeps its 2023 guard. A new state gets observation layers
without any model run. A pilot_model is not a 'model': it does not enter
MODEL_STATES, run_baseline.py or the six-state atlas group.
"""
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDIA_DISTRICTS = 'data/boundaries/india-districts/output.shp'


@dataclass(frozen=True)
class Boundary:
    path: str                      # relative to the repository root
    state_field: str = ''          # set when the file holds many states
    state_value: str = ''


@dataclass(frozen=True)
class Product:
    kind: str                      # 'model', 'observation' or 'pilot_model'
    disease: str
    year: int


@dataclass(frozen=True)
class State:
    key: str
    name: str                      # display name
    boundary: Boundary
    products: tuple

    @property
    def slug(self):
        return self.name.lower().replace(' ', '-')

    def years(self, kind, disease='malaria'):
        return sorted(p.year for p in self.products if p.kind == kind and p.disease == disease)


def _model_state(key, name, file):
    return State(key, name, Boundary(f'states/{name}/{file}'),
                 (Product('model', 'malaria', 2023),))


def _observed_state(key, name, pilot_years=(), boundary_name=None):
    # boundary_name: the spelling in output.shp when it differs from the NCVBDC name (Orissa, Chhatisgarh)
    return State(key, name, Boundary(INDIA_DISTRICTS, 'statename', boundary_name or name),
                 tuple(Product('observation', 'malaria', year) for year in (2022, 2023, 2024, 2025))
                 + tuple(Product('pilot_model', 'malaria', year) for year in pilot_years))


_ALL = (
    _model_state('HimachalPradesh', 'Himachal Pradesh', 'HIMACHAL PRADESH_DISTRICTS.geojson'),
    _model_state('Bihar', 'Bihar', 'BIHAR_DISTRICTS.geojson'),
    _model_state('Haryana', 'Haryana', 'HARYANA_DISTRICTS.geojson'),
    _model_state('Punjab', 'Punjab', 'PUNJAB_DISTRICTS.geojson'),
    _model_state('Rajasthan', 'Rajasthan', 'RAJASTHAN_DISTRICTS.geojson'),
    _model_state('Uttarakhand', 'Uttarakhand', 'UTTARAKHAND_DISTRICTS.geojson'),
    _observed_state('Maharashtra', 'Maharashtra'),
    _observed_state('MadhyaPradesh', 'Madhya Pradesh', pilot_years=(2022, 2023, 2024, 2025)),   # MP-MODEL version 1
    _observed_state('Jharkhand', 'Jharkhand', pilot_years=(2022, 2023, 2024, 2025)),   # JH-MODEL
    _observed_state('Kerala', 'Kerala'),
    _observed_state('Karnataka', 'Karnataka'),
    _observed_state('Odisha', 'Odisha', boundary_name='Orissa'),   # NEW-MAP (B7)
    _observed_state('Chhattisgarh', 'Chhattisgarh', boundary_name='Chhatisgarh'),   # NEW-MAP (B7)
    _observed_state('Gujarat', 'Gujarat'),   # NEW-STRETCH (B8)
    _observed_state('Mizoram', 'Mizoram'),   # NEW-STRETCH (B8)
    _observed_state('Tripura', 'Tripura'),   # NEW-STRETCH (B8)
)
REGISTRY = {state.key: state for state in _ALL}


def get(key):
    return REGISTRY[key]


def keys_with(kind):
    """State keys that have at least one product of this kind, in registry order."""
    return tuple(s.key for s in _ALL if any(p.kind == kind for p in s.products))


MODEL_STATES = keys_with('model')
OBSERVATION_STATES = keys_with('observation')
PILOT_STATES = keys_with('pilot_model')
V2_HOLDOUT_STATES = frozenset(('Maharashtra', 'Karnataka', 'Kerala', 'Odisha', 'Chhattisgarh'))
