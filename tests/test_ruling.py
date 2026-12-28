"""All network and credential access is replaced before exercising the CLI or API."""

import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from generator import ruling


class RulingTests(unittest.TestCase):
    def setUp(self):
        # Replace the environment accessor itself. Never snapshot a real environment.
        self.env = {"OPENAI_API_KEY": "fictional-token-for-tests"}
        env = patch.object(ruling.os, "getenv", side_effect=self.env.get)
        net = patch.object(ruling.http.client, "HTTPSConnection", autospec=True)
        self.getenv = env.start()
        self.addCleanup(env.stop)
        self.https = net.start()
        self.addCleanup(net.stop)
        self.connection = self.https.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.input = {"text": "我想拿徽章换守卫的信任。", "state": {"gate_open": True},
                      "history": ["队长要求出示通行证。"]}

    def check_reply(self, reply, action, source="offline"):
        self.assertEqual(set(reply), {"action", "narration", "source"})
        self.assertEqual(reply["action"], action)
        self.assertEqual(reply["source"], source)
        self.assertRegex(reply["narration"], "[一-龥]")
        self.assertNotIn("fictional-token", json.dumps(reply, ensure_ascii=False))

    def test_actions_without_credentials_or_network(self):
        samples = {
            "collapse": ("我要把这个桥炸的稀巴烂", "我要把这座桥炸得稀巴烂！", "炸毁整座桥"),
            "break": ("炸断桥中间一段", "把桥面砸开一个缺口", "只拆掉那一段石桥"),
            "repair": ("把西边的桥修好", "修补损坏的桥段"),
            "dig": ("我要挖个坑", "在脚下刨个洞", "在河岸挖沟"),
            "fill": ("把刚才的坑填了", "填平地上的坑洞"),
            "chop": ("我想砍掉这棵树", "伐木"),
            "move": ("把那根圆木搬到门口", "挪开箱子", "搬运木头"),
        }
        for action, phrases in samples.items():
            for phrase in phrases:
                with self.subTest(phrase):
                    self.check_reply(ruling.propose({"text": phrase}), action)
        self.getenv.assert_not_called()
        self.https.assert_not_called()

    def test_questions_discussion_cancellation_and_multiple_actions(self):
        for text in ("我能把桥炸掉吗", "如果把整座桥炸掉会怎样", "要不把桥拆掉？",
                     "队友说把桥炸掉", "等等，我不挖了", "先别砍树", "挖个坑，算了",
                     "先砍树再搬木头", "砍掉这棵树然后挖坑", "我要挖一个坑，搬来木头填坑"):
            with self.subTest(text):
                self.check_reply(ruling.propose({"text": text}), "ask")
        self.check_reply(ruling.propose({"text": "我要炸毁石桥，等等，先别动。"}, cloud=True), "ask")
        self.https.assert_not_called()

    def test_unclear_target_and_unmodeled_story(self):
        for text in ("", "   ", "挖", "炸掉它", "炸桥", "炸掉桥上的箱子", "搬它"):
            self.check_reply(ruling.propose({"text": text}), "ask")
        result = ruling.propose(self.input)
        self.check_reply(result, "story")
        self.assertIn("自行填写裁定", result["narration"])
        self.check_reply(ruling.propose({"text": "把那块巨石搬过去"}), "story")

    def test_unavailable_targets(self):
        state = {"broken_segments": 5, "total_segments": 5, "trees_remaining": 0,
                 "pits": 0, "stacks": 0}
        for text in ("炸毁整座桥", "砍树", "回填坑洞", "移动木箱"):
            self.check_reply(ruling.propose({"text": text, "state": state}), "ask")
        state["broken_segments"] = 0
        self.check_reply(ruling.propose({"text": "修桥", "state": state}), "ask")
        self.mock_reply(self.payload({"action": "repair", "narration": "选中需要修补的位置。"}))
        self.check_reply(ruling.propose({"text": "修桥", "state": state}, cloud=True), "ask")

    def test_malformed_input_and_missing_key(self):
        for invalid in ({}, None, {"text": 1}, {"text": "abc", "history": {}},
                        {"text": "砍树", "state": 12}):
            self.check_reply(ruling.propose(invalid, cloud=True), "ask")
        self.env.clear()
        reply = ruling.propose(self.input, cloud=True)
        self.check_reply(reply, "ask")
        self.assertIn("未配置", reply["narration"])
        self.https.assert_not_called()

    @staticmethod
    def payload(proposal):
        return {"status": "completed", "output": [
            {"type": "reasoning", "summary": []},
            {"type": "message", "status": "completed", "role": "assistant",
             "content": [{"type": "output_text", "text": json.dumps(proposal)}]},
        ]}

    def mock_reply(self, payload):
        self.response.read.return_value = json.dumps(payload).encode("utf-8")

    def test_structured_request(self):
        self.mock_reply(self.payload({"action": "story", "narration": "若他认得徽章，也许会放你通行。"}))
        result = ruling.propose({**self.input, "extra": "勿上传"}, cloud=True)
        self.check_reply(result, "story", "gpt")
        self.https.assert_called_once_with("api.openai.com", timeout=20)
        method, path, body, headers = self.connection.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v1/responses"))
        self.assertEqual(headers["Authorization"], "Bearer " + self.env["OPENAI_API_KEY"])
        self.assertNotIn(b"fictional-token", body)
        req = json.loads(body)
        self.assertEqual(req["model"], "gpt-6.2-sol")
        self.assertIs(req["store"], False)
        self.assertNotIn("tools", req)
        self.assertEqual(json.loads(req["input"]), self.input)
        fmt = req["text"]["format"]
        self.assertEqual(fmt["type"], "json_schema")
        self.assertIs(fmt["strict"], True)
        self.assertIs(fmt["schema"]["additionalProperties"], False)
        self.assertEqual(set(fmt["schema"]["required"]), {"action", "narration"})
        self.assertEqual(set(fmt["schema"]["properties"]["action"]["enum"]),
                         {"collapse", "break", "repair", "dig", "fill", "chop", "move", "ask", "story"})
        self.connection.close.assert_called_once()

    def test_invalid_responses_fail_closed(self):
        valid = self.payload({"action": "story", "narration": "你打算怎么做？"})
        for payload in (
            None, {}, {"status": "completed", "output": []},
            {**valid, "status": "incomplete"},
            {"status": "completed", "output": [{"type": "message", "role": "assistant",
                "content": [{"type": "refusal", "refusal": "no"}]}]},
            {"status": "completed", "output": [{"type": "function_call"}]},
            self.payload({"action": "execute", "narration": "砍树。"}),
            self.payload({"action": "chop", "narration": "你已经砍倒了树。"}),
            self.payload({"action": "chop", "narration": "", "source": "gpt"}),
            self.payload({"action": "ask", "narration": "密钥" + self.env["OPENAI_API_KEY"]}),
            self.payload({"action": "move", "narration": 2}),
        ):
            with self.subTest(payload):
                self.mock_reply(payload)
                self.check_reply(ruling.propose(self.input, cloud=True), "ask")
        self.response.read.return_value = b"bad json"
        self.check_reply(ruling.propose(self.input, cloud=True), "ask")

    def test_network_errors_never_echo_details(self):
        self.response.status = 401
        reply = ruling.propose(self.input, cloud=True)
        self.check_reply(reply, "ask")
        self.assertIn("401", reply["narration"])
        self.response.read.assert_not_called()
        self.connection.request.side_effect = TimeoutError(self.env["OPENAI_API_KEY"])
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(stderr):
            self.check_reply(ruling.propose(self.input, cloud=True), "ask")
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(self.connection.request.call_count, 2)

    def test_cli_requires_explicit_flag_and_supports_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "发言.json"
            dst = Path(tmp) / "建议.json"
            args = [str(src), str(dst)]
            src.write_text(json.dumps({"text": "我要挖个坑", "cloud": True}), encoding="utf-8")
            ruling.main(args)
            self.check_reply(json.loads(dst.read_text(encoding="utf-8")), "dig")
            self.https.assert_not_called()
            self.env["OPENAI_DM_MODEL"] = "mock-model"
            self.mock_reply(self.payload({"action": "dig", "narration": "请指出位置。"}))
            ruling.main(args + ["--cloud"])
            self.check_reply(json.loads(dst.read_text(encoding="utf-8")), "dig", "gpt")
            self.assertEqual(json.loads(self.connection.request.call_args.args[2])["model"], "mock-model")
            src.write_text("[", encoding="utf-8")
            ruling.main(args + ["--cloud"])
            self.check_reply(json.loads(dst.read_text(encoding="utf-8")), "ask")
            self.https.assert_called_once()


if __name__ == "__main__":
    unittest.main()
