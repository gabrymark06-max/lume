from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
import os
from threading import Thread
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright, expect

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass

os.chdir(Path(__file__).resolve().parents[1])
server = ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory='web'))
Thread(target=server.serve_forever,daemon=True).start()
base = f'http://127.0.0.1:{server.server_port}'
image = 'https://fixture.example/poster.svg'
film = dict(title='Viaggio nella notte',url='https://fixture.example/film',kind='movie',year='2025',channel_id='a',poster=image,backdrop=image,description='Un ultimo viaggio attraverso la cittÃ , prima che sorga il sole.',rating=8.1)
series = dict(film,title='Viaggio oltre il mare',url='https://fixture.example/serie',kind='series',year='2024')
episodes = [dict(label=f'S{s} Â· E{e}',url=f'https://fixture.example/episodio-{s}-{e}',kind='page') for s,e in [(1,1),(1,2),(2,1)]]
hosts = [dict(label='Host A',url='https://fixture.example/host-a'),dict(label='Host B',url='https://fixture.example/host-b'),dict(label='Host C',url='https://fixture.example/host-c')]
scratch = TemporaryDirectory(prefix='lume-hls-check-')
fixture = Path(scratch.name)
run(['ffmpeg','-hide_banner','-loglevel','error','-f','lavfi','-i','testsrc2=size=320x180:rate=24',
     '-t','12','-c:v','libx264','-pix_fmt','yuv420p','-g','48','-sc_threshold','0',
     '-hls_time','2','-hls_list_size','0',str(fixture/'stream.m3u8')],check=True)
artwork = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 480"><defs><linearGradient id="g"><stop stop-color="#11182a"/><stop offset="1" stop-color="#8f4579"/></linearGradient></defs><rect width="900" height="480" fill="url(#g)"/><circle cx="670" cy="155" r="105" fill="#f4bb91"/><path d="M0 480V395L290 190 490 390 700 260 900 395V480Z" fill="#111529"/><path d="M0 480V430L210 340 430 455 740 360 900 405V480Z" fill="#1b2037"/></svg>"""
requests = []
def api(route):
    p = urlsplit(route.request.url)
    q = parse_qs(p.query)
    path = p.path
    if path == '/api/state': data = {'channels':[{'id':'a','name':'Canale di prova'}], 'favorites':[], 'progress':{}}
    elif path == '/api/home':
        data = {'hero':[film,series], 'platforms':[{'id':str(i),'name':f'Piattaforma {i}'} for i in range(10)], 'sections':[{'id':'top10','title':'Top 10', 'items':[dict(film,url=f'https://fixture.example/film-{i}',title=f'Viaggio nella notte {i}') for i in range(10)]}]}
    elif path == '/api/search': data = {'items':[film,series,dict(film,url='https://fixture.example/altro',year='2021',title='Viaggio, il ritorno')]}
    elif path == '/api/detail':
        url = q['url'][0]
        data = {'sources':hosts[1:]} if 'episodio-' in url else dict(series,episodes=episodes,sources=[hosts[0]]) if url == series['url'] else dict(film,sources=hosts)
    elif path == '/api/resolve':
        body=route.request.post_data_json
        requests.append(body['url'])
        data = {'sources':[],'error':'Host A offline'} if body['url']==hosts[0]['url'] else {'sources':[{'label':'Video '+body['url'][-1].upper(),'url':'https://fixture.example/stream.m3u8','kind':'hls'}]}
    elif path == '/api/media':
        media_path = Path(urlsplit(q['url'][0]).path).name
        body = (fixture/media_path).read_bytes()
        if media_path.endswith('.m3u8'):
            body = '\n'.join(line if line.startswith('#') else '/api/media?url=https%3A%2F%2Ffixture.example%2F'+line
                             for line in body.decode().splitlines()).encode()
        return route.fulfill(status=200,content_type='application/vnd.apple.mpegurl' if media_path.endswith('.m3u8') else 'video/mp2t',body=body)
    elif path == '/api/image': return route.fulfill(status=200,content_type='image/svg+xml',body=artwork)
    else: data = {}
    route.fulfill(json=data)

from urllib.parse import urlencode
from time import monotonic
healthy = False
fresh = []
failed_segments = []
def recovery_api(route):
    p=urlsplit(route.request.url)
    q=parse_qs(p.query)
    if p.path == '/api/resolve':
        body=route.request.post_data_json
        is_fresh=body.get('fresh') is True
        if is_fresh:
            fresh.append(body)
        if not is_fresh: requests.append(body['url'])
        folder='fresh' if is_fresh or body['url'].endswith(('host-b','host-c')) else 'initial'
        return route.fulfill(json={'sources':[{'label':'Sorgente HLS di prova','url':f'https://fixture.example/{folder}/stream.m3u8','kind':'hls'}]})
    if p.path == '/api/media':
        upstream=urlsplit(q['url'][0])
        folder,filename=upstream.path.strip('/').split('/')
        if filename.endswith('.m3u8'):
            lines=(fixture/filename).read_text().splitlines()
            text='\n'.join(line if line.startswith('#') else '/api/media?'+urlencode({'url':f'https://fixture.example/{folder}/{line}'})
                           for line in lines)+'\n'
            return route.fulfill(status=200,content_type='application/vnd.apple.mpegurl',body=text)
        if not healthy and folder=='initial' and filename!='stream0.ts':
            failed_segments.append(filename)
            return route.fulfill(status=503,body='Segmento indisponibile')
        return route.fulfill(status=200,content_type='video/mp2t',body=(fixture/filename).read_bytes())
    return api(route)

with sync_playwright() as pw, pw.chromium.launch(channel='chrome',args=['--mute-audio']) as browser:
    page=browser.new_page(viewport={'width':1280,'height':720},service_workers='block')
    errors=[]
    page.on('pageerror',lambda error: errors.append(str(error)))
    page.route('**/api/**',recovery_api)
    vendor=Path('web/vendor/hls.min.js').read_text(encoding='utf-8')
    page.route('**/vendor/hls.min.js',lambda r:r.fulfill(
        content_type='text/javascript',body=vendor+"""
          ;window.Hls = class extends window.Hls {
            constructor(config) {
              super({...config,fragLoadPolicy:{default:{maxTimeToFirstByteMs:1500,maxLoadTimeMs:2000,timeoutRetry:null,errorRetry:null}}});
              window.fixtureHls=this;
              window.fixtureEngines=(window.fixtureEngines||0)+1;
            }
          };
        """))
    page.goto(base+'/?tv=1')
    page.locator('[data-start-title]').click()
    page.wait_for_function("() => document.querySelector('#video').currentTime > 0.4 && window.fixtureEngines === 1")
    assert failed_segments
    assert page.locator('#player-message').is_hidden()
    assert not fresh
    page.wait_for_function("() => window.fixtureEngines === 2 && document.querySelector('#video').currentTime > 5.2",timeout=26000)
    assert len(fresh)==1 and fresh[0]['url'].endswith('host-a')
    assert page.locator('#player-message').is_hidden()
    previous=page.locator('#video').evaluate('(video)=>video.currentTime')
    page.evaluate("""() => window.fixtureHls.trigger(Hls.Events.ERROR,{
        type:Hls.ErrorTypes.MEDIA_ERROR,details:Hls.ErrorDetails.BUFFER_APPEND_ERROR,
        fatal:true,error:new Error('Errore decoder simulato')
    })""")
    page.wait_for_function("(position) => window.fixtureEngines === 3 && document.querySelector('#video').currentTime > position + .3",arg=previous,timeout=12000)
    assert page.evaluate('window.fixtureHls.autoLevelCapping') == 0
    expect(page.locator('#video')).to_have_attribute('data-frame-ready','')
    expect(page.locator('#player-message')).to_be_hidden()
    page.evaluate("""() => {
        document.querySelector('#video-frame').classList.add('controls-hidden');
        window.fixtureHls.trigger(Hls.Events.ERROR,{
            type:Hls.ErrorTypes.MEDIA_ERROR,details:Hls.ErrorDetails.BUFFER_APPEND_ERROR,
            fatal:true,error:new Error('Errore decoder persistente')
        });
    }""")
    # Se il browser offre HLS nativo, lo prova prima dell'host successivo.
    page.wait_for_function("() => !document.querySelector('#video').src.startsWith('blob:') || window.fixtureEngines === 4")
    if page.evaluate("!document.querySelector('#video').src.startsWith('blob:')"):
        page.locator('#video').evaluate("video => video.dispatchEvent(new Event('error'))")
    page.wait_for_function("(position) => window.fixtureEngines === 4 && document.querySelector('#video').currentTime > position + .2",arg=previous,timeout=12000)
    assert requests == ['https://fixture.example/host-a','https://fixture.example/host-b'], requests
    expect(page.locator('#player-message')).to_be_hidden()
    expect(page.locator('#video')).to_have_attribute('data-frame-ready','')
    # Esaurisce i motori e gli host, senza ricominciare da A o creare cicli.
    for count in (4,5,6,7):
        page.wait_for_function('(count) => window.fixtureEngines === count',arg=count)
        page.evaluate("""() => {
            HTMLMediaElement.prototype.canPlayType = () => '';
            window.fixtureHls.trigger(Hls.Events.ERROR,{
                type:Hls.ErrorTypes.MEDIA_ERROR,fatal:true
            });
        }""")
        page.wait_for_timeout(200)
    expect(page.locator('#player-message')).to_contain_text('Nessuna delle sorgenti',timeout=8000)
    assert requests == ['https://fixture.example/host-a','https://fixture.example/host-b','https://fixture.example/host-c'], requests
    assert page.evaluate('window.fixtureEngines') == 7
    assert not errors, errors
    print('OK: rinnovo URL, recupero decoder, motore nativo, cambio host dal punto raggiunto e arresto senza cicli se tutti falliscono.',flush=True)
    page.close()
    healthy = True
    requests.clear()
    page = browser.new_page(viewport={'width':1280,'height':720},service_workers='block')
    page.route('**/api/**',recovery_api)
    page.add_init_script("HTMLMediaElement.prototype.canPlayType = () => ''")
    page.goto(base+'/?tv=1')
    page.locator('[data-start-title]').click()
    page.wait_for_function("document.querySelector('#video').currentTime > .4")
    position = page.locator('#video').evaluate('(video)=>video.currentTime')
    page.locator('#video').evaluate("""video => {
        video.pause();
        window.realNow = Date.now.bind(Date);
        Date.now = () => realNow() + 26000;
    }""")
    page.wait_for_timeout(1200)
    assert len(requests) == 1, 'La pausa volontaria non deve cambiare host'
    page.locator('#video').evaluate("""video => {
        Object.defineProperty(video,'paused',{get:()=>false,configurable:true});
        Date.now = () => realNow() + 52000;
    }""")
    page.wait_for_timeout(1200)
    page.evaluate('Date.now = () => realNow() + 104000')
    page.wait_for_timeout(2500)
    assert requests == ['https://fixture.example/host-a','https://fixture.example/host-b'], requests
    assert page.locator('#video').evaluate('(video)=>video.currentTime') >= position - .1
    page.locator('#player-dialog').evaluate('(dialog)=>dialog.close()')
    page.wait_for_timeout(1200)
    assert not page.locator('#player-dialog').evaluate('(dialog)=>dialog.open')
    assert len(requests) == 2
    print('OK: blocco senza errore recuperato; pausa volontaria rispettata; chiusura annulla i recuperi.',flush=True)
    page.close()

    # 3. Rinnovo preventivo del token HLS (t=&e=) via xhrSetup e recupero anche dopo un secondo blocco su singolo host.
    token_state = {'calls': 0}
    signed_segments = []
    def token_api(route):
        p_url = urlsplit(route.request.url)
        q_url = parse_qs(p_url.query)
        if p_url.path == '/api/detail':
            return route.fulfill(json=dict(film, sources=[hosts[0]]))
        if p_url.path == '/api/resolve':
            token_state['calls'] += 1
            tok = f'fresh-tok-{token_state['calls']}' if token_state['calls'] > 1 else 'initial-tok'
            exp = 9999999999999 if token_state['calls'] > 1 else 1000
            return route.fulfill(json={'sources': [{'label': 'Player HLS', 'url': f'https://fixture.example/hls/1/stream.m3u8?t={tok}&e={exp}&b=1', 'kind': 'hls'}]})
        if p_url.path == '/api/media':
            target_url = q_url['url'][0]
            upstream = urlsplit(target_url)
            filename = Path(upstream.path).name
            if filename.endswith('.m3u8'):
                lines = (fixture / 'stream.m3u8').read_text().splitlines()
                body = '\n'.join(
                    line if line.startswith('#') else '/api/media?' + urlencode({'url': f'https://fixture.example/hls/1/{line}?t=initial-tok&e=1000&b=1'})
                    for line in lines
                ) + '\n'
                return route.fulfill(status=200, content_type='application/vnd.apple.mpegurl', body=body)
            signed_segments.append(target_url)
            if 't=fresh-tok-' not in target_url:
                return route.fulfill(status=422, json={'error': 'Token scaduto'})
            return route.fulfill(status=200, content_type='video/mp2t', body=(fixture / filename).read_bytes())
        return api(route)

    page = browser.new_page(viewport={'width': 1280, 'height': 720}, service_workers='block')
    page.route('**/api/**', token_api)
    page.goto(base + '/?tv=1')
    page.locator('[data-start-title]').click()
    page.wait_for_function("document.querySelector('#video').currentTime > 0.5", timeout=12000)
    assert any('t=fresh-tok-' in u for u in signed_segments), signed_segments
    assert token_state['calls'] >= 2, token_state['calls']
    # Simula avanzamento oltre 8s seguito da un secondo blocco sullo stesso singolo host.
    page.evaluate("() => { document.querySelector('#video').currentTime = 8.5; }")
    page.wait_for_timeout(1200)
    calls_before = token_state['calls']
    page.locator('#video').evaluate("video => video.dispatchEvent(new Event('error'))")
    page.wait_for_function("() => document.querySelector('#video').getAttribute('data-frame-ready') !== null && !document.querySelector('#video-frame').classList.contains('media-failed')", timeout=12000)
    assert token_state['calls'] > calls_before, (calls_before, token_state['calls'])
    assert page.locator('#player-message').is_hidden()
    print('OK: rinnovo token HLS nei segmenti senza interrompere il video e recupero multiplo anche con singolo host.', flush=True)
    page.close()
    # 4. Errore HTTP422 reale nel gateway cloud: fallback e rinnovo senza bloccare la coda RPC.
    from types import SimpleNamespace
    cloud_attempts = []
    permanent = False
    class CloudRoute:
        def __init__(self, route, body):
            self.route, self.body = route, body
            self.request = SimpleNamespace(url=base+body['path'], post_data_json=body.get('data',{}))
        def fulfill(self, **kwargs):
            if 'json' in kwargs:
                kwargs['json'] = {'result':kwargs['json'],'state':self.body.get('state',{})}
            return self.route.fulfill(**kwargs)
    def cloud_api(route):
        path = urlsplit(route.request.url).path
        if path == '/api/session':
            return route.fulfill(json={'authenticated':True})
        if path != '/api/cloud':
            return api(route)
        body = route.request.post_data_json
        proxy = CloudRoute(route,body)
        if body['path'] == '/api/resolve':
            data = body['data']
            cloud_attempts.append((data['url'],data.get('fresh',False)))
            if permanent or not data.get('fresh') or data['url'] != hosts[1]['url']:
                return proxy.fulfill(status=422,json={'error':'Nessun flusso video diretto rilevato.'})
        return api(proxy)
    page = browser.new_page(viewport={'width':1280,'height':720},service_workers='block')
    page.route('**/runtime-config.js',lambda route:route.fulfill(content_type='text/javascript',body='window.LUME_CLOUD=true;'))
    page.route('**/api/**',cloud_api)
    page.goto(base+'/?tv=1')
    page.locator('[data-start-title]').click()
    page.wait_for_function("document.querySelector('#video').currentTime > .4",timeout=15000)
    assert cloud_attempts == [(h['url'],False) for h in hosts]+[(h['url'],True) for h in hosts[:2]],cloud_attempts
    expect(page.locator('#source-feedback')).to_be_hidden()
    page.locator('#player-dialog').evaluate('(dialog)=>dialog.close()')
    page.locator('#detail-dialog').evaluate('(dialog)=>dialog.close()')
    permanent = True
    cloud_attempts.clear()
    page.locator('[data-start-title]').click()
    expect(page.locator('#source-feedback')).to_contain_text('Nessun flusso',timeout=12000)
    assert len(cloud_attempts) == 6,cloud_attempts
    assert not page.locator('#player-dialog').evaluate('(dialog)=>dialog.open')
    print('OK: HTTP422 cloud supera gli host falliti, ritenta con dati freschi e termina dopo due giri se tutti falliscono.',flush=True)
    page.close()
server.shutdown()
scratch.cleanup()
