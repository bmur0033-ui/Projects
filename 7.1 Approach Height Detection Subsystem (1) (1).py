"""
7.1 Approach Height Detection Subsystem
#Created by: WANGZHIHAORAN
#Created date: 1/1/26
#Last modified date: 8/1/26
#File version: 1.0
"""

# Import required libraries
import time
import threading
from datetime import datetime
from pymata4 import pymata4

# Arduino pin definitions (using lowerCamelCase for constants)
us1Trig = 2    # US1 trigger
us1Echo = 3    # US1 echo
us2Trig = 12   # US2 trigger
us2Echo = 13   # US2 echo

tl1Red = 4     # TL1 red light
tl1Yellow = 5  # TL1 yellow light
tl1Green = 6   # TL1 green light
tl2Red = 7     # TL2 red light
tl2Yellow = 8  # TL2 yellow light
tl2Green = 9   # TL2 green light

wl1Led1 = 10   # WL1 LED1
wl1Led2 = 11   # WL1 LED2

# 556 Buzzer control pins
buzzerLowFreqCtrl = 14   # A0 - Control low frequency 555 reset
buzzerHighFreqCtrl = 15  # A1 - Control high frequency 555 reset


class OverheightDetectionSystem:
    """
    Main class for overheight vehicle detection system.
    Controls ultrasonic sensors, traffic lights, warning lights, and buzzers.
    """
    
    def __init__(self):
        """Initialize the overheight detection system with default values."""
        self.board = None
        self.running = True
        self.heightLimitCm = 4
        
        # TL1 state machine
        self.tl1State = "GREEN"
        self.tl1YellowStartTime = 0
        self.tl1RedEndTime = 0
        
        # TL2 state
        self.tl2State = "GREEN"
        self.tl2RedEndTime = 0
        self.tl2BuzzerStartTime = 0
        
        # State tracking
        self.lastUs1DetectionTime = 0
        self.lastUs1DetectionHeight = 0
        self.vehicleCounter = 0
        
        # Buzzer state
        self.buzzerActive = False
        self.currentBuzzerFreq = "OFF"
        
        # WL1 warning light state
        self.wl1Active = False
        self.wl1FlashSpeed = 0.2
        self.wl1CurrentLed = 0
        self.lastWl1FlashTime = time.time()
        
        # Same vehicle judgment
        self.sameVehicleTimeWindow = 1.0
        self.sameVehicleHeightTolerance = 2.0
        
        # Cooldown time
        self.us1CooldownEnd = 0
        self.us2CooldownEnd = 0
        self.cooldownDuration = 2.0
    
    def get_configuration(self):
        """
        Get user configuration for the system.
        
        Prompts user for overheight limit and sets the system configuration.
        Uses default value if no valid input is provided.
        """
        print("=== Overheight Vehicle Detection System ===")
        
        try:
            userInput = input("Enter overheight limit (meters, default 4.0m, "
                               "press Enter to use default): ")
            
            if userInput.strip() == "":
                self.heightLimitCm = 4
                print(f"Using default overheight limit: 4.0 meters")
            else:
                heightLimitM = float(userInput)
                self.heightLimitCm = heightLimitM
                print(f"Overheight limit set to: {heightLimitM:.1f} meters")
                
        except ValueError:
            print("Invalid input, using default value 4.0 meters")
            self.heightLimitCm = 4
        
        print(f"Detection range: {self.heightLimitCm} cm to "
              f"{self.heightLimitCm + 10} cm")
    
    def setup_pins(self):
        """
        Initialize all pins on the Arduino board.
        
        Returns:
            bool: True if pin setup was successful, False otherwise
        """
        try:
            # Set ultrasonic sensor pins
            self.board.set_pin_mode_sonar(us1Trig, us1Echo)
            self.board.set_pin_mode_sonar(us2Trig, us2Echo)
            
            # Set traffic light pins
            self.board.set_pin_mode_digital_output(tl1Red)
            self.board.set_pin_mode_digital_output(tl1Yellow)
            self.board.set_pin_mode_digital_output(tl1Green)
            self.board.set_pin_mode_digital_output(tl2Red)
            self.board.set_pin_mode_digital_output(tl2Yellow)
            self.board.set_pin_mode_digital_output(tl2Green)
            
            # Set WL1 warning light pins
            self.board.set_pin_mode_digital_output(wl1Led1)
            self.board.set_pin_mode_digital_output(wl1Led2)
            
            # Set buzzer control pins
            self.board.set_pin_mode_digital_output(buzzerLowFreqCtrl)
            self.board.set_pin_mode_digital_output(buzzerHighFreqCtrl)
            
            # Initialize all lights to off state
            self.board.digital_write(tl1Red, 1)
            self.board.digital_write(tl1Yellow, 1)
            self.board.digital_write(tl1Green, 1)
            self.board.digital_write(tl2Red, 1)
            self.board.digital_write(tl2Yellow, 1)
            self.board.digital_write(tl2Green, 1)
            self.board.digital_write(wl1Led1, 1)
            self.board.digital_write(wl1Led2, 1)
            
            # Initialize buzzer off
            self.board.digital_write(buzzerLowFreqCtrl, 0)
            self.board.digital_write(buzzerHighFreqCtrl, 0)
            
            # Set initial state
            time.sleep(0.1)
            self.set_light_direct("TL1", "GREEN")
            self.set_light_direct("TL2", "GREEN")
            
            return True
        except Exception as e:
            print(f"Error setting up pins: {e}")
            return False
    
    def set_light_direct(self, lightName, color):
        """
        Set traffic light color directly.
        
        Args:
            lightName (str): Name of the light (TL1 or TL2)
            color (str): Color to set (RED, YELLOW, or GREEN)
        """
        if lightName == "TL1":
            redPin = tl1Red
            yellowPin = tl1Yellow
            greenPin = tl1Green
            self.tl1State = color
        else:
            redPin = tl2Red
            yellowPin = tl2Yellow
            greenPin = tl2Green
            self.tl2State = color
            
            if color == "RED" and self.tl2BuzzerStartTime == 0:
                self.tl2BuzzerStartTime = time.time()
            elif color == "GREEN":
                self.tl2BuzzerStartTime = 0
        
        # Turn off all colors of this light
        self.board.digital_write(redPin, 1)
        self.board.digital_write(yellowPin, 1)
        self.board.digital_write(greenPin, 1)
        
        time.sleep(0.01)
        
        # Turn on specified color light
        if color == "RED":
            self.board.digital_write(redPin, 0)
            if lightName == "TL1":
                self.tl1RedEndTime = time.time() + 30
            else:
                self.tl2RedEndTime = time.time() + 30
        elif color == "YELLOW":
            self.board.digital_write(yellowPin, 0)
        elif color == "GREEN":
            self.board.digital_write(greenPin, 0)
            if lightName == "TL1":
                self.tl1RedEndTime = 0
            else:
                self.tl2RedEndTime = 0
        
        # Update WL1 state
        self.update_wl1_state()
    
    def update_tl1_state(self):
        """Update TL1 state machine."""
        currentTime = time.time()
        
        if self.tl1State == "YELLOW":
            # Yellow light state: check if 1 second has passed
            if currentTime - self.tl1YellowStartTime >= 1.0:
                # Yellow light ends after 1 second, turn red for 30 seconds
                self.set_light_direct("TL1", "RED")
                self.tl1RedEndTime = currentTime + 30
        
        elif self.tl1State == "RED":
            # Red light state: check if should end
            if currentTime >= self.tl1RedEndTime:
                # Red light ends after 30 seconds, turn green
                self.set_light_direct("TL1", "GREEN")
    
    def start_tl1_sequence(self):
        """
        Start TL1 sequence.
        
        Immediately turn yellow for 1 second, then red for 30 seconds.
        """
        # Regardless of current state, immediately start yellow light for 1 second
        self.set_light_direct("TL1", "YELLOW")
        self.tl1YellowStartTime = time.time()
    
    def refresh_red_lights(self):
        """Refresh TL1 and TL2 red light duration."""
        currentTime = time.time()
        
        if self.tl1State == "RED" and currentTime < self.tl1RedEndTime:
            self.tl1RedEndTime = currentTime + 30
        
        if self.tl2State == "RED" and currentTime < self.tl2RedEndTime:
            self.tl2RedEndTime = currentTime + 30
    
    def update_wl1_state(self):
        """Update WL1 warning light state based on traffic light states."""
        self.wl1Active = (self.tl1State != "GREEN") or (self.tl2State != "GREEN")
        
        if not self.wl1Active:
            self.board.digital_write(wl1Led1, 1)
            self.board.digital_write(wl1Led2, 1)
            self.wl1CurrentLed = 0
    
    def control_wl1(self):
        """Control WL1 warning light flashing pattern."""
        if not self.wl1Active:
            return
        
        currentTime = time.time()
        
        if currentTime - self.lastWl1FlashTime >= self.wl1FlashSpeed:
            self.lastWl1FlashTime = currentTime
            
            # Turn off all WL1 LEDs
            self.board.digital_write(wl1Led1, 1)
            self.board.digital_write(wl1Led2, 1)
            
            # Light up current LED
            if self.wl1CurrentLed == 0:
                self.board.digital_write(wl1Led1, 0)
                self.wl1CurrentLed = 1
            else:
                self.board.digital_write(wl1Led2, 0)
                self.wl1CurrentLed = 0
    
    def start_buzzer_low(self):
        """Start low frequency buzzer."""
        if self.currentBuzzerFreq != "LOW":
            self.board.digital_write(buzzerHighFreqCtrl, 0)
            time.sleep(0.01)
            self.board.digital_write(buzzerLowFreqCtrl, 1)
            self.buzzerActive = True
            self.currentBuzzerFreq = "LOW"
    
    def start_buzzer_high(self):
        """Start high frequency buzzer."""
        if self.currentBuzzerFreq != "HIGH":
            self.board.digital_write(buzzerLowFreqCtrl, 0)
            time.sleep(0.01)
            self.board.digital_write(buzzerHighFreqCtrl, 1)
            self.buzzerActive = True
            self.currentBuzzerFreq = "HIGH"
    
    def stop_buzzer(self):
        """Stop buzzer."""
        if self.buzzerActive:
            self.board.digital_write(buzzerLowFreqCtrl, 0)
            self.board.digital_write(buzzerHighFreqCtrl, 0)
            self.buzzerActive = False
            self.currentBuzzerFreq = "OFF"
    
    def update_buzzer_state(self):
        """Update buzzer state based on traffic light conditions."""
        # Check if any red light is on
        hasRedLight = (self.tl1State == "RED") or (self.tl2State == "RED")
        
        if hasRedLight:
            # Check if TL2 buzzer timer exceeds 30 seconds
            if self.tl2BuzzerStartTime > 0:
                currentTime = time.time()
                buzzerDuration = currentTime - self.tl2BuzzerStartTime
                
                if buzzerDuration >= 30:
                    self.start_buzzer_high()
                else:
                    self.start_buzzer_low()
            else:
                self.start_buzzer_low()
        else:
            self.stop_buzzer()
    
    def read_sensor(self, sensorNum):
        """
        Read ultrasonic sensor distance.
        
        Args:
            sensorNum (int): Sensor number (1 or 2)
            
        Returns:
            float or None: Distance in cm if successful, None otherwise
        """
        try:
            if sensorNum == 1:
                data = self.board.sonar_read(us1Trig)
            else:
                data = self.board.sonar_read(us2Trig)
            
            if data and len(data) > 0:
                distanceCm = data[0]
                if 0 < distanceCm < 100:
                    return distanceCm
        except Exception:
            pass
        
        return None
    
    def is_overheight_vehicle(self, distanceCm):
        """
        Check if distance is in overheight detection range.
        
        Args:
            distanceCm (float): Distance measured by ultrasonic sensor
            
        Returns:
            bool: True if distance is in overheight range, False otherwise
        """
        return (self.heightLimitCm <= distanceCm <= 
                (self.heightLimitCm + 10))
    
    def is_same_vehicle(self, us2Height):
        """
        Determine if US2 detection is the same vehicle as previous US1 detection.
        
        Args:
            us2Height (float): Height detected by US2 sensor
            
        Returns:
            bool: True if same vehicle, False otherwise
        """
        if self.lastUs1DetectionTime == 0:
            return False
        
        timeDiff = time.time() - self.lastUs1DetectionTime
        heightDiff = abs(us2Height - self.lastUs1DetectionHeight)
        
        return (timeDiff <= self.sameVehicleTimeWindow and 
                heightDiff <= self.sameVehicleHeightTolerance)
    
    def execute_tl2_sequence(self):
        """Execute TL2 traffic light sequence in a separate thread."""
        def run_sequence():
            # If not currently green, turn green first before starting sequence
            if self.tl2State != "GREEN":
                self.set_light_direct("TL2", "GREEN")
                time.sleep(1)
            
            # Yellow light for 1 second
            self.set_light_direct("TL2", "YELLOW")
            time.sleep(1)
            
            # Red light for 30 seconds
            self.set_light_direct("TL2", "RED")
            
            # Wait until red light end time
            while time.time() < self.tl2RedEndTime and self.running:
                time.sleep(0.5)
            
            # Restore green light
            if self.running:
                self.set_light_direct("TL2", "GREEN")
        
        thread = threading.Thread(target=run_sequence)
        thread.daemon = True
        thread.start()
    
    def handle_us1_detection(self, distanceCm):
        """
        Handle US1 detection event.
        
        Args:
            distanceCm (float): Distance measured by US1 sensor
        """
        currentTime = time.time()
        
        # Check if in cooldown period
        if currentTime < self.us1CooldownEnd:
            return
        
        # Set cooldown time
        self.us1CooldownEnd = currentTime + self.cooldownDuration
        
        # Record detection information
        self.lastUs1DetectionTime = currentTime
        self.lastUs1DetectionHeight = distanceCm
        self.vehicleCounter += 1
        
        # Get current time
        currentTimeDt = datetime.now()
        timeStr = currentTimeDt.strftime("%Y-%m-%d %H:%M:%S")
        
        # Vehicle report (only US1 prints)
        print(f"[Vehicle {self.vehicleCounter}] US1 detected overheight vehicle! "
              f"Time: {timeStr}, Height: {distanceCm:.1f} cm")
        
        # Start TL1 sequence (state machine method)
        self.start_tl1_sequence()
    
    def handle_us2_detection(self, distanceCm):
        """
        Handle US2 detection event.
        
        Args:
            distanceCm (float): Distance measured by US2 sensor
        """
        currentTime = time.time()
        
        # Check if in cooldown period
        if currentTime < self.us2CooldownEnd:
            return
        
        # Set cooldown time
        self.us2CooldownEnd = currentTime + self.cooldownDuration
        
        # Refresh red light duration (both TL1 and TL2)
        self.refresh_red_lights()
        
        # Determine if it's the same vehicle as US1 detection
        sameVehicle = self.is_same_vehicle(distanceCm)
        
        if sameVehicle:
            # If same vehicle, only control TL2
            if self.tl2State != "RED":
                self.execute_tl2_sequence()
        else:
            # If not the same vehicle
            # For TL1: if TL1 is green, start sequence; if TL1 is red, only refresh time
            if self.tl1State == "GREEN":
                self.start_tl1_sequence()
            # Note: if TL1 is yellow or red, refresh_red_lights already handled
            
            # For TL2: if TL2 is not red, start sequence
            if self.tl2State != "RED":
                self.execute_tl2_sequence()
    
    def run(self):
        """Run main program loop."""
        # Get user configuration
        self.get_configuration()
        
        # Connect to Arduino
        try:
            self.board = pymata4.Pymata4()
            print("Arduino connection successful")
        except Exception as e:
            print(f"Arduino connection failed: {e}")
            return
        
        # Initialize pins
        if not self.setup_pins():
            print("Pin initialization failed, program exiting")
            return
        
        # Wait for hardware stabilization
        time.sleep(2)
        
        print("System starting...")
        print("Press Ctrl+C to stop program")
        
        try:
            while self.running:
                # Control WL1 warning light
                self.control_wl1()
                
                # Update TL1 state machine
                self.update_tl1_state()
                
                # Update buzzer state
                self.update_buzzer_state()
                
                # Read US1 sensor
                us1Distance = self.read_sensor(1)
                if us1Distance is not None:
                    if self.is_overheight_vehicle(us1Distance):
                        self.handle_us1_detection(us1Distance)
                
                # Read US2 sensor
                us2Distance = self.read_sensor(2)
                if us2Distance is not None:
                    if self.is_overheight_vehicle(us2Distance):
                        self.handle_us2_detection(us2Distance)
                
                time.sleep(0.1)
                
        except KeyboardInterrupt:
            print("\nProgram interrupted by user")
        except Exception as e:
            print(f"\nRuntime error: {e}")
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Clean up resources and shutdown system safely."""
        self.running = False
        
        # Turn off all LEDs
        ledPins = [tl1Red, tl1Yellow, tl1Green,
                   tl2Red, tl2Yellow, tl2Green,
                   wl1Led1, wl1Led2]
        
        for pin in ledPins:
            try:
                self.board.digital_write(pin, 1)
            except:
                pass
        
        # Turn off buzzer
        try:
            self.stop_buzzer()
        except:
            pass
        
        # Disconnect
        try:
            self.board.shutdown()
            print("Program ended, disconnected")
        except:
            pass


# Main program
if __name__ == "__main__":
    system = OverheightDetectionSystem()
    system.run()