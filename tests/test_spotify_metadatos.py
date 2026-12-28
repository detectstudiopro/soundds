import os, sys, unittest
from unittest import mock
BASE=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,BASE)
from motor import spotify_metadatos as sp
from motor.plataformas import spotify as imp

RESP={"tracks":{"items":[{"id":"abc","name":"Viva la Vida","duration_ms":242000,
"explicit":False,"artists":[{"name":"Coldplay"}],
"album":{"name":"Viva la Vida or Death and All His Friends","release_date":"2008-06-12",
"images":[{"url":"https://img/album.jpg"}]},"external_ids":{"isrc":"GBAYE0800472"}}]}}

class T(unittest.TestCase):
 def setUp(self):
  sp._cache.clear(); sp._circuito_hasta=0; sp._token.update(valor="tok",hasta=9999999999)
  os.environ["SPOTIFY_CLIENT_ID"]="x"; os.environ["SPOTIFY_CLIENT_SECRET"]="y"
  os.environ.pop("SOUNDDS_SPOTIFY_METADATOS",None)
 def test_reconoce_y_cachea_una_intentada(self):
  with mock.patch.object(sp,"_http_json",return_value=RESP) as h:
   a=sp.reconocer("Viva la Vida Coldplay"); b=sp.reconocer("Viva la Vida Coldplay")
  self.assertEqual(a["isrc"],"GBAYE0800472"); self.assertEqual(a,b); self.assertEqual(h.call_count,1)
 def test_fallo_sin_reintentos_y_circuito(self):
  with mock.patch.object(sp,"_http_json",side_effect=TimeoutError) as h:
   self.assertIsNone(sp.reconocer("Viva la Vida Coldplay"))
   self.assertIsNone(sp.reconocer("Otra Coldplay"))
  self.assertEqual(h.call_count,1)
 def test_apagado_y_sin_claves(self):
  os.environ["SOUNDDS_SPOTIFY_METADATOS"]="0"; self.assertIsNone(sp.reconocer("Viva la Vida"))
  os.environ.pop("SOUNDDS_SPOTIFY_METADATOS"); os.environ.pop("SPOTIFY_CLIENT_ID")
  self.assertIsNone(sp.reconocer("Viva la Vida"))
 def test_enriquece_deduplica_y_marca(self):
  oficial=sp.reconocer.__wrapped__ if hasattr(sp.reconocer,"__wrapped__") else None
  of={"titulo":"Viva la Vida","artista":"Coldplay","album":"Viva","duracion":242,
      "portada":"p","anio":"2008","explicita":False,"isrc":"GB1","spotify_id":"abc","confianza":.95}
  r=sp.enriquecer([
   {"titulo":"Coldplay - Viva la Vida (Official Video)","artista":"Coldplay","duracion":242},
   {"titulo":"Viva la Vida","artista":"Coldplay - Topic","duracion":241},
   {"titulo":"Viva la Vida (Karaoke)","artista":"Karaoke","duracion":242},
   {"titulo":"Viva la Vida (Live)","artista":"Coldplay","duracion":300}],of)
  self.assertEqual(len(r),3); self.assertEqual(r[0]["duplicados"],1)
  self.assertEqual(r[0]["album"],"Viva"); self.assertEqual(r[1]["version_tipo"],"karaoke")
  self.assertEqual(r[2]["version_tipo"],"directo")
 def test_importador_track_album(self):
  self.assertTrue(imp.reconoce("https://open.spotify.com/track/3n3Ppam7vgaVa1iaRUc9Lp"))
  self.assertTrue(imp.reconoce("spotify:album:4aawyAB9vmqN3uQ7FjRGTy"))
if __name__=="__main__": unittest.main()
