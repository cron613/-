"""Render the updated, dialogue-free 90-second spatial audition.
This offline audition uses the shipped recordings and scene gains. Room-filtered
bells use pre-rendered comparisons; the live engine's reverb is not bit-identical.
Rebuild dependencies: numpy + ffmpeg. The game itself needs neither.
"""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
import wave
import numpy as np
from build_spaces import RATE, ROOT, read


def export_mp3(path,data,title):
    peak=float(np.max(np.abs(data)))
    if peak>=.95:raise RuntimeError('Mix needs headroom: '+str(peak))
    with tempfile.TemporaryDirectory() as folder:
        wav=Path(folder)/'preview.wav'
        with wave.open(str(wav),'wb') as f:
            f.setnchannels(2);f.setsampwidth(2);f.setframerate(RATE);f.writeframes((data*32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(wav),'-metadata','title='+title,'-c:a','libmp3lame','-b:a','192k',str(path)],check=True)
    return peak


def main():
    doc=json.loads((ROOT/'game/audio/cues.json').read_text())
    cues=doc['cues'];cache={};out=np.zeros((90*RATE,2),dtype=np.float64)
    def asset(cid):
        if cid not in cache:
            d=cues[cid];files=d['files']+d.get('fallback',[])
            p=next(ROOT/'game'/f for f in files if (ROOT/'game'/f).is_file())
            cache[cid]=read(p)
        return cache[cid]
    def add(cid,at,duration=None,gain=None,pan=None,fadein=.03,fadeout=.05,envelope=None):
        d=cues[cid];data=asset(cid)
        n=len(data) if duration is None else round(duration*RATE)
        if d.get('loop'):
            data=np.tile(data,(1+n//len(data),1))[:n].copy()
        else:
            data=data[:n].copy();n=len(data)
        if n==0:return
        g=d.get('gain',.7) if gain is None else gain
        p=d.get('pan',0) if pan is None else pan
        data*=np.array([1-max(0,p)*.65,1+min(0,p)*.65])[None,:]*g*.8
        fi=min(round(fadein*RATE),n);fo=min(round(fadeout*RATE),n)
        if fi:data[:fi]*=np.linspace(0,1,fi)[:,None]
        if fo:data[-fo:]*=np.linspace(1,0,fo)[:,None]
        if envelope is not None:data*=envelope[:n,None]
        i=round(at*RATE);n=min(n,len(out)-i)
        if n>0:out[i:i+n]+=data[:n]
    def scene(name,at,duration,start_tension=None,end_tension=None):
        profile=doc['scenes'][name]
        for row in profile.get('beds',[]):
            # First establish places using their objects, without a musical label.
            if cues[row['cue']]['bus']=='music':continue
            add(row['cue'],at,duration,row.get('gain'),row.get('pan'),1.0,1.0)
        start=profile.get('tension',0) if start_tension is None else start_tension
        end=start if end_tension is None else end_tension
        x=np.linspace(start,end,round(duration*RATE));x=x*x*(3-2*x)
        for row in profile.get('layers',[]):
            env=row.get('floor',1)+(1-row.get('floor',1))*x
            add(row['cue'],at,duration,row.get('gain',.5),row.get('pan'),1.0,1.0,env)
    scene('memory',0,18)
    add('space.door',16.1,gain=.3,pan=.1)
    scene('lab',18,18)
    add('space.glass',20,gain=.4,pan=-.18)
    add('detail.drop',28,gain=.22,pan=-.15)
    add('space.bell_lab',32,gain=.4)
    scene('corridor',36,18)
    add('space.steps_near',36.3,gain=.43,pan=-.12)
    add('space.steps_far',45,gain=.28,pan=.18)
    add('space.door_far',49,gain=.27,pan=-.18)
    scene('eden',54,22,.25,.94)
    add('space.door_far',54.1,gain=.35,pan=.1)
    add('space.bell_chamber',62,gain=.42)
    scene('tail',76,10,.65,.94)
    for at in (77,80,83):
        add('space.bell_chamber',at,gain=.32)
        add('space.shutter',at+.22,duration=2.7,gain=.42,fadeout=.4)
    # Whole-world withdrawal before the final, isolated bell.
    cut=round(86*RATE);ramp=round(.12*RATE)
    out[cut-ramp:cut]*=np.linspace(1,0,ramp)[:,None];out[cut:]=0
    add('bell.cut',86.4,gain=.5,fadeout=.15)
    peak=export_mp3(ROOT/'MIA_sound_preview.mp3',out,'MIA · 부엌 / 연구실 / 복도 / 지하 · 90초')
    # A repeated source in four rooms makes the acoustic change directly audible.
    total=28;comparison=np.zeros((total*RATE,2),dtype=np.float64)
    for at,name in [(0,'small_room'),(6,'lab'),(12,'corridor'),(20,'chamber')]:
        data=asset('space.bell_'+name)*.5*.8;i=at*RATE
        comparison[i:i+len(data)]+=data
    other=export_mp3(ROOT/'MIA_room_comparison.mp3',comparison,'MIA · 같은 종, 네 공간')
    print('90-second place audition peak',round(peak,5),'room comparison peak',round(other,5))


if __name__=='__main__':main()
