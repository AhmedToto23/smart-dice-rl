"""Fixed demonstration boards. These are NOT the historical research boards."""

from app.engine.game import BoardConfig

DEMO_BOARDS: dict[str, BoardConfig] = {
    "demo-30": BoardConfig(
        size=30,
        ladders={3: 11, 9: 21, 16: 25},
        snakes={27: 12, 19: 6, 14: 4},
    ),
    "demo-50": BoardConfig(
        size=50,
        ladders={4: 17, 9: 28, 21: 35, 30: 44, 37: 46},
        snakes={15: 6, 26: 11, 33: 20, 42: 24, 48: 31},
    ),
    "demo-100": BoardConfig(
        size=100,
        ladders={4: 23, 9: 31, 20: 41, 28: 55, 36: 57, 51: 72, 63: 82, 71: 92},
        snakes={17: 7, 34: 12, 47: 26, 56: 38, 69: 50, 87: 66, 95: 75, 98: 79},
    ),
}
