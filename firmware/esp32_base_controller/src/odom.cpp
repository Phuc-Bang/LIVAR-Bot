#include "odom.h"
#include <math.h>

void setQuatFromYaw(float yaw, double& qz, double& qw) {
  qz = sin(yaw * 0.5);
  qw = cos(yaw * 0.5);
}
