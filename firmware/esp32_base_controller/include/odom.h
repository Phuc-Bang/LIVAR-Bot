#ifndef ODOM_H
#define ODOM_H

#include <Arduino.h>

void setQuatFromYaw(float yaw, double& qz, double& qw);

#endif // ODOM_H
