"""Rebuild the original MIA sound palette (numpy + ffmpeg, development only).
No samples, speech, commercial recordings or network downloads are used.
Peak limits are conservative; final playback still depends on device volume.
"""
from pathlib import Path
import math
import shutil
import subprocess
import tempfile
import wave
import numpy as np

RATE = 22050
ROOT = Path(__file__).resolve().parents[1] / 'game' / 'audio' / 'mia_original'
RNG = np.random.default_rng(1707)


def t(n): return np.arange(round(n*RATE)) / RATE


def air(n, low=150, high=2200):
    # Circular band-limited noise: the loop boundary belongs to the same period.
    size=round(n*RATE)
    spectrum=np.fft.rfft(RNG.normal(size=size))
    f=np.fft.rfftfreq(size,1/RATE)
    mask=np.minimum(1, np.maximum(0,(f-low)/120))*np.minimum(1,np.maximum(0,(high-f)/300))
    y=np.fft.irfft(spectrum*mask, n=size)
    return y/max(1e-8,np.std(y))


def soften(x, seconds=.025):
    x=x.copy();n=min(len(x)//2,round(seconds*RATE))
    if n:
        ramp=np.sin(np.linspace(0,math.pi/2,n))**2
        x[:n]*=ramp;x[-n:]*=ramp[::-1]
    return x


def bell(freq, n=3):
    a=t(n)
    return soften(sum(w*np.sin(2*np.pi*freq*r*a)*np.exp(-a*k) for r,w,k in [(1,.16,1.5),(2,.05,2.5),(2.8,.035,3.7),(4.2,.012,5)]))


def put(base, sound, at, gain=1):
    i=round(at*RATE);length=min(len(sound),len(base)-i)
    if length>0:base[i:i+length]+=sound[:length]*gain


def write(name,x,loop=False):
    if loop: x=x*2.5
    peak=float(np.max(np.abs(x)))
    if peak>.28:x=x*(.28/peak)
    # Stable center image; no forced one-ear effects or abrupt stereo jumps.
    left=x
    right=x if not loop else .94*x+.06*np.roll(x,round(.009*RATE))
    stereo=np.stack([left,right],axis=1)
    pcm=(np.clip(stereo,-1,1)*32767).astype('<i2')
    with tempfile.TemporaryDirectory() as folder:
        wav=Path(folder)/'sound.wav'
        with wave.open(str(wav),'wb') as f:
            f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE);f.writeframes(pcm.tobytes())
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(wav),'-c:a','libvorbis','-q:a','4',str(ROOT/(name+'.ogg'))],check=True)
    print(name, len(x)/RATE, 'sec', 'peak',round(float(np.max(np.abs(x))),3))


def main():
    if not shutil.which('ffmpeg'):raise SystemExit('ffmpeg is required only to rebuild assets.')
    ROOT.mkdir(parents=True,exist_ok=True)
    a=t(16)
    mia=.026*np.sin(2*np.pi*90*a)+.008*np.sin(2*np.pi*180*a)+air(16,180,1600)*(.006+.004*np.sin(2*np.pi*a/8)**2)
    lab=.024*np.sin(2*np.pi*120*a)+.006*np.sin(2*np.pi*240*a)+.006*air(16,250,2300)
    hall=.009*air(16,150,1900)+.015*np.sin(2*np.pi*82*a)
    eden=.022*np.sin(2*np.pi*104*a)+.014*np.sin(2*np.pi*104.125*a)+.005*air(16,160,1400)
    tail=.006*air(16,180,1200)+.012*np.sin(2*np.pi*75*a)*(0.4+0.6*np.sin(2*np.pi*a/8)**2)
    pressure=.026*np.sin(2*np.pi*98*a)+.013*np.sin(2*np.pi*98.125*a)+.008*np.sin(2*np.pi*147*a)
    breath=t(6);breath=air(6,220,1450)*(.022*np.maximum(0,np.sin(2*np.pi*breath/6))**2)
    write('breath',soften(breath))
    b=t(.18);relay=soften(.07*air(.18,500,2100)*np.exp(-42*b))
    b=t(.7);drop=soften(.075*np.sin(2*np.pi*(850*b-220*b*b))*np.exp(-11*b))
    b=t(.55);lock=soften((.08*air(.55,220,1900)+.04*np.sin(2*np.pi*170*b))*np.exp(-14*b))
    b=t(.45);step=soften(.045*air(.45,90,700)*np.exp(-13*b))
    for name,sound in [('relay',relay),('drop',drop),('lock',lock),('step',step)]:write(name,sound)
    for at in range(1,16):put(lab,relay,at,.12)
    for at in (2,6,10,14):put(hall,step,at,.35)
    for at in (3,7,11,15):put(tail,relay,at,.16)
    for name,sound in [('room_mia',mia),('room_lab',lab),('room_hall',hall),('room_eden',eden),('room_tail',tail),('pressure',pressure)]:write(name,sound,loop=True)
    memory=np.zeros_like(a)
    for at,freq in [(0,220),(2.5,261.6256),(5,329.6276),(9,246.9417),(12,220)]:
        b=t(3.8)
        note=soften((.055*np.sin(2*np.pi*freq*b)+.018*np.sin(2*np.pi*2*freq*b)+.006*np.sin(2*np.pi*3*freq*b))*np.exp(-1.5*b),.015)
        put(memory,note,at)
    write('memory',memory,loop=True)
    for kind,freq,gain in [('normal',392,1),('low',369.9944,.9),('cut',392,.7),('far',392,.45)]:write('bell_'+kind,bell(freq,3.5)*gain)
    for i in range(1,6):write('bell_low%d'%i,bell(369.9944*2**(-i/12),3.5)*.85)
    b=t(4);ring=np.zeros_like(b)
    for at in (0,.52,2.05,2.57):
        q=t(.34);s=soften(.065*(np.sin(2*np.pi*440*q)+.45*np.sin(2*np.pi*480*q)),.03)
        put(ring,s,at)
    write('phone_ring',ring)
    b=t(.7);write('reject',soften(.08*np.sin(2*np.pi*220*b)*(np.sin(2*np.pi*2.5*b)>0),.02))
    b=t(1);write('vibrate',soften(.06*np.sin(2*np.pi*105*b)*(0.5+0.5*np.sin(2*np.pi*12*b)),.06))
    write('tick',relay*.5)


if __name__=='__main__':main()
