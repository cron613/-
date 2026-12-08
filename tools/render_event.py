"""Render a bank event with the actual browser DSP. Development-only Playwright.

Set MIA_CHROMIUM to an installed Chromium executable. If needed, set
PLAYWRIGHT_NODEJS_PATH to the local Node executable. No server is started.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--event', default='perception.encounter')
    parser.add_argument('--out', type=Path, default=ROOT/'MIA_Following_Footsteps.wav')
    args=parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        options=dict(headless=True,args=['--no-sandbox','--autoplay-policy=no-user-gesture-required','--disable-dev-shm-usage'])
        if os.environ.get('MIA_CHROMIUM'):
            options['executable_path']=os.environ['MIA_CHROMIUM']
        browser=p.chromium.launch(**options)
        page=browser.new_page(accept_downloads=True)
        errors=[];page.on('pageerror', lambda e:errors.append(str(e)))
        page.goto((ROOT/'studio/index.html').as_uri())
        page.locator('#folderInput').set_input_files(str(ROOT/'game'))
        page.wait_for_function('miaAudio.files.length>10')
        page.evaluate('name => {miaStudio.state.event=name;}', args.event)
        with page.expect_download(timeout=60000) as download:
            page.locator('#wavBtn').click()
        download.value.save_as(str(args.out))
        stats=page.evaluate('({peak:lastRender.peak,duration:lastRender.buffer.duration,rate:lastRender.buffer.sampleRate,channels:lastRender.buffer.numberOfChannels})')
        if errors:
            raise RuntimeError(errors)
        if not 0<stats['peak']<.98:
            raise RuntimeError('Invalid render peak: '+str(stats))
        stats.update(event=args.event,renderer='Web Audio OfflineAudioContext',page_errors=errors)
        args.out.with_suffix('.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
        browser.close()
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(args.out),'-c:a','libmp3lame','-q:a','2',
                    '-metadata','title=MIA - 멈춘 뒤의 두 걸음',str(args.out.with_suffix('.mp3'))],check=True)
    print(json.dumps(stats,ensure_ascii=False))


if __name__=='__main__':
    main()
