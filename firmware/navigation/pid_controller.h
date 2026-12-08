#pragma once

struct PidState {
    float kp;
    float ki;
    float kd;
    float integral;
    float prevError;
    float integralLimit;
    float outputLimit;
};

// Wrap any angle difference into [-180.0, 180.0] degrees.
float wrapAngleErrorDeg(float targetDeg, float currentDeg);

// Initialize a PID controller struct.
void initPid(PidState* pid, float kp, float ki, float kd,
             float integralLimit = 30.0f, float outputLimit = 1.0f);

// Update PID given target & current heading in degrees and dt in seconds.
// Returns steering command in [-outputLimit, +outputLimit].
float updateHeadingPid(PidState* pid, float targetHeadingDeg, float currentHeadingDeg, float dtSec);

// Mix base throttle [0..1] and steering [-1..1] into left/right motor PWM [0..255].
void computeDifferentialMotorPwm(float baseThrottle, float steering, int* leftPwm, int* rightPwm);
