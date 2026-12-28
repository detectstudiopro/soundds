"""Estrés SoundDS Deezer metadatos. Local/mock por defecto; --real consulta
la API pública de Deezer (sin claves) con canciones reales de 20 estilos,
ritmo prudente (~8/s, límite publicado ~50/5 s por IP). Nunca producción/VPS.
Uso: python3 tests/estres_deezer_metadatos.py [--real]
"""
import os, sys, time, statistics, concurrent.futures
BASE=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,BASE)
from motor import fuentes, deezer_metadatos as dz

ESTILOS=["pop","rock","jazz","clásica","flamenco","reguetón","electrónica","folk",
"metal","blues","soul","punk","indie","country","rap","salsa","tango","ópera",
"ambient","funk"]
CANCIONES=[(f"Canción {e} {i}",f"Artista {e} {i%37}",180+i%90)
           for e in ESTILOS for i in range(30)]  # 600

REALES={
"pop":["Viva la Vida Coldplay","Shape of You Ed Sheeran","Blinding Lights The Weeknd","Levitating Dua Lipa","As It Was Harry Styles","Bad Guy Billie Eilish","Rolling in the Deep Adele","Halo Beyoncé","Uptown Funk Bruno Mars","Perfect Ed Sheeran","Someone Like You Adele","All of Me John Legend","Thinking Out Loud Ed Sheeran","Stay Justin Bieber","Flowers Miley Cyrus"],
"rock":["Bohemian Rhapsody Queen","Hotel California Eagles","Sweet Child O Mine Guns N Roses","Smells Like Teen Spirit Nirvana","Back in Black AC/DC","Stairway to Heaven Led Zeppelin","Imagine John Lennon","Hey Jude The Beatles","Wonderwall Oasis","Creep Radiohead","One U2","Lose Yourself Eminem","Californication Red Hot Chili Peppers","Zombie The Cranberries","Nothing Else Matters Metallica"],
"jazz":["Take Five Dave Brubeck","So What Miles Davis","My Favorite Things John Coltrane","What a Wonderful World Louis Armstrong","Fly Me to the Moon Frank Sinatra","Summertime Ella Fitzgerald","Blue in Green Miles Davis","Take the A Train Duke Ellington","Feeling Good Nina Simone","Misty Erroll Garner","Autumn Leaves Cannonball Adderley","Round Midnight Thelonious Monk","Sing Sing Sing Benny Goodman","In the Mood Glenn Miller","Georgia on My Mind Ray Charles"],
"clásica":["Clair de Lune Debussy","Moonlight Sonata Beethoven","Nocturne Chopin","Canon in D Pachelbel","Für Elise Beethoven","The Four Seasons Vivaldi","Gymnopédie No 1 Satie","Prelude in C Major Bach","Bolero Ravel","Swan Lake Tchaikovsky","Ave Maria Schubert","Eine kleine Nachtmusik Mozart","Ode to Joy Beethoven","Hungarian Rhapsody Liszt","Adagio for Strings Barber"],
"flamenco":["Entre dos aguas Paco de Lucía","La leyenda del tiempo Camarón","Volando voy Camarón","Soy gitano Camarón","Bamboleo Gipsy Kings","Djobi Djoba Gipsy Kings","María de la O Marifé de Triana","La bien pagá Miguel de Molina","Ojos verdes Concha Piquer","Tatuaje Concha Piquer","Como el agua Camarón","Almoraima Paco de Lucía","Río ancho Paco de Lucía","La tarara Estrella Morente","Alegría de vivir Ray Heredia"],
"reguetón":["Despacito Luis Fonsi","Gasolina Daddy Yankee","Dákiti Bad Bunny","Tití me preguntó Bad Bunny","La bicicleta Carlos Vives","Danza kuduro Don Omar","Limbo Daddy Yankee","Con calma Daddy Yankee","China Anuel AA","Provenza Karol G","Bichota Karol G","Tusa Karol G","Pepas Farruko","La noche de anoche Bad Bunny","Yonaguni Bad Bunny"],
"electrónica":["One More Time Daft Punk","Get Lucky Daft Punk","Titanium David Guetta","Wake Me Up Avicii","Levels Avicii","Animals Martin Garrix","Faded Alan Walker","Lean On Major Lazer","Closer Chainsmokers","Starboy The Weeknd","Midnight City M83","Strobe Deadmau5","Opus Eric Prydz","Adagio for Strings Tiësto","Sandstorm Darude"],
"folk":["Blowin in the Wind Bob Dylan","The Sound of Silence Simon Garfunkel","Hallelujah Leonard Cohen","Wish You Were Here Pink Floyd","Scarborough Fair Simon Garfunkel","El condor pasa Simon Garfunkel","Gracias a la vida Mercedes Sosa","Alfonsina y el mar Mercedes Sosa","Mediterráneo Joan Manuel Serrat","Paraules d amor Joan Manuel Serrat","L estaca Lluís Llach","País petit Lluís Llach","Què volen aquesta gent Maria del Mar Bonet","La gavina Marina Rossell","Boig per tu Sau"],
"metal":["Master of Puppets Metallica","Paranoid Black Sabbath","Ace of Spades Motörhead","The Trooper Iron Maiden","Painkiller Judas Priest","Holy Diver Dio","Crazy Train Ozzy Osbourne","Chop Suey System of a Down","Duality Slipknot","Down with the Sickness Disturbed","Enter Sandman Metallica","Fear of the Dark Iron Maiden","Run to the Hills Iron Maiden","Breaking the Law Judas Priest","Symphony of Destruction Megadeth"],
"blues":["The Thrill Is Gone B.B. King","Pride and Joy Stevie Ray Vaughan","Sweet Home Chicago Robert Johnson","Hoochie Coochie Man Muddy Waters","Born Under a Bad Sign Albert King","Crossroads Cream","Red House Jimi Hendrix","Mannish Boy Muddy Waters","Boom Boom John Lee Hooker","Stormy Monday T-Bone Walker","Dust My Broom Elmore James","Wang Dang Doodle Howlin Wolf","Key to the Highway Big Bill Broonzy","Statesboro Blues Allman Brothers","Texas Flood Stevie Ray Vaughan"],
"soul":["Respect Aretha Franklin","I Heard It Through the Grapevine Marvin Gaye","What s Going On Marvin Gaye","A Change Is Gonna Come Sam Cooke","Stand by Me Ben E. King","My Girl The Temptations","Sexual Healing Marvin Gaye","Let s Stay Together Al Green","Superstition Stevie Wonder","Sir Duke Stevie Wonder","I Will Always Love You Whitney Houston","Unchained Melody Righteous Brothers","Dock of the Bay Otis Redding","Try a Little Tenderness Otis Redding","Chain of Fools Aretha Franklin"],
"punk":["Blitzkrieg Bop Ramones","London Calling The Clash","Anarchy in the UK Sex Pistols","God Save the Queen Sex Pistols","Basket Case Green Day","American Idiot Green Day","Smells Like Teen Spirit Nirvana","Holiday in Cambodia Dead Kennedys","Rise Above Black Flag","Teenage Kicks The Undertones","Ever Fallen in Love Buzzcocks","New Rose The Damned","White Riot The Clash","Rockaway Beach Ramones","I Wanna Be Sedated Ramones"],
"indie":["Mr Brightside The Killers","Seven Nation Army White Stripes","Do I Wanna Know Arctic Monkeys","Take Me Out Franz Ferdinand","Last Nite The Strokes","Reptilia The Strokes","Float On Modest Mouse","Such Great Heights Postal Service","1901 Phoenix","Kids MGMT","Electric Feel MGMT","Pumped Up Kicks Foster the People","Somebody That I Used to Know Gotye","Ho Hey Lumineers","Riptide Vance Joy"],
"country":["Ring of Fire Johnny Cash","Jolene Dolly Parton","Friends in Low Places Garth Brooks","Take Me Home Country Roads John Denver","The Gambler Kenny Rogers","Folsom Prison Blues Johnny Cash","I Walk the Line Johnny Cash","9 to 5 Dolly Parton","Achy Breaky Heart Billy Ray Cyrus","Boot Scootin Boogie Brooks Dunn","Man I Feel Like a Woman Shania Twain","Before He Cheats Carrie Underwood","Need You Now Lady A","Cruise Florida Georgia Line","Old Town Road Lil Nas X"],
"rap":["Lose Yourself Eminem","Juicy Notorious B.I.G.","California Love Tupac","Nuthin but a G Thang Dr Dre","Gold Digger Kanye West","Alright Kendrick Lamar","HUMBLE Kendrick Lamar","Sicko Mode Travis Scott","God s Plan Drake","Hotline Bling Drake","Empire State of Mind Jay-Z","99 Problems Jay-Z","Ms Jackson Outkast","Hey Ya Outkast","In Da Club 50 Cent"],
"salsa":["Vivir mi vida Marc Anthony","La vida es un carnaval Celia Cruz","Quimbara Celia Cruz","Pedro Navaja Rubén Blades","El cantante Héctor Lavoe","Idilio Willie Colón","Cali pachanguero Grupo Niche","Una aventura Grupo Niche","Gitana Willie Colón","El gran varón Willie Colón","Llorarás Oscar D León","Detalles Oscar D León","Talento de televisión Willie Colón","Valió la pena Marc Anthony","Flor pálida Marc Anthony"],
"tango":["Por una cabeza Carlos Gardel","La cumparsita Gerardo Matos Rodríguez","El día que me quieras Carlos Gardel","Volver Carlos Gardel","Cambalache Enrique Santos Discépolo","Libertango Astor Piazzolla","Adiós Nonino Astor Piazzolla","Oblivion Astor Piazzolla","Mi Buenos Aires querido Carlos Gardel","Caminito Juan de Dios Filiberto","Uno Enrique Santos Discépolo","Sur Aníbal Troilo","Malena Homero Manzi","Naranjo en flor Virgilio Expósito","Balada para un loco Astor Piazzolla"],
"ópera":["Nessun dorma Puccini","O mio babbino caro Puccini","La donna è mobile Verdi","Habanera Bizet","Casta diva Bellini","Vissi d arte Puccini","E lucevan le stelle Puccini","Una furtiva lagrima Donizetti","Libiamo ne lieti calici Verdi","Queen of the Night Mozart","Che gelida manina Puccini","Sempre libera Verdi","Mon coeur s ouvre à ta voix Saint-Saëns","Der Hölle Rache Mozart","Va pensiero Verdi"],
"ambient":["Weightless Marconi Union","An Ending Ascent Brian Eno","Music for Airports Brian Eno","Porcelain Moby","Teardrop Massive Attack","Roads Portishead","Glory Box Portishead","Angel Massive Attack","Svefn-g-englar Sigur Rós","Hoppípolla Sigur Rós","Your Hand in Mine Explosions in the Sky","First Breath After Coma Explosions in the Sky","Avril 14th Aphex Twin","Windowlicker Aphex Twin","Xtal Aphex Twin"],
"funk":["Superstition Stevie Wonder","Get Up I Feel Like Being a Sex Machine James Brown","Papa s Got a Brand New Bag James Brown","I Got You James Brown","Brick House Commodores","Play That Funky Music Wild Cherry","Le Freak Chic","Good Times Chic","September Earth Wind Fire","Boogie Wonderland Earth Wind Fire","Give Up the Funk Parliament","Flash Light Parliament","One Nation Under a Groove Funkadelic","Jungle Boogie Kool and the Gang","Celebration Kool and the Gang"],
}

def proveedor(nombre):
 def f(q,limite,**kw):
  time.sleep(0.002)
  titulo=q.rsplit(" Artista",1)[0]
  return [fuentes.Candidato(nombre,"id-"+nombre,titulo+" (Official Video)",
          "Artista",duracion=200,portada="video.jpg",version_album=True)]
 return f

def http_ok(url,timeout=None):
 time.sleep(0.003)
 return {"data":[{"id":1,"title":"Canción pop 1","duration":200,
  "artist":{"name":"Artista"},"album":{"title":"Álbum","cover_xl":"album.jpg"},
  "isrc":"ISRC1"}]}

def medir(fn,n=120):
 ts=[]
 for i in range(n):
  t=time.perf_counter(); fn(i); ts.append((time.perf_counter()-t)*1000)
 ts.sort(); return {"media_ms":round(statistics.mean(ts),2),
  "p50_ms":round(ts[len(ts)//2],2),"p95_ms":round(ts[int(len(ts)*.95)-1],2),
  "max_ms":round(ts[-1],2)}

def reales():
 total=ok=con_isrc=con_portada=0; ts=[]; por_estilo={}
 for estilo,consultas in REALES.items():
  e_ok=0
  for q in consultas:
   dz._cache.clear(); dz._circuito_hasta=0; dz._circuitos.update(itunes=0,musicbrainz=0)
   t=time.perf_counter(); r=dz.reconocer(q); ts.append((time.perf_counter()-t)*1000)
   total+=1
   if r: ok+=1; e_ok+=1; con_isrc+=bool(r["isrc"]); con_portada+=bool(r["portada"])
   time.sleep(0.12)  # ~8/s, bajo el límite publicado
  por_estilo[estilo]=f"{e_ok}/{len(consultas)}"
 ts.sort()
 return {"consultas":total,"reconocidas":ok,"con_isrc":con_isrc,
  "con_portada":con_portada,"media_ms":round(statistics.mean(ts),1),
  "p50_ms":round(ts[len(ts)//2],1),"p95_ms":round(ts[int(len(ts)*.95)-1],1),
  "por_estilo":por_estilo}

def main():
 fuentes.PROVEEDORES=[(n,proveedor(n)) for n in
  ("youtube","deezer","itunes","musicbrainz","archive.org")]
 consultas=[f"{t} {a}" for t,a,d in CANCIONES]
 os.environ["SOUNDDS_DEEZER_METADATOS"]="0"
 antes=medir(lambda i:fuentes.buscar(consultas[i%len(consultas)],limite=20))
 os.environ.pop("SOUNDDS_DEEZER_METADATOS",None)
 dz._http_json=http_ok; dz._cache.clear(); dz._circuito_hasta=0; dz._circuitos.update(itunes=0,musicbrainz=0)
 despues=medir(lambda i:fuentes.buscar(consultas[i%len(consultas)],limite=20))
 cache=medir(lambda i:fuentes.buscar(consultas[0],limite=20))
 fallos={}
 for nombre,fn in [
  ("timeout",lambda u,timeout=None:(_ for _ in ()).throw(TimeoutError())),
  ("http429",lambda u,timeout=None:(_ for _ in ()).throw(Exception("429"))),
  ("error_deezer",lambda u,timeout=None:{"error":{"code":4,"message":"quota"}}),
  ("malformado",lambda u,timeout=None:{"data":"no"}),
  ("vacio",lambda u,timeout=None:{"data":[]}),
  ("sin_coincidencia",lambda u,timeout=None:{"data":[{"title":"Otra","artist":{"name":"Nadie"}}]})]:
  dz._cache.clear(); dz._circuito_hasta=0; dz._circuitos.update(itunes=0,musicbrainz=0); dz._http_json=fn
  t=time.perf_counter(); r=fuentes.buscar("Canción pop 1 Artista",limite=20)
  fallos[nombre]={"resultados":len(r),"ms":round((time.perf_counter()-t)*1000,2)}
 dz._http_json=http_ok; dz._cache.clear(); dz._circuito_hasta=0; dz._circuitos.update(itunes=0,musicbrainz=0)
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
 salida={"canciones_estilos":len(CANCIONES),"estilos":len(ESTILOS),
  "antes_sin_deezer":antes,"despues_con_deezer_mock":despues,
  "cache_caliente":cache,"fallos":fallos,"concurrencia":concurrencia}
 if "--real" in sys.argv:
  # restaurar el HTTP real (el mock lo ha sustituido en este proceso)
  import importlib; importlib.reload(dz)
  salida["deezer_real"]=reales()
 print(salida)
if __name__=="__main__": main()
