import os,json,base64,urllib.request,urllib.error,hmac
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
PROMPT="""Interpretiere das Foto als handgezeichnetes Haltverbotsprotokoll (Negativ). Verstehe die räumliche Anordnung, nicht nur Text. Gib ausschließlich JSON mit street,date,qty,validity,entries,roads zurück. entries: Liste mit kind (Kennzeichen, Hausnummer, Laternenmast, Fahrzeug, VZ 283, X, Notiz), value, brand, side (A oder B nur wenn eindeutig), house, x,y (normierte Bildkoordinaten 0..1 oder null), uncertain (boolean). Ein Fahrzeug pro Eintrag; Kennzeichen und Marke zusammen, Hausnummern und Schilder in Reihenfolge, Pfeilrichtung im Zusatz brand, keine erfundenen Daten, unleserliche Stellen kennzeichnen. roads: Liste der sichtbaren Straßenverläufe mit name und points (normierte x,y). Kopfzeile vollständig soweit lesbar. Nicht aus Vermutungen ergänzen. Bei einem Kamerafoto statt Skizze erkenne nur sichtbare Objekte der angefragten Kategorie. Alle Vorschläge sind ungeprüft."""
class Handler(SimpleHTTPRequestHandler):
 def do_POST(self):
  if self.path!='/api/vision': return self.send_error(404)
  if self.headers.get('Origin') not in (None,'http://127.0.0.1:8080','http://localhost:8080'): return self.send_error(403)
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=16_000_000:return self.send_error(413)
   j=json.loads(self.rfile.read(n)); image=j['image']
   if not isinstance(image,str) or not image.startswith(('data:image/jpeg;base64,','data:image/png;base64,','data:image/webp;base64,','data:image/gif;base64,')):return self.send_error(400,'Use JPG, PNG or WebP')
   base64.b64decode(image.split(',',1)[1],validate=True)
   key=os.environ.get('OPENAI_API_KEY')
   if not key:return self.send_error(503,'OPENAI_API_KEY missing')
   mode=j.get('mode','sketch')
   if mode not in ('sketch','Kennzeichen','Hausnummer','Laternenmast','Fahrzeug'):return self.send_error(400)
   payload={'model':os.getenv('OPENAI_VISION_MODEL','gpt-4.1-mini'),'input':[{'role':'user','content':[{'type':'input_text','text':PROMPT+' Modus: '+mode},{'type':'input_image','image_url':image,'detail':'high'}]}],'text':{'format':{'type':'json_object'}},'store':False}
   req=urllib.request.Request('https://api.openai.com/v1/responses',data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=75) as f: result=json.load(f)
   raw=''.join(c['text'] for o in result.get('output',[]) for c in o.get('content',[]) if c.get('type')=='output_text')
   obj=json.loads(raw)
   if not isinstance(obj.get('entries'),list):raise ValueError('Invalid entries')
   data=json.dumps(obj,ensure_ascii=False).encode()
   self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
  except urllib.error.HTTPError as e:self.send_error(502,'OpenAI API error '+str(e.code))
  except Exception:self.send_error(502,'Vision request failed')
 def list_directory(self,path):return self.send_error(403)
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',8080),Handler).serve_forever()
