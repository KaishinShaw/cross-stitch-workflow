"""Small literal exchange files, independent of the production writer."""

import io
import unittest

from cross_stitch.oxs import compare

HEADER = """<chart><format/>
<properties oxsversion="1.0" chartwidth="2" chartheight="1"
 stitchesperinch="14" stitchesperinch_y="14" palettecount="2"/>
<palette><palette_item index="0" color="FFFFFF"/>
<palette_item index="1" number="DMC 310" color="000000"/>
<palette_item index="2" number="DMC 01" color="E3E3E6"/></palette>
<fullstitches><stitch x="0" y="0" palindex="2"/></fullstitches>
<backstitches><backstitch objecttype="backstitch" x1="2" y1="1" x2="0" y2="0" palindex="1"/></backstitches>
<ornaments_inc_knots_and_beads>"""
HALF = '<object objecttype="tent" direction="1" x1="1" y1="0" palindex="1"/>'
QUARTER = '<object objecttype="quarter" petit="false" x1="1.5" y1="0" palindex="1"/>'
PAIR = """<object objecttype="quarter" petit="false" x1="1" y1="0" palindex="1"/>
<object objecttype="quarter" petit="false" x1="1.5" y1="0.5" palindex="1"/>"""
END = "</ornaments_inc_knots_and_beads></chart>"
SAMPLE = HEADER + HALF + END


class Exchange(unittest.TestCase):
    def check(self, xml, *masks):
        d = dict(
            ct=14,
            width=2,
            height=1,
            palette=[dict(code="310", hex="#000000"), dict(code="01", hex="#e3e3e6")],
            stitches=[[0, 0, 15, "01"]] + [[1, 0, m, "310"] for m in masks],
            lines=[[0, 0, 4, 2, "310"]],
            knots=[],
        )
        compare(d, io.BytesIO(xml.encode()))

    def test_half_and_quarters_are_distinct(self):
        self.check(SAMPLE, 9)
        self.check(HEADER + PAIR + END, 1, 8)
        self.check(HEADER + QUARTER + HALF + END, 11)
        for xml, masks in [
            (SAMPLE, (1, 8)),
            (HEADER + PAIR + END, (9,)),
            (HEADER + PAIR + QUARTER + END, (11,)),
        ]:
            with (
                self.subTest(masks=masks),
                self.assertRaisesRegex(ValueError, "mismatch"),
            ):
                self.check(xml, *masks)

    def test_section_structure(self):
        for xml in [
            SAMPLE.replace("fullstitches", "fullstitches_typo"),
            SAMPLE.replace("<fullstitches>", "<fullstitches/><fullstitches>"),
            SAMPLE.replace("<palette>", "<unknown/><palette>"),
            SAMPLE.replace("<format/>", "<format><stitch/></format>"),
            SAMPLE.replace('direction="1"', 'direction="0"'),
            SAMPLE.replace('x1="1"', 'x1="0.75"'),
            SAMPLE.replace('objecttype="tent"', 'objecttype="mystery"'),
            SAMPLE.replace(HALF, ""),
            SAMPLE.replace(HALF, HALF * 2),
        ]:
            with self.subTest(xml=xml), self.assertRaises(ValueError):
                self.check(xml, 9)

    def test_index_integrity_and_color(self):
        first = '<palette_item index="1" number="DMC 310" color="000000"/>'
        second = '<palette_item index="2" number="DMC 01" color="E3E3E6"/>'
        for xml in [
            SAMPLE.replace(first, first * 2),
            SAMPLE.replace(first + "\n" + second, second + first),
            SAMPLE.replace('palettecount="2"', 'palettecount="3"'),
            SAMPLE.replace('index="2"', 'index="4"').replace(
                'palindex="2"', 'palindex="4"'
            ),
            SAMPLE.replace('palindex="2"', 'palindex="99"'),
            SAMPLE.replace('color="000000"', 'color="111111"'),
            SAMPLE.replace('number="DMC 01"', 'number="DMC 02"'),
        ]:
            with (
                self.subTest(xml=xml),
                self.assertRaisesRegex(ValueError, "palette|index|floss"),
            ):
                self.check(xml, 9)

    def test_implicit_and_explicit_blends_are_unsupported(self):
        base = 'number="DMC 310" color="000000"'
        for row in [
            base + ' name="DMC 310[+]DMC 666" blendcolor="E31D42"/>',
            base + '><blend number="DMC 666"/></palette_item>',
            'number="310" color="000000"/>',
        ]:
            with (
                self.subTest(row=row),
                self.assertRaisesRegex(ValueError, "Unsupported OXS.*palette"),
            ):
                self.check(SAMPLE.replace(base + "/>", row), 9)

    def test_escaped_numeric_attributes_do_not_hide_lost_stitches(self):
        for old, new in [
            ('palindex="2"', 'palindex="&#50;"'),
            ('x="0"', "x = '&#x30;'"),
            ('x1="1"', 'x1="1_0e-1"'),
            ('y="0"', 'y=" 0 "'),
            ('x1="1"', 'x1="1.00000000000000001"'),
            ('direction="1"', 'direction="&#49;"'),
        ]:
            with (
                self.subTest(attr=new),
                self.assertRaisesRegex(ValueError, "Unsupported OXS"),
            ):
                self.check(SAMPLE.replace(old, new), 9)
        self.check(
            SAMPLE.replace(
                "<properties ",
                '<properties charttitle="x &amp; y" instructions="A&#10;B" ',
            ),
            9,
        )

    def test_out_of_range_reader_dimension_is_rejected(self):
        from cross_stitch.oxs import write

        file = io.BytesIO()
        data = dict(
            width=65536,
            height=1,
            ct=14,
            palette=[],
            stitches=[],
            knots=[],
            lines=[],
            instructions="",
            title="large",
        )
        with self.assertRaisesRegex(ValueError, "65535"):
            write(data, file)
        self.assertEqual(file.getvalue(), b"")
