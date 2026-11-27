"""读取并转发本地设备事件记录。"""

import argparse
import json
from pathlib import Path
import socket
import sys


def encode_events(path):
    with path.open(encoding="utf-8") as source:
        last_time = -1
        for line_number, line in enumerate(source, 1):
            event = json.loads(line)
            if not isinstance(event, dict):
                raise ValueError(f"第 {line_number} 行不是事件对象")
            timestamp = event.get("received")
            if (type(timestamp) is not int or timestamp < last_time
                    or not all(isinstance(event.get(key), str) and event[key]
                               for key in ("kind", "source"))
                    or not isinstance(event.get("data"), dict)):
                raise ValueError(f"第 {line_number} 行的时间或事件字段无效")
            last_time = timestamp
            yield (json.dumps(event, ensure_ascii=False) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description="转发合成设备日志")
    parser.add_argument("path", type=Path)
    parser.add_argument("--port", type=int, help="本机 TCP 接收端口，省略时写到标准输出")
    args = parser.parse_args()
    if args.port is None:
        for event in encode_events(args.path):
            sys.stdout.buffer.write(event)
    else:
        with socket.create_connection(("127.0.0.1", args.port), timeout=5) as receiver:
            for event in encode_events(args.path):
                receiver.sendall(event)


if __name__ == "__main__":
    main()
