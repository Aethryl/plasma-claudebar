import sys
from datetime import datetime
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).parent / "plasmoid/contents/code"))
    from weekly_projection import HOUR, WEEK, weekly_projection

    start = datetime(2026, 11, 30, 14).timestamp()
    now = datetime(2026, 12, 1, 8).timestamp()
    reset = start + WEEK
    history = [
        [start - WEEK + hour * HOUR, min(98, hour)] for hour in range(WEEK // HOUR)
    ]
    current = [[start, 0], [now - HOUR, 4], [now, 5]]
    light = weekly_projection([history, current], now, reset, 5)
    assert light is not None
    assert light["observed_today"] == 1
    assert light["hits_in"] is None and light["projected"] <= 46.7, light["projected"]
    print(f"Light week: {light['projected']}% at reset")

    heavy = weekly_projection([history, [[now - HOUR, 39], [now, 40]]], now, reset, 40)
    assert heavy is not None and heavy["hits_in"] is not None
    print(f"Heavy week: 100% in {heavy['hits_in'] / HOUR:.1f}h")

    assert weekly_projection([current], now, reset, 5) is None
    print("Insufficient history: linear fallback selected")


if __name__ == "__main__":
    main()
