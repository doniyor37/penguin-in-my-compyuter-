"""Short playful penguin song using the Windows built-in speech voice."""
import os
import subprocess

_process = None

def play():
    """Sing a tiny original line; do not block the animation."""
    global _process
    if os.name != "nt":
        return
    if _process is not None and _process.poll() is None:
        return
    script = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Volume = 90
$s.Rate = -1
$ssml = '<speak version="1.0" xml:lang="en-US"><prosody pitch="+25%" rate="-12%">La-la-la! Qor yog''adi, pingvincha kuylaydi! La-la-la!</prosody></speak>'
$s.SpeakSsml($ssml)
$s.Dispose()
"""
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        _process = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
    except OSError:
        _process = None
