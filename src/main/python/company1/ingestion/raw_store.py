"""Raw store: received text, one line per message, partitioned by host and topic.

    <raw>/<host>/<topic>/<YYYY-MM-DDTHH>.jsonl

The hour comes from the computer's UTC arrival time. Files are only appended
to; a clock rollback keeps the latest file, including after a restart.
"""

import json
from datetime import timezone
from pathlib import Path


def hour_file(root, host, topic, now):
    folder = Path(root) / host / topic
    hour = now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H")
    path = folder / f"{hour}.jsonl"
    latest = max(folder.glob("*.jsonl"), default=path)
    return max(path, latest)


def end_unfinished_line(path):
    """Keep a previous interrupted write separate; callers ensure one writer."""
    with open(path, "ab+") as f:
        if f.tell():
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                f.write(b"\n")


def append(root, host, line, now):
    try:
        message = json.loads(line)
    except ValueError:
        topic = "_unparseable"
    else:
        params = message.get("params") if isinstance(message, dict) else None
        topic = params.get("topic") if isinstance(params, dict) else None
        if not isinstance(topic, str) or not topic:
            topic = "_other"
    path = hour_file(root, host, topic, now)
    path.parent.mkdir(parents=True, exist_ok=True)
    end_unfinished_line(path)
    with open(path, "a", encoding="utf-8", newline="") as f:
        f.write(line.rstrip("\n") + "\n")
