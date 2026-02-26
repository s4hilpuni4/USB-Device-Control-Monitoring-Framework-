import json
import os
from datetime import datetime

class Reporter:
    def __init__(self, log_file="usb_monitor.log", report_dir="reports"):
        self.log_file = log_file
        self.report_dir = report_dir
        if not os.path.exists(self.report_dir):
            os.makedirs(self.report_dir)

    def parse_logs(self):
        """Reads the log file and categorizes events."""
        events = {"audits": [], "unauthorized": [], "authorized": [], "errors": []}
        if not os.path.exists(self.log_file):
            return events

        with open(self.log_file, "r") as f:
            for line in f:
                if "AUDIT:" in line:
                    events["audits"].append(line.strip())
                elif "UNAUTHORIZED USB DETECTED" in line:
                    events["unauthorized"].append(line.strip())
                elif "AUTHORIZED USB DETECTED" in line:
                    events["authorized"].append(line.strip())
                elif "[ERROR]" in line:
                    events["errors"].append(line.strip())
        return events

    def generate_report(self):
        events = self.parse_logs()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = os.path.join(self.report_dir, f"usb_security_report_{timestamp}.html")

        html_content = f"""
        <html>
        <head>
            <title>USB Security Report [{timestamp}]</title>
            <style>
                body {{ font-family: Arial, sans-serif; background-color: #f4f4f9; padding: 20px; }}
                h1, h2 {{ color: #333; }}
                .section {{ background: white; padding: 15px; margin-bottom: 20px; border-radius: 8px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }}
                .alert {{ color: #d9534f; font-weight: bold; }}
                .info {{ color: #5bc0de; }}
                ul {{ list-style-type: none; padding: 0; }}
                li {{ padding: 5px; border-bottom: 1px solid #eee; }}
            </style>
        </head>
        <body>
            <h1>USB Security Audit Report</h1>
            <p>Generated at: {timestamp}</p>
            
            <div class="section alert">
                <h2>Unauthorized Attempts ({len(events['unauthorized'])})</h2>
                <ul>
                    {''.join([f"<li>{e}</li>" for e in events['unauthorized']])}
                </ul>
            </div>

            <div class="section">
                <h2>File Movement Audits ({len(events['audits'])})</h2>
                <ul>
                    {''.join([f"<li>{e}</li>" for e in events['audits']])}
                </ul>
            </div>

            <div class="section info">
                <h2>Authorized Devices ({len(events['authorized'])})</h2>
                <ul>
                    {''.join([f"<li>{e}</li>" for e in events['authorized']])}
                </ul>
            </div>
            
        </body>
        </html>
        """

        with open(report_path, "w") as f:
            f.write(html_content)
        
        return report_path

if __name__ == "__main__":
    Reporter().generate_report()
