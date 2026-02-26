import time
import logging
import json
from core.detector import USBDemonitor

def setup_logging():
    logging.basicConfig(
        filename="usb_monitor.log",
        level=logging.INFO,
        format="%(asctime)s - [%(levelname)s] - %(message)s"
    )
    # Also print to stdout
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    formatter = logging.Formatter('%(asctime)s - [%(levelname)s] - %(message)s')
    console.setFormatter(formatter)
    logging.getLogger('').addHandler(console)

def load_config(path="config.json"):
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading config: {e}")
        return {}

if __name__ == "__main__":
    setup_logging()
    logging.info("Starting USB Device Control & Monitoring Framework")
    
    config = load_config()
    monitor = USBDemonitor(config)
    
    try:
        monitor.start()
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logging.info("Stopping USB Monitor...")
        monitor.stop()
