import os, sys, unittest
from unittest import mock
BASE=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,BASE)
from motor import deezer_metadatos as dz

RESP={"data":[{"id":123,"title":"Viva la Vida","duration":242,
"explicit_lyrics":False,"artist":{"name":"Coldplay"},
"album":{"title":"Viva la Vida or Death and All His Friends",
"cover_xl":"https://img/album-xl.jpg","cover_big":"https://img/album.jpg"},
"isrc":"GBAYE0800472"}]}

class T(unittest.TestCase):
 def setUp(self):
  dz._cache.clear(); dz._circuito_hasta=0; dz._circuitos.update(itunes=0,musicbrainz=0)
  os.environ.pop("SOUNDDS_DEEZER_METADATOS",None)
 def test_reconoce_y_cachea_una_intentada_sin_claves(self):
  with mock.patch.object(dz,"_http_json",return_value=RESP) as h:
   a=dz.reconocer("Viva la Vida Coldplay"); b=dz.reconocer("Viva la Vida Coldplay")
  self.assertEqual(a["isrc"],"GBAYE0800472"); self.assertEqual(a,b)
  self.assertEqual(h.call_count,1); self.assertEqual(a["portada"],"https://img/album-xl.jpg")
 def test_fallo_sin_reintentos_y_circuito(self):
  with mock.patch.object(dz,"_http_json",side_effect=TimeoutError) as h:
   self.assertIsNone(dz.reconocer("Viva la Vida Coldplay"))
   self.assertIsNone(dz.reconocer("Otra Coldplay"))
  self.assertEqual(h.call_count,3)  # una intentada por proveedor, sin bucle
 def test_error_deezer_y_malformado(self):
  for resp in ({"error":{"code":4}}, {"data":"no"}, [], None):
   dz._cache.clear(); dz._circuito_hasta=0; dz._circuitos.update(itunes=0,musicbrainz=0)
   with mock.patch.object(dz,"_http_json",return_value=resp):
    self.assertIsNone(dz.reconocer("Viva la Vida Coldplay"))
 def test_apagado(self):
  os.environ["SOUNDDS_DEEZER_METADATOS"]="0"
  with mock.patch.object(dz,"_http_json") as h:
   self.assertIsNone(dz.reconocer("Viva la Vida"))
  h.assert_not_called()
 def test_sin_coincidencia_no_enriquece(self):
  resp={"data":[{"id":9,"title":"Otra Cosa","duration":100,
   "artist":{"name":"Nadie"},"album":{"title":"X"}}]}
  with mock.patch.object(dz,"_http_json",return_value=resp):
   self.assertIsNone(dz.reconocer("Viva la Vida Coldplay"))
 def test_enriquece_deduplica_y_marca(self):
  of={"titulo":"Viva la Vida","artista":"Coldplay","album":"Viva","duracion":242,
      "portada":"p","anio":"","explicita":False,"isrc":"GB1","deezer_id":"123","confianza":.95}
  r=dz.enriquecer([
   {"titulo":"Coldplay - Viva la Vida (Official Video)","artista":"Coldplay","duracion":242},
   {"titulo":"Viva la Vida","artista":"Coldplay - Topic","duracion":241},
   {"titulo":"Viva la Vida (Karaoke)","artista":"Karaoke","duracion":242},
   {"titulo":"Viva la Vida (Live)","artista":"Coldplay","duracion":300}],of)
  self.assertEqual(len(r),3); self.assertEqual(r[0]["duplicados"],1)
  self.assertEqual(r[0]["album"],"Viva"); self.assertEqual(r[0]["metadatos_fuente"],"deezer")
  self.assertEqual(r[1]["version_tipo"],"karaoke")
  self.assertEqual(r[2]["version_tipo"],"directo")
if __name__=="__main__": unittest.main()

ITUNES={"results":[{"trackId":456,"trackName":"Viva la Vida","artistName":"Coldplay",
"collectionName":"Viva la Vida or Death and All His Friends","trackTimeMillis":242000,
"artworkUrl100":"https://img/100x100bb.jpg","releaseDate":"2008-06-13T07:00:00Z",
"trackExplicitness":"notExplicit"}]}
MB={"recordings":[{"id":"mb-1","title":"Viva la Vida","length":242000,
"artist-credit-phrase":"Coldplay","first-release-date":"2008-06-13",
"isrcs":["GBAYE0800472"],"releases":[{"title":"Viva la Vida or Death and All His Friends"}]}]}

class Cadena(unittest.TestCase):
 def setUp(self):
  dz._cache.clear(); dz._circuito_hasta=0; dz._circuitos.update(itunes=0,musicbrainz=0)
  for k in ("SOUNDDS_DEEZER_METADATOS","SOUNDDS_METADATOS_CADENA","SOUNDDS_ITUNES_METADATOS","SOUNDDS_MUSICBRAINZ_METADATOS"):
   os.environ.pop(k,None)
 def _http(self,deezer=None,itunes=None,mb=None):
  def f(url,timeout=None):
   if "api.deezer.com" in url:
    if isinstance(deezer,Exception): raise deezer
    return deezer
   if "itunes.apple.com" in url:
    if isinstance(itunes,Exception): raise itunes
    return itunes
   if isinstance(mb,Exception): raise mb
   return mb
  return f
 def test_deezer_primero_no_llama_fallback(self):
  with mock.patch.object(dz,"_http_json",side_effect=self._http(RESP,ITUNES,MB)) as h:
   a=dz.reconocer("Viva la Vida Coldplay")
  self.assertEqual(a["fuente_metadatos"],"deezer"); self.assertEqual(h.call_count,1)
 def test_deezer_falla_itunes_responde_una_intentada_cada_uno(self):
  with mock.patch.object(dz,"_http_json",side_effect=self._http(TimeoutError(),ITUNES,MB)) as h:
   a=dz.reconocer("Viva la Vida Coldplay")
   b=dz.reconocer("Viva la Vida Coldplay")
  self.assertEqual(a["fuente_metadatos"],"itunes"); self.assertEqual(a,b)
  self.assertEqual(h.call_count,2); self.assertIn("600x600",a["portada"])
 def test_deezer_e_itunes_fallan_musicbrainz_responde(self):
  with mock.patch.object(dz,"_http_json",side_effect=self._http(Exception("403"),Exception("429"),MB)) as h:
   a=dz.reconocer("Viva la Vida Coldplay")
  self.assertEqual(a["fuente_metadatos"],"musicbrainz")
  self.assertEqual(a["isrc"],"GBAYE0800472"); self.assertEqual(h.call_count,3)
 def test_todos_fallan_circuito_sin_bucle(self):
  with mock.patch.object(dz,"_http_json",side_effect=TimeoutError) as h:
   self.assertIsNone(dz.reconocer("Viva la Vida Coldplay"))
   self.assertIsNone(dz.reconocer("Otra Coldplay"))
  self.assertEqual(h.call_count,3)
 def test_sin_coincidencia_deezer_pasa_a_itunes(self):
  vacio={"data":[{"id":9,"title":"Otra Cosa","artist":{"name":"Nadie"},"album":{}}]}
  with mock.patch.object(dz,"_http_json",side_effect=self._http(vacio,ITUNES,MB)):
   a=dz.reconocer("Viva la Vida Coldplay")
  self.assertEqual(a["fuente_metadatos"],"itunes")
 def test_enriquece_con_fuente_itunes(self):
  of={"titulo":"Viva la Vida","artista":"Coldplay","album":"Viva","duracion":242,
      "portada":"p","anio":"2008","explicita":False,"isrc":"","deezer_id":"",
      "id_externo":"456","fuente_metadatos":"itunes","confianza":.95}
  r=dz.enriquecer([{"titulo":"Viva la Vida (Official Video)","artista":"Coldplay","duracion":242},
                    {"titulo":"Viva la Vida","artista":"Coldplay - Topic","duracion":241}],of)
  self.assertEqual(len(r),1); self.assertEqual(r[0]["metadatos_fuente"],"itunes")
  self.assertEqual(r[0]["duplicados"],1)
