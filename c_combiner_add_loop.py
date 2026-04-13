import struct
import os


def add_loop_to_wav(
    input_wav,
    loop_start,
    loop_end,
    midi_unity_note=60
):
    print(input_wav)
    with open(input_wav, "rb") as f:
        riff = f.read()

    # ---- Parse RIFF header ----
    riff_id, riff_size, wave_id = struct.unpack("<4sI4s", riff[:12])
    if riff_id != b"RIFF" or wave_id != b"WAVE":
        raise ValueError("Not a valid WAV file")

    pos = 12
    chunks = []

    while pos < len(riff):
        chunk_id, chunk_size = struct.unpack("<4sI", riff[pos:pos+8])
        chunk_data = riff[pos+8:pos+8+chunk_size]
        chunks.append((chunk_id, chunk_data))
        pos += 8 + chunk_size
        if chunk_size & 1:
            pos += 1  # pad byte

    # ---- Remove existing smpl chunk if present ----
    chunks = [(cid, cdata) for cid, cdata in chunks if cid != b"smpl"]

    # ---- Build smpl chunk ----
    smpl_data = struct.pack(
        "<9I6I",
        0,                      # manufacturer
        0,                      # product
        0,                      # sample period (optional)
        midi_unity_note,        # MIDI unity note
        0,                      # pitch fraction
        0,                      # SMPTE format
        0,                      # SMPTE offset
        1,                      # number of loops
        0,                      # sampler data
        0,                      # loop identifier
        0,                      # loop type (0 = forward)
        loop_start,             # start sample
        loop_end,               # end sample (inclusive)
        0,                      # fraction
        0                       # play count (0 = infinite)
    )

    smpl_chunk = (b"smpl", smpl_data)

    # ---- Insert smpl before data ----
    new_chunks = []
    inserted = False

    for cid, cdata in chunks:
        if cid == b"data" and not inserted:
            new_chunks.append(smpl_chunk)
            inserted = True
        new_chunks.append((cid, cdata))

    if not inserted:
        new_chunks.append(smpl_chunk)

    # ---- Rebuild RIFF ----
    body = b""
    for cid, cdata in new_chunks:
        body += cid + struct.pack("<I", len(cdata)) + cdata
        if len(cdata) & 1:
            body += b"\x00"

    new_riff_size = len(body) + 4
    new_riff = b"RIFF" + struct.pack("<I", new_riff_size) + b"WAVE" + body

    name, ext = os.path.splitext(input_wav)

    new_filename = f"{name}-127{ext}"
    print(new_filename)



    with open(new_filename, "wb") as f:
        f.write(new_riff)


