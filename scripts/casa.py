"""Lume online dal PC di casa, per iPhone e iPad tramite Tailscale.

Stesso servizio di Vercel (cloud.py + build in public/), ma pagine e video partono dall'IP di casa:
niente 403 di Cloudflare e niente quota Vercel. Ascolta solo su 127.0.0.1; dai dispositivi lo
raggiunge `tailscale serve`, cioe' solo chi e' nella rete Tailscale, e serve comunque il codice di accesso.

Avvio: python scripts/casa.py  (prima `npm run build` se e' cambiata l'interfaccia)
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ['LOCALAPPDATA']) / 'Lume'
PORT = 8795


def configure():
    os.environ['LUME_ACCESS_KEY'] = (DATA / 'cloud-access.txt').read_text(encoding='utf-8').strip()
    sync = DATA / 'database-sync.env'
    if sync.exists():  # progressi condivisi con la TV; senza, restano sul dispositivo
        for line in sync.read_text(encoding='utf-8').splitlines():
            key, _, value = line.partition('=')
            if key.strip() == 'LUME_DATABASE_URL':
                os.environ['LUME_DATABASE_URL'] = value.strip().strip('"')
    os.environ['LUME_TRAFFIC_LIMIT_GB'] = '0'  # il traffico di casa non conta sul tetto di Vercel
    if not (ROOT / 'public' / 'index.html').exists():
        sys.exit('Manca la build: esegui prima "npm run build" nella cartella lume.')


def build_app():
    sys.path.insert(0, str(ROOT))
    import cloud
    from starlette.staticfiles import StaticFiles

    static = StaticFiles(directory=str(ROOT / 'public'), html=True)
    # Stessi header di sicurezza che Vercel aggiunge da vercel.json.
    rules = json.loads((ROOT / 'vercel.json').read_text(encoding='utf-8'))['headers']
    common = [(h['key'].lower().encode(), h['value'].encode()) for r in rules if r['source'] == '/(.*)' for h in r['headers']]

    async def app(scope, receive, send):
        if scope['type'] == 'http' and scope.get('path', '').startswith('/api/'):
            return await cloud.app(scope, receive, send)

        async def with_headers(message):
            if message['type'] == 'http.response.start':
                message['headers'] = list(message.get('headers', [])) + common
            await send(message)
        await static(scope, receive, with_headers)
    return app


if __name__ == '__main__':
    configure()
    import uvicorn
    uvicorn.run(build_app(), host='127.0.0.1', port=PORT, log_level='warning')
