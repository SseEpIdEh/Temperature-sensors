// SimpleFilters.h
// Two small filters for noisy sensor readings. No dynamic memory, no
// Arduino-only calls, so the same file also compiles on a PC for testing
// (see tests/test_filters_cpp.py).
//
// The same copy of this file sits in each sketch folder, because the
// Arduino IDE only sees files inside the sketch's own folder.

#ifndef SIMPLE_FILTERS_H
#define SIMPLE_FILTERS_H

// Moving average over the last N samples.
// Noise that changes from sample to sample shrinks by about sqrt(N).
// The cost: the output lags the real signal by about (N - 1) / 2 samples.
template <int N>
class MovingAverage {
 public:
  MovingAverage() : index_(0), count_(0), sum_(0.0f) {
    for (int i = 0; i < N; i++) buffer_[i] = 0.0f;
  }

  float update(float x) {
    if (count_ == N) {
      sum_ -= buffer_[index_];  // drop the oldest sample
    } else {
      count_++;
    }
    buffer_[index_] = x;
    sum_ += x;
    index_ = (index_ + 1) % N;
    return sum_ / count_;  // until the buffer is full, average what we have
  }

 private:
  float buffer_[N];
  int index_;
  int count_;
  float sum_;
};

// First-order low-pass filter (also called an exponential moving average):
//   y[n] = y[n-1] + alpha * (x[n] - y[n-1])
// Small alpha = smoother but slower. With a sample period dt and a wanted
// cutoff frequency fc, alpha = dt / (RC + dt) where RC = 1 / (2 * pi * fc).
class LowPass {
 public:
  explicit LowPass(float alpha) : alpha_(alpha), y_(0.0f), started_(false) {}

  float update(float x) {
    if (!started_) {  // start at the first reading, not at zero
      y_ = x;
      started_ = true;
    } else {
      y_ += alpha_ * (x - y_);
    }
    return y_;
  }

  static float alphaFor(float cutoffHz, float samplePeriodS) {
    const float rc = 1.0f / (2.0f * 3.14159265f * cutoffHz);
    return samplePeriodS / (rc + samplePeriodS);
  }

 private:
  float alpha_;
  float y_;
  bool started_;
};

#endif
