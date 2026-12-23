"""Offline ablations and stem routing for the shared spectral kernel."""
from dataclasses import dataclass

from mastering.deshimmer import mask_db, suppress


@dataclass(frozen=True)
class Config:
    route: str
    depth: float
    threshold: float = 10
    mode: str = 'guard'
    linked: bool = True
    band: tuple = (5000, 8000)


MATRIX = {
    'band': Config('mix', 3, mode='band'),
    'median': Config('mix', 3, mode='median'),
    'other3': Config('other', 3),
    'other6': Config('other', 6),
    'mix2': Config('mix', 2),
    'mix3': Config('mix', 3),
    'mix6': Config('mix', 6),
    'safe': Config('mix', 3, 16),
    'loose': Config('mix', 6, 6),
    'split': Config('mix', 3, linked=False),
    'wide': Config('mix', 3, band=(3100, 10000)),
}


def apply(mix, other, cfg):
    source = other if cfg.route == 'other' else mix
    filtered = suppress(source, cfg.depth, cfg.threshold, cfg.mode, cfg.linked, cfg.band)
    return mix + (filtered - source) if cfg.route == 'other' else filtered
