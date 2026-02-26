import os
import time
import logging
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

class AuditHandler(FileSystemEventHandler):
    def __init__(self, volume_path):
        self.volume_path = volume_path
        super().__init__()

    def log_event(self, action, src_path, dest_path=None):
        if dest_path:
            logging.info(f"AUDIT: [{action}] from {src_path} to {dest_path}")
        else:
            logging.info(f"AUDIT: [{action}] on {src_path}")

    def on_created(self, event):
        self.log_event("CREATED", event.src_path)

    def on_deleted(self, event):
        self.log_event("DELETED", event.src_path)

    def on_modified(self, event):
        # Ignore directory modifications to reduce noise
        if not event.is_directory:
            self.log_event("MODIFIED", event.src_path)

    def on_moved(self, event):
        self.log_event("MOVED", event.src_path, event.dest_path)


class Auditor:
    def __init__(self, config):
        self.config = config
        self.enabled = config.get("monitor_file_events", True)
        self.observers = {}

    def start_monitoring(self, volume_path):
        if not self.enabled:
            return
        if volume_path in self.observers:
            return # Already monitoring
            
        logging.info(f"Starting file audit on volume: {volume_path}")
        
        event_handler = AuditHandler(volume_path)
        observer = Observer()
        # Ensure path exists
        if os.path.exists(volume_path):
            observer.schedule(event_handler, volume_path, recursive=True)
            observer.start()
            self.observers[volume_path] = observer
        else:
            logging.warning(f"Could not start audit on {volume_path}: Path does not exist")

    def stop_monitoring(self, volume_path):
        if volume_path in self.observers:
            observer = self.observers.pop(volume_path)
            logging.info(f"Stopping file audit on volume: {volume_path}")
            observer.stop()
            observer.join()

    def stop_all(self):
        for path, observer in self.observers.items():
            observer.stop()
        for path, observer in self.observers.items():
            observer.join()
        self.observers.clear()
