import argparse
import json
from pathlib import Path

from engine import CHANNEL_SPECS

REPO_ROOT = Path(__file__).resolve().parent


def summarize_channel_lessons(history, channel_name):
    """Aggregate measured analytics and failures per style for one channel."""
    runs = [item for item in history.get("runs", []) if item.get("channel") == channel_name]
    stats = {}
    for run in runs:
        style_id = run.get("style_id")
        if not style_id:
            continue
        bucket = stats.setdefault(style_id, {"runs": 0, "failures": 0, "retentions": [], "watch_mins": []})
        bucket["runs"] += 1
        if run.get("outcome") != "success":
            bucket["failures"] += 1
        analytics = run.get("youtube_analytics")
        if isinstance(analytics, dict) and analytics.get("status") == "measured":
            bucket["retentions"].append(float(analytics.get("averageViewPercentage", 0) or 0))
            bucket["watch_mins"].append(float(analytics.get("estimatedMinutesWatched", 0) or 0))

    ranked = []
    for style_id, bucket in stats.items():
        avg_ret = sum(bucket["retentions"]) / len(bucket["retentions"]) if bucket["retentions"] else 0.0
        avg_watch = sum(bucket["watch_mins"]) / len(bucket["watch_mins"]) if bucket["watch_mins"] else 0.0
        ranked.append((avg_ret, avg_watch, style_id, bucket["runs"], bucket["failures"]))
    ranked.sort(reverse=True)
    return ranked


def write_lessons_file(channel_name, history_path=None):
    path = Path(history_path) if history_path else REPO_ROOT / "run_history.json"
    history = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"runs": []}
    ranked = summarize_channel_lessons(history, channel_name)
    lines = [f"# Learned Performance Summary: {channel_name}", ""]
    if not ranked:
        lines.append("- No measured runs yet; keep exploring styles safely.")
    else:
        for avg_ret, avg_watch, style_id, count, failures in ranked:
            lines.append(
                f"- `{style_id}`: runs={count}, failures={failures}, "
                f"avg_retention={avg_ret:.1f}%, avg_watch_min={avg_watch:.1f}"
            )
    target = REPO_ROOT / "skills" / f"lessons_{channel_name}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description="Update channel performance lessons from run_history.json.")
    parser.add_argument("--channel", choices=list(CHANNEL_SPECS), required=True)
    parser.add_argument("--history", default=str(REPO_ROOT / "run_history.json"))
    args = parser.parse_args()
    out = write_lessons_file(args.channel, args.history)
    print(f"EVOLVE PASS: updated {out}")


if __name__ == "__main__":
    main()
