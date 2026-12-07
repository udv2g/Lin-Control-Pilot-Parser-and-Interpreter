# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
# globals.py

from PyQt5.QtCore import QTimer

from frame_store import FrameRecords, FrameTimes

#   Core variables for serial and live data
ser = None
live_data_log = []
auto_update = True
live_data_state = False
na_toggle_active = False


frame_time_active = False
all_frame_types = []
frame_timestamps = {}       # frame type -> frame_store.TimedFrames
frame_time_by_number = FrameTimes()   # frame number -> time (seconds since 1970) of that frame
frame_records = FrameRecords()  # (time or None, "frame" | "header", bytes) as received, for export
live_data_start_time = 0

# Additional display widgets
task_operation_display = None
contactor_state_display = None
selected_protocol_version_display = None
sesupported_protocol_versions_display = None
ratings_display = None
seavailable_current_display = None
evpresent_current_display = None
evrequested_current_display = None
EvInfo_display = None
SeInfo_display = None
cable_Node_display = None
sleep_connection_display = None
control_page_display = None
OP252_control_page_display = None
EvModeCtrl_display = None
SeModeCtrl_display = None
SeTargets1_display = None
EvJ3072_tab_display = None
SeJ3072_tab_display = None

# Collapsible box widget globals
collapsible_task = None
collapsible_contactor_state = None
collapsible_selected_protocol_version = None
collapsible_sesupported_protocol_versions = None
collapsible_ratings = None
collapsible_seavailable_current = None
collapsible_evpresent_current = None
collapsible_evrequested_current = None
collapsible_EvInfo = None
collapsible_SeInfo = None
collapsible_cable_Node = None
collapsible_sleep_Connection = None
collapsible_control_page = None
collapsible_OP252_control_page = None
collapsible_EvModeCtrl  = None
collapsible_SeModeCtrl_page = None
collapsible_SeTargets1_page = None


# Constants
color_map = {
    "Incomplete": "orange",
    "Complete": "green",
    "Error": "red",
    "Not_Available": "#cfcfcf",
    "N/A": "#cfcfcf",
    "Deny_V": "red",
    "Permit_V": "green"
}

protocol_version_names = {
    0: "PWM-CP",
    1: "IEC 61851-1",
    2: "SAE J3068",
    3: "SAE J3068/1",
    103: "SAE J3068/1 + proprietary data",  # J3068/1 Appendix A
    252: "SAE J3068/2",
    253: "UD Advanced",
    255: "N/A"
}

# CRC-32 cycles of the ID stage: (result key, frame of the cycle's control page)
# -> "Match" or "Mismatch", once the cycle's CRC page has been decoded; and the
# control-page frame of the cycle in progress, per result key.
crc_results = {}
crc_cycle_start = {}
