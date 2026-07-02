#ifndef IMU_H
#define IMU_H

#include <Arduino.h>
#include <Wire.h>

extern bool g_imu_found;

void setupIMU();
void readIMU(float& ax, float& ay, float& az, float& gx, float& gy, float& gz);

#endif // IMU_H
