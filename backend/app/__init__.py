"""The AstroLaabh Intelligence server."""
import os

# ONNX Runtime, which runs the small models, reports its version, the hardware and a device number to Microsoft
# unless it is told not to before it is loaded. The reports hold no conversations, but this server should send nothing.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
