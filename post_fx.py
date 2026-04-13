# PostEffects

import numpy as np
from scipy.interpolate import interp1d

samplerate = 48000
f_freq = 220


def fx_chain(lowpass, pcm, highpass, flutter, noise, h_even, h_odd, drive, signal, samplerate_, f_freq_):
    global samplerate, f_freq
    samplerate =samplerate_
    f_freq = f_freq_

    #if noise:
   #     signal = add_noise(signal, samplerate)

    if h_even:
        signal = add_harmonics_fft(signal, (2, 4, 6))

    if h_odd:
        signal = add_harmonics_fft(signal, (3, 5, 7))

    if pcm:
        signal = pcm_6_bit(signal)       

    if flutter:
        signal = wow_and_flutter(signal)

    if noise:
        signal = add_noise(signal)

    if lowpass:
        signal = one_pole_lowpass(signal, samplerate)

    if highpass:
        signal = highpass_filter(signal)

    if drive:
        signal = add_harmonics_distortion(signal)

    

    return signal

def one_pole_lowpass(signal, cutoff_hz = 8000):
    alpha = cutoff_hz / (cutoff_hz + samplerate)
    y = np.zeros_like(signal)

    for n in range(1, len(signal)):
        y[n] = y[n - 1] + alpha * (signal[n] - y[n - 1])

    return y

def pcm_6_bit(arr):
    print("pcm")
    # 6-bit quantization
    bits = 6
    levels = 2 ** bits  # 64 levels
    # Map float range -1 to 1 -> 0 to levels-1
    data_scaled = (arr + 1.0) / 2.0 * (levels - 1)
    data_quantized = np.round(data_scaled)

    # Map back to float -1 to 1
    data_6bit_float = data_quantized / (levels - 1) * 2.0 - 1.0

    return data_6bit_float

def highpass_filter(signal):
    """
    First-order high-pass filter.

    :param signal: input signal (1D array)
    :param cutoff_freq: cutoff frequency in Hz
    :param sample_rate: sampling rate in Hz
    :return: filtered signal
    """
    cutoff_freq = 50
    dt = 1 / samplerate
    rc = 1 / (2 * np.pi * cutoff_freq)
    alpha = rc / (rc + dt)

    filtered = np.zeros_like(signal)
    filtered[0] = signal[0]

    for i in range(1, len(signal)):
        filtered[i] = alpha * (filtered[i-1] + signal[i] - signal[i-1])

    return filtered

def wow_and_flutter(signal):

    t = np.arange(len(signal)) / samplerate

    # Parameter
    wow_freq = 0.5      # Hz (langsam)
    flutter_freq = 3.0  # Hz (schnell)

    wow_depth = 0.001    # Sekunden (~2 ms)
    flutter_depth = 0.0002  # Sekunden (~0.5 ms)

    # Modulation
    wow = wow_depth * np.sin(2 * np.pi * wow_freq * t)
    flutter = flutter_depth * np.sin(2 * np.pi * flutter_freq * t)

    modulation = wow + flutter

    t_mod = t + modulation

    # Interpolator bauen
    interp = interp1d(t, signal, kind='cubic', fill_value="extrapolate")

    # Neues Signal
    signal = interp(t_mod)

    return signal

def add_noise(signal):
    noise = np.random.normal(0, 0.01, size=len(signal))
    noise = one_pole_lowpass(noise, 4000)
    noisy = signal + signal * noise
    return noisy

def add_harmonics_distortion(signal, drive=2.0):
    return np.tanh(drive * signal)/drive

def add_harmonics_fft(signal, harmonics, strength=0.3):
    spectrum = np.fft.rfft(signal)
    freqs = np.fft.rfftfreq(len(signal), 1/samplerate)

    for n in harmonics:  # add 2nd–5th harmonics
        target_freq = n * f_freq
        idx = np.argmin(np.abs(freqs - target_freq))
        spectrum[idx] += strength * np.max(np.abs(spectrum))

    enriched = np.fft.irfft(spectrum)
    enriched /= np.max(np.abs(enriched))
    return enriched