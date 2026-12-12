# BCM numbering. All GPIO and ADC inputs must stay within 0..3.3 V.
ADS_ADDRESS = 0x48
ADS_GAIN = 1
MQ2_CHANNEL = 0
SHARP_CHANNEL = 1
DHT_BCM = 4
FLAME_BCM = 17
SHARP_LED_BCM = 18
DIVIDER_RATIO = 0.5  # 10k series + 10k to ground

# Actuator GPIOs (BCM); polarity of modules must be verified on hardware.
GREEN_LED_BCM = 22
YELLOW_LED_BCM = 23
RED_LED_BCM = 24
BLUE_LED_BCM = 26  # FAULT, physical pin 37
BUZZER_BCM = 25
RELAY_BCM = 27
FLAME_ACTIVE_HIGH = True  # confirmed by team during functional test

# Reserved status LED mapping for later output integration.
STATUS_LED_BCM = {
    'NORMAL': GREEN_LED_BCM,
    'WARNING': YELLOW_LED_BCM,
    'FIRE': RED_LED_BCM,
    'FAULT': BLUE_LED_BCM,
}
