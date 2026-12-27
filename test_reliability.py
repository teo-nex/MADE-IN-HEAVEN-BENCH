"""Offline regressions for diagnostics, trial isolation and recovery."""
import contextlib
import http.client
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import heaven as h
from controller import audit, watch
from controller.adapters.common import frozen, sky_receipt, wire
from controller.adapters.teobench import pacing
from controller.long_clients.runner import meter
from controller.resilience import retry_engine, validate_saved


class Reliability(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        root = patch.object(h, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)

    def test_only_transient_grading_errors_are_retried(self):
        grader = Mock(side_effect=[OSError(), OSError(), 42])
        sleep = Mock()
        self.assertEqual(retry_engine(grader, OSError, sleep), 42)
        self.assertEqual(sleep.call_count, 2)
        permanent = Mock(side_effect=OSError())
        with self.assertRaises(OSError):
            retry_engine(permanent, OSError, sleep)
        self.assertEqual(permanent.call_count, 3)
        bad = Mock(side_effect=ValueError())
        with self.assertRaises(ValueError):
            retry_engine(bad, OSError, sleep)
        self.assertEqual(bad.call_count, 1)

    def test_engine_outage_stops_before_forward(self):
        (self.root / "engine-outage").touch()
        with patch.object(meter.wire, "key", return_value="fixture"), patch.object(meter.wire, "fetch") as send:
            with meter.meter(self.root, "clean") as (port, ticket):
                client = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
                client.request("POST", "/v1/responses", json.dumps({"model": meter.wire.MODELS["parent"][0]}),
                               {"Authorization": "Bearer " + ticket})
                response = client.getresponse()
                self.assertEqual(response.status, 502)
                response.read()
                client.close()
            send.assert_not_called()
        receipt = h.read(self.root / "calls.jsonl")
        self.assertEqual(receipt["why"], "engine-outage")
        self.assertIs(receipt["sent"], False)
        self.assertFalse((self.root / "forward.jsonl").exists())

    def test_saved_client_rejects_file_and_trace_drift(self):
        c = Mock()
        c.sha.return_value = "digest"
        c.diff.return_value = {}
        c.protocol.return_value = True, {"tool_calls": 1}
        c.lines.return_value = [{"sent": True}]
        before = {"TASK.md": b"brief"}
        result = dict(arm="clean", mock=False, rc=0, changes={}, calls=1, protocol=True,
                      prompt_sha="digest", tool_calls=1)
        for name, value in (("result", result), ("before", {"TASK.md": "digest"}),
                            ("request", {"task": "brief", "outputs": []})):
            h.write(self.root / (name + ".json"), h.dump(value))
        def recover():
            return validate_saved(self.root, {"arm": "clean"}, before, [], c, h.require)
        self.assertEqual(recover()[0], result)
        c.diff.return_value = {"evil": "unexpected"}
        with self.assertRaisesRegex(ValueError, "delivery drift"):
            recover()
        c.diff.return_value = {}
        c.lines.return_value = []
        with self.assertRaisesRegex(ValueError, "trace drift"):
            recover()
        c.execute.assert_not_called()

    def test_stopped_runner_never_finalizes_blind_packet(self):
        with patch.object(sys, "argv", ["watch"]), patch.object(watch, "git", return_value="head"), \
             patch("campaign.packet") as packet, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(watch.main(), 2)
            packet.assert_not_called()

    def test_schema_bounds_preserve_credentials_filter(self):
        receipt_id = "task-chain-node-0123456789ab"
        self.assertTrue(frozen.private_marker(receipt_id))
        props = {"request_id": {"type": "string"}, "task": {"type": "string"}}
        raw = json.dumps({"result": {"tools": [{"name": "sky_run", "inputSchema": {"properties": props}}]}})
        tool = json.loads(sky_receipt.study_schema(raw.encode()))["result"]["tools"][0]
        schema = tool["inputSchema"]["properties"]
        self.assertEqual(schema["task"]["maxLength"], 1000)
        self.assertEqual(schema["request_id"]["enum"], ["job"])
        self.assertFalse(frozen.private_marker("job"))
        self.assertTrue(frozen.private_marker("sk-" + "x" * 24))
        self.assertTrue(frozen.private_marker("task-sk-" + "x" * 24))

    def test_pacing_deadline_does_not_consume_a_slot(self):
        p = self.root / "last_request"
        p.write_text(str(time.monotonic()))
        old = p.read_bytes()
        with patch.dict(os.environ, W=str(self.root)), patch.object(pacing.time, "sleep") as sleep:
            with self.assertRaises(TimeoutError):
                pacing.delay(time.monotonic() + 0.1)
            sleep.assert_not_called()
        self.assertEqual(p.read_bytes(), old)

    def test_incomplete_stream_is_not_replayed(self):
        for expired, expected in ((False, http.client.IncompleteRead), (True, TimeoutError)):
            with self.subTest(expired=expired), patch.object(wire.http.client, "HTTPConnection") as factory, \
                 patch.object(wire.time, "monotonic", return_value=0) as clock:
                conn = factory.return_value
                def interrupt():
                    clock.return_value = 11 if expired else 2
                    raise http.client.IncompleteRead(b"")
                conn.getresponse.return_value.read.side_effect = interrupt
                with self.assertRaises(expected):
                    wire.fetch({}, 1234, "fixture", {"meter_id": "id"}, "/v1/responses", deadline=10)
                conn.request.assert_called_once()
                conn.close.assert_called_once()

    def test_error_in_success_and_control_are_separate_and_redacted(self):
        t = next(x for x in h.inventory() if x["lane"] == "skybench")
        slot = h.location(t, "clean")
        h.write(slot / "result.json", h.dump(dict(uid=slot.name, arm="clean", task=t["task"],
                strict=True, protocol=True, within=True, hidden=True, public=True, seconds=3, rc=0)))
        h.write(slot / "calls.jsonl", json.dumps(dict(id=1, role="parent", sent=True, state="completed", http=200)))
        h.write(slot / "forward.jsonl", '{"id":1}')
        h.write(slot / "tools.jsonl", '{"tool":"run","exit":127,"output":"SECRET_DATA"}')
        h.write(slot.parent / "control-fixture" / "tools.jsonl", '{"tool":"SECRET_DATA","error":true}')
        out = self.root / "report"
        with contextlib.redirect_stdout(io.StringIO()):
            result = audit.audit(h, out)
        self.assertEqual(result["states"]["pass"], 1)
        self.assertEqual(result["events"], {"project.run.exit_127": 1})
        self.assertEqual(result["controls"]["mcp.other.error"], 1)
        for p in out.iterdir():
            self.assertNotIn("SECRET_DATA", p.read_text())

    def test_aggregate_chapter_calls_are_not_double_counted(self):
        task = next(x for x in h.inventory() if x["id"] == "workflows/chapters")
        slot = h.location(task, "sky")
        event = '{"role":"worker","exception":"IncompleteRead"}'
        h.write(slot / "calls.jsonl", event + "\n" + event)
        for prefix in ("first-", "second-"):
            h.write(slot.with_name(prefix + slot.name) / "calls.jsonl", event)
        with contextlib.redirect_stdout(io.StringIO()):
            result = audit.audit(h, self.root / "diagnostics")
        self.assertEqual(result["events"]["worker.transport.IncompleteRead"], 2)

    def test_open_engine_failure_is_not_counted_as_a_loss(self):
        task = next(x for x in h.inventory() if x["lane"] == "long")
        slot = h.location(task, "clean")
        h.write(slot / "result.json", "{}")
        (slot / "engine-outage").touch()
        observed = h.observed(task, "clean")
        self.assertEqual((observed["state"], observed["reason"]), ("open", "engine_outage"))


if __name__ == "__main__":
    unittest.main()
