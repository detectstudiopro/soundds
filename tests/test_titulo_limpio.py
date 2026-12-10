# Prueba del limpiador de títulos: los adornos de publicación FUERA de la
# vista, la canción igual.
#
# Lo que pidió Albert el 03/12/2026: «en muchas canciones aparece (lyrics) o
# (video oficial) o (official video) o (explicit)… pero que ese trozo de
# texto no se muestre. Pero que no perdamos el ver las canciones,
# reproducirlas o guardarlas… Ojo, habrá que ver qué sí y qué no, porque no
# vale con quitar todo lo que esté entre paréntesis o corchetes. A veces
# puede encontrarse. ej. La perla - Rosalia (ft. Aitana & others)».

# Regla: se quita un paréntesis/corchete SOLO si TODAS sus palabras son
# adornos de publicación (official, video, lyrics, explicit, hd, audio…).
# Cualquier palabra de verdad («ft.», «2011», «Rosalía») deja el trozo
# entero. Los que cambian la canción (live, remix, acústico) NO se quitan.

# Uso: python3 tests/test_titulo_limpio.py

import io
import os
import sys
import unittest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)

from motor.fuentes import titulo_limpio, _solo_adornos          # noqa: E402


class PruebasTituloLimpio(unittest.TestCase):
    def test_los_adornos_se_van(self):
        """Los adornos de publicación desaparecen, donde estén."""
        casos = [
            # (entrada, artista, esperado)
            ("Coldplay - Viva La Vida (Official Video)", "Coldplay",
             "Viva La Vida"),
            ("Coldplay - Viva La Vida (Official Video)", "",
             "Coldplay - Viva La Vida"),
            ("Cançó (Lyrics) [4K]", "", "Cançó"),
            ("Títol | Official Video", "", "Títol"),
            ("Official Video: Títol", "", "Títol"),
            ("Títol · Lyrics", "", "Títol"),
            ("Tema HD", "", "Tema"),
            ("Tema 4K", "", "Tema"),
            ("Tema Explicit", "", "Tema"),
            ("Title Song HD", "", "Title Song"),
            ("Boig per tu - Sopa de Cabra (Video Lyrics)", "Sopa de Cabra",
             "Boig per tu - Sopa de Cabra"),
            # el paréntesis con el artista se QUEDA, el de adorno se va
            ("Malamente (Rosalía) [Official Audio]", "",
             "Malamente (Rosalía)"),
            ("LA GRACIOSA - Quevedo ft. Elvis Crespo (Official Video) | EL BAIFO",
             "Quevedo",
             "LA GRACIOSA - Quevedo ft. Elvis Crespo | EL BAIFO"),
        ]
        for entrada, artista, esperado in casos:
            self.assertEqual(titulo_limpio(entrada, artista), esperado,
                             "con %r y artista %r" % (entrada, artista))

    def test_lo_necesario_se_queda(self):
        """Lo que es parte del título de verdad NO se toca."""
        casos = [
            # el ejemplo de Albert, tal cual
            ("La perla - Rosalia (ft. Aitana & others)", "Rosalia"),
            # el artista entre paréntesis ES información (el adorno de al
            # lado se va, pero eso se ve en el grupo de arriba)
            ("Malamente (Rosalía)", ""),
            # las versiones cambian la canción: se quedan
            ("Tema (2011 Remaster)", ""),
            ("Tema (Live)", ""),
            ("Tema (Remix)", ""),
            # un título que contiene una palabra que también es adorno
            ("La letra", ""),
        ]
        for entrada, artista in casos:
            self.assertEqual(titulo_limpio(entrada, artista), entrada,
                             "no debía tocarse %r" % entrada)

    def test_nunca_se_queda_sin_nada(self):
        """Un título que es SÓO adornos se devuelve tal cual: mejor un adorno
        que ninguna canción."""
        for solo in ("Official Video", "HD", "(Lyrics)", "Lyrics"):
            self.assertEqual(titulo_limpio(solo, ""), solo, solo)
        self.assertEqual(titulo_limpio("", ""), "")
        self.assertEqual(titulo_limpio(None, ""), None)

    def test_la_regla_es_palabra_por_palabra(self):
        """Un paréntesis mixto (adorno + palabra real) se queda ENTERO."""
        self.assertFalse(_solo_adornos("ft. Aitana & others"))
        self.assertFalse(_solo_adornos("2011 Remaster"))
        self.assertFalse(_solo_adornos("Rosalía"))
        self.assertFalse(_solo_adornos("Aitana"))
        self.assertFalse(_solo_adornos(""))          # vacío: no es adorno
        self.assertTrue(_solo_adornos("Official Video"))
        self.assertTrue(_solo_adornos("lyrics"))
        self.assertTrue(_solo_adornos("Full Album"))

    def test_el_artista_repetido_se_va(self):
        """«ROSALÍA - LA PERLA» con artista Rosalía se ve «LA PERLA»."""
        self.assertEqual(titulo_limpio("ROSALÍA - LA PERLA", "Rosalía"),
                         "LA PERLA")
        self.assertEqual(titulo_limpio("Sopa de Cabra - L'Empordà", "Sopa de Cabra"),
                         "L'Empordà")
        # …pero si el artista no es el del principio, no se toca nada
        self.assertEqual(titulo_limpio("La perla - Rosalia", "Aitana"),
                         "La perla - Rosalia")


if __name__ == "__main__":
    unittest.main(verbosity=2)