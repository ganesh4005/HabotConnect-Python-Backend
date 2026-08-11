"""Local mock payment gateway for assignment/demo use.

Run with:
    python mock_payment_server.py

The Django app calls POST /mock-payment and receives HTTP 200 for a valid
JSON payload. This is intentionally a local stand-in for a third-party
payment verification service.
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = "127.0.0.1"
PORT = 9000


class MockPaymentHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/mock-payment":
            self.send_json(404, {"detail": "Not found."})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            payload = json.loads(body or b"{}")
        except (ValueError, json.JSONDecodeError):
            self.send_json(400, {"detail": "Invalid JSON."})
            return

        if not payload.get("booking_id") or payload.get("event") not in {
            "payment.success",
            "payment.failed",
        }:
            self.send_json(400, {"detail": "Invalid payment event."})
            return

        self.send_json(
            200,
            {
                "verified": True,
                "booking_id": payload["booking_id"],
                "event": payload["event"],
            },
        )

    def send_json(self, status_code, payload):
        response = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, format, *args):
        print(f"[mock-payment] {self.address_string()} - {format % args}")


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), MockPaymentHandler)
    print(f"Mock payment gateway running at http://{HOST}:{PORT}/mock-payment")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMock payment gateway stopped.")
    finally:
        server.server_close()
