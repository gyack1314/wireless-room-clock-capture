"""检查合成设备资料及本机消息入口。"""

import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
import wave

from device_feed import encode_events


ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "inputs" / "devices.jsonl"


class DeviceFeedTest(unittest.TestCase):
    def test_data_and_file_links(self):
        config = json.loads((ROOT / "inputs" / "site.json").read_text(encoding="utf-8"))
        events = [json.loads(line) for line in encode_events(RECORD)]
        self.assertGreater(len({event["source"] for event in events}), 2)
        self.assertGreater(len({event["kind"] for event in events}), 3)
        for file, sha in config.get("files", {}).items():
            path = ROOT / "inputs" / file
            self.assertEqual(sha, hashlib.sha256(path.read_bytes()).hexdigest(), file)
        for event in events:
            details = event["data"]
            if "file" in details:
                self.assertIn(details["file"], config["files"])
            if event["kind"] == "clip":
                path = ROOT / "inputs" / config["clips"][details["id"]]
                with wave.open(str(path)) as audio:
                    self.assertEqual(8000, audio.getframerate())
                    start, end = details["local"]
                    present = end - start - sum(b - a for a, b in details["gaps"])
                    self.assertEqual(present, audio.getnframes() * config["frame_period_us"])

    def test_stream_over_loopback(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            server.settimeout(10)
            with subprocess.Popen(
                [sys.executable, str(ROOT / "device_feed.py"), str(RECORD),
                 "--port", str(server.getsockname()[1])],
            ) as sender:
                receiver, _ = server.accept()
                with receiver, receiver.makefile("rb") as stream:
                    receiver.settimeout(10)
                    actual = [json.loads(line) for line in stream]
                self.assertEqual(sender.wait(timeout=10), 0)
        expected = [json.loads(line) for line in RECORD.read_bytes().splitlines()]
        self.assertEqual(expected, actual)

    def test_rejects_inverted_receive_order(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "inverted.jsonl"
            path.write_bytes(b"".join(reversed(list(encode_events(RECORD)))))
            with self.assertRaisesRegex(ValueError, "第 2 行"):
                list(encode_events(path))
