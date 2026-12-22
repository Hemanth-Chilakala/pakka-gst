import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from PIL import Image

from pakka.reader.http import HttpReader
from pakka.reader.tokens import TokenDecoder, _byte_table


@pytest.fixture
def tokenizer(tmp_path):
    """A five-token vocabulary in the file format of the real one. "₹" is split over two tokens."""
    chars = {b: c for c, b in _byte_table().items()}
    word = lambda raw: "".join(chars[b] for b in raw)
    rupee = "₹".encode()
    spec = {"model": {"vocab": {word(b"Rs"): 0, word(rupee[:2]): 1, word(rupee[2:]): 2, word(b" 5"): 3}},
            "added_tokens": [{"id": 4, "content": "   ", "special": False},
                             {"id": 100265, "content": "<|im_end|>", "special": True}]}
    path = tmp_path / "tokenizer.json"
    path.write_text(json.dumps(spec), encoding="utf-8")
    return path


def test_pieces_join_to_the_text(tokenizer):
    d = TokenDecoder(tokenizer)
    assert d.pieces([0, 1, 2, 3, 4]) == ["Rs", "", "₹", " 5", "   "]
    assert d.pieces([1, 100265]) == ["", "\ufffd"], "a character that is never finished is shown, not dropped"
    assert d.single(100265) == "<|im_end|>"


def test_tokens_drop_the_end_and_agree_with_their_alternatives(tokenizer):
    steps = [(-0.1, [1, 0], [-0.1, -2.0]), (-0.2, [2, 100265], [-0.2, -3.0]), (0.0, [100265, 3], [0.0, -9.0])]
    out = TokenDecoder(tokenizer).tokens([1, 2, 100265], steps)
    assert [(t.text, t.id) for t in out] == [("", 1), ("₹", 2)]
    assert out[1].topk == [("₹", -0.2), ("<|im_end|>", -3.0)]


def test_http_reader(tokenizer):
    seen = {}

    class Server(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            tok = lambda i, lp, *alts: {"token": f"token_id:{i}", "logprob": lp,
                                        "top_logprobs": [{"token": f"token_id:{j}", "logprob": p} for j, p in alts]}
            content = [tok(0, -0.1, (0, -0.1), (3, -2.5)), tok(3, -0.3, (3, -0.3), (0, -1.5))]
            body = json.dumps({"choices": [{"logprobs": {"content": content}}], "usage": {"prompt_tokens": 12}}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        reader = HttpReader(f"http://127.0.0.1:{server.server_port}", tokenizer, "bf16")
        g = reader.generate([Image.new("RGB", (4, 4))], "total?", max_new_tokens=9, topk=2)
    finally:
        server.shutdown()
    assert (g.text, g.prompt_tokens, g.backend, g.dtype) == ("Rs 5", 12, "vllm-http", "bf16")
    assert g.tokens[0].topk == [("Rs", -0.1), (" 5", -2.5)]
    assert (seen["temperature"], seen["max_tokens"]) == (0, 9)
    assert seen["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
