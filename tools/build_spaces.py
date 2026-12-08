"""Build spatial Foley and room ambiences from verified CC0 field recordings.
Development-only dependencies: numpy and ffmpeg. Runtime needs neither.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import tempfile
import urllib.request
import wave
import numpy as np

RATE=32000
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'game/audio/mia_spaces'
RNG=np.random.default_rng(170703)
ROOMS={
 'small_room':(.32,[.009,.018,.031,.047],.16),
 'lab':(.65,[.014,.032,.051,.078],.19),
 'corridor':(1.8,[.039,.083,.131,.197],.28),
 'chamber':(2.6,[.059,.117,.184,.291],.32),
 'cell':(.55,[.016,.025,.039,.061],.23),
 'dry':(.1,[],0),
}


def secs(n):return np.arange(round(n*RATE))/RATE


def band(x,low=0,high=6000):
    # Smooth frequency windows avoid ringing from rectangular FFT gates.
    n=len(x);f=np.fft.rfftfreq(n,1/RATE)
    a=np.ones_like(f)
    if low:a*=1-np.exp(-(f/max(low,1))**4)
    a*=np.exp(-(f/high)**4)
    return np.fft.irfft(np.fft.rfft(x,axis=0)*a[:,None] if x.ndim==2 else np.fft.rfft(x)*a,n=n,axis=0)


def ramp(x,seconds=.04):
    x=x.copy();n=min(round(seconds*RATE),len(x)//2)
    shape=np.linspace(0,1,n)**2
    if x.ndim==2:shape=shape[:,None]
    if n:x[:n]*=shape;x[-n:]*=shape[::-1]
    return x


def mono(x):return x.mean(axis=1) if x.ndim==2 else x


def stereo(x,pan=0):
    x=mono(x)
    # Deliberately modest image displacement; both ears keep the source.
    return np.stack([x*(1-max(0,pan)*.65),x*(1+min(0,pan)*.65)],axis=1)


def convolve(x,h):
    n=len(x)+len(h)-1;size=1<<(n-1).bit_length()
    return np.fft.irfft(np.fft.rfft(x,size)*np.fft.rfft(h,size),size)[:n]


def room(x,name):
    if name=='dry':return stereo(x) if x.ndim==1 else x.copy()
    rt,taps,wet=ROOMS[name];n=round(rt*RATE)
    dry=stereo(x) if x.ndim==1 else x
    source=mono(x)
    result=np.pad(dry,((0,n-1),(0,0)))*.94
    for side in range(2):
        rng=np.random.default_rng(400+side+list(ROOMS).index(name)*13)
        tt=np.arange(n)/RATE
        h=rng.normal(size=n)*np.exp(-6.9*tt/rt)
        h[:round(.03*RATE)]=0
        h=band(h,high=2900 if name=='chamber' else 5000)
        h/=max(np.sqrt(np.sum(h*h)),1e-8)
        h*=wet*.24
        for i,d in enumerate(taps):
            j=round((d+side*.0017)*RATE)
            h[j]+=(.43/(1+i))*wet
        result[:,side]+=convolve(source,h)
    return result


def level(x,rms=None,peak=.5):
    x=x.astype(np.float64)
    if rms is not None:x*=rms/max(np.sqrt(np.mean(x*x)),1e-8)
    p=float(np.max(np.abs(x)))
    if p>peak:x*=peak/p
    return x


def loop(x,duration=24,blend=.6):
    n=round(duration*RATE);cross=round(blend*RATE)
    if len(x)<n+cross:x=np.tile(x,((n+cross)//len(x)+1,1))
    else:x=x.copy()
    y=x[cross:n+cross].copy()
    # Overlap the outgoing source with the exact beginning that follows it.
    curve=np.linspace(0,1,cross)[:,None]
    y[-cross:]=x[n:n+cross]*(1-curve)+x[:cross]*curve
    return y


def read(path):
    raw=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-i',str(path),'-f','f32le','-ac','2','-ar',str(RATE),'-'])
    return np.frombuffer(raw,dtype='<f4').reshape(-1,2).astype(np.float64)


def write(name,x,looping=False):
    x=level(x,peak=.62)
    if not looping:x=ramp(x,.012)
    DEST.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/'asset.wav'
        with wave.open(str(p),'wb') as f:
            f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE);f.writeframes((x*32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(p),'-c:a','libvorbis','-q:a','5',str(DEST/(name+'.ogg'))],check=True)
    print(name,round(len(x)/RATE,2),'sec')


def noise(n,lo,hi):return band(RNG.normal(size=round(n*RATE)),lo,hi)


def add(base,x,at,gain=1):
    i=round(at*RATE);n=min(len(x),len(base)-i)
    if n>0:base[i:i+n]+=x[:n]*gain


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--sources',type=Path,default=ROOT.parent/'field_sources');parser.add_argument('--fetch',action='store_true');args=parser.parse_args()
    manifest=json.loads((DEST/'sources.json').read_text())
    args.sources.mkdir(parents=True,exist_ok=True)
    for row in manifest:
        p=args.sources/(row['key']+'.mp3')
        if not p.exists() and args.fetch:p.write_bytes(urllib.request.urlopen(row['preview'],timeout=40).read())
        if not p.exists():raise SystemExit('Source missing; use --sources or --fetch: '+str(p))
        if hashlib.sha256(p.read_bytes()).hexdigest()!=row['sha256']:raise SystemExit('Source checksum differs: '+str(p))
    data={r['key']:read(args.sources/(r['key']+'.mp3')) for r in manifest}
    # Field recordings provide recognizable objects; room transforms locate them.
    cooking=level(loop(data['cooking'][round(2*RATE):],24),rms=.075,peak=.45)
    fridge=level(loop(band(data['fridge'][round(4*RATE):],40,3500),24),rms=.04,peak=.22)
    vent=level(loop(band(data['air_vent'][round(12*RATE):],80,7000),24),rms=.06,peak=.3)
    write('kitchen_pan',cooking,True);write('kitchen_fridge',fridge,True)
    # Fan lives above the listener; occasional pressure changes keep it physical.
    a=secs(24);lab=vent*(.94+.06*np.sin(2*np.pi*a/12))[:,None]
    write('lab_air',lab,True)
    hall=level(band(vent,130,2400),rms=.028,peak=.17)
    write('hall_air',hall,True)
    eden=level(band(vent,60,4700),rms=.065,peak=.3)
    write('eden_duct',eden,True)
    write('sealed_air',level(band(vent,130,1000),rms=.022,peak=.14),True)
    # Real glass and tile; no periodic synthetic clicks in their place.
    glass=level(data['glass'],peak=.5)
    write('glass_near',room(glass,'lab'))
    steps=level(data['tile_steps'],peak=.54)
    write('steps_near',room(steps[:round(7*RATE)],'corridor'))
    write('steps_far',room(band(steps[round(8*RATE):round(15*RATE)],100,2400)*.6,'corridor'))
    # Pick one actual shoe impact for the short, single-step API.
    energy=np.mean(steps*steps,axis=1)
    onset=int(np.argmax(np.convolve(energy,np.ones(round(.04*RATE))/round(.04*RATE),mode='same')[:round(8*RATE)]))
    single=steps[max(0,onset-round(.12*RATE)):onset+round(.5*RATE)]
    write('step_single',room(single,'corridor'))
    door=level(data['metal_door'],peak=.58)
    write('door_near',room(door,'small_room'))
    write('door_far',room(band(door,70,1700)*.7,'corridor'))
    # Window outside the home: sparse tonal bird calls and air, below the pan.
    outside=stereo(noise(24,500,6000)*.0015)
    for at in (3.5,4.2,12.8,13.5,20.4):
        q=secs(.28);bird=np.sin(2*np.pi*(1750*q+800*q*q))*np.sin(np.pi*q/.28)**2*.03
        add(outside,stereo(bird,pan=.25),at)
    write('home_window',loop(outside,24),True)
    # Thin equipment chatter is distinct from the room fan and glass foreground.
    machine=stereo(noise(24,600,2600)*.003)
    for at in (1.1,4.9,9.7,15.3,21.1):
        q=secs(.07);pip=.045*np.sin(2*np.pi*880*q)*np.sin(np.pi*q/.07)**2
        add(machine,stereo(pip,-.2),at)
    write('lab_equipment',loop(machine,24),True)
    # Material movement: short rising hydraulic hiss followed by a metal latch.
    q=secs(2.4);env=np.sin(np.pi*q/2.4)**1.5
    motor=(noise(2.4,100,1400)*.018+np.sin(2*np.pi*(112*q+4*q*q))*.026)*env
    hydraulic=room(motor,'chamber')
    add(hydraulic,room(door[-round(.6*RATE):]*.24,'chamber'),1.9)
    write('shutter_move',level(hydraulic,peak=.3))
    # A slow mechanical pulse, with uneven paired contacts instead of an alarm.
    pulse=np.zeros((24*RATE,2))
    for at in np.arange(.6,24,2.4):
        q=secs(.28);thud=np.sin(2*np.pi*(95*q-18*q*q))*np.exp(-18*q)*.11
        thud=ramp(thud,.025)
        add(pulse,room(thud,'chamber'),at)
        if at+.3<24:add(pulse,room(thud*.45,'chamber'),at+.3)
    write('eden_pulse',loop(pulse,24),True)
    # Cage of metal expands and contracts slowly; high frequencies remain subdued.
    q=secs(24)
    metal=(np.sin(2*np.pi*141*q)+.45*np.sin(2*np.pi*197*q))*.018*(.3+.7*np.sin(2*np.pi*q/12)**4)
    write('eden_metal',loop(stereo(metal),24),True)
    # Telephone line crops and narrows the same actual room, linking both scenes.
    phone=level(band(vent,380,2700),rms=.035,peak=.2)
    write('phone_room',phone,True)
    write('phone_line',loop(stereo(noise(24,420,3200)*.003),24),True)
    # Memory returns as a slow, incomplete pitched afterimage rather than a new tune.
    memory=read(ROOT/'game/audio/mia_original/memory.ogg')
    ghost=band(memory[::-1],120,1800)
    idx=np.arange(24*RATE)*(len(ghost)-1)/(24*RATE-1)
    stretched=np.stack([np.interp(idx,np.arange(len(ghost)),ghost[:,i]) for i in range(2)],axis=1)
    write('memory_afterimage',level(loop(stretched,24),rms=.024,peak=.15),True)
    # One bell in four acoustic spaces, useful as an audible geometry comparison.
    b=read(ROOT/'game/audio/mia_original/bell_normal.ogg')
    for name in ('small_room','lab','corridor','chamber'):
        write('bell_'+name,room(b,name))


if __name__=='__main__':main()
