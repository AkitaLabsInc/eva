"""Exercise the Swarm command parser, real profile, ledger and HTTP transport together."""

from __future__ import annotations

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from plugins.platforms.a2a import swarm_cli


@pytest.fixture
def local_swarm(tmp_path, monkeypatch):
    posts = []
    states = {"second": "TASK_STATE_WORKING"}
    answers = {
        "first": '{"count":2, "detail":"review only"}',
        "second": '{"detail":"review only", "count":2}',
        "third": '{"count":1, "detail":"different"}',
        "writer": "Two samples",
    }

    class Peer(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def respond(self, body):
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            name = self.path.split("/")[1]
            self.respond({"name": name, "swarm": {"role": "worker"}})

        def do_POST(self):
            name = self.path.strip("/")
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            message = request["params"]["message"]
            posts.append((name, message["parts"][0]["text"], message["contextId"]))
            task = {
                "id": request["id"], "contextId": message["contextId"],
                "status": {"state": states.get(name, "TASK_STATE_COMPLETED")},
                "artifacts": [{"parts": [{"text": answers[name]}]}],
            }
            self.respond({"jsonrpc": "2.0", "id": request["id"], "result": {"task": task}})

    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server:
        peers = {
            name: {"url": f"http://127.0.0.1:{server.server_port}/{name}", "timeout": 5,
                   "capabilities": ["write" if name == "writer" else "review"]}
            for name in answers
        }
        (tmp_path / "config.yaml").write_text(json.dumps({"a2a_agents": peers}), encoding="utf-8")
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield posts, states
        finally:
            server.shutdown()
            thread.join(timeout=5)


def test_preview_recover_and_inspect_http_workflow(local_swarm, capsys):
    posts, states = local_swarm
    parser = argparse.ArgumentParser()
    swarm_cli.register_cli(parser)

    def command(*argv, expected=0):
        args = parser.parse_args(argv)
        code = args.func(args)
        text = capsys.readouterr().out
        assert code == expected, text
        return json.loads(text) if "--json" in argv else text

    preview = command("dispatch", "review", "count", "--mode", "agree", "--peers", "first,second",
                      "--requires", "worker", "--json-keys", "count", "--dry-run")
    assert "2 peer(s)" in preview and "third" not in preview
    tasks = [
        {"id": "check", "capability": "review", "message": "Count A and B", "mode": "agree",
         "requires": ["worker"], "json_keys": ["count"]},
        {"id": "write", "capability": "write", "message": "Report {{check.count}}",
         "mode": "failover", "depends_on": ["check"]},
    ]
    command("plan", "--plan-id", "sample", "--goal", "Count", "--tasks", json.dumps(tasks))
    preview = command("run", "sample", "--until", "check", "--dry-run", "--json")
    assert [task["action"] for task in preview["tasks"]] == ["run", "skip"]
    assert not posts
    failed = command("run", "sample", "--retries", "1", "--json", expected=1)
    assert failed["tasks"]["write"]["status"] == "blocked"
    assert "no agreement" in failed["tasks"]["check"]["error"]
    assert len(posts) == 3
    states.clear()
    resumed = command("run", "sample", "--parallel", "1", "--json")
    assert resumed["status"] == "done"
    assert posts[-1] == ("writer", "Report 2", "swarm-sample-write")
    assert len(posts) == 7
    assert command("board", "sample", "check", "--json") == resumed["tasks"]["check"]
    assert command("run", "sample", "--json") == resumed
    assert len(posts) == 7

    split = command("dispatch", "review", "count", "--mode", "agree", "--peers", "first,third",
                    "--json-keys", "count", "--json", expected=1)
    assert split["status"] == "failed" and not split["selected"]
    assert {row["peer"] for row in split["replies"]} == {"first", "third"}
    states["first"] = ""
    missing = command("dispatch", "review", "count", "--peers", "first", "--json", expected=1)
    assert missing["status"] == "failed" and not missing["result"]
