#!/usr/bin/env python3
"""Локальный сервер для терминала WASTELAND.

Зачем он нужен: страница не может записать файл на сайт сама — браузеру это
запрещено. Этот скрипт отдаёт папку как сайт и принимает изменения карты,
перезаписывая map.json рядом с index.html. Именно поэтому карта сохраняется
между запусками.

Запуск:
    python3 server.py
затем откройте http://localhost:8000/

Остановить: Ctrl+C.
"""

import json
import os
import posixpath
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
MAP_FILE = os.path.join(ROOT, "map.json")
MAX_BODY = 64 * 1024          # карта — это 70 байт, больше нам не нужно
ROWS, COLS = 7, 10
PORT = int(os.environ.get("PORT", "8000"))


class Handler(SimpleHTTPRequestHandler):
    # все файлы лежат рядом со скриптом
    def translate_path(self, path):
        path = urlparse(path).path
        path = posixpath.normpath(unquote(path))
        parts = [p for p in path.split("/") if p and p not in (".", "..")]
        return os.path.join(ROOT, *parts)

    # ---------- сохранение карты ----------
    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/map-save.php", "/map-save"):
            self.send_error(404, "Not Found")
            return

        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            self._json({"ok": False, "error": "некорректная длина запроса"}, 400)
            return

        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._json({"ok": False, "error": "ожидался JSON"}, 400)
            return

        codes = str(data.get("codes", ""))
        rows = int(data.get("rows", 0) or 0)
        cols = int(data.get("cols", 0) or 0)

        if rows != ROWS or cols != COLS:
            self._json({"ok": False, "error": "некорректные размеры карты"}, 422)
            return
        if len(codes) != ROWS * COLS or any(c not in "12345678" for c in codes):
            self._json({"ok": False, "error": "некорректная карта"}, 422)
            return

        payload = {"v": 1, "rows": ROWS, "cols": COLS, "codes": codes}
        tmp = MAP_FILE + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
                f.write("\n")
            os.replace(tmp, MAP_FILE)   # атомарно: файл не побьётся при обрыве
        except OSError as e:
            self._json({"ok": False, "error": "не удалось записать map.json: %s" % e}, 500)
            return

        self._json({"ok": True, "saved": len(codes)})

    def do_PUT(self):
        self.send_error(405, "Method Not Allowed")

    # ---------- служебное ----------
    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # чтобы правки карты и разметки подхватывались сразу, без кэша
        if self.path.split("?")[0].endswith((".json", ".html", ".php", "/")):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        # тихий лог: только ошибки, чтобы не засорять консоль
        if str(args[1] if len(args) > 1 else "").startswith(("4", "5")):
            super().log_message(fmt, *args)


def main():
    if not os.path.exists(MAP_FILE):
        # файла ещё нет — стартуем с пустой картой, страница её создаст
        with open(MAP_FILE, "w", encoding="utf-8") as f:
            json.dump({"v": 1, "rows": ROWS, "cols": COLS, "codes": ""}, f,
                      ensure_ascii=False, indent=2)
            f.write("\n")

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print("WASTELAND терминал: http://localhost:%d/" % PORT)
    print("Карта сохраняется в %s" % MAP_FILE)
    print("Остановить: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")


if __name__ == "__main__":
    main()
