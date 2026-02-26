import logging
import json

class Authorizer:
    def __init__(self, config):
        self.config = config
        self.allowlist = self.config.get("allowlist", [])
        self.block_mode = self.config.get("block_mode", "eject")

    def is_authorized(self, device_info):
        """
        Check if a device is in the allowlist.
        device_info: dict containing 'vendor_id', 'product_id', and 'serial_num'
        """
        vid = device_info.get("vendor_id", "").lower()
        pid = device_info.get("product_id", "").lower()
        serial = device_info.get("serial_num", "").lower()

        if not vid and not pid and not serial:
            return False # Cannot authorize unknown devices

        for allowed_device in self.allowlist:
            allowed_vid = allowed_device.get("vendor_id", "").lower()
            allowed_pid = allowed_device.get("product_id", "").lower()
            allowed_serial = allowed_device.get("serial_num", "").lower()

            # We can require exact matches on provided fields
            match = True
            if allowed_vid and vid != allowed_vid:
                match = False
            if allowed_pid and pid != allowed_pid:
                match = False
            if allowed_serial and serial != allowed_serial:
                match = False
                
            if match:
                return True
                
        return False
