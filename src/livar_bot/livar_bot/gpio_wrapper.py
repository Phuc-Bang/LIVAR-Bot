class GPIOWrapper:
    def __init__(self, pin_config: dict, use_mock: bool = True):
        self.pin_config = pin_config
        self.use_mock = use_mock
        
        self.left_speed = 0.0
        self.right_speed = 0.0
        
        # Track pin states for mock
        self.left_pins = {'in1': 0, 'in2': 0, 'pwm': 0.0}
        self.right_pins = {'in1': 0, 'in2': 0, 'pwm': 0.0}
        
        if not self.use_mock:
            from gpiozero import PWMOutputDevice, DigitalOutputDevice
            self.left_pwm = PWMOutputDevice(pin_config['left_pwm'])
            self.left_in1 = DigitalOutputDevice(pin_config['left_in1'])
            self.left_in2 = DigitalOutputDevice(pin_config['left_in2'])
            
            self.right_pwm = PWMOutputDevice(pin_config['right_pwm'])
            self.right_in1 = DigitalOutputDevice(pin_config['right_in1'])
            self.right_in2 = DigitalOutputDevice(pin_config['right_in2'])

    def set_motor_speeds(self, left: float, right: float) -> None:
        """Sets Left and Right motor speeds. Values range from -1.0 to 1.0."""
        self.left_speed = max(-1.0, min(1.0, left))
        self.right_speed = max(-1.0, min(1.0, right))
        
        self._write_motor('left', self.left_speed)
        self._write_motor('right', self.right_speed)

    def _write_motor(self, motor: str, speed: float) -> None:
        is_left = (motor == 'left')
        in1_val = 1 if speed > 0.0 else 0
        in2_val = 1 if speed < 0.0 else 0
        pwm_val = abs(speed)
        
        if self.use_mock:
            if is_left:
                self.left_pins = {'in1': in1_val, 'in2': in2_val, 'pwm': pwm_val}
            else:
                self.right_pins = {'in1': in1_val, 'in2': in2_val, 'pwm': pwm_val}
        else:
            in1 = self.left_in1 if is_left else self.right_in1
            in2 = self.left_in2 if is_left else self.right_in2
            pwm = self.left_pwm if is_left else self.right_pwm
            
            in1.value = in1_val
            in2.value = in2_val
            pwm.value = pwm_val
