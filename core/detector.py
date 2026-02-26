import subprocess
import json
import logging
import time
import threading
import os
from core.authorizer import Authorizer
from core.auditor import Auditor

class USBDemonitor:
    def __init__(self, config):
        self.config = config
        self.authorizer = Authorizer(config)
        self.auditor = Auditor(config)
        self.running = False
        self.thread = None
        self.known_devices = {} # serial_num or unique id -> dict
        
    def start(self):
        self.running = True
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()
        
    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join()
        self.auditor.stop_all()

    def _monitor_loop(self):
        while self.running:
            try:
                current_devices = self.get_connected_usb_devices()
                self._reconcile_devices(current_devices)
            except Exception as e:
                logging.error(f"Error in monitor loop: {e}")
            time.sleep(3)

    def _extract_devices_recursive(self, node, devices):
        """Recursively parses system_profiler JSON to find actual devices."""
        # A node might be a hub or a device
        if isinstance(node, dict):
            # Check if this node is a device (usually has vendor_id, product_id)
            if "vendor_id" in node and ("serial_num" in node or "product_id" in node):
                devices.append(node)
            
            # Recurse into any children or specific keys that hold arrays
            for key, value in node.items():
                if isinstance(value, (dict, list)):
                    self._extract_devices_recursive(value, devices)
        elif isinstance(node, list):
            for item in node:
                self._extract_devices_recursive(item, devices)

    def get_connected_usb_devices(self):
        """Uses system_profiler to get USB devices."""
        try:
            result = subprocess.run(
                ['system_profiler', 'SPUSBDataType', '-json'],
                capture_output=True,
                text=True,
                check=True
            )
            data = json.loads(result.stdout)
            devices = []
            self._extract_devices_recursive(data, devices)
            return devices
        except Exception as e:
            logging.error(f"Failed to get USB devices: {e}")
            return []

    def _reconcile_devices(self, current_devices):
        # Create a map of currently connected devices by a unique identifier
        current_map = {}
        for dev in current_devices:
            # Construct a unique ID. Prefer serial, fallback to name + vendor + product
            uid = dev.get("serial_num", "")
            if not uid:
                uid = f"{dev.get('_name', 'Unk')}_{dev.get('vendor_id', '')}_{dev.get('product_id', '')}"
            if not uid.strip('_'):
                continue # Skip devices with no identifying information
                
            current_map[uid] = dev

        # Check for newly connected devices
        for uid, dev in current_map.items():
            if uid not in self.known_devices:
                self._handle_new_device(uid, dev)
                
        # Check for disconnected devices
        disconnected = []
        for uid in self.known_devices:
            if uid not in current_map:
                disconnected.append(uid)
                
        for uid in disconnected:
            self._handle_disconnected_device(uid)
            del self.known_devices[uid]

    def _handle_new_device(self, uid, dev):
        self.known_devices[uid] = dev
        name = dev.get("_name", "Unknown USB")
        vid = dev.get("vendor_id", "Unknown")
        pid = dev.get("product_id", "Unknown")
        serial = dev.get("serial_num", "Unknown")
        
        logging.info(f"NEW USB DETECTED: {name} (VID: {vid}, PID: {pid}, Serial: {serial})")
        
        is_allowed = self.authorizer.is_authorized(dev)
        if not is_allowed:
            logging.warning(f"UNAUTHORIZED USB DETECTED: {name}. Blocking...")
            self._block_device(dev)
            return

        logging.info(f"AUTHORIZED USB DETECTED: {name}. Allowed.")
        # If authorized, attempt to find its volume and audit it if it's storage
        self._start_audit_if_storage(dev)

    def _handle_disconnected_device(self, uid):
        dev = self.known_devices[uid]
        name = dev.get("_name", "Unknown USB")
        logging.info(f"USB DISCONNECTED: {name}")
        # Assuming we used the uid as a key or stored volume path, we don't know the volume path easily here 
        # But we could stop auditors. For simplicity, we can let auditor handle unmounts, or scan /Volumes
        self._cleanup_stale_auditors()
        
    def _block_device(self, dev):
        """Attempts to unmount/eject the device.
           Requires finding its BSD Name (e.g. disk4).
           system_profiler sometimes nests 'Media' items under the device.
        """
        bsd_names = []
        self._find_media_bsd_recursive(dev, bsd_names)
        
        if not bsd_names:
            logging.info("Device does not appear to be storage or BSD name not found. Cannot eject.")
            return
            
        for bsd in bsd_names:
            logging.warning(f"Ejecting volume {bsd}...")
            try:
                subprocess.run(['diskutil', 'eject', bsd], check=True, capture_output=True)
                logging.info(f"Successfully ejected {bsd}.")
            except subprocess.CalledProcessError as e:
                logging.error(f"Failed to eject {bsd}: {e.stderr.decode().strip() if e.stderr else e}")

    def _find_media_bsd_recursive(self, node, bsd_names):
        if isinstance(node, dict):
            if "bsd_name" in node:
                bsd_names.append(node["bsd_name"])
            for key, value in node.items():
                if isinstance(value, (dict, list)):
                    self._find_media_bsd_recursive(value, bsd_names)
        elif isinstance(node, list):
            for item in node:
                self._find_media_bsd_recursive(item, bsd_names)

    def _start_audit_if_storage(self, dev):
        bsd_names = []
        self._find_media_bsd_recursive(dev, bsd_names)
        
        for bsd in bsd_names:
            # Use diskutil to find the Mount Point
            try:
                result = subprocess.run(['diskutil', 'info', '-plist', bsd], capture_output=True, text=True)
                # Parse plist manually or fast-regex to avoid adding plistlib dependency if simple
                import plistlib
                if result.stdout:
                    info = plistlib.loads(result.stdout.encode())
                    mount_point = info.get("MountPoint")
                    if mount_point:
                        self.auditor.start_monitoring(mount_point)
            except Exception as e:
                logging.error(f"Error checking mount point for {bsd}: {e}")

    def _cleanup_stale_auditors(self):
        stale_paths = []
        for mount_point in self.auditor.observers.keys():
            if not os.path.ismount(mount_point) and not os.path.exists(mount_point):
                stale_paths.append(mount_point)
        for path in stale_paths:
            self.auditor.stop_monitoring(path)
