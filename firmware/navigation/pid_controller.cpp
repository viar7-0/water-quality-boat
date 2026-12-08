#include "pid_controller.h"

#include <math.h>

namespace {

float clampf(float v, float lo, float hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

}  // namespace

float wrapAngleErrorDeg(float targetDeg, float currentDeg) {
    float err = fmodf(targetDeg - currentDeg + 540.0f, 360.0f) - 180.0f;
    return err;
}

void initPid(PidState* pid, float kp, float ki, float kd,
             float integralLimit, float outputLimit) {
    if (!pid) return;
    pid->kp = kp;
    pid->ki = ki;
    pid->kd = kd;
    pid->integral = 0.0f;
    pid->prevError = 0.0f;
    pid->integralLimit = integralLimit;
    pid->outputLimit = outputLimit;
}

float updateHeadingPid(PidState* pid, float targetHeadingDeg, float currentHeadingDeg, float dtSec) {
    if (!pid || dtSec <= 0.0f) return 0.0f;

    float error = wrapAngleErrorDeg(targetHeadingDeg, currentHeadingDeg);
    pid->integral = clampf(pid->integral + error * dtSec,
                           -pid->integralLimit, pid->integralLimit);
    float derivative = (error - pid->prevError) / dtSec;
    pid->prevError = error;

    // Normalize error scale (~90 deg -> full steering) before applying gains
    float output = (pid->kp * (error / 90.0f)) +
                   (pid->ki * (pid->integral / 90.0f)) +
                   (pid->kd * (derivative / 90.0f));
    return clampf(output, -pid->outputLimit, pid->outputLimit);
}

void computeDifferentialMotorPwm(float baseThrottle, float steering, int* leftPwm, int* rightPwm) {
    float left = clampf(baseThrottle + steering * 0.5f, 0.0f, 1.0f);
    float right = clampf(baseThrottle - steering * 0.5f, 0.0f, 1.0f);
    if (leftPwm) *leftPwm = static_cast<int>(roundf(left * 255.0f));
    if (rightPwm) *rightPwm = static_cast<int>(roundf(right * 255.0f));
}
