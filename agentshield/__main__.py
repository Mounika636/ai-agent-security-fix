"""Start the AgentShield dashboard:  python -m agentshield"""

import argparse
import threading
import webbrowser

from .server import HOST, PORT, serve


def main():
    parser = argparse.ArgumentParser(description="AgentShield - AI Agent Security Lab (local dashboard)")
    parser.add_argument("--port", type=int, default=PORT, help=f"port to listen on (default {PORT})")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args()

    server = serve(args.port)
    url = f"http://{HOST}:{args.port}/"
    print(f"AgentShield is running at {url}  (press Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(0.5, webbrowser.open, args=[url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


main()
