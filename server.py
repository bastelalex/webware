import os,json,base64,urllib.request,urllib.error,hmac
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
PROMPT="""Interpretiere das Foto als handgezeichnetes Haltverbotsprotokoll (Negativ). Verstehe die räumliche Anordnung, nicht nur Text. Gib ausschließlich JSON mit street,date,qty,validity,entries,roads zurück. entries: Liste mit kind (Kennzeichen, Hausnummer, Laternenmast, Fahrzeug, VZ 283, X, Notiz), value, brand, side (A oder B nur wenn eindeutig), house, x,y (normierte Bildkoordinaten 0..1 oder null), uncertain (boolean). Ein Fahrzeug pro Eintrag; Kennzeichen und Marke zusammen, Hausnummern und Schilder in Reihenfolge, Pfeilrichtung im Zusatz brand, keine erfundenen Daten, unleserliche Stellen kennzeichnen. roads: Liste der sichtbaren Straßenverläufe mit name und points (normierte x,y). Kopfzeile vollständig soweit lesbar. Nicht aus Vermutungen ergänzen. Bei einem Kamerafoto statt Skizze erkenne nur sichtbare Objekte der angefragten Kategorie. Alle Vorschläge sind ungeprüft."""
class Handler(SimpleHTTPRequestHandler):
 def do_POST(self):
  if self.path!='/api/vision': return self.send_error(404)
  allowed={'http://127.0.0.1:8080','http://localhost:8080'}
  if os.getenv('CODESPACE_NAME') and os.getenv('GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN'):
   allowed.add('https://'+os.environ['CODESPACE_NAME']+'-8080.'+os.environ['GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN'])
  if self.headers.get('Origin') not in allowed: return self.send_error(403)
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=16_000_000:return self.send_error(413)
   j=json.loads(self.rfile.read(n)); image=j['image']
   if not isinstance(image,str) or not image.startswith(('data:image/jpeg;base64,','data:image/png;base64,','data:image/webp;base64,','data:image/gif;base64,')):return self.send_error(400,'Use JPG, PNG or WebP')
   base64.b64decode(image.split(',',1)[1],validate=True)
   mode=j.get('mode','sketch')
   if mode not in ('sketch','Kennzeichen','Hausnummer','Laternenmast','Fahrzeug'):return self.send_error(400)
   from copilot_vision import interpret
   import asyncio
   raw=asyncio.run(interpret(image,PROMPT+' Modus: '+mode))
   obj=json.loads(raw)
   if not isinstance(obj.get('entries'),list):raise ValueError('Invalid entries')
   data=json.dumps(obj,ensure_ascii=False).encode()
   self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
  except urllib.error.HTTPError as e:self.send_error(502,'OpenAI API error '+str(e.code))
  except Exception as e:
   print('Copilot Vision:',type(e).__name__,flush=True)
   self.send_error(502,'Copilot Vision failed; check model availability and authentication')
 def do_GET(self):
  if self.path=='/api/health':
   data=json.dumps({'status':'server running','provider':'copilot','model':os.getenv('COPILOT_MODEL','gpt-6.3-astra'),'model_verified':False}).encode()
   self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(data);return
  if self.path.split('?')[0] not in ('/','/index.html','/geo.html','/streetbuilder.html','/catalog.js'):return self.send_error(404)
  return super().do_GET()
 def list_directory(self,path):return self.send_error(403)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0' if os.getenv('CODESPACES')=='true' else '127.0.0.1',8080),Handler).serve_forever()
