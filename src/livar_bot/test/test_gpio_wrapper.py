import pytest
from livar_bot.gpio_wrapper import GPIOWrapper

def test_gpio_wrapper_mock():
    pin_config = {
        'left_pwm': 12, 'left_in1': 5, 'left_in2': 6,
        'right_pwm': 13, 'right_in1': 7, 'right_in2': 8
    }
    wrapper = GPIOWrapper(pin_config, use_mock=True)
    
    # Test Forward
    wrapper.set_motor_speeds(0.5, 0.8)
    assert wrapper.left_speed == 0.5
    assert wrapper.right_speed == 0.8
    assert wrapper.left_pins['in1'] == 1
    assert wrapper.left_pins['in2'] == 0
    assert wrapper.right_pins['in1'] == 1
    assert wrapper.right_pins['in2'] == 0

    # Test Backward
    wrapper.set_motor_speeds(-0.3, -0.4)
    assert wrapper.left_speed == -0.3
    assert wrapper.right_speed == -0.4
    assert wrapper.left_pins['in1'] == 0
    assert wrapper.left_pins['in2'] == 1
    assert wrapper.right_pins['in1'] == 0
    assert wrapper.right_pins['in2'] == 1

    # Test Stop
    wrapper.set_motor_speeds(0.0, 0.0)
    assert wrapper.left_speed == 0.0
    assert wrapper.right_speed == 0.0
    assert wrapper.left_pins['in1'] == 0
    assert wrapper.left_pins['in2'] == 0
    assert wrapper.right_pins['in1'] == 0
    assert wrapper.right_pins['in2'] == 0
