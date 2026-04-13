import numpy as np
import matplotlib.pyplot as plt
from scipy import signal
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import tkinter as tk
import sounddevice as sd
import scipy.io.wavfile as wavf
import uuid
import os
import random

 # Sampling parameters
#fs = 48000      # Sampling frequency (Hz)
f = 1024        # Signal frequency (Hz)
duration = 1.0 # seconds

subfolder = "wav"
# Ensure the subfolder exists
os.makedirs(subfolder, exist_ok=True)

t = np.linspace(0, duration, f, endpoint=False)

phase = np.arange(f) / f

phi = np.pi / 2
dt = f / 2  # quarter period

# Generate waveforms
sine_wave = []
anti = []
square_wave = []

triangle_sync = []
triangle_wave = []
sawtooth_wave = []
sawtooth_wave_sync = []
linear = []
double_sine_wave = []
sine_folded_wave = []
pn = []

def create_tables():
    # Globals
    # Sampling parameters

    global f
    f = param1_var.get()        # Signal frequency (Hz)
    global t
    t = np.linspace(0, duration, f, endpoint=False)

    # Generate waveforms
    global sine_wave
    sine_wave = np.sin(2 * np.pi * t)
    global anti
    anti = -sine_wave
    global square_wave
    square_wave = signal.square(2 * np.pi * t)

    global triangle_sync
    triangle_sync = signal.sawtooth(2 * np.pi * t + np.pi/2 , 0.5)
    global triangle_wave
    triangle_wave = signal.sawtooth(2 * np.pi * t, 0.5)
    global sawtooth_wave
    sawtooth_wave = signal.sawtooth(2 * np.pi * t)
    global sawtooth_wave_sync
    sawtooth_wave_sync = signal.sawtooth(2 * np.pi * t - np.pi)
    global pn
    pn = pink_noise(f)
    global double_sine_wave
    double_sine_wave = cz_double_sine(phase)
    global sine_folded_wave
    sine_folded_wave = sine_folded()
    global linear
    linear = phase

def pink_noise(N=f, n_sources=16):
    """
    Generate pink noise using the Voss-McCartney algorithm.
    N: number of samples
    n_sources: number of random sources
    """
    array = np.zeros(N)
    random_sources = np.random.randn(n_sources, N)
    
    # Keep track of previous values
    prev = np.zeros(n_sources)
    
    for i in range(N):
        # For each source, randomly replace with new value with probability 1/2**(source_index)
        for j in range(n_sources):
            if np.random.rand() < 1/2**(j+1):
                prev[j] = random_sources[j, i]
        array[i] = np.sum(prev)
    
    # Normalize
    array /= np.max(np.abs(array))
    return array



def get_phase_distortion(arr):
    arr_phase_dist = np.zeros(f)
    arr = (arr + 1) / 2 * len(arr) -1
    intarr = arr.astype(int)
    for index,_ in enumerate(intarr):
        arr_phase_dist[index] = sine_wave[_]
    
    return arr_phase_dist

def cz_double_sine(phase):
    """
    CZ-style Double Sine waveform.

    phase : ndarray
        Normalized phase in range [0, 1)

    returns : ndarray
        Double Sine waveform
    """
    #s1 = np.sin(2 * np.pi * phase)
    s2 = -np.sin(2 * np.pi * ((phase *2) % 1.0))
    #return 0.5 * (s1 + s2)
    return s2




def sine_folded():
    base = sine_wave

    half = f // 2
    folded = np.empty(f)

    # First half: normal
    folded[:half] = base[:half]

    # Second half: mirrored copy of first
    folded[half:] = base[half-1::-1]

    # Normalize
    folded /= np.max(np.abs(folded))
    return folded



def lerp(a, b, t):
    return a + t * (b - a)

def absolute(arr, value):
    if value == 0:
        return arr
    arr_abs = arr / np.max(np.abs(arr))
    
    return lerp(arr, arr_abs, value)

def wrap(arr, v):
    x_old = np.linspace(0, 1, len(arr))
    x_new = np.linspace(0, 1, int(len(arr) / v))
    arr_short = np.interp(x_new, x_old, arr)
    arr_short = np.tile(arr_short,5)
    return arr_short[:len(arr)]

def stretch(arr, v):
    x_old = np.linspace(0, 1, len(arr))
    x_new = np.linspace(0, 1, int(len(arr) / 100 * v))
    return np.interp(x_new, x_old, arr)

def pwm(arr, v):
    if v == 50:
        return arr
    length = arr.size
    diff = abs(50 - v) * 2
    mid = int((len(arr)/2))
    arr_first = arr[:mid]
    arr_second = arr[mid:]
    if v < 50:
        arr_first = stretch(arr_first, 100 - diff)
        arr_second = stretch(arr_second, 100 + diff)
    elif 50 < v:
        arr_first = stretch(arr_first, 100 + diff)
        arr_second = stretch(arr_second, 100 - diff)    
    result = np.concatenate((arr_first, arr_second))
    

    if result.size > length:
        return result[:length]
    if result.size < length:
        pad_width = length - result.size
        return np.pad(result, (0, pad_width), constant_values=0)
    return result


def apply_wavefolding(wave, fold_amount):
    if fold_amount == 0:
        return wave
    threshold = 1 - fold_amount / 100  # fold threshold
    folded = wave.copy()
    folded[folded > threshold] = threshold - (folded[folded > threshold] - threshold)
    folded[folded < -threshold] = -threshold - (folded[folded < -threshold] + threshold)
    return folded

def apply_saturation(wave, sat_amount):
    if sat_amount == 0:
        return wave
    limit = sat_amount / 100
    return np.clip(wave, -limit, limit)

def soft_saturation_tanh(waveform, amount):
    """
    Applies soft saturation using tanh function.
    gain: higher value = more saturation
    """
    if amount == 0:
        return waveform
    sat = np.tanh(waveform * amount * 10)
    
    return (lerp(waveform, sat, amount))

def cubic_saturation(waveform, drive):
    """
    Cubic soft clipping: y = x - (1/3) * x^3
    drive: amplification factor before clipping
    """
    x = waveform * (1 + drive * 1)
    return x - (1/3) * (x**3)

def exp_saturation(waveform, drive=1.0):
    """
    Exponential soft clipping.
    waveform: audio array
    drive: scaling factor
    """
    x = waveform * drive
    return (1 - np.exp(-x)) / (1 - np.exp(-1))  # normalized

def bit_reduce_int(arr, bits, original_bits=16):
    if bits == 16:
        return arr
    arr = np.int16(arr * 32767)
    shift = original_bits - bits
    arr = (arr >> shift) << shift
    arr = np.float32(arr / 32767)
    return arr

def write_wav():
    arr = get_combined_wave()
    filename = name_var.get() + ".wav"
    filepath = os.path.join(subfolder, filename)
    wav_data = np.int16(arr * 32767)    
    wavf.write(filepath, get_samplerate(), wav_data)

def get_combined_wave():
    s0 = slider0.get() / 100
    if s0 == 0:
        s0 = 0.001
    s1 = slider1.get() / 100
    s9 = slider9.get() / 100
    s10 = slider10.get() / 100
    s2 = slider2.get() / 100
    s3 = slider3.get() / 100
    s4 = slider4.get() / 100
    s5 = slider5.get() / 100
    s6 = slider6.get() / 100
    s7 = slider7.get()/ 25 + 1
    spwm = slider8.get()
    fold = wavefold_slider.get()
    #sat = 101 - saturation_slider.get()
    sat = saturation_slider.get()/100
    btrs = bitreduction_slider.get()
    abss = abs_slider.get() / 100

    total =  1 + abs(s0) + abs(s1) + abs(s2) + abs(s3)
    
    combined_wave = (
        s0*sine_wave + 
        s1*square_wave + 
        s9*double_sine_wave + 
        s10*sine_folded_wave + 
        s2*triangle_sync + 
        s3*sawtooth_wave_sync + 
        s4*linear + 
        s5*pn) / total    

    # Apply wavefolding
    combined_wave = apply_wavefolding(combined_wave, fold)

    # Apply Phasedistortion
    phase_distortion_wave = get_phase_distortion(absolute(combined_wave.copy(),1))
    combined_wave = lerp(combined_wave, phase_distortion_wave, s6)

    # Apply Wrap
    if s7 != 0:
        wrapped_wave = wrap(combined_wave, s7)
        combined_wave = (combined_wave + wrapped_wave)/2

    # Apply PWM
    combined_wave = pwm(combined_wave, spwm)   

    # Apply saturation
    #combined_wave = apply_saturation(combined_wave, sat)
    combined_wave = soft_saturation_tanh(combined_wave, sat)
    #combined_wave = cubic_saturation(combined_wave, sat)
    #combined_wave = exp_saturation(combined_wave, sat)

    # Apply Bitreduction
    combined_wave = bit_reduce_int(combined_wave, btrs)

    combined_wave = absolute(combined_wave.copy(), abss)

    return combined_wave


# Function to update plot
def update_plot(val=None):    
    combined_wave = get_combined_wave()
    ax.clear()
    ax.plot(t, combined_wave, label='Combined Wave')
    ax.set_title("Waveform Combination")
    ax.set_xlabel("Time")
    ax.set_ylabel("Amplitude")
    ax.legend()
    ax.grid(True)
    canvas.draw()

def play_waveform():
    combined_wave = get_combined_wave()
    shorter = combined_wave[::param2_var.get()]
    wave_play = np.tile(shorter, 100)
    wave_play = wave_play.astype(np.float32)

    sd.play(wave_play, get_samplerate())
    sd.wait()

def randomize():
    slider0.set(random.randint(-100,100))
    slider1.set(random.randint(-100,100))
    slider2.set(random.randint(-100,100))
    slider3.set(random.randint(-100,100))
    slider4.set(random.randint(-100,100))
    #slider5.set(random.randint(-100,100))
    slider6.set(random.randint(-100,100))
    slider7.set(random.randint(-100,100))
    slider8.set(random.randint(0,100))
    slider9.set(random.randint(-100,100))
    slider10.set(random.randint(-100,100))
    wavefold_slider.set(random.randint(0,100))
    saturation_slider.set(random.randint(-100,100))
    bitreduction_slider.set(random.randint(4,50))

def get_samplerate():
    samplerate = 48000
    try:
        samplerate = int(samplerate_var.get())
    except Exception:
        print("Falsche Samplerate")
    return samplerate


def generate_uuid():
    filename = str(uuid.uuid4())
    name_var.set(filename)

def generate_filename():
    slider_list = (slider0.get(), slider1.get(), slider9.get(), slider10.get(), slider2.get(), slider3.get(), slider4.get(), slider5.get(), slider6.get(), slider7.get(), slider8.get(), wavefold_slider.get(), saturation_slider.get(), bitreduction_slider.get(), abs_slider.get())
    filename = ""
    for _ in slider_list:
        filename += str(_) + "_"
    #print(filename)
    name_var.set(filename)

def on_closing():
    plt.close('all')  # close all matplotlib figures
    root.destroy()

root = tk.Tk()
root.title("Waveform Mixer")

# --- Matplotlib Figure ---
fig, ax = plt.subplots(figsize=(8, 4))
canvas = FigureCanvasTkAgg(fig, master=root)
canvas.get_tk_widget().grid(row=0, column=0, columnspan=2, padx=5, pady=5, sticky='nsew')

# --- Input Fields ---
tk.Label(root, text="Wavetable Size").grid(row=1, column=0, sticky='w', padx=5)
param1_var = tk.IntVar(value=1024)
param1_entry = tk.Entry(root, textvariable=param1_var, width=10)
param1_entry.grid(row=1, column=1, sticky='e', padx=5)
param1_var.trace_add("write", lambda *args: create_tables())

tk.Label(root, text="Playback Speed").grid(row=2, column=0, sticky='w', padx=5)
param2_var = tk.IntVar(value=4)
param2_entry = tk.Entry(root, textvariable=param2_var, width=10)
param2_entry.grid(row=2, column=1, sticky='e', padx=5)

tk.Label(root, text="Sample Rate").grid(row=3, column=0, sticky='w', padx=5)
samplerate_var = tk.IntVar(value=48000)
samplerate_entry = tk.Entry(root, textvariable=samplerate_var, width=10)
samplerate_entry.grid(row=3, column=1, sticky='e', padx=5)
param1_var.trace_add("write", lambda *args: create_tables())

# --- Sliders (hardcoded) ---
slider0 = tk.Scale(root, from_=-99, to=100, orient=tk.HORIZONTAL, label="Sine", command=update_plot)
slider0.set(100)
slider0.grid(row=4, column=0, sticky='ew', padx=5, pady=2)

slider1 = tk.Scale(root, from_=-100, to=100, orient=tk.HORIZONTAL, label="Square", command=update_plot)
slider1.grid(row=4, column=1, sticky='ew', padx=5, pady=2)

slider9 = tk.Scale(root, from_=-100, to=100, orient=tk.HORIZONTAL, label="Inverse Double", command=update_plot)
slider9.grid(row=5, column=0, sticky='ew', padx=5, pady=2)

slider10 = tk.Scale(root, from_=-100, to=100, orient=tk.HORIZONTAL, label="Folded Sine", command=update_plot)
slider10.grid(row=5, column=1, sticky='ew', padx=5, pady=2)

slider2 = tk.Scale(root, from_=-100, to=100, orient=tk.HORIZONTAL, label="Triangle", command=update_plot)
slider2.grid(row=6, column=0, sticky='ew', padx=5, pady=2)

slider3 = tk.Scale(root, from_=-100, to=100, orient=tk.HORIZONTAL, label="Saw", command=update_plot)
slider3.grid(row=6, column=1, sticky='ew', padx=5, pady=2)

slider4 = tk.Scale(root, from_=-99, to=99, orient=tk.HORIZONTAL, label="Linear", command=update_plot)
slider4.grid(row=7, column=0, sticky='ew', padx=5, pady=2)

slider5 = tk.Scale(root, from_=0, to=100, orient=tk.HORIZONTAL, label="Pink Noise", command=update_plot)
slider5.grid(row=7, column=1, sticky='ew', padx=5, pady=2)

slider6 = tk.Scale(root, from_=0, to=100, orient=tk.HORIZONTAL, label="Phase Distortion", command=update_plot)
slider6.grid(row=8, column=0, sticky='ew', padx=5, pady=2)

slider7 = tk.Scale(root, from_=-25, to=99, orient=tk.HORIZONTAL, label="Wrap", command=update_plot)
slider7.grid(row=8, column=1, sticky='ew', padx=5, pady=2)

slider8 = tk.Scale(root, from_=1, to=99, orient=tk.HORIZONTAL, label="PWM", command=update_plot)
slider8.set(50)
slider8.grid(row=9, column=0, sticky='ew', padx=5, pady=2)

wavefold_slider = tk.Scale(root, from_=0, to=100, orient=tk.HORIZONTAL, label="Wavefold Amount", command=update_plot)
wavefold_slider.grid(row=9, column=1, sticky='ew', padx=5, pady=2)

saturation_slider = tk.Scale(root, from_=0, to=100, orient=tk.HORIZONTAL, label="Saturation Amount", command=update_plot)
saturation_slider.grid(row=10, column=0, sticky='ew', padx=5, pady=2)

bitreduction_slider = tk.Scale(root, from_=16, to=4, orient=tk.HORIZONTAL, label="Bitreduction", command=update_plot)
bitreduction_slider.set(16)
bitreduction_slider.grid(row=10, column=1, sticky='ew', padx=5, pady=2)

abs_slider = tk.Scale(root, from_=0, to=100, orient=tk.HORIZONTAL, label="Absolute", command=update_plot)
abs_slider.grid(row=11, column=0, sticky='ew', padx=5, pady=2)

# --- Buttons ---
rnd_button = tk.Button(root, text="Random Waveform", command=randomize)
rnd_button.grid(row=12, column=0, columnspan=2, sticky='ew', padx=5, pady=5)

play_button = tk.Button(root, text="Play Waveform", command=play_waveform)
play_button.grid(row=13, column=0, columnspan=2, sticky='ew', padx=5, pady=5)


tk.Label(root, text="Name ").grid(row=14, column=0, padx=5)

name_var = tk.StringVar(value="waveform")
name_entry = tk.Entry(root, textvariable=name_var)
name_entry.grid(row=14, column=1,sticky='ew', padx=5)

uuid_button = tk.Button(root, text="Generate Filename", command=generate_filename)
uuid_button.grid(row=15, column=0, padx=5, pady=5)

write_button = tk.Button(root, text="Save Waveform", command=write_wav)
write_button.grid(row=15, column=1, padx=5, pady=5)

# Expand columns
root.grid_columnconfigure(0, weight=1)
root.grid_columnconfigure(1, weight=1)

# Handle window close
root.protocol("WM_DELETE_WINDOW", on_closing)

# Inital Waveforms
create_tables()
generate_filename()

# Initial plot
update_plot()

root.mainloop()