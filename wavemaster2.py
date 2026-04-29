"""
Waveform Combiner App (No Classes, Fixed 3 Rows)

Features:
- Load WAV files from a folder
- Three rows, each selecting exactly one waveform
- Combine waveforms by mixing or concatenation
- Set final output duration in seconds (trim or zero-pad)
- Save result to WAV

Dependencies:
    pip install numpy soundfile
"""

import os
import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
import numpy as np
import soundfile as sf
import uuid
import sounddevice as sd
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from c_combiner_add_loop import add_loop_to_wav
from post_fx import fx_chain

# -----------------------------
# Global state
# -----------------------------
waveforms = {}
sample_rate = 44100
a_2_b_g = []
multi_name = "double"

# -----------------------------
# Helper functions
# -----------------------------

def enforce_duration(signal, duration_sec):
    target_len = int(duration_sec * sample_rate)

    if len(signal) > target_len:
        return signal[:target_len]
    elif len(signal) < target_len:
        x = int(sample_rate / len(signal) * duration_sec)
        signal = np.tile(signal, x)
        return signal
    return signal

def note_to_frequency(note: str) -> float:
    """Return frequency in Hz for a given note name, e.g. 'C4', 'A4', 'F#3'."""
    # Define semitone mapping relative to C0
    note_base = {'C': 0, 'C#': 1, 'D': 2, 'D#': 3, 'E': 4, 'F': 5,
    'F#': 6, 'G': 7, 'G#': 8, 'A': 9, 'A#': 10, 'B': 11}


    if len(note) == 2:
        key = note[0]
        octave = int(note[1])
    elif len(note) == 3: # sharp note
        key = note[0:2]
        octave = int(note[2])
    else:
        raise ValueError(f"Invalid note format: {note}")


    semitone_number = note_base[key] + 12 * octave
    freq = 16.35 * 2 ** (semitone_number / 12) # C0 = 16.35 Hz
    return freq

def get_c():
    return c_dropdown.get()

def get_samplerate():
    return sample_rate

# Example usage:
# print(note_to_frequency('C4')) # 261.63 Hz
# print(note_to_frequency('A4')) # 440 Hz

def get_repetitions(len,duration):
    return round(sample_rate/len*float(duration))

def lerp(a, b, t):
    return a + t * (b - a)

# -----------------------------
# UI callbacks
# -----------------------------

def load_folder():
    global waveforms, sample_rate

    folder = os.path.join(".", "wav")
    if not folder:
        return

    waveforms.clear()
    #sample_rate = None

    files = []
    for file in os.listdir(folder):
        if file.lower().endswith(".wav"):
            path = os.path.join(folder, file)
            data, sr = sf.read(path)
            #print(sr)

            if data.ndim > 1:
                data = np.mean(data, axis=1)

            # if sample_rate is None:
            #     sample_rate = sr
            # elif sr != sample_rate:
            #     messagebox.showerror("Error", "All files must have same sample rate")
            #     return

            waveforms[file] = data
            files.append(file)

    if not files:
        messagebox.showwarning("Warning", "No WAV files found")
        return

    for var1, combo1 in zip(selectors1, comboboxes1):
        current = var1.get()
        combo1["values"] = files

        if current in files:
            var1.set(current)
        else:
            var1.set(files[0])

    for var2, combo2 in zip(selectors2, comboboxes2):
        current = var2.get()
        combo2["values"] = files

        if current in files:
            var2.set(current)
        else:
            var2.set(files[0])

    morph_combo["values"] = files

def scale(arr,oct):
    if oct == "-1":
        return stretch_to_note(arr,len(arr)*2)
    if oct == "+1":
        return np.tile(stretch_to_note(arr,len(arr)/2),4)
    return np.tile(arr,2)
    

def combine(l):
    # min_len = min(len(w) for w in l) an tuple anpassen
    combined = np.zeros(len(l[0][0])*2)
    for _ in l:
        f = (_[1]/100)
        combined += scale(_[0],_[2]) * f
    combined /= len(l)
    return combined

def get_length_to_note():
    c = c_dropdown.get()
    c = note_to_frequency(c)    
    return round(sample_rate/c)

def stretch_to_note(arr, note_freq):
    
    x_old = np.linspace(0, 1, len(arr),endpoint=False)
    x_new = np.linspace(0, 1, int(note_freq),endpoint=False)
    return np.interp(x_new, x_old, arr)


def get_combined1():
    if not waveforms:
        messagebox.showwarning("Warning", "No waveforms loaded")
        return

    try:
        duration_sec = float(duration_entry.get())
        if duration_sec <= 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Error", "Invalid duration")
        return

    # waveform_row = (name of file, power, octave)
    selected = []
    for _ in range(len(selectors1)):
        name = selectors1[_].get()
        if name not in waveforms:
            messagebox.showerror("Error", "Invalid waveform selection")
            return
        power = powers1[_].get()
        octave = octaves1[_].get()
        selected.append((waveforms[name],power,octave))

    

    #method = combine_method.get()
    # print(selected)
    combined = combine(selected)
    return combined

def get_combined2():
    if not waveforms:
        messagebox.showwarning("Warning", "No waveforms loaded")
        return

    try:
        duration_sec = float(duration_entry.get())
        if duration_sec <= 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Error", "Invalid duration")
        return

    # waveform_row = (name of file, power, octave)
    selected = []
    for _ in range(len(selectors2)):
        name = selectors2[_].get()
        if name not in waveforms:
            messagebox.showerror("Error", "Invalid waveform selection")
            return
        power = powers2[_].get()
        octave = octaves2[_].get()
        selected.append((waveforms[name],power,octave))

    

    #method = combine_method.get()
    # print(selected)
    combined = combine(selected)
    return combined

def a_to_b1():
    name = morph_var.get()
    if name not in waveforms:
        messagebox.showerror("Error", "Invalid waveform selection")
        return
    
    try:
        duration_sec = float(morph_duration_entry.get())
        if duration_sec <= 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Error", "Invalid duration")
        return
    
    
    A = get_combined1()
    A = stretch_to_note(A,get_length_to_note())
    #print(len(A))
    B = scale(waveforms[name],morph_octave_var.get())
    B = stretch_to_note(B,get_length_to_note())
    #print(len(B))

    appended = []

    # Moprhed Array from A to B
    reps = get_repetitions(len(A),duration_entry.get())
    appended = morph(A,B,reps)
    tail_loop_start = len(appended)

    # Add Tail Waveform
    reps = get_repetitions(len(B),morph_duration_entry.get())
    appended = np.append(appended,np.tile(B,reps))

    # Waveform+Tail + Tailstart + Tail End for Tailloop
    return (appended, tail_loop_start, len(appended))

    #wave_play = appended.astype(np.float32)
    #sd.play(wave_play, sample_rate)
    #sd.wait()

def a_to_b2():
    name = morph_var.get()
    if name not in waveforms:
        messagebox.showerror("Error", "Invalid waveform selection")
        return
    
    try:
        duration_sec = float(morph_duration_entry.get())
        if duration_sec <= 0:
            raise ValueError
    except ValueError:
        messagebox.showerror("Error", "Invalid duration")
        return
    
    
    A = get_combined2()
    A = stretch_to_note(A,get_length_to_note())
    #print(len(A))
    B = scale(waveforms[name],morph_octave_var.get())
    B = stretch_to_note(B,get_length_to_note())
    #print(len(B))

    appended = []

    # Moprhed Array from A to B
    reps = get_repetitions(len(A),duration_entry.get())
    appended = morph(A,B,reps)
    tail_loop_start = len(appended)

    # Add Tail Waveform
    reps = get_repetitions(len(B),morph_duration_entry.get())
    appended = np.append(appended,np.tile(B,reps))

    # Waveform+Tail + Tailstart + Tail End for Tailloop
    return (appended, tail_loop_start, len(appended))

    #wave_play = appended.astype(np.float32)
    #sd.play(wave_play, sample_rate)
    #sd.wait()

def morph(A,B,reps):
    lin = np.linspace(0,1,reps)
    appended = []
    for _ in lin:
        appended = np.append(appended,lerp(A,B,_))
    return appended


def and_save():
    combined_wave1 = []
    combined_wave2 = []
    tail_loop_start = 0
    tail_loop_end = 0

    duration_sec = 1.0
    try:
        duration_sec = float(morph_duration_entry.get())
    except ValueError:
        messagebox.showerror("Error", "Invalid duration")

    if morph_toggle_var.get():
        a_b1 = a_to_b1()
        a_b2 = []
        if anzahl2 > 0:
            a_b2 = a_to_b2()
            combined_wave2 = a_b2[0]
        combined_wave1 = a_b1[0]
        tail_loop_start = a_b1[1]
        tail_loop_end = a_b1[2]
        #print(tail_loop_start)
        #print(tail_loop_end)
        
    else:
        #print(duration_entry.get())
        combined_wave1 = get_combined1()
        combined_wave1 = stretch_to_note(combined_wave1, get_length_to_note())
        combined_wave1 = enforce_duration(combined_wave1, duration_sec)
        if anzahl2 > 0:
            combined_wave2 = get_combined2()
            combined_wave2 = stretch_to_note(combined_wave2, get_length_to_note())
            combined_wave2 = enforce_duration(combined_wave2, duration_sec)

    

    combined_wave1 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(), post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave1, sample_rate, note_to_frequency(c_dropdown.get()))
    if anzahl2 > 0:
        combined_wave2 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(),post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave2, sample_rate, note_to_frequency(c_dropdown.get()))

            

    save_path = os.path.join(".", "out")
    os.makedirs(save_path, exist_ok=True)
    save_name = ""
    try:
        save_name = save_name_var.get()
    except Exception:
        print("Wrong Filename")

    filename = save_name + "-" + c_dropdown.get() + ".wav"
    filepath = os.path.join(save_path, filename)
    out = []

    if anzahl2 == 0:
        out = np.int16(combined_wave1 * 32767)
    else:
        l = np.int16(combined_wave1 * 32767)
        r = np.int16(combined_wave2 * 32767)
        out = np.column_stack((l, r)).astype(np.int16)
    

    if filepath:
        sf.write(filepath, out, sample_rate)
        #messagebox.showinfo("Success", f"Saved to {filepath}")

    if loop_tail_var.get():
        add_loop_to_wav(filepath,tail_loop_start,tail_loop_end)

def and_save2():
    make_wave_out = make_wave()
    save_path = os.path.join(".", "out")
    os.makedirs(save_path, exist_ok=True)
    save_name = ""
    try:
        save_name = save_name_var.get()
    except Exception:
        print("Wrong Filename")

    filename = save_name + "-" + c_dropdown.get() + ".wav"
    filepath = os.path.join(save_path, filename)

    if anzahl2 == 0:
        out = np.int16(make_wave_out[0] * 32767)
    else:
        l = np.int16(make_wave_out[0] * 32767)
        r = np.int16(make_wave_out[1] * 32767)
        out = np.column_stack((l, r)).astype(np.int16)
    

    if filepath:
        sf.write(filepath, out, sample_rate)
        #messagebox.showinfo("Success", f"Saved to {filepath}")

    if loop_tail_var.get():
        add_loop_to_wav(filepath, make_wave_out[2], make_wave_out[3])

def make_wave():
    combined_wave1 = []
    combined_wave2 = []
    tail_loop_start = 0
    tail_loop_end = 0

    duration_sec = 1.0
    try:
        duration_sec = float(morph_duration_entry.get())
    except ValueError:
        messagebox.showerror("Error", "Invalid duration")

    if morph_toggle_var.get():
        a_b1 = a_to_b1()
        a_b2 = []
        if anzahl2 > 0:
            a_b2 = a_to_b2()
            combined_wave2 = a_b2[0]
        combined_wave1 = a_b1[0]
        tail_loop_start = a_b1[1]
        tail_loop_end = a_b1[2]
        #print(tail_loop_start)
        #print(tail_loop_end)
        
    else:
        #print(duration_entry.get())
        combined_wave1 = get_combined1()
        combined_wave1 = stretch_to_note(combined_wave1, get_length_to_note())
        combined_wave1 = enforce_duration(combined_wave1, duration_sec)
        if anzahl2 > 0:
            combined_wave2 = get_combined2()
            combined_wave2 = stretch_to_note(combined_wave2, get_length_to_note())
            combined_wave2 = enforce_duration(combined_wave2, duration_sec)

    

    combined_wave1 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(), post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave1, sample_rate, note_to_frequency(c_dropdown.get()))
    if anzahl2 > 0:
        combined_wave2 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(),post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave2, sample_rate, note_to_frequency(c_dropdown.get()))
 

    return (combined_wave1, combined_wave2, tail_loop_start, tail_loop_end)
    

    

def multi_save():

    for _ in c_options:
        c_dropdown.set(_)
        combined_wave1 = []
        combined_wave2 = []
        tail_loop_start = 0
        tail_loop_end = 0

        duration_sec = 1.0
        try:
            duration_sec = float(morph_duration_entry.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid duration")

        if morph_toggle_var.get():
            a_b1 = a_to_b1()
            a_b2 = []
            if anzahl2 > 0:
                a_b2 = a_to_b2()
                combined_wave2 = a_b2[0]
            combined_wave1 = a_b1[0]
            tail_loop_start = a_b1[1]
            tail_loop_end = a_b1[2]
            #print(tail_loop_start)
            #print(tail_loop_end)
            
        else:
            #print(duration_entry.get())
            combined_wave1 = get_combined1()
            combined_wave1 = stretch_to_note(combined_wave1, get_length_to_note())
            combined_wave1 = enforce_duration(combined_wave1, duration_sec)
            if anzahl2 > 0:
                combined_wave2 = get_combined2()
                combined_wave2 = stretch_to_note(combined_wave2, get_length_to_note())
                combined_wave2 = enforce_duration(combined_wave2, duration_sec)

        combined_wave1 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(), post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave1, sample_rate, note_to_frequency(c_dropdown.get()))
        if anzahl2 > 0:
            combined_wave2 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(),post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave2, sample_rate, note_to_frequency(c_dropdown.get()))
        
        save_path = os.path.join(".", "out")
        save_name = ""
        try:
            save_name = save_name_var.get()
        except Exception:
            print("Wrong Filename")

        filename = save_name + "-" + c_dropdown.get() + ".wav"
        filepath = os.path.join(save_path, filename)
        if anzahl2 == 0:
            out = np.int16(combined_wave1 * 32767)
        else:
            l = np.int16(combined_wave1 * 32767)
            r = np.int16(combined_wave2 * 32767)
            out = np.column_stack((l, r))
        

        if save_path:
            sf.write(filepath, out, sample_rate)
            #messagebox.showinfo("Success", f"Saved to {filepath}")

        if loop_tail_var.get():
            add_loop_to_wav(filepath,tail_loop_start,tail_loop_end)
        


def play_waveform():
    update_plot()
    combined_wave1 = []
    combined_wave2 = []

    duration_sec = 1.0
    try:
        duration_sec = float(morph_duration_entry.get())
    except ValueError:
        messagebox.showerror("Error", "Invalid duration")

    if morph_toggle_var.get():
        combined_wave1 = a_to_b1()[0]
        if anzahl2 > 0:
            combined_wave2 = a_to_b2()[0]

        
    else:
        #print(duration_entry.get())
        combined_wave1 = get_combined1()
        combined_wave1 = stretch_to_note(combined_wave1,get_length_to_note())
        combined_wave1 = enforce_duration(combined_wave1, duration_sec)
        if anzahl2 > 0:
            combined_wave2 = get_combined2()
            combined_wave2 = stretch_to_note(combined_wave2,get_length_to_note())
            combined_wave2 = enforce_duration(combined_wave2, duration_sec)
            

    combined_wave1 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(), post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave1, sample_rate, note_to_frequency(c_dropdown.get()))
    if anzahl2 > 0:
        combined_wave2 = fx_chain(post_lowpass_var.get(), post_6pcm_var.get(),post_highpass_var.get(), post_w_flutter_var.get(), post_noise_var.get(), post_harmonics_even_var.get(), post_harmonics_odd_var.get(), post_drive_var.get(), combined_wave2, sample_rate, note_to_frequency(c_dropdown.get()))

    

    #TODO Tonart
    if combined_wave1 is None:
        messagebox.showinfo("Error", f"Something did not work")

    else:
        if anzahl2 == 0:
            wave_play = combined_wave1.astype(np.float32)
            sd.play(wave_play, sample_rate)
            sd.wait()
        else:
            stereo_wave = np.column_stack((combined_wave1, combined_wave2)).astype(np.float32)
            sd.play(stereo_wave, sample_rate)
            sd.wait()

        

# Function to update plot
def update_plot(val=None):    
    combined_wave1 = get_combined1()
    if anzahl2 > 0:
        combined_wave2 = get_combined2()
    ax.clear()
    ax.plot(combined_wave1[:2048], label='Combined Wave L')
    if anzahl2 > 0:
        ax.plot(combined_wave2[:2048], label='Combined Wave R')
    ax.set_title("Waveform Combination")
    ax.set_xlabel("Time")
    ax.set_ylabel("Amplitude")
    ax.legend()
    ax.grid(True)
    canvas.draw()

def set_frame_state(frame, enabled):
    bg = "SystemButtonFace" if enabled else "#d9d9d9"
    frame.configure(bg=bg)



# -----------------------------
# Build UI
# -----------------------------

root = tk.Tk()
root.title("Waveform Combiner (3 Rows)")

main = tk.Frame(root)
main.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

# --- Matplotlib Figure ---
fig, ax = plt.subplots(figsize=(8, 4))

canvas = FigureCanvasTkAgg(fig, master=main)
canvas_widget = canvas.get_tk_widget()
canvas_widget.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

# Optional: initial draw
ax.set_title("Waveform Preview")
ax.plot([0, 1], [0, 0])
canvas.draw()

def samplerate_changed(*args):
    global sample_rate
    try:
        sample_rate = int(entry_samplerate.get())
    except ValueError:
        print("Invalid number")

sample_rate_var = tk.StringVar()
sample_rate_var.trace_add("write", samplerate_changed)

entry_samplerate = tk.Entry(main, textvariable=sample_rate_var)
entry_samplerate.insert(0, "48000")
entry_samplerate.pack(pady=10)


tk.Button(main, text="Load Folder", command=load_folder).pack(fill=tk.X)


# List of options
c_options = [f"C{i}" for i in range(9)]  # C0 to C8

# Create the Combobox
c_dropdown = ttk.Combobox(main, values=c_options)
c_dropdown.current(3)  # Set default selection to the first item
c_dropdown.pack(padx=20, pady=10, fill=tk.X)
anzahl1 = 0
anzahl2 = 0

rows_frame1 = tk.Frame(main)
rows_frame1.pack(fill=tk.X, padx=10)


def clear_rows1():
    for widget in rows_frame1.winfo_children():
        widget.destroy()

def clear_rows2():
    for widget in rows_frame2.winfo_children():
        widget.destroy()

def get_current_selections1():
    return [var1.get() for var1 in selectors1]

def get_current_selections2():
    return [var2.get() for var2 in selectors2]


selectors1 = []
comboboxes1 = []
powers1 = []
octaves1 = []


def create_rows1(anzahl1, previous_selections=None):
    clear_rows1()

    selectors1.clear()
    comboboxes1.clear()
    powers1.clear()
    octaves1.clear()

    for i in range(anzahl1):
        row1 = tk.Frame(rows_frame1)
        row1.pack(fill=tk.X, pady=2)

        tk.Label(row1, text=f"Waveform {i + 1}").pack(side=tk.LEFT)

        var1 = tk.StringVar()
        combo1 = ttk.Combobox(row1, textvariable=var1, state="readonly")
        combo1.pack(side=tk.LEFT, fill=tk.X, expand=True)

        octave_var1 = tk.StringVar(value="0")
        octave1 = tk.OptionMenu(row1, octave_var1, "-1", "0", "+1")
        octave1.pack(side=tk.RIGHT)

        power_var1 = tk.IntVar(value=100)
        power_scale1 = tk.Scale(row1,from_=0,to=100,orient=tk.HORIZONTAL,variable=power_var1)
        power_scale1.pack(side=tk.RIGHT)

        # Restore selection if available
        if previous_selections and i < len(previous_selections):
            var1.set(previous_selections[i])

        selectors1.append(var1)
        comboboxes1.append(combo1)
        powers1.append(power_var1)
        octaves1.append(octave_var1)

def increase_anzahl1():    
    global anzahl1
    if anzahl1 < 9:
        previous = get_current_selections1()
        anzahl1 += 1
        create_rows1(anzahl1, previous)
        load_folder()
    else:
        print("Nicht mehr als 9 erlaubt")

def decrease_anzahl1():
    global anzahl1
    if anzahl1 > 0:
        previous = get_current_selections1()
        anzahl1 -= 1
        create_rows1(anzahl1, previous)
        load_folder()
    else:
        print("Nicht weniger als 0 erlaubt")

button_frame1 = tk.Frame(main)
button_frame1.pack(fill=tk.X, padx=10, pady=10)

tk.Button(button_frame1, text="+", command=increase_anzahl1).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
tk.Button(button_frame1, text="-", command=decrease_anzahl1).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 0))


###################################################################################################################
rows_frame2 = tk.Frame(main)
rows_frame2.pack(fill=tk.X, padx=10)


selectors2 = []
comboboxes2 = []
powers2 = []
octaves2 = []


def create_rows2(anzahl2, previous_selections=None):
    clear_rows2()

    selectors2.clear()
    comboboxes2.clear()
    powers2.clear()
    octaves2.clear()

    for i in range(anzahl2):
        row2 = tk.Frame(rows_frame2)
        row2.pack(fill=tk.X, pady=2)

        tk.Label(row2, text=f"Waveform {i + 1}").pack(side=tk.LEFT)

        var2 = tk.StringVar()
        combo2 = ttk.Combobox(row2, textvariable=var2, state="readonly")
        combo2.pack(side=tk.LEFT, fill=tk.X, expand=True)

        octave_var2 = tk.StringVar(value="0")
        octave2 = tk.OptionMenu(row2, octave_var2, "-1", "0", "+1")
        octave2.pack(side=tk.RIGHT)

        power_var2 = tk.IntVar(value=100)
        power_scale2 = tk.Scale(row2,from_=0,to=100,orient=tk.HORIZONTAL,variable=power_var2)
        power_scale2.pack(side=tk.RIGHT)

        # Restore selection if available
        if previous_selections and i < len(previous_selections):
            var2.set(previous_selections[i])

        selectors2.append(var2)
        comboboxes2.append(combo2)
        powers2.append(power_var2)
        octaves2.append(octave_var2)

def increase_anzahl2():    
    global anzahl2
    if anzahl2 < 9:
        previous = get_current_selections2()
        anzahl2 += 1
        create_rows2(anzahl2, previous)
        load_folder()
    else:
        print("Nicht mehr als 9 erlaubt")

def decrease_anzahl2():
    global anzahl2

    if anzahl2 > 0:
        previous = get_current_selections2()
        anzahl2 -= 1
        create_rows2(anzahl2, previous)
        load_folder()
    else:
        print("Nicht weniger als 0 erlaubt")

button_frame2 = tk.Frame(main)
button_frame2.pack(fill=tk.X, padx=10, pady=10)

tk.Button(button_frame2, text="+", command=increase_anzahl2).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
tk.Button(button_frame2, text="-", command=decrease_anzahl2).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 0))

##########################################################################################################################################

row1 = tk.Frame(main)
row1.pack(fill=tk.X, pady=5)

tk.Label(row1, text="Duration of Combined (seconds)").pack(side=tk.LEFT)

duration_entry = tk.Entry(row1)
duration_entry.insert(0, "1.0")
duration_entry.pack(side=tk.RIGHT, fill=tk.X, expand=True)

row2 = tk.Frame(main)
row2.pack(fill=tk.X, pady=5)

# [MorpH]------------------------------------

morph_frame = tk.Frame(main)
morph_frame.pack(fill=tk.X, padx=10)

morph_toggle_var = tk.BooleanVar(value=False)

toggle_btn = tk.Checkbutton(
    morph_frame,
    text="Enable",
    variable=morph_toggle_var,
    onvalue=True,
    offvalue=False,
    command=lambda: set_frame_state(morph_frame, morph_toggle_var.get()))

toggle_btn.pack(side=tk.LEFT)

tk.Label(morph_frame, text=f"Morph to").pack(side=tk.LEFT)

morph_var = tk.StringVar()
morph_combo = ttk.Combobox(morph_frame, textvariable=morph_var, state="readonly")
morph_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

morph_octave_var = tk.StringVar(value="0")
moprh_octave = tk.OptionMenu(morph_frame, morph_octave_var, "-1", "0", "+1")
moprh_octave.pack(side=tk.RIGHT)

tk.Label(morph_frame, text="Tail Duration (seconds)").pack(side=tk.LEFT)

morph_duration_entry = tk.Entry(morph_frame)
morph_duration_entry.insert(0, "1.0")
morph_duration_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

loop_tail_var = tk.BooleanVar(value=False)

loop_tail_btn = tk.Checkbutton(
    morph_frame,
    text="Loop Tail",
    variable=loop_tail_var,
    onvalue=True,
    offvalue=False)

loop_tail_btn.pack(side=tk.LEFT)

set_frame_state(morph_frame, morph_toggle_var.get())

tk.Button(main, text="Play", command=play_waveform).pack(fill=tk.X, pady=10)
#tk.Button(main, text="A->B", command=a_2_b).pack(fill=tk.X, pady=10)

# ---------------------------------- Post Effects Frame
post_frame = tk.Frame(main)
post_frame.pack(fill=tk.X, padx=10)

post_lowpass_var = tk.BooleanVar(value=False)

post_lowpass_btn = tk.Checkbutton(
    post_frame,
    text="PS1 Lowpass",
    variable=post_lowpass_var,
    onvalue=True,
    offvalue=False)

post_lowpass_btn.pack(side=tk.LEFT)

post_6pcm_var = tk.BooleanVar(value=False)

post_6pcm_btn = tk.Checkbutton(
    post_frame,
    text="PCM 6 Bit",
    variable=post_6pcm_var,
    onvalue=True,
    offvalue=False)

post_6pcm_btn.pack(side=tk.LEFT)

post_highpass_var = tk.BooleanVar(value=False)

post_highpass_btn = tk.Checkbutton(
    post_frame,
    text="Highpass 50hz",
    variable=post_highpass_var,
    onvalue=True,
    offvalue=False)

post_highpass_btn.pack(side=tk.LEFT)

post_w_flutter_var = tk.BooleanVar(value=False)

post_w_flutter_btn = tk.Checkbutton(
    post_frame,
    text="Wow Flutter",
    variable=post_w_flutter_var,
    onvalue=True,
    offvalue=False)

post_w_flutter_btn.pack(side=tk.LEFT)

post_noise_var = tk.BooleanVar(value=False)

post_noise_btn = tk.Checkbutton(
    post_frame,
    text="Noize",
    variable=post_noise_var,
    onvalue=True,
    offvalue=False)

post_noise_btn.pack(side=tk.LEFT)

post_harmonics_even_var = tk.BooleanVar(value=False)

post_harmonics_even_btn = tk.Checkbutton(
    post_frame,
    text="H_even",
    variable=post_harmonics_even_var,
    onvalue=True,
    offvalue=False)

post_harmonics_even_btn.pack(side=tk.LEFT)

post_harmonics_odd_var = tk.BooleanVar(value=False)

post_harmonics_odd_btn = tk.Checkbutton(
    post_frame,
    text="H_odd",
    variable=post_harmonics_odd_var,
    onvalue=True,
    offvalue=False)

post_harmonics_odd_btn.pack(side=tk.LEFT)

post_drive_var = tk.BooleanVar(value=False)

post_drive_btn = tk.Checkbutton(
    post_frame,
    text="Drive",
    variable=post_drive_var,
    onvalue=True,
    offvalue=False)

post_drive_btn.pack(side=tk.LEFT)

##################################################################################################

save_name_var = tk.StringVar()

save_name = tk.Entry(main, textvariable=save_name_var)
save_name.insert(0, "out")
save_name.pack(fill=tk.X, pady=10)

tk.Button(main, text="Combine & Save", command=and_save).pack(fill=tk.X, pady=10)

tk.Button(main, text="Multisave", command=multi_save).pack(fill=tk.X, pady=10)

#########################################################################################################

def on_closing():
    plt.close('all')  # close all matplotlib figures
    root.destroy()

# Handle window close
root.protocol("WM_DELETE_WINDOW", on_closing)

root.mainloop()


#TODO
# preview button X
# octave button X
# octave funktion einbauen
# add row X
# delete row X
# flutter
# fade to sine X
# loop

# Fade out
# Button Loop
# Stereo
# Flutter

# Fade To X
# Fade out
# Loop to start
# Loop last Bit X
# PS1 Lowpass

# Bug with just one file