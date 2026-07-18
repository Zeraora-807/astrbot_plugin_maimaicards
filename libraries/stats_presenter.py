from datetime import datetime
import math


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(str(value).replace("T", " ").replace("Z", ""))


def prepare_stats_data(result: dict) -> dict:
    """Normalize MaiJ stats data for both summary and trend templates."""
    samples = []
    for item in result.get("data") or []:
        try:
            value = max(0.0, float(item.get("cnt", 0)))
            parsed_time = _parse_time(item.get("time", ""))
        except (TypeError, ValueError):
            continue
        samples.append({"time": parsed_time, "value": value})

    samples.sort(key=lambda item: item["time"])
    if not samples:
        return {}

    values = [item["value"] for item in samples]
    peak_index = max(range(len(samples)), key=lambda index: values[index])
    latest = values[-1]
    previous = values[-2] if len(values) > 1 else latest
    average = sum(values) / len(values)
    maximum = max(values)
    minimum = min(values)

    chart_max = max(4, int(math.ceil(maximum / 4.0) * 4))
    chart_left, chart_right = 24.0, 656.0
    chart_top, chart_bottom = 18.0, 208.0
    chart_width = chart_right - chart_left
    chart_height = chart_bottom - chart_top

    points = []
    for index, item in enumerate(samples):
        ratio = index / max(1, len(samples) - 1)
        x = chart_left + chart_width * ratio
        y = chart_bottom - chart_height * item["value"] / chart_max
        points.append(
            {
                "x": round(x, 1),
                "y": round(y, 1),
                "value": item["value"],
                "value_text": f"{item['value']:.1f}",
                "time_text": item["time"].strftime("%m-%d %H:%M"),
                "is_peak": index == peak_index,
                "is_latest": index == len(samples) - 1,
            }
        )

    line_points = " ".join(f"{point['x']},{point['y']}" for point in points)
    area_points = (
        f"{chart_left},{chart_bottom} {line_points} "
        f"{chart_right},{chart_bottom}"
    )
    y_ticks = [
        {
            "y": round(chart_bottom - chart_height * ratio, 1),
            "label": f"{chart_max * ratio:.0f}",
        }
        for ratio in (0, 0.25, 0.5, 0.75, 1)
    ]

    label_indexes = sorted({0, len(samples) // 2, len(samples) - 1})
    x_labels = [
        {
            "x": points[index]["x"],
            "label": samples[index]["time"].strftime("%m-%d %H:%M"),
            "anchor": (
                "start"
                if index == 0
                else "end"
                if index == len(samples) - 1
                else "middle"
            ),
        }
        for index in label_indexes
    ]

    recent = []
    for item in reversed(samples[-8:]):
        recent.append(
            {
                "time": item["time"].strftime("%m-%d %H:%M"),
                "value": item["value"],
                "value_text": f"{item['value']:.1f}",
                "bar_width": round(item["value"] / chart_max * 100, 1),
            }
        )

    delta = latest - previous
    return {
        "place_name": result.get("placeName") or "未知机厅",
        "sample_count": len(samples),
        "latest": f"{latest:.1f}",
        "average": f"{average:.1f}",
        "maximum": f"{maximum:.1f}",
        "minimum": f"{minimum:.1f}",
        "peak_time": samples[peak_index]["time"].strftime("%m-%d %H:%M"),
        "date_range": (
            f"{samples[0]['time'].strftime('%m-%d')} — "
            f"{samples[-1]['time'].strftime('%m-%d')}"
        ),
        "delta_text": f"{abs(delta):.1f}",
        "delta_class": "up" if delta > 0 else "down" if delta < 0 else "flat",
        "delta_symbol": "↑" if delta > 0 else "↓" if delta < 0 else "—",
        "recent": recent,
        "points": points,
        "line_points": line_points,
        "area_points": area_points,
        "y_ticks": y_ticks,
        "x_labels": x_labels,
    }
