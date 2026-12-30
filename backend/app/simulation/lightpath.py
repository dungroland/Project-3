from dataclasses import dataclass
from hashlib import sha256
import json

from .topology import Edge, Path


@dataclass(frozen=True, order=True)
class Lightpath:
    ip_link: Edge
    optical_path: Path
    wavelength: int
    established_at: int = 0
    release_at: int | None = None

    @property
    def optical_source(self):
        return self.optical_path[0]

    @property
    def optical_destination(self):
        return self.optical_path[-1]

    @property
    def status(self):
        return "pending_release" if self.release_at is not None else "active"

    @property
    def key(self):
        return self.ip_link, self.optical_path, self.wavelength

    @property
    def id(self):
        return "LP-" + sha256(json.dumps(self.key).encode()).hexdigest()[:12]

    @classmethod
    def from_dict(cls, data):
        return cls(tuple(data["ip_link"]), tuple(data["optical_path"]), data["wavelength"],
                   data.get("established_at", 0), data.get("release_at"))
