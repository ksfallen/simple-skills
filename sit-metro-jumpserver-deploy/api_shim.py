#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
地铁测试环境接口本地 shim —— 把 127.0.0.1:<port> 的 HTTP 请求经堡垒机转发到运行机。

JumpServer 的 2222 禁用了 TCP 转发，本地做不了 `ssh -L` 真隧道；本工具复用 deploy_jumpserver
的 --api 通道（构建机上 curl + base64 回传），维持一条常驻堡垒机会话，把本机端口上的
每个请求转成一次 curl。因此它是「能用的近似」而不是隧道：每请求一个 shell 往返（秒级），
SSE / WebSocket / 分块流式不支持，请求体受 pty 单行长度限制。

    python api_shim.py -s metro-receipt                  # 本地 18081 -> api_base
    python api_shim.py -s metro-receipt --port 8081      # 端口与运行机对齐
    python api_shim.py --api-base http://192.168.24.166:8081 --port 18081
"""

import argparse
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deploy_jumpserver as dj  # noqa: E402

# 逐跳头不能原样转发
HOP_BY_HOP = {"host", "connection", "content-length", "keep-alive", "upgrade",
              "proxy-connection", "te", "transfer-encoding"}
STATUS_RE = re.compile(r"^HTTP/\d(?:\.\d)?\s+(\d{3})")


class Bridge:
    """一条常驻堡垒机会话 + 串行执行锁（pty 只有一个，请求必须排队）"""

    def __init__(self, target_host, target_user, jump_host, jump_port, keepalive):
        self.target_host = target_host
        self.target_user = target_user
        self.jump_host = jump_host
        self.jump_port = jump_port
        self.keepalive = keepalive
        self.lock = threading.Lock()
        self.session = None
        self.stop_event = threading.Event()

    def _connect(self):
        sess = dj.JumpServerSession(
            jump_host=self.jump_host, jump_port=self.jump_port,
            jump_user=dj.JUMP_USER, jump_pass=dj.JUMP_PASS,
            target_host=self.target_host, target_user=self.target_user,
        )
        sess.connect()
        if not sess.connect_target():
            sess.close()
            raise RuntimeError("无法通过 JumpServer 连接到构建机")
        sess.test_target_connection()
        transport = sess._client.get_transport()
        if transport:
            transport.set_keepalive(30)
        self.session = sess
        dj.log_ok(f"堡垒机会话就绪: {self.target_host}")

    def ensure(self):
        if self.session is None:
            self._connect()

    def drop(self):
        if self.session:
            self.session.close()
        self.session = None

    def close(self):
        self.stop_event.set()
        with self.lock:
            self.drop()

    def ping(self):
        """空闲保活：跑一条无害的 echo，避免会话被堡垒机掐掉"""
        with self.lock:
            if not self.session:
                return
            try:
                _, out = self.session.exec_on_target("echo __SHIM_PING__",
                                                     show_output=False, timeout=20)
                if "__SHIM_PING__" not in out:
                    self.drop()
            except Exception:
                self.drop()

    def run(self, base, method, path, headers, body, curl_timeout):
        """返回 (status, resp_headers, body_bytes, error_text)"""
        cmd, url = dj.build_api_command(base, path, method, headers, body, curl_timeout)
        for attempt in (1, 2):
            with self.lock:
                self.ensure()
                try:
                    _, out = self.session.exec_on_target(
                        cmd, show_output=False, timeout=max(90, curl_timeout + 40))
                except Exception as e:
                    self.drop()
                    if attempt == 2:
                        raise
                    dj.log_warn(f"会话异常 {type(e).__name__}: {e}，重连重试")
                    continue
                head, resp_body, diag = dj.parse_api_output(out)
                if head is None:
                    if dj.API_START not in out or dj.API_END not in out:
                        # 哨兵都没回来 —— 会话已经掉了
                        self.drop()
                        if attempt == 2:
                            return None, {}, b"", f"堡垒机会话已断开且重连后仍无输出\n{diag}"
                        dj.log_warn("会话疑似失效，重连重试")
                        continue
                    return None, {}, b"", diag or "curl 无输出（目标机上 curl 不可用或链路不通）"
                status = None
                resp_headers = {}
                for line in head.splitlines():
                    m = STATUS_RE.match(line.strip())
                    if m:
                        status = int(m.group(1))
                        continue
                    if ":" in line:
                        k, v = line.split(":", 1)
                        resp_headers[k.strip()] = v.strip()
                return status or 0, resp_headers, resp_body, diag
        return None, {}, b"", "重试后仍未取得响应"


class Handler(BaseHTTPRequestHandler):
    bridge = None
    base = ""
    curl_timeout = 20
    protocol_version = "HTTP/1.1"

    def _reply(self, status, headers, body, note=""):
        self.send_response(status)
        for k, v in headers.items():
            if k.lower() in HOP_BY_HOP:
                continue
            self.send_header(k, v)
        if "Content-Type" not in headers:
            self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        print(f"  {self.command} {self.path} -> {status} ({len(body)}B) {note}", flush=True)

    def _proxy(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = [f"{k}: {v}" for k, v in self.headers.items()
                   if k.lower() not in HOP_BY_HOP]
        method = self.command
        if method == "HEAD":
            method = "GET"
        try:
            status, resp_headers, resp_body, diag = self.bridge.run(
                self.base, method, self.path, headers, body, self.curl_timeout)
        except ValueError as e:
            self._reply(400, {}, str(e).encode("utf-8"))
            return
        except Exception as e:
            self._reply(502, {}, f"堡垒机链路异常 {type(e).__name__}: {e}".encode("utf-8"))
            return
        if status is None:
            self._reply(502, {}, f"接口调用失败: {diag}".encode("utf-8"))
            return
        self._reply(status, resp_headers, resp_body, diag.strip()[:80])

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _proxy

    def log_message(self, fmt, *args):
        pass  # 用自己的单行日志


def main():
    p = argparse.ArgumentParser(
        description="本地 HTTP -> 堡垒机 -> 地铁测试环境接口 shim",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例:\n"
               "  %(prog)s -s metro-receipt\n"
               "  %(prog)s -s metro-receipt --port 8081\n"
               "  %(prog)s --api-base http://192.168.24.166:8081 -H test-tools001\n")
    p.add_argument("-s", "--service", help="已注册服务名（用其 api_base 与 target_host）")
    p.add_argument("--api-base", help="接口根地址，覆盖服务配置里的 api_base")
    p.add_argument("--listen", default="127.0.0.1", help="本地监听地址（默认仅 127.0.0.1）")
    p.add_argument("--port", type=int, default=18081, help="本地监听端口 (默认 18081)")
    p.add_argument("-H", "--host", default=dj.TARGET_HOST, help=f"发起请求的构建机 (默认 {dj.TARGET_HOST})")
    p.add_argument("-u", "--user", default=dj.TARGET_USER, help=f"构建机登录账号名 (默认 {dj.TARGET_USER})")
    p.add_argument("--jump-host", default=dj.JUMP_HOST, help=f"跳板机地址 (默认 {dj.JUMP_HOST})")
    p.add_argument("--jump-port", type=int, default=dj.JUMP_PORT, help=f"跳板机端口 (默认 {dj.JUMP_PORT})")
    p.add_argument("--api-timeout", type=int, default=20, help="远端 curl 超时秒数 (默认 20)")
    p.add_argument("--keepalive", type=int, default=120,
                   help="空闲保活秒数，0 表示关闭 (默认 120)")
    args = p.parse_args()

    dj.load_service_registry()
    dj.load_jump_settings()
    if not dj.JUMP_PASS:
        dj.log_err("缺少跳板机凭据：检查 deploy_config.json 的 jump.password")
        return 1

    svc = dj.SERVICE_REGISTRY.get(args.service) if args.service else None
    if args.service and svc is None:
        dj.log_err(f"未注册的服务: {args.service}（./deploy.sh -l 看列表）")
        return 1
    base = args.api_base or (svc or {}).get("api_base")
    if not base:
        dj.log_err("未指定接口根地址：给服务加 api_base，或用 --api-base http://<运行机>:<端口>")
        return 1
    target_host = (svc or {}).get("target_host") or args.host
    target_user = (svc or {}).get("target_user") or args.user

    Handler.base = base
    Handler.curl_timeout = args.api_timeout
    bridge = Bridge(target_host, target_user, args.jump_host, args.jump_port, args.keepalive)
    Handler.bridge = bridge

    def heartbeat():
        while not bridge.stop_event.wait(bridge.keepalive):
            try:
                bridge.ping()
            except Exception as e:
                dj.log_warn(f"保活失败: {e}")

    if args.keepalive > 0:
        threading.Thread(target=heartbeat, daemon=True).start()

    print(f"""
{dj.color('╔══════════════════════════════════════════╗', dj.Colors.BOLD)}
{dj.color(f'║  本地接口 shim  127.0.0.1:{args.port}', dj.Colors.BOLD)}
{dj.color('╚══════════════════════════════════════════╝', dj.Colors.BOLD)}
  本地      http://{args.listen}:{args.port}/metro/xxx
  → 构建机  {target_host}
  → 运行机  {base}
  堡垒机    {dj.JUMP_HOST}:{dj.JUMP_PORT} (该端口禁用 TCP 转发，这里是 curl 代跑)
  请求串行执行，每请求一个 shell 往返；Ctrl+C 退出
""")
    try:
        bridge._connect()
    except Exception as e:
        dj.log_err(f"连接堡垒机失败: {type(e).__name__}: {e}")
        return 1
    try:
        srv = ThreadingHTTPServer((args.listen, args.port), Handler)
    except OSError as e:
        dj.log_err(f"本地端口 {args.listen}:{args.port} 起不来: {e}")
        dj.log_err("多半是 IDEA 本地服务已占用（8081/8080 常见），换一个：--port 18081")
        bridge.close()
        return 1
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print()
        dj.log_info("收到 Ctrl+C，关闭会话")
    finally:
        srv.server_close()
        bridge.close()
    return 0


if __name__ == "__main__":
    main()
