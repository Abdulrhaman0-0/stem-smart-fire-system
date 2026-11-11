"""GPIO / ADC choices for *diagnostic* tests; BCM pin numbering.
Do not connect 5 V signals directly to Raspberry Pi GPIO or a 3.3 V ADS1115.
Review actual wiring BEFORE running a test.
"""
ADS_ADDRESS = 0x48
ADS_GAIN = 1           # +/-4.096 V; input still MUST remain in 0..3.3 V
MQ2_CHANNEL = 0        # ADS A0; 5 V AO must be safely divided
SHARP_CHANNEL = 1      # ADS A1; buffered/scaled 0..3.3 V only
FLAME_BCM = 17         # D0 must be limited to 3.3 V
# Sharp optical LED pulsing is NOT implemented here; needs verified drive circuit
# and deterministic acquisition, generally a faster ADC than ADS1115.
