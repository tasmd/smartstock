"""Compatibility entrypoint for the dedicated durable MQTT worker."""

from backend.app.worker import main

if __name__ == "__main__":
    main()
