"""Make the expectation clock clearly audible at a modest playback gain."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parents[1]
subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(ROOT/'game/audio/mia_original/tick.ogg'),'-af','volume=8','-c:a','libvorbis','-q:a','5',str(ROOT/'game/audio/mia_spaces/expectation_tick.ogg')],check=True)
