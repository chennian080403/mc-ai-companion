#!/usr/bin/env python3
"""本机语音服务：给 Numen（我的世界 AI 同伴）这类程序用，地址 http://127.0.0.1:8766。

1. 听写：POST /v1/audio/transcriptions（OpenAI 兼容），后端是本地 SenseVoice，key 随便填。
   转写复用 sensevoice-asr 的同一份代码（唯一真源），只关掉大模型纠错，保证全本地。
2. 说话加速：POST /v1/chat/completions 原样转给小米 MiMo 语音合成，拿回的声音按
   --tts-speed 倍速变快（音调不变）再交回。key 用调用方自己带的，本服务不存。

用法：sensevoice-server [--port 8766] [--tts-speed 1.25]   前台跑，Ctrl+C 停。
"""
import argparse
import email.parser
import email.policy
import importlib.util
import json
import sys
import tempfile
import time
import base64
import subprocess
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ASR_SCRIPT = Path.home() / ".local/bin/sensevoice-asr"


def _load_asr():
    from importlib.machinery import SourceFileLoader
    loader = SourceFileLoader("transcribe_media", str(ASR_SCRIPT.resolve()))
    spec = importlib.util.spec_from_loader("transcribe_media", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


ASR = _load_asr()
TTS_UPSTREAM = "https://api.xiaomimimo.com/v1/chat/completions"
TTS_SPEED = 1.25
FFMPEG = ASR._ffmpeg_path()


def _parse_multipart(content_type: str, body: bytes) -> dict:
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body
    )
    fields = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if name:
            fields[name] = part.get_payload(decode=True)
    return fields


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, obj: dict) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"ok": True, "backend": "sensevoice-local"})

    def do_POST(self):
        if self.path.rstrip("/").endswith("/chat/completions"):
            return self._tts()
        if not self.path.rstrip("/").endswith("/audio/transcriptions"):
            return self._send(404, {"error": {"message": "only /v1/audio/transcriptions"}})
        length = int(self.headers.get("Content-Length") or 0)
        fields = _parse_multipart(self.headers.get("Content-Type", ""), self.rfile.read(length))
        audio = fields.get("file")
        if not audio:
            return self._send(400, {"error": {"message": "missing file"}})
        started = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="sensevoice-srv-") as tmp:
            src = Path(tmp) / "in.wav"
            src.write_bytes(audio)
            try:
                ASR.transcribe(src, Path(tmp) / "out", None, correction=False)
                text = (Path(tmp) / "out" / "transcript.txt").read_text(encoding="utf-8").strip()
            except Exception as exc:  # noqa: BLE001 — 报回给调用方
                sys.stderr.write(f"[sensevoice-server] 转写失败: {exc}\n")
                return self._send(500, {"error": {"message": str(exc)[:300]}})
        sys.stderr.write(f"[sensevoice-server] {len(audio)}B → {time.perf_counter()-started:.2f}s: {text}\n")
        self._send(200, {"text": text})

    def _tts(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        headers = {"Content-Type": "application/json"}
        for h in ("api-key", "Authorization"):
            if self.headers.get(h):
                headers[h] = self.headers[h]
        started = time.perf_counter()
        try:
            req = urllib.request.Request(TTS_UPSTREAM, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=60) as r:
                code, raw = r.status, r.read()
        except urllib.error.HTTPError as e:
            code, raw = e.code, e.read()
        except Exception as exc:  # noqa: BLE001
            return self._send(502, {"error": {"message": f"upstream: {exc}"}})
        if code // 100 == 2 and TTS_SPEED != 1.0:
            try:
                d = json.loads(raw)
                audio = d["choices"][0]["message"]["audio"]
                wav = base64.b64decode(audio["data"])
                # 写文件而不是管道：管道输出的 wav 头里长度是占位值，游戏读会出错
                with tempfile.TemporaryDirectory(prefix="voice-tts-") as tmp:
                    src, dst = Path(tmp) / "in.wav", Path(tmp) / "out.wav"
                    src.write_bytes(wav)
                    subprocess.run([FFMPEG, "-loglevel", "error", "-y", "-i", str(src),
                                    "-filter:a", f"atempo={TTS_SPEED}", "-bitexact", str(dst)],
                                   capture_output=True, check=True)
                    fast = dst.read_bytes()
                audio["data"] = base64.b64encode(fast).decode()
                raw = json.dumps(d).encode()
            except Exception as exc:  # noqa: BLE001 — 加速失败就原样交回，不让同伴哑掉
                sys.stderr.write(f"[voice] 加速失败，原速交回: {exc}\n")
        sys.stderr.write(f"[voice] 合成 {code} {time.perf_counter()-started:.2f}s x{TTS_SPEED}\n")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--tts-speed", type=float, default=1.25, help="说话倍速，0.5~2.0，1 为原速")
    args = ap.parse_args()
    global TTS_SPEED
    TTS_SPEED = max(0.5, min(2.0, args.tts_speed))
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    sys.stderr.write(f"[sensevoice-server] 监听 http://127.0.0.1:{args.port}/v1/audio/transcriptions\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
