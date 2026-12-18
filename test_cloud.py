"""Verifica isolamento tra browser, accesso e superficie cloud senza rete."""
import os
import time
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from requests import Response
import cloud


class CloudTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {'LUME_ACCESS_KEY': 'test-secret-with-entropy', 'LUME_CLOUD_DEV': '1'})
        self.env.start()
        self.client = TestClient(cloud.app, base_url='https://lume.test')
        self.headers = {'Origin': 'https://lume.test'}

    def tearDown(self):
        self.client.close()
        self.env.stop()

    def login(self):
        return self.client.post('/api/session',json={'code':'test-secret-with-entropy'},headers=self.headers)

    def rpc(self, path, state=None, data=None, method='GET'):
        return self.client.post('/api/cloud',json={'path':path,'state':state or {},'data':data or {},'method':method},headers=self.headers)

    def test_unauthenticated_cannot_read_or_proxy(self):
        self.assertEqual(self.rpc('/api/state').status_code,401)
        self.assertEqual(self.client.get('/api/media?url=https://example.com').status_code,401)

    def test_cookie_is_private_and_signed(self):
        result=self.login()
        self.assertEqual(result.status_code,200)
        self.assertIn('HttpOnly',result.headers['set-cookie'])
        self.assertIn('Secure',result.headers['set-cookie'])
        self.assertFalse(cloud.valid_session(str(int(time.time()+100))+'.fake'))
        self.assertFalse(cloud.valid_session('broken'))

    def test_rejects_other_origin_and_missing_configuration(self):
        self.assertEqual(self.client.post('/api/session',json={'code':'x'},headers={'Origin':'https://evil.test'}).status_code,403)
        with patch.dict(os.environ,{'LUME_ACCESS_KEY':''}):
            self.assertEqual(self.client.get('/api/session').status_code,503)

    def test_state_isolated_and_engine_restored(self):
        self.login()
        previous=cloud.engine.STATE
        a=self.rpc('/api/state',{'favorites':[{'title':'Browser A','url':'https://example.com/a'}]}).json()
        b=self.rpc('/api/state',{}).json()
        self.assertEqual(a['result']['favorites'][0]['title'],'Browser A')
        self.assertEqual(b['result']['favorites'],[])
        self.assertIs(cloud.engine.STATE,previous)

    def test_no_native_operations_or_arbitrary_routes(self):
        self.login()
        for path in ('/api/mpv','/api/library/pick','/index.html','https://evil.test/api/state'):
            self.assertEqual(self.rpc(path,data={},method='POST').status_code,404)
        self.assertEqual(self.rpc('/api/downloads',data={},method='POST').status_code,422)
        self.assertEqual(self.rpc('/api/library',{'library_paths':['/etc']}).json()['result']['items'],[])

    def test_media_proxy_serves_https_8443_playlist_and_segment(self):
        self.login()
        manifest = 'https://media.example:8443/video/playlist.m3u8'
        segment = 'https://media.example:8443/video/segment.ts'

        def upstream(url, **_):
            response = Response()
            response.status_code = 200
            response.url = url
            if url == manifest:
                response.headers['Content-Type'] = 'application/vnd.apple.mpegurl'
                response._content = b'#EXTM3U\n#EXTINF:4,\nsegment.ts\n'
            else:
                self.assertEqual(url, segment)
                response.headers['Content-Type'] = 'video/mp2t'
                response._content = b'video fixture'
            response._content_consumed = True
            return response

        with (
            patch('socket.getaddrinfo', return_value=[(0, 0, 0, '', ('8.8.8.8', 8443))]),
            patch.object(cloud.engine.requests, 'get', side_effect=upstream) as request,
        ):
            result = self.client.get('/api/media', params={'url': manifest})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(self.client.get(result.text.splitlines()[-1]).content, b'video fixture')
            self.assertEqual(self.client.get('/api/image', params={'url': manifest}).status_code, 422)
            self.assertEqual(request.call_count, 2)

    def test_image_is_cached_on_device_and_errors_are_not(self):
        self.login()
        poster = 'https://img.example/poster.jpg'

        def upstream(url, **_):
            response = Response()
            response.status_code, response.url = 200, url
            response.headers['Content-Type'] = 'image/jpeg'
            response._content, response._content_consumed = b'jpeg', True
            return response

        with (
            patch('socket.getaddrinfo', return_value=[(0, 0, 0, '', ('8.8.8.8', 443))]),
            patch.object(cloud.engine.requests, 'get', side_effect=upstream),
        ):
            result = self.client.get('/api/image', params={'url': poster})
        self.assertEqual(result.content, b'jpeg')
        self.assertEqual(result.headers['cache-control'], 'private, max-age=604800, immutable')
        failed = self.client.get('/api/image', params={'url': 'http://127.0.0.1/x.jpg'})
        self.assertEqual(failed.headers['cache-control'], 'no-store')
        self.assertEqual(self.rpc('/api/state').headers['cache-control'], 'no-store')

    def test_traffic_cap_stops_media_and_counts_bytes(self):
        self.login()
        sql = []

        class Connection:
            def __init__(self, total): self.total = total
            def __enter__(self): return self
            def __exit__(self, *_): return False
            def execute(self, query, params=()):
                sql.append((query, params))
                total = self.total
                return type('Cursor', (), {'fetchone': lambda _: (total,)})()

        import watching
        fresh = {'pending': 0, 'flushed': time.time(), 'total': 0, 'read': 0.0}
        with patch.dict(os.environ, {'LUME_DATABASE_URL': 'postgres://test'}), patch.dict(cloud.TRAFFIC, fresh):
            with patch.object(watching, 'connect', return_value=Connection(cloud.TRAFFIC_LIMIT)):
                self.assertEqual(self.client.get('/api/media', params={'url': 'https://media.example/a.ts'}).status_code, 429)
            cloud.TRAFFIC['read'] = 0.0
            with patch.object(watching, 'connect', return_value=Connection(0)):
                self.assertFalse(cloud.traffic_over_limit())
                cloud.count_traffic(5_000_000)
                self.assertEqual(cloud.TRAFFIC['pending'], 5_000_000)  # sotto soglia: niente scrittura
                cloud.count_traffic(20_000_000)
            self.assertEqual(sql[-1][1], (25_000_000,))
            self.assertEqual(cloud.TRAFFIC['total'], 25_000_000)
            with patch.object(watching, 'connect', side_effect=OSError):
                cloud.count_traffic(30_000_000)
                self.assertEqual(cloud.TRAFFIC['pending'], 30_000_000)  # ritentato più tardi
                cloud.TRAFFIC['read'] = 0.0
                self.assertFalse(cloud.traffic_over_limit())  # database giù: il film continua

    def test_settings_roundtrip(self):
        self.login()
        a=self.rpc('/api/settings',data={'poster_size':'large'},method='POST').json()
        self.assertEqual(a['result']['settings']['poster_size'],'large')
        b=self.rpc('/api/settings',state=a['state']).json()
        self.assertEqual(b['result']['settings']['poster_size'],'large')
        self.assertEqual(self.rpc('/api/state',{'channels':[{}]}).status_code,422)

    def test_old_tv_client_uploads_and_reads_shared_episode_progress(self):
        import watching
        self.login()
        saved = {}

        def sync(data):
            for change in data['changes']:
                entry = watching.clean_change(change)
                key = (data['profile'].lower(), entry['url'])
                if entry['updated_at'] > saved.get(key, {}).get('updated_at', -1):
                    saved[key] = entry
            return {'entries': [entry for (profile, _), entry in saved.items()
                                if profile == data['profile'].lower()]}

        episode = {'url': 'https://example.com/mr-robot/4', 'title': 'Mr. Robot S1 E4',
                   'series_url': 'https://example.com/mr-robot',
                   'episode': {'label': 'S1 E4'}}
        bedroom = {'profiles': [{'id': 'bedroom', 'name': 'Principale'}], 'active_profile': 'bedroom',
                   'history': [{'media': episode, 'watched_at': time.time() - 60}],
                   'progress': {episode['url']: {'position': 2500, 'duration': 3000}}}
        kitchen = {'profiles': [{'id': 'kitchen', 'name': 'Principale'}], 'active_profile': 'kitchen'}
        with patch.dict(os.environ, {'LUME_DATABASE_URL': 'test'}), patch.object(watching, 'sync', side_effect=sync):
            self.rpc('/api/state', bedroom)
            result = self.rpc('/api/state', kitchen).json()['result']
            self.assertEqual(result['progress'][episode['url']]['position'], 2500)
            self.assertEqual(result['history'][0]['media']['episode']['label'], 'S1 E4')
            self.rpc('/api/progress', bedroom, {'url': episode['url'], 'position': 2700,
                                              'duration': 3000, 'media': episode}, 'POST')
            # Una schermata rimasta aperta non può sovrascrivere un punto più recente.
            self.rpc('/api/state', bedroom)
            result = self.rpc('/api/history', kitchen).json()['result']
            self.assertEqual(result['progress'][episode['url']]['position'], 2700)
            self.rpc('/api/history', kitchen, {'url': episode['url']}, 'DELETE')
            self.assertEqual(self.rpc('/api/state', bedroom).json()['result']['history'], [])

    def test_resolve_failure_keeps_cloud_session_usable(self):
        self.login()
        with patch.object(cloud.engine, 'resolve', side_effect=cloud.engine.SourceError('Nessun flusso video diretto rilevato.')):
            result = self.rpc('/api/resolve', data={'url':'https://host.example/film'}, method='POST')
        self.assertEqual(result.status_code,422)
        self.assertIn('Nessun flusso',result.json()['result']['error'])
        with patch.object(cloud.engine, 'resolve', return_value=[{'url':'https://host.example/film.m3u8','kind':'hls'}]) as resolve:
            result = self.rpc('/api/resolve', data={'url':'https://host.example/film','fresh':True}, method='POST')
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()['result']['sources'][0]['kind'],'hls')
        resolve.assert_called_once_with('https://host.example/film','',fresh=True)

    def test_denied_page_is_fetched_by_android_app(self):
        import base64, gzip
        self.login()
        state = {'channels':[{'id':'c','name':'C','url':'https://cinema.example/'}]}
        page = '<a href="/titles/42-film" data-title="Il film"><img src="/cover.jpg"></a>'
        packed = lambda text: base64.b64encode(gzip.compress(text.encode())).decode()
        call = lambda **extra: self.client.post('/api/cloud',json={'path':'/api/catalog?channel=c','state':state,'data':{},'method':'GET',**extra},headers=self.headers)
        denied = cloud.engine.DeniedError('La sorgente nega l’accesso (HTTP 403).')
        with patch.object(cloud.engine, 'request_url', side_effect=denied) as remote:
            self.assertEqual(call().status_code,422)  # browser senza app: errore di sempre
            need = call(relay=True,pages={})
            self.assertEqual(need.status_code,409)
            self.assertEqual(need.json()['need'][0]['url'],'https://cinema.example/')
            self.assertIn('User-Agent',need.json()['need'][0]['headers'])
            calls = remote.call_count
            done = call(relay=True,pages={'https://cinema.example/':{'final':'https://cinema.example/','type':'text/html','body':packed(page)}})
            self.assertEqual(done.status_code,200)
            self.assertEqual(done.json()['result']['items'][0]['title'],'Il film')
            self.assertEqual(remote.call_count,calls)
            self.assertNotIn(('https://cinema.example/',''),cloud.engine.CACHE)
            failed = call(relay=True,pages={'https://cinema.example/':{'error':'La sorgente nega l’accesso anche dal dispositivo (HTTP 403).'}})
            self.assertEqual(failed.status_code,422)
            self.assertIn('anche dal dispositivo',failed.json()['result']['error'])
            huge = call(relay=True,pages={'https://cinema.example/':{'final':'https://cinema.example/','body':packed(' '*(9*1024*1024))}})
            self.assertIn('8 MB',huge.json()['result']['error'])
            self.assertIsNone(cloud.engine.RELAY)
        with patch.object(cloud.engine, 'request_url', side_effect=denied), patch.object(cloud.engine, 'public_url', side_effect=lambda url, **_: url):
            video = self.rpc('/api/resolve', data={'url':'https://cdn.example/film.mp4'}, method='POST')
            self.assertEqual(video.status_code,422)
            video = self.client.post('/api/cloud',json={'path':'/api/resolve','state':{},'data':{'url':'https://cdn.example/film.mp4'},'method':'POST','relay':True,'pages':{}},headers=self.headers)
            self.assertEqual(video.status_code,200)  # il video lo scarica l'app

if __name__=='__main__':
    unittest.main()
