from pathlib import Path
import json
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=__import__('os').environ.get('MIA_CHROMIUM','/tmp/mia-chrome/chrome-headless-shell-linux64/chrome-headless-shell'),headless=True,args=['--no-sandbox','--autoplay-policy=no-user-gesture-required','--disable-dev-shm-usage'])
 page=browser.new_page(viewport={'width':1600,'height':1100},accept_downloads=True)
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto((root/'studio/index.html').as_uri())
 page.locator('#folderInput').set_input_files(str(root/'game'))
 page.wait_for_function('miaAudio.files.length > 10')
 page.locator('#arcBtn').click()
 page.wait_for_function('miaAudio.instances.size > 0',timeout=30000)
 page.wait_for_timeout(1300)
 print('state',page.evaluate('({instances:miaAudio.instances.size,voices:miaAudio.voices.size,meters:miaAudio.meters(),bytes:miaAudio.bytes})'))
 page.evaluate("miaAudio.parameter('Tension',0.8)")
 page.wait_for_timeout(600)
 assert page.evaluate('miaAudio.params.Tension')>.5
 page.screenshot(path='/tmp/mia_studio.png',full_page=True)
 # Edit via inspector and undo, then curve editing.
 page.locator('.clip').first.click(position={'x':10,'y':15})
 old=page.evaluate('miaStudio.state.bank.events[miaStudio.state.event].clips[0].gain')
 page.locator('#clipInspector input[type=number]').nth(2).fill('0.39')
 page.locator('#clipInspector input[type=number]').nth(2).press('Tab')
 assert page.evaluate('miaStudio.state.bank.events[miaStudio.state.event].clips[0].gain')==.39
 page.locator('#undoBtn').click()
 assert page.evaluate('miaStudio.state.bank.events[miaStudio.state.event].clips[0].gain')==old
 page.locator('#curvePoints').fill('[[0,0.2],[1,0.9]]')
 page.locator('#applyCurve').click()
 assert page.evaluate('miaStudio.state.bank.events[miaStudio.state.event].clips[0].automation.gain.points[0][1]')==.2
 page.locator('#undoBtn').click()
 with page.expect_download() as dl:
  page.locator('#exportBtn').click()
 dl.value.save_as('/tmp/mia_studio_events.json')
 assert json.loads(Path('/tmp/mia_studio_events.json').read_text())['kind']=='mia_event_bank'
 page.locator('#stopBtn').click()
 with page.expect_download(timeout=60000) as dl:
  page.locator('#wavBtn').click()
 dest=Path('/tmp/MIA_Perception_Test.wav')
 dl.value.save_as(str(dest))
 print('render',page.evaluate('({peak:lastRender.peak,duration:lastRender.buffer.duration,rate:lastRender.buffer.sampleRate})'))
 assert page.evaluate('lastRender.peak')>.001
 assert page.evaluate('lastRender.peak')<.981
 print('errors',errors)
 if errors:raise AssertionError(errors)
 browser.close()
