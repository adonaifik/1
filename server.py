import http.server
import socketserver
import contextlib
import socket
import webbrowser
import threading
import json
import random
import os
import urllib.request
import urllib.error

HOST = "0.0.0.0"  # Allow connections from any IP
PORT = 8000


class QuietHandler(http.server.SimpleHTTPRequestHandler):
	def log_message(self, format, *args):
		return

	def do_GET(self):
		if self.path == "/theme":
			self._handle_theme()
			return
		if self.path == "/questions":
			self._handle_questions()
			return
		return super().do_GET()

	def _handle_theme(self):
		palette_options = [
			("#ff6b6b", "#f7b267", "#5eead4"),
			("#a78bfa", "#60a5fa", "#34d399"),
			("#f472b6", "#fb7185", "#f59e0b"),
			("#22d3ee", "#38bdf8", "#a7f3d0"),
			("#f43f5e", "#f97316", "#84cc16"),
		]
		c1, c2, c3 = random.choice(palette_options)
		data = {"c1": c1, "c2": c2, "c3": c3}
		payload = json.dumps(data).encode("utf-8")
		self.send_response(200)
		self.send_header("Content-Type", "application/json; charset=utf-8")
		self.send_header("Cache-Control", "no-store")
		self.send_header("Content-Length", str(len(payload)))
		self.end_headers()
		self.wfile.write(payload)

	def _handle_questions(self):
		local_items = []
		remote_items = []
		# Load local questions.json if present
		try:
			with open("questions.json", "r", encoding="utf-8") as f:
				data = json.load(f)
				if isinstance(data, dict) and isinstance(data.get("items"), list):
					local_items = data["items"]
		except FileNotFoundError:
			pass
		except Exception:
			pass

		# Optionally fetch remote questions if questions_source.txt specifies a URL
		src_url = None
		try:
			with open("questions_source.txt", "r", encoding="utf-8") as f:
				src_url = f.read().strip()
		except FileNotFoundError:
			src_url = None

		if src_url and (src_url.startswith("http://") or src_url.startswith("https://")):
			try:
				req = urllib.request.Request(src_url, headers={"User-Agent": "SAT-Quiz/1.0"})
				with urllib.request.urlopen(req, timeout=5) as resp:
					if resp.status == 200:
						remote_data = json.loads(resp.read().decode("utf-8"))
						if isinstance(remote_data, dict) and isinstance(remote_data.get("items"), list):
							remote_items = remote_data["items"]
			except Exception:
				remote_items = []

		# Merge items, prefer remote on id conflicts
		merged_by_id = {}
		for item in local_items:
			if isinstance(item, dict) and item.get("id"):
				merged_by_id[item["id"]] = item
		for item in remote_items:
			if isinstance(item, dict) and item.get("id"):
				merged_by_id[item["id"]] = item

		# Validate/normalize items
		validated = []
		for raw in merged_by_id.values():
			try:
				qid = str(raw.get("id"))
				choices = raw.get("choices") or raw.get("options")
				prompt = raw.get("prompt") or raw.get("question")
				answer_index = raw.get("answerIndex") if isinstance(raw.get("answerIndex"), int) else raw.get("correctIndex")
				if not qid or not isinstance(choices, list) or not isinstance(prompt, str):
					continue
				if not isinstance(answer_index, int) or answer_index < 0 or answer_index >= len(choices):
					continue
				validated.append({
					"id": qid,
					"type": raw.get("type") or "Mixed",
					"prompt": prompt,
					"choices": choices,
					"answerIndex": answer_index,
					"explanation": raw.get("explanation") or raw.get("explain") or ""
				})
			except Exception:
				continue

		payload_obj = {"items": validated}
		payload = json.dumps(payload_obj).encode("utf-8")
		self.send_response(200)
		self.send_header("Content-Type", "application/json; charset=utf-8")
		self.send_header("Cache-Control", "no-store")
		self.send_header("Content-Length", str(len(payload)))
		self.end_headers()
		self.wfile.write(payload)


def _open_browser_later(url: str, delay_seconds: float = 0.8) -> None:
	def _open():
		try:
			webbrowser.open(url)
		except Exception:
			pass
		return

	timer = threading.Timer(delay_seconds, _open)
	timer.daemon = True
	timer.start()


def _find_free_port(preferred_port: int) -> int:
	with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
		if s.connect_ex((HOST, preferred_port)) != 0:
			return preferred_port
	with contextlib.closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as s:
		s.bind(("", 0))
		return s.getsockname()[1]


if __name__ == "__main__":
	port = _find_free_port(PORT)
	url = f"http://{HOST}:{port}"
	handler = QuietHandler
	with socketserver.TCPServer((HOST, port), handler) as httpd:
		print(f"Serving this folder at {url}")
		print("Press Ctrl+C to stop.")
		_open_browser_later(url)
		try:
			httpd.serve_forever()
		except KeyboardInterrupt:
			print("\nShutting down...")


