#Over-height exit detection subsystem.py
#Created by: Ooi Kerk Way
#Created date: 7/1/26
#Last modified date: 9/1/25
#File version: 1.0

from pymata4 import pymata4
import time
from collections import deque

#initializing the board
board = pymata4.Pymata4()

#define each pins
trigPin = 10
echoPin = 11

ledRed = 8
ledYellow = 9
ledGreen = 7     # Arduino pin controls steady green directly
astaReset = 6    # Astable 556 flashes green LED

flood1 = 4
flood2 = 5

ldrPin = 0             # Analog A0

#set modes for pins
board.set_pin_mode_sonar(trigPin, echoPin)

board.set_pin_mode_digital_output(ledRed)
board.set_pin_mode_digital_output(ledYellow)
board.set_pin_mode_digital_output(ledGreen)
board.set_pin_mode_digital_output(astaReset)
board.set_pin_mode_digital_output(flood1)
board.set_pin_mode_digital_output(flood2)
board.set_pin_mode_analog_input(ldrPin)

#make constants
dayGreenTime = 5      # seconds
nightGreenTime = 10
yellowTime = 3

overheightThreshold = 4    # cm
ldrThreshold = 500         # below = night

movingAvgSize = 3          # moving average window
readInterval = 0.5         # 200 ms between readings

#initial states
board.digital_write(ledRed, 1)
board.digital_write(ledYellow, 0)
board.digital_write(ledGreen, 0)    
board.digital_write(astaReset, 0)    
board.digital_write(flood1, 0)
board.digital_write(flood2, 0)

# ldr 
def is_night():
    """
    Reads the LDR sensor and determines if it is night.

    Returns:
        bool: True if light level is below threshold (night), False otherwise.
    """
    ldrValue, _ = board.analog_read(ldrPin)
    if ldrValue is None:
        return False
    return ldrValue < ldrThreshold

# Moving average filter for ultrasonic
distanceWindow = deque(maxlen=movingAvgSize)

def smooth_distance(rawDistance):
    """
    Smooths ultrasonic distance readings using a moving average filter.

    Args:
        rawDistance (tuple): Raw sonar distance reading.

    Returns:
        float or None: Smoothed distance value.
    """
    if rawDistance:
        distanceWindow.append(rawDistance[0])
    if len(distanceWindow) == 0:
        return None
    return sum(distanceWindow) / len(distanceWindow)

#main function
try:
    while True:
        rawDistance = board.sonar_read(trigPin)
        dist = smooth_distance(rawDistance)

        night = is_night()  # LDR-based night detection

        if dist is not None:
            print(f"Distance: {dist:.2f} cm | Night: {night}")

        baseGreenTime = nightGreenTime if night else dayGreenTime

        #when vecicle is detected
        if dist is not None and dist < overheightThreshold:

            # RED and YELLOW OFF
            board.digital_write(ledRed, 0)
            board.digital_write(ledYellow, 0)

            # Floodlights (night only)
            if night:
                board.digital_write(flood1, 1)
                board.digital_write(flood2, 1)
            else:
                board.digital_write(flood1, 0)
                board.digital_write(flood2, 0)

            # Steady green 
            board.digital_write(ledGreen, 1)
            steadyEnd = time.time() + baseGreenTime
            while time.time() < steadyEnd:
                rawDistance = board.sonar_read(trigPin)
                dist = smooth_distance(rawDistance)
                if dist is not None:
                    print(f"Steady Green | Distance: {dist:.2f} cm | Night: {night}")
                time.sleep(readInterval)

            # Turn off steady green before flashing
            board.digital_write(ledGreen, 0)

            # Flashing green
            rawDistance = board.sonar_read(trigPin)
            dist = smooth_distance(rawDistance)
            while dist is not None and dist < overheightThreshold:
                board.digital_write(astaReset, 1)  # enable flashing
                rawDistance = board.sonar_read(trigPin)
                dist = smooth_distance(rawDistance)
                if dist is not None:
                    print(f"Flashing Green | Distance: {dist:.2f} cm | Night: {night}")
                time.sleep(readInterval)
            board.digital_write(astaReset, 0)  # stop flashing

            # Yellow to red sequence
            board.digital_write(ledYellow, 1)
            time.sleep(yellowTime)
            board.digital_write(ledYellow, 0)
            board.digital_write(ledRed, 1)

            # Floodlights OFF
            board.digital_write(flood1, 0)
            board.digital_write(flood2, 0)

        # When no vehicle is detected
        else:
            # Keep default state
            board.digital_write(ledRed, 1)
            board.digital_write(ledYellow, 0)
            board.digital_write(ledGreen, 0)
            board.digital_write(astaReset, 0)
            board.digital_write(flood1, 0)
            board.digital_write(flood2, 0)

        time.sleep(readInterval)

except KeyboardInterrupt:
    print("Program ending")

finally:
    board.shutdown()
