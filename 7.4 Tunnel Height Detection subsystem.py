#Tunnel Height Detection subsystem.py
#Created by: Balaji Murugan
#Created date: 7/1/26
#Last modified date: 9/1/26
#File version: 1.0

from pymata4 import pymata4
import time


"""
Overheight Vehicle Detection System
----------------------------------
- Uses two ultrasonic sensors (US3 and US4)
- Confirms detection using both sensors
- Turns TL3 red if an object is closer than maxVehicleHeight minus tolerance
- Enables WL2 to flash warning LEDs using external 555 timer
- Prints filtered distance from moving average for both sensors
- Uses a tolerance to avoid false alarms due to small sensor noise
"""

# initialize board
board = pymata4.Pymata4()

# configuration
maxVehicleHeight = input("Enter maximum height (distance from sensor) in cm (default 40 cm): ")
if maxVehicleHeight == "":
    maxVehicleHeight = 40
else:
    maxVehicleHeight = int(maxVehicleHeight)

tolerance = 2  # cm tolerance for noise / measurement fluctuations

# ultrasonic sensor function
def setup_ultrasonic(trigger_pin, echo_pin):
    """Configure an ultrasonic sensor."""
    board.set_pin_mode_sonar(trigger_pin, echo_pin, timeout=5000)

def get_distance(trigger_pin):
    """Read distance from ultrasonic sensor. Returns cm or None if failed."""
    data = board.sonar_read(trigger_pin)
    if data:
        return data[0]
    return None

# main program
if __name__ == "_main_":

    # pin definitions
    TRIGGER1 = 6    #US3
    ECHO1    = 7    #US3
    TRIGGER2 = 8    #US4
    ECHO2    = 9    #US4
    WL2 = 10
    TL3_GREEN = 11
    TL3_RED   = 12

    # pin modes
    setup_ultrasonic(TRIGGER1, ECHO1)
    setup_ultrasonic(TRIGGER2, ECHO2)

    board.set_pin_mode_digital_output(WL2)
    board.set_pin_mode_digital_output(TL3_GREEN)
    board.set_pin_mode_digital_output(TL3_RED)

    # moving average
    us3_values = []
    us4_values = []
    moving_average_size = 5

    # initial state
    board.digital_write(TL3_GREEN, 1)
    board.digital_write(TL3_RED, 0)
    board.digital_write(WL2, 0)

    # loop
    try:
        while True:
            # Read sensors
            d1 = get_distance(TRIGGER1)
            time.sleep(0.02)  # prevent sonar interference
            d2 = get_distance(TRIGGER2)

            if d1 is not None and d2 is not None:
                # Add to moving average lists
                us3_values.append(d1)
                us4_values.append(d2)

                if len(us3_values) > moving_average_size:
                    us3_values.pop(0)
                if len(us4_values) > moving_average_size:
                    us4_values.pop(0)

                # Compute filtered distance (moving average)
                avg_d1 = sum(us3_values) / len(us3_values)
                avg_d2 = sum(us4_values) / len(us4_values)

                # Print filtered distance
                print(f"Filtered US3: {avg_d1:.1f} cm | Filtered US4: {avg_d2:.1f} cm")

                # Only trigger if both sensors detect overheight considering tolerance
                if avg_d1 < (maxVehicleHeight - tolerance) and avg_d2 < (maxVehicleHeight - tolerance):
                    # Overheight: flash WL2 and turn TL3 red
                    board.digital_write(TL3_GREEN, 0)
                    board.digital_write(TL3_RED, 1)
                    board.digital_write(WL2, 1)
                else:
                    # Normal: reset lights
                    board.digital_write(TL3_GREEN, 1)
                    board.digital_write(TL3_RED, 0)
                    board.digital_write(WL2, 0)

            else:
                board.digital_write(WL2, 0)
                print("Sensor read failed")

            time.sleep(0.05)

    except KeyboardInterrupt:
        print("\nUser had stopped the system.")
        board.digital_write(TL3_GREEN, 0)
        board.digital_write(TL3_RED, 0)
        board.digital_write(WL2, 0)
        time.sleep(0.2)
        board.shutdown()