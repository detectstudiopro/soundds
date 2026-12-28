"""Estrés LOCAL/mock SoundDS Spotify metadatos. Nunca producción/VPS.
Uso: python3 tests/estres_spotify_metadatos.py
"""
import os, sys, time, statistics, concurrent.futures
BASE=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,BASE)
os.environ.update(SPOTIFY_CLIENT_ID="mock",SPOTIFY_CLIENT_SECRET="mock")
from motor import fuentes, spotify_metadatos as sp

ESTILOS=["pop","rock","jazz","clásica","flamenco","reguetón","electrónica","folk",
"metal","blues","soul","punk","indie","country","rap","salsa","tango","ópera",
"ambient","funk"]
CANCIONES=[(f"Canción {e} {i}",f"Artista {e} {i%37}",180+i%90)
           for e in ESTILOS for i in range(30)]  # 600

def proveedor(nombre):
 def f(q,limite,**kw):
  # latencia local simulada determinista, sin red
  time.sleep(0.002)
  titulo=q.rsplit(" Artista",1)[0]
  return [fuentes.Candidato(nombre,"id-"+nombre,titulo+" (Official Video)",
          "Artista",duracion=200,portada="video.jpg",version_album=True)]
 return f

def http_ok(url,**kw):
 time.sleep(0.003)
 return {"tracks":{"items":[{"id":"sp1","name":"Canción pop 1","duration_ms":200000,
  "artists":[{"name":"Artista"}],"album":{"name":"Álbum","release_date":"2020",
  "images":[{"url":"album.jpg"}]},"external_ids":{"isrc":"ISRC1"}}]}}

def medir(fn,n=120):
 ts=[]
 for i in range(n):
  t=time.perf_counter(); fn(i); ts.append((time.perf_counter()-t)*1000)
 ts.sort(); return {"media_ms":round(statistics.mean(ts),2),
  "p50_ms":round(ts[len(ts)//2],2),"p95_ms":round(ts[int(len(ts)*.95)-1],2),
  "max_ms":round(ts[-1],2)}

def main():
 fuentes.PROVEEDORES=[(n,proveedor(n)) for n in
  ("youtube","deezer","itunes","musicbrainz","archive.org")]
 sp._token.update(valor="tok",hasta=9999999999)
 consultas=[f"{t} {a}" for t,a,d in CANCIONES]
 os.environ["SOUNDDS_SPOTIFY_METADATOS"]="0"
 antes=medir(lambda i:fuentes.buscar(consultas[i%len(consultas)],limite=20))
 os.environ.pop("SOUNDDS_SPOTIFY_METADATOS",None)
 sp._http_json=http_ok; sp._cache.clear(); sp._circuito_hasta=0
 despues=medir(lambda i:fuentes.buscar(consultas[i%len(consultas)],limite=20))
 cache=medir(lambda i:fuentes.buscar(consultas[0],limite=20))
 # fallos: cada uno una intentada, sin bucle
 fallos={}
 for nombre,fn in [
  ("timeout",lambda *a,**k:(_ for _ in ()).throw(TimeoutError())),
  ("http429",lambda *a,**k:(_ for _ in ()).throw(Exception("429"))),
  ("malformado",lambda *a,**k:{"tracks":{"items":"no"}}),
  ("vacio",lambda *a,**k:{"tracks":{"items":[]}}),
  ("sin_coincidencia",lambda *a,**k:{"tracks":{"items":[{"name":"Otra","artists":[{"name":"Nadie"}]}]}})]:
  sp._cache.clear(); sp._circuito_hasta=0; sp._http_json=fn
  t=time.perf_counter(); r=fuentes.buscar("Canción pop 1 Artista",limite=20)
  fallos[nombre]={"resultados":len(r),"ms":round((time.perf_counter()-t)*1000,2)}
 # concurrencia local hasta degradación observable
 sp._http_json=http_ok; sp._cache.clear(); sp._circuito_hasta=0
 concurrencia={}
 for usuarios in (1,4,8,16,32,64,128,256):
  def trabajo(i): return fuentes.buscar(consultas[i%len(consultas)],limite=20)
  t=time.perf_counter()
  with concurrent.futures.ThreadPoolExecutor(max_workers=usuarios) as ex:
   res=list(ex.map(trabajo,range(usuarios*4)))
  seg=time.perf_counter()-t
  concurrencia[str(usuarios)]={"consultas":len(res),"segundos":round(seg,3),
   "consultas_s":round(len(res)/seg,1),
   "ms_por_consulta":round(seg*1000/len(res),2)}
 print({"canciones_estilos":len(CANCIONES),"estilos":len(ESTILOS),
  "antes_sin_spotify":antes,"despues_con_spotify_mock":despues,
  "cache_caliente":cache,"fallos":fallos,"concurrencia":concurrencia})
if __name__=="__main__": main()
