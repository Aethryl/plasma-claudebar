from collections import defaultdict
from datetime import datetime
from itertools import pairwise

HOUR = 3600
WEEK = 7 * 24 * HOUR
HISTORY_WEEKS = 4


def hour_start(t):
    whole = int(t)
    local = datetime.fromtimestamp(whole)
    return whole - local.minute * 60 - local.second


def hourly_usage(windows, now):
    hours = defaultdict(lambda: [0.0, 0.0])
    for samples in windows:
        for (start, before), (end, after) in pairwise(samples):
            if (
                not 0 < end - start <= HOUR
                or end > now
                or after < before
                or before >= 100
            ):
                continue
            rate = (after - before) / (end - start)
            while start < end:
                hour = hour_start(start)
                stop = min(end, hour + HOUR)
                hours[hour][0] += rate * (stop - start)
                hours[hour][1] += stop - start
                start = stop
    return hours


def calendar_hour(t):
    local = datetime.fromtimestamp(t)
    return local.date(), local.weekday(), local.hour


def hour_segments(start, stop):
    while start < stop:
        end = min(stop, hour_start(start) + HOUR)
        yield start, end
        start = end


def weekly_projection(windows, now, reset, pct):
    if pct >= 100 or reset <= now:
        return None
    start = reset - WEEK
    elapsed = now - start
    if elapsed <= 0:
        return None
    today = datetime.fromtimestamp(now).date()
    history = defaultdict(list)
    days = defaultdict(int)
    active = windows[-1] if windows else []
    current = [sample for sample in active if sample[0] >= start]
    observed = sum(
        burn
        for t, (burn, _) in hourly_usage([current], now).items()
        if datetime.fromtimestamp(t).date() == today
    )
    for t, (burn, seconds) in hourly_usage([*windows[:-1], current], now).items():
        day, weekday, hour = calendar_hour(t)
        if day != today and seconds >= HOUR / 2:
            weight = 0.5 ** ((today - day).days / 7)
            history[hour].append((weekday, burn * HOUR / seconds, weight))
            days[day] += 1
    if sum(count >= 8 for count in days.values()) < 2:
        return None

    def typical(weekday, hour):
        rows = history[hour]
        matching = [row for row in rows if row[0] == weekday]
        comparable = [row for row in rows if (row[0] < 5) == (weekday < 5)]
        rows = matching or comparable or rows
        return (
            sum(burn * weight for _, burn, weight in rows)
            / sum(weight for _, _, weight in rows)
            if rows
            else 0
        )

    def profile(from_time, to_time):
        for t, end in hour_segments(from_time, to_time):
            _, weekday, hour = calendar_hour(t)
            yield t, end, typical(weekday, hour) / HOUR

    expected = sum(rate * (end - t) for t, end, rate in profile(start, now))
    scale = min(2.0, pct / max(2.0, expected))
    future = list(profile(now, reset))
    if elapsed < 48 * HOUR:
        remaining = sum(rate * (end - t) for t, end, rate in future)
        if remaining > 0:
            scale = min(scale, pct / elapsed * (reset - now) / remaining)

    curve = [[now, pct]]
    projected = pct
    hits_in = None
    for t, end, rate in future:
        rate *= scale
        if rate > 0 and projected + rate * (end - t) >= 100:
            end = t + (100 - projected) / rate
            if end < reset:
                hits_in = end - now
            curve.append([end, 100])
            projected = 100
            break
        projected += rate * (end - t)
        curve.append([end, projected])
    return {
        "projection": curve,
        "projected": round(projected, 1),
        "hits_in": hits_in,
        "observed_today": round(observed, 1),
    }
