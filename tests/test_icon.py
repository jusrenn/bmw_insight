from pathlib import Path
import unittest
import os


class IconTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("BMW_INSIGHT_GUI_TEST") == "1", "Desktop")
    def test_small_sizes(self):
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        icon = Path("bmw_insight/bmw-insight.svg")
        for size in (16, 24, 32, 64, 128):
            image = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(icon),size,size,True)
            self.assertEqual((image.get_height(),image.get_width()), (size,size))
            pixels = image.get_pixels()
            self.assertEqual(pixels[3], 0)
            self.assertGreater(max(pixels[1::4]), 190)
