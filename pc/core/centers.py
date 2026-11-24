"""Persistent commanded reference per USB identity; no position sensing."""
import json
import math
from pathlib import Path

DEFAULT_FILE = Path(__file__).resolve().parents[2] / "config" / "centros.json"


def validate_pair(values):
    if not isinstance(values, (list, tuple)) or len(values) != 2:
        raise ValueError("Centro invalido")
    if any(isinstance(v, bool) for v in values):
        raise ValueError("Centro invalido")
    pair = tuple(float(v) for v in values)
    if not all(math.isfinite(v) and abs(v) <= 20 for v in pair):
        raise ValueError("Centro fuera del limite de +/-20 grados")
    return pair


class Centers:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else DEFAULT_FILE

    def _read(self):
        if not self.path.exists():
            return {"version": 1, "modules": {}}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data.get("version") != 1 or not isinstance(data.get("modules"), dict):
            raise ValueError("Archivo de centros invalido; revisar antes de mover")
        return data

    def load(self, identity):
        record = self._read()["modules"].get(identity)
        return None if record is None else validate_pair(record["q"])

    def save(self, identity, values):
        pair = validate_pair(values)
        data = self._read()
        data["modules"][identity] = {"q": list(pair), "protocol": "SOFIA_TRACK1",
                                    "reference": "commanded_not_measured"}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        temporary.replace(self.path)
        return pair
