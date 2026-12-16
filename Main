from machine import Pin, ADC, I2C, PWM
import dht
import time

# Pump Output
PUMP_OUTPUT_ENABLED = True  # False: PRINT pump actions only. No water delivered.
# Enable real output only after checking wiring and motor-spike protection.
# A software timeout does NOT provide electrical flyback protection.

# Soil calibration
SOIL_DRY_RAW = 50000
SOIL_WET_RAW = 20000
# These percentages are relative calibration, NOT actual soil water content.

# Light calibration
LIGHT_DARK_RAW = 0
LIGHT_PEAK_RAW = 3000
LIGHT_REFERENCES_TEMPORARY = True  # Informational notice, not a warning fault.
# Replace BOTH references using this program's fixed sensor settings:
# gain 1/8, integration 25 ms. Do not use 65535 as a peak reference.
# 0-3000 is a convenient test scale, NOT verified outdoor calibration.

# Soil decisions
SOIL_START_PERCENT = 25       # Start only BELOW this percentage.
SOIL_TARGET_PERCENT = 60      # Wet target: AT OR ABOVE this percentage.
CONFIRM_READINGS = 10         # Required consecutive readings.
CONFIRM_WINDOW = 30           # Maximum readings per confirmation assessment.
ADC_SAMPLES_PER_READING = 10  # Average this many ADC samples per reading.
SOIL_SAMPLE_INTERVAL_MS = 100 # Approximately 0.1 s between averaged readings.

# Watering times / dose limit
SOIL_CHECK_SECONDS = 2 * 60 * 60   # 2 hours between eligible routine checks.
PUMP_DOSE_SECONDS = 20           # Maximum per dose; may stop EARLIER.
SOAK_SECONDS = 30 * 60            # 30 minutes after EACH dose.
MAX_DOSES = 3                     # Interrupted/early-stopped doses count.
WATER_LOCKOUT_SECONDS = 24 * 60 * 60  # 24 h from POST-SOAK wet confirmation.
PUMP_FLOW_ML_PER_MIN = 60          # Display estimate only; not feedback.
# At this measured flow, a FULL 100-second dose is approximately 100 mL.

# Temperature and shade
SHADE_CLOSE_F = 86       # Close when temperature >=86 AND light >=80%.
SHADE_EMERGENCY_F = 95   # Close regardless of light; overrides reopening.
SHADE_OPEN_F = 81        # Below 95 F, reopen at <=81 F OR light <70%.
SHADE_LIGHT_CURVE = (
    (50, 20),
    (60, 40),
    (70, 60),
    (80, 100),
)
ENVIRONMENT_INTERVAL_SECONDS =  60  # Normal temperature/light reads: 1 min.
SENSOR_RETRY_SECONDS = 60          # Retry failed sensors: 1 min.

# Servo
SERVO_OPEN_US = 1500
SERVO_CLOSED_US = 2350
STARTUP_SHADE_CLOSED = False
SERVO_STEP_US = 4
SERVO_STEP_INTERVAL_MS = 20
SERVO_SETTLE_MS = 500         # Hold pulses briefly after each normal movement.
SERVO_STARTUP_HOLD_MS = 1000  # Unknown starting angle: command CLOSED directly.
# Startup movement may be abrupt: there is no position-feedback sensor.
# Pulses stop afterward. The mechanism MUST hold without those pulses.

# Estimated sunlight
SUNLIGHT_MIN_PERCENT = 50
SUNLIGHT_TARGET_HOURS = 6
SUNLIGHT_PERIOD_SECONDS = 24 * 60 * 60
# Counts only with valid light >=50% and canopy commanded/settled OPEN.
# Uses the last sampled light level between scheduled reads; estimate only.

# Startup
STARTUP_STABILIZE_SECONDS = 5
LED_HALF_PERIOD_MS = 500       # 0.5 s ON, 0.5 s OFF while warning is active.
STATUS_INTERVAL_SECONDS = 10   # Console only; does NOT trigger sensor reads.
LOOP_SLEEP_MS = 10

# Wiring: GPIO numbers
PUMP_GPIO = 16       # XY-MOS TRIG/PWM; active HIGH.
SERVO_GPIO = 14
SOIL_GPIO = 26       # ADC0, physical pin 31.
DHT_GPIO = 17        # DHT11 DATA, physical pin 22.
SDA_GPIO = 0         # VEML7700 SDA, physical pin 1.
SCL_GPIO = 1         # VEML7700 SCL, physical pin 2.
LED_GPIO = 25        # Original Raspberry Pi Pico onboard LED (not Pico W).
I2C_FREQUENCY = 100000
LIGHT_ADDRESS = 0x10


def percent_between(value, low, high):
    return max(0.0, min(100.0, 100.0 * (value - low) / (high - low)))

def shade_for_light(light_percent):
    if light_percent < SHADE_LIGHT_CURVE[0][0]:
        return 0.0
    for index in range(1, len(SHADE_LIGHT_CURVE)):
        light0, shade0 = SHADE_LIGHT_CURVE[index - 1]
        light1, shade1 = SHADE_LIGHT_CURVE[index]
        if light_percent <= light1:
            fraction = (light_percent - light0) / (light1 - light0)
            return shade0 + fraction * (shade1 - shade0)
    return float(SHADE_LIGHT_CURVE[-1][1])

def shade_to_pulse(shade_percent):
    fraction = max(0.0, min(100.0, shade_percent)) / 100
    return int(round(SERVO_OPEN_US + fraction * (SERVO_CLOSED_US - SERVO_OPEN_US)))

def validate_settings():
    if not (0 < SOIL_WET_RAW < SOIL_DRY_RAW < 65535):
        raise ValueError("Soil calibration must satisfy 0 < WET < DRY < 65535")
    if not (0 <= LIGHT_DARK_RAW < LIGHT_PEAK_RAW < 65535):
        raise ValueError("Light calibration must satisfy 0 <= DARK < PEAK < 65535")
    if not (0 <= SOIL_START_PERCENT < SOIL_TARGET_PERCENT <= 100):
        raise ValueError("Require 0 <= soil START < TARGET <= 100")
    if not (SHADE_OPEN_F < SHADE_CLOSE_F < SHADE_EMERGENCY_F):
        raise ValueError("Temperature thresholds must be OPEN < CLOSE < EMERGENCY")
    if len(SHADE_LIGHT_CURVE) < 2:
        raise ValueError("Shade light curve needs at least two points")
    previous_light = -1
    previous_shade = -1
    for light, shade in SHADE_LIGHT_CURVE:
        if not (0 <= light <= 100 and 0 <= shade <= 100):
            raise ValueError("Shade curve points must be within 0-100 percent")
        if light <= previous_light or shade < previous_shade:
            raise ValueError("Curve light points must increase; shade must not decrease")
        previous_light, previous_shade = light, shade
    if not (0 <= SUNLIGHT_MIN_PERCENT <= 100):
        raise ValueError("Sunlight threshold must be within 0-100")
    if CONFIRM_READINGS < 1 or CONFIRM_WINDOW < CONFIRM_READINGS:
        raise ValueError("Confirmation window must fit the required streak")
    if not all(isinstance(v, int) for v in (
        CONFIRM_READINGS, CONFIRM_WINDOW, ADC_SAMPLES_PER_READING,
        MAX_DOSES, SERVO_STEP_US, SERVO_STEP_INTERVAL_MS
    )):
        raise ValueError("Counts and servo step settings must be whole numbers")
    if not all(v > 0 for v in (
        ADC_SAMPLES_PER_READING, SOIL_SAMPLE_INTERVAL_MS,
        SOIL_CHECK_SECONDS, PUMP_DOSE_SECONDS, SOAK_SECONDS, MAX_DOSES,
        WATER_LOCKOUT_SECONDS, ENVIRONMENT_INTERVAL_SECONDS,
        SENSOR_RETRY_SECONDS, SERVO_STEP_US, SERVO_STEP_INTERVAL_MS,
        SERVO_SETTLE_MS, SERVO_STARTUP_HOLD_MS, SUNLIGHT_PERIOD_SECONDS,
        LED_HALF_PERIOD_MS, STATUS_INTERVAL_SECONDS, LOOP_SLEEP_MS
    )):
        raise ValueError("Timing, sample counts and dose limits must be positive")
    if STARTUP_STABILIZE_SECONDS < 0 or SUNLIGHT_TARGET_HOURS < 0:
        raise ValueError("Startup wait and sunlight target cannot be negative")
    if not all(500 <= v <= 2500 for v in (SERVO_OPEN_US, SERVO_CLOSED_US)):
        raise ValueError("Servo endpoints outside the configured 500-2500 us guard")


class PlantPot:
    def __init__(self, pump):
        self.pump = pump
        self.pump.value(0)
        self.led = Pin(LED_GPIO, Pin.OUT, value=0)
        self.servo = PWM(Pin(SERVO_GPIO))
        self.servo.freq(50)
        self.servo.duty_u16(0)
        self.soil_adc = ADC(Pin(SOIL_GPIO))
        self.temperature_sensor = dht.DHT11(Pin(DHT_GPIO))
        self.i2c = I2C(0, sda=Pin(SDA_GPIO), scl=Pin(SCL_GPIO),
                       freq=I2C_FREQUENCY)

        # Accumulating short tick differences avoids keeping an old wrapping
        # tick reference for weeks. All deadlines below use this elapsed clock.
        self.last_tick = time.ticks_ms()
        self.now = 0
        self.startup_done = False
        self.config_error = None
        try:
            validate_settings()
        except (ValueError, TypeError) as error:
            self.config_error = str(error)

        self.temp_f = None
        self.light_raw = None
        self.light_percent = None
        self.soil_raw = None
        self.soil_percent = None
        self.temp_ok = False
        self.light_ok = False
        self.temp_checked = False
        self.light_checked = False
        self.soil_ok = False
        self.next_temp = 0
        self.next_light = 0
        self.next_soil_retry = 0
        self.last_soil_time = -1000000
        self.light_initialized = False

        self.desired_shade_percent = 100.0 if STARTUP_SHADE_CLOSED else 0.0
        self.shade_percent = None  # Last completed command, NOT measured position.
        self.servo_target = None
        self.servo_target_percent = None
        self.servo_us = None
        self.servo_next_step = 0
        self.servo_release_at = None

        self.state = "IDLE"
        self.doses = 0
        self.watering_fault = False
        self.next_soil_check = 0
        self.soak_until = 0
        self.lockout_until = 0
        self.sample_due = 0
        self.sample_count = 0
        self.low_count = 0
        self.high_count = 0
        self.pump_started = 0
        self.ready_kind = "dry"
        self.ready_reconfirm = False

        self.sun_period_elapsed = 0
        self.sunlight_ms = 0
        self.sun_counting = False
        self.next_status = 0

        print("\nPLANT POT MAIN -- REAL OPERATING TIMERS")
        print("PHYSICAL PUMP:", "ENABLED" if PUMP_OUTPUT_ENABLED else "DISABLED / DRY RUN")
        print("A dry run does not simulate soil becoming wetter.")
        if LIGHT_REFERENCES_TEMPORARY:
            print("TEMPORARY light references:", LIGHT_DARK_RAW, LIGHT_PEAK_RAW)
        if self.config_error:
            print("CONFIGURATION ERROR:", self.config_error)
        else:
            self.start_servo(self.desired_shade_percent)
        print("Restart resets dose history, lockout and sunlight totals.")

    def log(self, message):
        print("[", round(self.now / 1000, 1), "s ]", message)

    def environment_ok(self):
        return self.temp_ok and self.light_ok and self.config_error is None

    def all_sensors_ok(self):
        return self.environment_ok() and self.soil_ok

    def servo_busy(self):
        return self.servo_target is not None

    def set_pulse(self, pulse_us):
        self.servo.duty_u16(int(pulse_us * 65535 / 20000))

    def shade_at_request(self):
        return (self.shade_percent is not None and not self.servo_busy()
                and self.servo_us == shade_to_pulse(self.desired_shade_percent))

    def more_shade_requested(self):
        return (self.shade_percent is not None and not self.shade_at_request()
                and self.desired_shade_percent > self.shade_percent)

    def start_servo(self, shade_percent):
        # Call only while the pump's commanded dose is stopped.
        self.pump.value(0)
        self.servo_target_percent = max(0.0, min(100.0, shade_percent))
        self.servo_target = shade_to_pulse(self.servo_target_percent)
        self.log("SHADE moving to " + str(round(self.servo_target_percent, 1)) + "% closed")
        if self.servo_us is None:
            self.servo_us = self.servo_target
            self.set_pulse(self.servo_us)
            self.servo_release_at = self.now + SERVO_STARTUP_HOLD_MS
        else:
            self.set_pulse(self.servo_us)
            self.servo_release_at = None
            self.servo_next_step = self.now + SERVO_STEP_INTERVAL_MS

    def service_servo(self):
        if not self.servo_busy():
            if self.state != "PUMPING" and not self.shade_at_request():
                self.start_servo(self.desired_shade_percent)
            return
        if self.servo_release_at is not None:
            if self.now >= self.servo_release_at:
                self.servo.duty_u16(0)
                self.shade_percent = self.servo_target_percent
                self.servo_target = None
                self.servo_target_percent = None
                self.servo_release_at = None
                self.log("SHADE settled at " + str(round(self.shade_percent, 1))
                         + "% closed; pulses OFF")
            return
        if self.now >= self.servo_next_step:
            if self.servo_us < self.servo_target:
                self.servo_us = min(self.servo_us + SERVO_STEP_US, self.servo_target)
            else:
                self.servo_us = max(self.servo_us - SERVO_STEP_US, self.servo_target)
            self.set_pulse(self.servo_us)
            self.servo_next_step = self.now + SERVO_STEP_INTERVAL_MS
            if self.servo_us == self.servo_target:
                self.servo_release_at = self.now + SERVO_SETTLE_MS

    def service_environment(self):
        # Separate operations: temperature, then light. Never parallel reads.
        if self.now >= self.next_temp:
            self.temp_checked = True 
            try:
                self.temperature_sensor.measure()
                temp_c = self.temperature_sensor.temperature()
                if not (0 <= temp_c <= 50):
                    raise ValueError("DHT11 temperature outside expected 0-50 C range")
                self.temp_f = temp_c * 9 / 5 + 32
                self.temp_ok = True
                self.next_temp = self.now + ENVIRONMENT_INTERVAL_SECONDS * 1000
            except (OSError, ValueError) as error:
                self.temp_ok = False
                self.next_temp = self.now + SENSOR_RETRY_SECONDS * 1000
                self.log("TEMPERATURE ERROR: " + str(error))

        if self.now >= self.next_light:
            try:
                if not self.light_initialized:
                    # Low sensitivity: gain 1/8, integration 25 ms, ALS enabled.
                    self.i2c.writeto_mem(LIGHT_ADDRESS, 0x00, b"\x00\x13")
                    self.i2c.writeto_mem(LIGHT_ADDRESS, 0x03, b"\x00\x00")
                    self.light_initialized = True
                    self.next_light = self.now + 100  # First conversion wait.
                else:
                    self.light_checked = True
                    data = self.i2c.readfrom_mem(LIGHT_ADDRESS, 0x04, 2)
                    raw = data[0] | (data[1] << 8)
                    if raw == 65535:
                        raise ValueError("VEML7700 saturated; reading unusable")
                    self.light_raw = raw
                    self.light_percent = percent_between(raw, LIGHT_DARK_RAW, LIGHT_PEAK_RAW)
                    self.light_ok = True
                    self.next_light = self.now + ENVIRONMENT_INTERVAL_SECONDS * 1000
            except (OSError, ValueError) as error:
                self.light_checked = True
                self.light_ok = False
                self.light_initialized = False
                self.next_light = self.now + SENSOR_RETRY_SECONDS * 1000
                self.log("LIGHT ERROR: " + str(error))

        if ((self.temp_checked and not self.temp_ok)
                or (self.light_checked and not self.light_ok)):
            # A real sensor failure still requests safe closure.
            self.desired_shade_percent = 100.0
        elif self.temp_ok and self.temp_f >= SHADE_EMERGENCY_F:
            self.desired_shade_percent = 100.0
        elif not (self.temp_checked and self.light_checked):
            return
        elif self.temp_f <= SHADE_OPEN_F or self.light_percent < SHADE_LIGHT_CURVE[0][0]:
            self.desired_shade_percent = 0.0
        elif self.temp_f >= SHADE_CLOSE_F:
            self.desired_shade_percent = shade_for_light(self.light_percent)
        # Between thresholds: retain the previous request.

    def read_soil(self):
        try:
            total = 0
            for _ in range(ADC_SAMPLES_PER_READING):
                sample = self.soil_adc.read_u16()
                if not (0 <= sample <= 65535):
                    raise ValueError("ADC result outside valid range")
                total += sample
            raw = total // ADC_SAMPLES_PER_READING
            if raw == 0 or raw == 65535:
                raise ValueError("Soil ADC at a supply rail; inspect wiring")
            self.soil_raw = raw
            self.soil_percent = 100.0 - percent_between(raw, SOIL_WET_RAW, SOIL_DRY_RAW)
            self.soil_ok = True
            self.last_soil_time = self.now
            return self.soil_percent
        except (OSError, ValueError) as error:
            self.soil_ok = False
            self.soil_percent = None
            self.low_count = 0
            self.high_count = 0
            self.next_soil_retry = self.now + SENSOR_RETRY_SECONDS * 1000
            self.ready_reconfirm = True
            self.log("SOIL ERROR: " + str(error))
            return None

    def begin_confirmation(self, kind):
        self.state = "DRY_CONFIRM" if kind == "dry" else "ASSESS"
        self.sample_count = 0
        self.low_count = 0
        self.high_count = 0
        self.sample_due = self.now
        self.log("SOIL confirmation: " + kind)

    def ready_for_dose(self, kind):
        self.state = "READY"
        self.ready_kind = kind
        self.ready_reconfirm = False

    def start_dose(self):
        self.doses += 1
        self.state = "PUMPING"
        self.pump_started = self.now
        self.sample_due = self.now
        self.high_count = 0
        self.servo.duty_u16(0)
        self.pump.value(1 if PUMP_OUTPUT_ENABLED else 0)
        self.log(("PUMP ON" if PUMP_OUTPUT_ENABLED else "DRY RUN: would turn pump ON")
                 + " | dose " + str(self.doses) + "/" + str(MAX_DOSES))

    def stop_dose(self, reason):
        self.pump.value(0)
        seconds = (self.now - self.pump_started) / 1000
        estimate_ml = seconds * PUMP_FLOW_ML_PER_MIN / 60
        self.log("PUMP OFF: " + reason + " | " + str(round(seconds, 1))
                 + " s | " + str(round(estimate_ml, 1))
                 + " mL estimated" + (" (NOT delivered: dry run)" if not PUMP_OUTPUT_ENABLED else ""))
        self.state = "SOAK"
        self.soak_until = self.now + SOAK_SECONDS * 1000
        self.low_count = 0
        self.high_count = 0
        self.log("SOAK: pump OFF for " + str(SOAK_SECONDS) + " seconds")

    def watering_failure(self):
        self.pump.value(0)
        self.watering_fault = True
        self.state = "FAULT"
        self.log("WATERING WARNING: final wet target not confirmed after "
                 + str(MAX_DOSES) + " doses. Inspect before restarting.")

    def watering_success(self):
        self.pump.value(0)
        self.state = "LOCKOUT"
        self.lockout_until = self.now + WATER_LOCKOUT_SECONDS * 1000
        self.log("POST-SOAK wet target confirmed. 24-hour lockout starts now"
                 if WATER_LOCKOUT_SECONDS == 86400 else
                 "POST-SOAK wet target confirmed. Lockout starts now")

    def service_watering(self):
        if self.state == "LOCKOUT":
            # Intentionally no routine/retry soil reads during this lockout.
            if self.now < self.lockout_until:
                return
            self.log("Watering lockout ended")
            self.state = "IDLE"
            self.next_soil_check = self.now

        # Failed-soil retries do not reset dose counts, soak or lockout timers.
        if not self.soil_ok and self.now >= self.next_soil_retry:
            self.read_soil()

        if self.state == "FAULT":
            return

        if self.state == "PUMPING":
            if not self.all_sensors_ok():
                self.stop_dose("sensor problem")
                return
            if self.more_shade_requested():
                self.stop_dose("close canopy before continuing")
                return
            if self.now - self.pump_started >= PUMP_DOSE_SECONDS * 1000:
                self.stop_dose("dose time limit")
                return
            if self.now >= self.sample_due:
                self.sample_due = self.now + SOIL_SAMPLE_INTERVAL_MS
                moisture = self.read_soil()
                if moisture is None:
                    self.stop_dose("invalid soil reading")
                    return
                self.high_count = self.high_count + 1 if moisture >= SOIL_TARGET_PERCENT else 0
                if self.high_count >= CONFIRM_READINGS:
                    self.stop_dose("wet threshold confirmed during dose")
            return

        if self.state == "SOAK":
            if self.now < self.soak_until:
                return
            self.begin_confirmation("assess")

        if self.state == "IDLE":
            if self.now < self.next_soil_check or not self.soil_ok:
                return
            # Soil routine checks still occur if an environment sensor failed;
            # actual dose output is separately inhibited in READY.
            self.doses = 0
            self.begin_confirmation("dry")

        if self.state == "READY":
            if not self.all_sensors_ok():
                self.ready_reconfirm = True
                return
            if not self.shade_at_request():
                return
            # If blocked for a while, obtain a fresh streak before starting.
            freshness_ms = CONFIRM_WINDOW * SOIL_SAMPLE_INTERVAL_MS
            if self.ready_reconfirm or self.now - self.last_soil_time > freshness_ms:
                self.begin_confirmation(self.ready_kind)
                return
            self.start_dose()
            return

        if self.state not in ("DRY_CONFIRM", "ASSESS"):
            return
        if not self.soil_ok or self.now < self.sample_due:
            return
        self.sample_due = self.now + SOIL_SAMPLE_INTERVAL_MS
        moisture = self.read_soil()
        if moisture is None:
            # Pause for the retry timer. Invalid samples never count as valid
            # confirmation; the streak resets, but dose/wait history survives.
            return
        self.sample_count += 1

        if self.state == "DRY_CONFIRM":
            self.low_count = self.low_count + 1 if moisture < SOIL_START_PERCENT else 0
            if self.low_count >= CONFIRM_READINGS:
                self.ready_for_dose("dry")
            elif self.sample_count >= CONFIRM_WINDOW:
                self.log("Dryness not confirmed. Next eligible soil check in 2 h"
                         if SOIL_CHECK_SECONDS == 7200 else
                         "Dryness not confirmed. Waiting for next soil check")
                self.state = "IDLE"
                self.next_soil_check = self.now + SOIL_CHECK_SECONDS * 1000
            return

        # Post-soak assessment: consecutive wet OR consecutive below target.
        if moisture >= SOIL_TARGET_PERCENT:
            self.high_count += 1
            self.low_count = 0
        else:
            self.low_count += 1
            self.high_count = 0
        if self.high_count >= CONFIRM_READINGS:
            self.watering_success()
        elif self.low_count >= CONFIRM_READINGS:
            if self.doses >= MAX_DOSES:
                self.watering_failure()
            else:
                self.ready_for_dose("assess")
        elif self.sample_count >= CONFIRM_WINDOW:
            if self.doses >= MAX_DOSES:
                self.watering_failure()
            else:
                self.state = "SOAK"
                self.soak_until = self.now + SOAK_SECONDS * 1000
                self.log("Assessment inconclusive; wait another soak period")

    def account_sunlight(self, elapsed):
        # Split an interval at a monitoring-period boundary when necessary.
        period_ms = SUNLIGHT_PERIOD_SECONDS * 1000
        while elapsed > 0:
            portion = min(elapsed, period_ms - self.sun_period_elapsed)
            if self.sun_counting:
                self.sunlight_ms += portion
            self.sun_period_elapsed += portion
            elapsed -= portion
            if self.sun_period_elapsed >= period_ms:
                hours = self.sunlight_ms / 3600000
                self.log("SUNLIGHT PERIOD: " + str(round(hours, 2)) + " hours | "
                         + ("target reached" if hours >= SUNLIGHT_TARGET_HOURS else "below target (not a fault)"))
                self.sun_period_elapsed = 0
                self.sunlight_ms = 0

    def status(self):
        if self.now < self.next_status:
            return
        self.next_status = self.now + STATUS_INTERVAL_SECONDS * 1000
        def show(value):
            return "--" if value is None else str(round(value, 1))
        print("\nSTATE:", self.state, "| doses:", self.doses, "/", MAX_DOSES,
              "| physical pump:", "enabled" if PUMP_OUTPUT_ENABLED else "DISABLED")
        print("Temperature F:", show(self.temp_f) if self.temp_ok else "ERROR/WAIT",
              "| Light raw:", self.light_raw,
              "| Light %:", show(self.light_percent) if self.light_ok else "ERROR/WAIT")
        print("Soil raw:", self.soil_raw, "| Soil %:",
              show(self.soil_percent) if self.soil_ok else "ERROR/WAIT",
              "| soil age s:", show((self.now - self.last_soil_time) / 1000)
              if self.last_soil_time >= 0 else "--")
        print("Shade requested % closed:", show(self.desired_shade_percent),
              "| last completed %:", show(self.shade_percent),
              "| moving:", self.servo_busy(), "| sunlight h:", show(self.sunlight_ms / 3600000))
        if self.state == "PUMPING":
            remaining = max(0, PUMP_DOSE_SECONDS - (self.now - self.pump_started) / 1000)
            print("Dose seconds remaining:", show(remaining), "| wet streak:", self.high_count)
        elif self.state == "SOAK":
            print("Soak seconds remaining:", show(max(0, self.soak_until - self.now) / 1000))
        elif self.state == "LOCKOUT":
            print("Lockout hours remaining:", show(max(0, self.lockout_until - self.now) / 3600000))
        elif self.state == "IDLE":
            print("Next soil check seconds:", show(max(0, self.next_soil_check - self.now) / 1000))
        elif self.state in ("DRY_CONFIRM", "ASSESS"):
            print("Confirmation samples:", self.sample_count, "/", CONFIRM_WINDOW,
                  "| low streak:", self.low_count, "| high streak:", self.high_count)
        if self.watering_fault:
            print("INSPECTION REQUIRED before restart: watering is latched OFF")
        print("Displayed sensor values are cached between scheduled reads.")

    def step(self):
        tick = time.ticks_ms()
        elapsed = max(0, time.ticks_diff(tick, self.last_tick))
        self.last_tick = tick
        self.now += elapsed
        self.account_sunlight(elapsed)

        if not self.config_error and self.now >= STARTUP_STABILIZE_SECONDS * 1000:
            self.startup_done = True
            self.service_environment()

            # Stop a dose before any requested shade-closing movement.
            if self.state == "PUMPING" and (
                not self.all_sensors_ok()
                or self.more_shade_requested()
            ):
                self.stop_dose("sensor warning or canopy-closing request")

            # Sequential services: never command pump and servo together.
            self.service_servo()
            self.service_watering()
        elif not self.config_error:
            self.service_servo()

        sensor_warning = ((self.temp_checked and not self.temp_ok)
                          or (self.light_checked and not self.light_ok)
                          or (self.startup_done and not self.soil_ok))
        warning = bool(self.config_error or self.watering_fault or sensor_warning)
        self.led.value(1 if warning and (self.now // LED_HALF_PERIOD_MS) % 2 == 0 else 0)
        self.sun_counting = bool(
            self.startup_done and not self.config_error and self.light_ok
            and self.light_percent >= SUNLIGHT_MIN_PERCENT
            # Unchanged conservative exposure rule: partial closure does not count.
            and self.desired_shade_percent == 0 and self.shade_percent == 0
            and not self.servo_busy()
        )
        self.status()

    def shutdown(self):
        self.pump.value(0)
        self.servo.duty_u16(0)
        self.servo.deinit()
        Pin(SERVO_GPIO, Pin.OUT, value=0)
        self.led.value(0)


def main():
    pump = Pin(PUMP_GPIO, Pin.OUT, value=0)
    controller = None
    try:
        controller = PlantPot(pump)
        while True:
            controller.step()
            time.sleep_ms(LOOP_SLEEP_MS)
    except KeyboardInterrupt:
        print("\nStopped by user") # Only if connected to computer 
    finally:
        pump.value(0)
        if controller is not None:
            controller.shutdown()
        else:
            Pin(SERVO_GPIO, Pin.OUT, value=0)
        print("Pump OFF; servo signal disabled")


if __name__ == "__main__":
    main()
