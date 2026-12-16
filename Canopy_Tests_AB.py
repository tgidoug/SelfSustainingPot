    print("Moving to target:", target, "%")
    pulse = move_to(target)
    print("TARGET COMMAND REACHED - PWM enabled for 2 seconds.")
    print("Use the final powered video frame as your angle reference.")
    time.sleep_ms(MEASUREMENT_HOLD_MS)
    return pulse


def run_test_a(number, target, approach):
    direction = "closing" if approach == "o" else "opening"
    endpoint = 0 if approach == "o" else 100
    print("\nTEST A | trial", number, "| target", target, "% |", direction)
    try:
        pulse = approach_target(endpoint, target)
    finally:
        servo.duty_u16(0)
        pump.value(0)
    print("PULSES OFF - measure the video frame just BEFORE this event.")
    print("Record: A", number, "|", target, "% |", pulse, "us |", direction)
    print("Enter the actual measured angle in your Test A sheet.\n")


def run_test_b(number, target):
    print("\nTEST B | trial", number, "| target", target, "% | approach: closing")
    print("Record video now. Ctrl+C stops the entire test if the canopy falls.")
    try:
        pulse = approach_target(0, target)  # Always approach from OPEN.
        servo.duty_u16(0)
        released_at = time.ticks_ms()
        print("PULSES OFF | t = 0 s. Servo supply remains connected.")
        print("Record the held angle from just BEFORE pulses stopped.")

        # Deadlines are relative to pulse removal, not successive sleep calls.
        for seconds in DRIFT_CHECKPOINTS_SECONDS:
            while time.ticks_diff(time.ticks_ms(), released_at) < seconds * 1000:
                time.sleep_ms(20)
            elapsed = time.ticks_diff(time.ticks_ms(), released_at) / 1000
            print("DRIFT CHECK |", seconds, "s mark | elapsed:", elapsed, "s")
            print("Read the canopy angle from the video at this mark.")
    finally:
        servo.duty_u16(0)
        pump.value(0)

    print("Test B trial complete. Pulses remain OFF; no automatic return movement.")
    print("Record: B", number, "|", target, "% |", pulse, "us | from 0 %")
    print("Enter held angle, 10 s angle and 60 s angle in your Test B sheet.\n")


def main():
    test = None
    a_trials = 0
    b_trials = 0
    print("CANOPY TESTS A / B - MicroPython / Thonny")
    print("Pump trigger is held LOW. Keep the canopy sweep clear.")
    print("First command, or resuming PWM after sag, can move abruptly.")
    print("Pulses are OFF while waiting for input. Use a non-loading catch.")
    print("Angles are measured by YOU, not by this program.")
    print("Ctrl+C stops an active movement or timed test.")
    print("R or 0 resets open at either test's input prompts; it is not a trial.")
    print("Opening the A/B menu automatically commands 0 % open.")

    while True:
        if test is None:
            reset_open()
            print("\nA = positioning repeatability (10/30/50/70/90 %)")
            print("B = pulse-off holding drift (10/50/90 %; 60 seconds)")
            choice = input("Choose A or B, or Q to quit: ").strip().upper()
            if choice == "Q":
                return
            if choice not in ("A", "B"):
                print("Enter A, B or Q.")
                continue
            test = choice
            print("\nTEST", test, "selected. R/0 resets open; M returns to the A/B menu.")

        target = ask_target(TEST_A_CHOICES if test == "A" else TEST_B_CHOICES)
        if target == "q":
            return
        if target == "m":
            test = None
            continue

        if test == "A":
            approach = ask_approach()
            if approach == "q":
                return
            if approach == "m":
                test = None
                continue
            a_trials += 1
            run_test_a(a_trials, target, approach)
        else:
            b_trials += 1
            run_test_b(b_trials, target)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nTest interrupted.")
    finally:
        pump.value(0)
        servo.duty_u16(0)
        servo.deinit()
        Pin(SERVO_GPIO, Pin.OUT, value=0)
