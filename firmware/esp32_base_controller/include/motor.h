#ifndef MOTOR_H
#define MOTOR_H

#include <Arduino.h>

void setupMotors();
void writeMotor(int in_a, int in_b, int pin_en, float speed);
void applyCmd(float v, float w);

#endif // MOTOR_H
