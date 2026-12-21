#!/usr/bin/env python
# vim: fileencoding=utf-8

"""
Copyright (C) 2011 Tatt61880 (tatt61880@gmail.com, @tatt61880)
Last Modified: 2012/04/21 18:00:26.

"""

from optparse import OptionParser, OptionValueError
import sys
import unittest
from unittest.mock import patch
import phn_output
from xml.etree.ElementTree import fromstring
from math import *

parser = OptionParser()
parser.add_option(
    "-d", "--debug",
     action="store_true", # Trueを保存
                          # store_falseならFalseを保存
     default=False,
     help="debug"
)
parser.add_option(
    "-X", "--disable_warnings",
     action="store_true",
     default=False,
     help="disable_warnings"
)
(options, args) = parser.parse_args()

if options.disable_warnings:
    phn_output.warning = lambda x: x


# ============================================
def create_elements(e):#{{{
    ret = ""
    if isinstance(e, tuple):
        ret += "<g "
        for key, value in e[0].items():
            ret += ''' %s="%s"''' % (key, value)
        ret += "> "
        ret += create_elements(e[1])
        ret += "</g>"
    elif isinstance(e, list):
        for e_ in e:
            ret += create_elements(e_)
    else:
        ret += "<%s " % e.pop('tag')
        for key, value in e.items():
            ret += ''' %s="%s"''' % (key, value)
        ret += " />"
    return ret
#}}}
def parse_elements(elements):#{{{
    elements_data = create_elements(elements)

    svg_data = fromstring("""
<svg
   xmlns:dc="http://purl.org/dc/elements/1.1/"
   xmlns:cc="http://creativecommons.org/ns#"
   xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
   xmlns:svg="http://www.w3.org/2000/svg"
   xmlns="http://www.w3.org/2000/svg"
   xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
   width="90"
   height="90"
   id="svg2"
   version="1.1"
   inkscape:version="0.48.0 r9654"
   sodipodi:docname="a.svg">""" + elements_data + "</svg>")
    phunData=[]
    phn_output.parse_svg(phunData, svg_data)
    return phunData
#}}}

# ============================================
# Classes
# ============================================
class Vecs(list): #{{{
    def __init__(self, vecs):
        self.extend([phn_output.Vector(a) for a in vecs])
#}}}

class _SVG_element(dict):#{{{
    default_attributes = None
    def parse(self):
        return parse_elements(self)[0]
    def __init__(self, **keywords):
        self.update(self.default_attributes)
        self.update(**keywords)
#}}}
class Path(_SVG_element):#{{{
    default_attributes = dict(tag='path', d='M 0,0 1,0 0,1z')
#}}}
class Rect(_SVG_element):#{{{
    default_attributes = dict(tag='rect', width=1, height=1)
#}}}
class Circle(_SVG_element):#{{{
    default_attributes = dict(tag='circle', r=1)
#}}}
class PathCircleRadius1m(_SVG_element):#{{{  #FIXME Inkscapeからの依存をなくす
    default_attributes = {
            'tag':'path',
            'sodipodi:cx':0, 'sodipodi:cy':0, 'sodipodi:rx':1, 'sodipodi:ry':1, 'sodipodi:type':'arc',
            'd':'m -1,-1 a 1,1 0 0 0 1,0 1,1 0 0 0 -1,0 z'
            }
#}}}
class Ellipse(_SVG_element):#{{{
    default_attributes = dict(tag='ellipse', cx=0, cy=0)
#}}}

class Line(_SVG_element):#{{{
    default_attributes = dict(tag='line', x1=0, y1=0, x2=0, y2=0)
#}}}
class Polyline(_SVG_element):#{{{
    default_attributes = dict(tag='polyline')
#}}}
class Polygon(_SVG_element):#{{{
    default_attributes = dict(tag='polygon')
#}}}

# ============================================
# Tests
# ============================================
# Geoms
class testPath(unittest.TestCase):#{{{
    pass #TODO Pathが真円状の場合に, sodipodi:rxのような表記がなくても、Polygonでなく、Circleに変換できるように。
#    def test_path_perfect_circle(self):
#        p = Path(d="m -201.59999,10.8 a 28.799999,28.799999 0 1 1 -57.6,0 28.799999,28.799999 0 1 1 57.6,0 z").parse()
#        self.assertTrue(isinstance(p, phn_output.Circle))

    def test_path_pos(self):#{{{2
        p = Path(d="M0 0 10 0 10 10 0 10").parse()
        self.assertAlmostEqual(p['pos'], phn_output.Vector([5, 5]))
    #}}}2
    def test_path_area(self):#{{{2
        p = Path(d="M0 0 10 0 10 10 0 10").parse()
        self.assertAlmostEqual(p._area, 100)
    #}}}2
    def test_path_pos_triangle(self):#{{{2
        p = Path(d="M0 0 10 0 5 6").parse()
        self.assertAlmostEqual(p['pos'], phn_output.Vector([5, 2]))
    #}}}2
    def test_path_laststring_equals_whitespace(self):#{{{2
        p = Path(d="M0 0 10 0 5 6 ").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))
    #}}}2
    def test_path_pos_hollow(self):#{{{2
        p = Path(d="M0 0 10 0 10 10 0 10zM1 1 6,1 6,6 1 6z", style="fill-rule:evenodd").parse()
        self.assertAlmostEqual(p['pos'], phn_output.Vector([5.5, 5.5]))
    #}}}2
    def test_path_pos_hollow2(self):#{{{2
        p = Path(d="M0 0 10 0 10 10 0 10zM1 1 1,6 6,6 6 1z").parse()
        self.assertAlmostEqual(p['pos'], phn_output.Vector([5.5, 5.5]))
    #}}}2
    def test_path_pos_hollow_noncommand_followingZ(self):#{{{2
        # z以下が無視される
        p = Path(d="M0 0 10 0 10 10 0 10z1 1 6,1 6,6 1 6z").parse()
        self.assertAlmostEqual(p['pos'], phn_output.Vector([5.0, 5.0]))
    #}}}2
    def test_path_arc_ellipse(self):#{{{2
        p = Path(d="m 95.400003,53.099998 a 8.1000004,15.3 0 1 1 -16.2,0 a 8.1000004,15.3 0 1 1 16.2,0 z").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))
    #}}}2
    def test_path_h_v(self):#{{{2
        p = Path(d="M 14 13 h 60 v 60").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))
        self.assertAlmostEqual(p['pos'], phn_output.Vector([54.0, 33.0]))
    #}}}2
    def test_path_H_V(self):#{{{2
        p = Path(d="M 20 30 H 50 V 60").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))
        self.assertAlmostEqual(p['pos'], phn_output.Vector([40.0, 40.0]))
    #}}}2
    def test_path_q(self):#{{{2
        p = Path(d="m 214.28571,452.36218 q 0,0 -239.99999,-692.36218 q -239.99999,-692.36218 357.14286,-74.28571z").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))
    #}}}2
    def test_path_Q(self):#{{{2
        p = Path(d="m 214.28571,452.36218 Q 928.57143,303.79076 417.14286,-100 z").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))
    #}}}2
#}}}
class testRect(unittest.TestCase):#{{{
    def test_clamp_radii(self):
        for attrs in [dict(rx=20), dict(ry=20), dict(rx=20, ry=10), dict(rx=1, ry=10)]:
            with self.subTest(attrs=attrs):
                poly = Rect(width=8, height=2, **attrs).parse()
                points = poly['surfaces'][0]
                for axis, extent in enumerate((8, 2)):
                    self.assertAlmostEqual(min(p[axis] for p in points), 0)
                    self.assertAlmostEqual(max(p[axis] for p in points), extent)

    def test_rect(self): #{{{2
        p = Rect(width=100,height=30).parse()
        self.assertTrue(isinstance(p, phn_output._PhunGeometry))
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["size"], tuple([100, 30]))
    #}}}2
    def test_rect_rotate90deg(self):
        p = Rect(transform="rotate(90)").parse()
        self.assertTrue(isinstance(p, phn_output._PhunGeometry))
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["angle"], pi/2)

    def test_rect_rotate30deg(self):
        p = Rect(transform="rotate(30)").parse()
        self.assertAlmostEqual(p['angle'], pi/6)

    def test_rect_rotate0deg(self):
        p = Rect(transform="rotate(0)").parse()
        self.assertEqual(p["angle"], 0)

    def test_rect_rotate3args(self):
        p = Rect(transform="rotate(30 100 200)").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertAlmostEqual(p['angle'], pi/6)

    def test_rect_double_transform(self):
        p = Rect(transform="rotate(0) rotate(60)").parse()
        self.assertAlmostEqual(p["angle"], pi/3)

    def test_rect_double_transform2(self):
        p = Rect(width=100, height=200, transform="rotate(30) scale(10, 3)").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertAlmostEqual(p['angle'], pi/6)
        self.assertEqual(p["size"], (1000,600))

    def test_rect_matrix(self):
        p = Rect(width=100, height=200, transform="matrix(2,0,0,1,0,0)").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["angle"], 0)
        self.assertEqual(p["size"], (200,200))

    def test_rect_sclae(self):
        p = Rect(width=100, height=200, transform="scale(2, -1)").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["size"], (200,200))

    def test_rect_void_transform(self):
        p = Rect().parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["angle"], 0)

    def test_rect_transform2polygon(self):
        p = Rect(transform="scale(10, 2) rotate(30)").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))

    def test_rect_ry(self):
        p = Rect(ry="0.1").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))

    def test_rect_ry_rx0(self):
        p = Rect(ry="0.1", rx="0").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
#}}}
class testCircle(unittest.TestCase): #{{{
    def test_hinge_direction(self):
        for transform, ccw in [('rotate(90)', False), ('matrix(0,1,-1,0,0,0)', False),
                               ('rotate(90) scale(1,-1)', True), ('matrix(0,1,1,0,0,0)', True)]:
            with self.subTest(transform=transform):
                motor = Circle(transform=transform, style='marker-start:url(#arrow)')
                hinge = parse_elements([Rect(x=-1, y=-1, width=2, height=2), motor])[1]
                self.assertTrue(hinge['motor'])
                self.assertEqual(hinge['ccw'], ccw)

    def test_circle(self):
        p = Circle(r=1).parse()
        self.assertTrue(isinstance(p, phn_output._PhunGeometry))
        self.assertTrue(isinstance(p, phn_output.Circle))
        self.assertEqual(p["radius"], 1)

    def test_circle_scale(self):
        p = Circle(r=1, transform="scale(2,1)").parse()
        self.assertTrue(isinstance(p, phn_output._PhunGeometry))
        self.assertTrue(isinstance(p, phn_output.Polygon))

    def test_circle_filtered(self):
        '''Filtered circle should be converted into tracer'''
        p = Circle(r=1, style="filter:hoge").parse()
        self.assertTrue(isinstance(p, phn_output._PhunAttachment))
        self.assertTrue(isinstance(p, phn_output.Pen))

#}}}
class testInkscapeEllipse(unittest.TestCase):#{{{
    def test_inkscape_ellipse_normal_ellipse(self):
        p = PathCircleRadius1m().parse()
        self.assertTrue(isinstance(p, phn_output.Circle))

    def test_inkscape_ellipse_rotated_ellipse(self):
        p = PathCircleRadius1m(transform="rotate(30)").parse()
        self.assertTrue(isinstance(p, phn_output.Circle), type(p))
        self.assertTrue('angle' in p)
        self.assertAlmostEqual(p['angle'], pi/6)
        self.assertEqual(p['radius'], 1)

    def test_inkscape_ellipse_scaled_ellipse(self):
        p = PathCircleRadius1m(transform="scale(1,2)").parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))

    def test_inkscape_ellipse_ellipse_with_end_angle(self):
        p = PathCircleRadius1m(**{"sodipodi:end":"1"}).parse()
        self.assertTrue(isinstance(p, phn_output.Polygon))
#}}}
class testEllipse(unittest.TestCase): #{{{
    def test_non_orthogonal_transform(self):
        for shape in (Circle(), Ellipse(rx=1, ry=1), PathCircleRadius1m()):
            shape['transform'] = 'matrix(2,1,1,2,0,0)'
            self.assertIsInstance(shape.parse(), phn_output.Polygon)

    def test_ellipse_scaled_to_circle(self):
        shape = Ellipse(rx=2, ry=1, cx=1, cy=2, transform='scale(1,2)').parse()
        self.assertIsInstance(shape, phn_output.Circle)
        self.assertEqual(shape['pos'], (1, 4))
        self.assertEqual(shape['radius'], 2)

    def test_ellipse(self):
        p = Ellipse(rx=2, ry=1).parse()
        self.assertTrue(isinstance(p, phn_output._PhunGeometry))
        self.assertTrue(isinstance(p, phn_output.Polygon))

    def test_ellipse_rx_equal_ry(self):
        p = Ellipse(rx=2, ry=2).parse()
        self.assertTrue(isinstance(p, phn_output._PhunGeometry))
        self.assertTrue(isinstance(p, phn_output.Circle))
        self.assertTrue(p['radius'], 2)

    def test_ellipse_rx_equal_ry_scaled(self):
        p = Ellipse(rx=2, ry=2, transform="scale(1,2)").parse()
        self.assertTrue(isinstance(p, phn_output._PhunGeometry))
        self.assertTrue(isinstance(p, phn_output.Polygon))

#}}}
# ============================================
class testSpringGeom0Geom1(unittest.TestCase): #{{{1
    def test_disconnected_line_before_spring(self):
        objects = parse_elements([Rect(x=-1, y=-1, width=2, height=2),
                                  Rect(x=9, y=-1, width=2, height=2),
                                  Line(x1=20, x2=21), Line(x1=0, x2=10),
                                  Line(x1=20, x2=21), Line(x1=21, x2=22)])
        self.assertEqual(len(objects), 3)
        self.assertEqual((objects[2]['geom0'], objects[2]['geom1']), (1, 2))

    """
    For testing attachment issue.
    Thanks nishina2525 for reporting this issue!
    http://nishina2525.cocolog-nifty.com/blog/2012/04/phn-3a3b.html
    """
    def test_1_2_case1(self):
        elements = [Rect(**{"x": -1,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 1);
        self.assertEqual(p['geom1'], 2);

    def test_1_2_case2(self):
        elements = [Rect(**{"x": -1,  "y":-1, "height":2, "width":200}),
                    Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 1);
        self.assertEqual(p['geom1'], 2);

    def test_2_1_case1(self):
        elements = [Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x": -1,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 2);
        self.assertEqual(p['geom1'], 1);

    def test_2_1_case2(self):
        elements = [Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x": -1,  "y":-1, "height":2, "width":200}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 2);
        self.assertEqual(p['geom1'], 1);

    def test_none_none_case1(self):
        elements = [Rect(**{"x":100,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x":100,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        objects = parse_elements(elements)
        self.assertEqual(len(objects), 2); # No Spring

    def test_none_none_case2(self):
        elements = [Rect(**{"x":100,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        objects = parse_elements(elements)
        self.assertEqual(len(objects), 1); # No Spring

    def test_none_none_case3(self):
        elements = [Path(**{"d":"m 0,0 10,0"}),]
        objects = parse_elements(elements)
        self.assertEqual(len(objects), 0); # No Spring

    def test_none_none_case4(self):
        elements = [Path(**{"d":"m 0,0 10,0"}),
                    Rect(**{"x": -1,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),
                    ]
        objects = parse_elements(elements)
        self.assertEqual(len(objects), 2); # No Spring

    def test_1_none_case1(self):
        elements = [Rect(**{"x": -1,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x":100,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 1);
        self.assertEqual(p['geom1'], 0);

    def test_1_none_case2(self):
        elements = [Rect(**{"x": -1,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[1] # spring
        self.assertEqual(p['geom0'], 1);
        self.assertEqual(p['geom1'], 0);

    def test_1_none_case3(self):
        elements = [Rect(**{"x": -1,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),
                    Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),]
        p = parse_elements(elements)[1] # spring
        self.assertEqual(p['geom0'], 1);
        self.assertEqual(p['geom1'], 0);

    def test_2_none_case1(self):
        elements = [Rect(**{"x":100,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x": -1,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 2);
        self.assertEqual(p['geom1'], 0);

    def test_none_1_case1(self):
        elements = [Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x":100,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 0);
        self.assertEqual(p['geom1'], 1);

    def test_none_2_case1(self):
        elements = [Rect(**{"x":100,  "y":-1, "height":2, "width":2}),
                    Rect(**{"x":  9,  "y":-1, "height":2, "width":2}),
                    Path(**{"d":"m 0,0 10,0"}),]
        p = parse_elements(elements)[2] # spring
        self.assertEqual(p['geom0'], 0);
        self.assertEqual(p['geom1'], 2);


#}}}1

class testViewport(unittest.TestCase):
    def convert(self, dimensions, content):
        doc = fromstring('<svg xmlns="http://www.w3.org/2000/svg" ' + dimensions + '>' + content + '</svg>')
        objects = []
        phn_output.parse_svg(objects, doc, matrix=None)
        return objects

    def test_inch(self):
        for size, width in [('1in', 1), ('25.4mm', 25.4), ('2.54cm', 2.54), ('96px', 96), ('72pt', 72)]:
            with self.subTest(size=size):
                dims = 'width="{0}" height="{0}" viewBox="1 2 {1} {1}"'.format(size, width)
                obj, = self.convert(dims, '<rect x="1" y="2" width="{0}" height="{0}"/>'.format(width))
                self.assertAlmostEqual(obj['size'][0], 1)
                self.assertAlmostEqual(obj['pos'][0], 0.5)
                self.assertAlmostEqual(obj['pos'][1], -0.5)

    def test_legacy(self):
        dims = 'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" inkscape:version="0.48.0 r9654"'
        obj, = self.convert(dims, '<rect width="900" height="450"/>')
        self.assertEqual(obj['size'], (10, 5))

    def test_absolute_units_and_percentages(self):
        box, circle = self.convert('width="1in" height="1in"',
                                   '<rect width="25.4mm" height="3pc"/><circle cx="50%" cy="50%" r="6pt"/>')
        self.assertAlmostEqual(box['size'][0], 1)
        self.assertEqual(box['size'][1], 0.5)
        self.assertEqual(circle['pos'], (0.5, -0.5))
        self.assertAlmostEqual(circle['radius'], 1/12)

    def test_aspect_ratio(self):
        dims = 'width="2in" height="1in" viewBox="0 0 96 96"'
        shape = '<rect width="96" height="1in"/>'
        obj, = self.convert(dims, shape)
        self.assertEqual(obj['pos'], (1, -0.5))
        self.assertEqual(obj['size'], (1, 1))
        stretched, = self.convert(dims + ' preserveAspectRatio="none"', shape)
        self.assertEqual(stretched['size'], (2, 1))

    def test_unsupported_length_skips_only_that_shape(self):
        obj, = self.convert('', '<rect width="4ex" height="1"/><circle r="96px"/>')
        self.assertEqual(obj['radius'], 1)


class testRelease(unittest.TestCase):
    # Exercise complete SVG documents with the same units and Y flip as the CLI.
    convert = testViewport.convert
    box = '<rect width="96" height="96"/>'

    def test_closed_relative_path_keeps_hole(self):
        for rule in ('evenodd', 'nonzero'):
            for y in (0.1, 1.1, 32.752, 33.752):
                with self.subTest(y=y, rule=rule):
                    d = f'M0 {y}h96v96h-96v-96z M24 {y+24}v48h48v-48z'
                    obj, = self.convert('', f'<path d="{d}" fill-rule="{rule}"/>'
                                        f'<line x1="48" y1="{y+48}" x2="120"/>')
                    self.assertEqual(list(map(len, obj['surfaces'])), [5, 5])
                    self.assertAlmostEqual(obj._area, 0.75)

    def test_small_closing_edge_is_preserved(self):
        obj, = self.convert('', '<path d="M0 0H96V96L0 .000000001Z"/>')
        self.assertEqual(len(obj['surfaces'][0]), 5)
        self.assertAlmostEqual(obj['surfaces'][0][-2][1] * 96, -1e-9, places=14)

    def test_invalid_elements_do_not_discard_valid_siblings(self):
        invalid = ('<circle/>', '<circle r="0"/>', '<rect height="2"/>',
                   '<rect width="2" height="-1"/>', '<ellipse rx="5"/>',
                   '<polyline/>', '<polyline points="0,0 1,1 1,1"/>', '<line/>',
                   '<polygon points=""/>', '<polygon points="0,0 1,1"/>',
                   '<polygon points="0,0 1,1 2,2"/>', '<polygon points="1 2 3"/>',
                   '<path/>', '<path d="M0 0 L1e9999 1"/>', '<circle r="1e999"/>')
        with patch.object(phn_output, 'warning') as warning:
            objs = self.convert('', self.box + ''.join(invalid) + '<circle r="48"/>')
        self.assertEqual([type(o) for o in objs], [phn_output.Box, phn_output.Circle])
        self.assertGreaterEqual(warning.call_count, len(invalid))

    def test_invalid_clone_and_nested_shape(self):
        p, = self.convert('xmlns:xlink="http://www.w3.org/1999/xlink"',
            '<defs><circle id="broken"/></defs><use xlink:href="#broken"/>'
            '<svg width="96" height="96"><ellipse rx="12"/>' + self.box + '</svg>')
        self.assertEqual(p['size'], (1, 1))

    def test_filter_applies_to_group_only(self):
        a, b, spring = self.convert('', '<g filter="url(#blur)">'
                                    '<circle r="10"/><circle cx="96" r="10"/>'
                                    '<line x2="96"/></g>')
        self.assertEqual([type(a), type(b), type(spring)],
                         [phn_output.Circle, phn_output.Circle, phn_output.Spring])
        self.assertEqual((spring['geom0'], spring['geom1']), (1, 2))

    def test_filter_on_circle_is_still_a_tracer(self):
        objs = self.convert('', '<g style="filter:url(#blur)">'
                            '<circle r="10" filter="inherit"/><circle r="10" filter="none"/>'
                            '<circle r="10" style="filter:url(#a)"/></g>')
        self.assertEqual(list(map(type, objs)), [phn_output.Pen, phn_output.Circle, phn_output.Pen])

    def test_spaces_around_transform_arguments(self):
        for name, args in (('translate', '48 0'), ('scale', '3, 2'), ('rotate', '30 2 4'),
                           ('matrix', '1 0 0 1 -1 4'), ('skewX', '20'), ('skewY', '-15')):
            transform = f'translate(12 0) {name}'
            expected = phn_output.Transforms(f'{transform}({args})').to_matrix()
            for arg in (' ' + args, args + ' ', '\t' + args + '\n'):
                with self.subTest(name=name, arg=arg):
                    self.assertEqual(phn_output.Transforms(f'{transform} ( {arg})').to_matrix(),
                                     expected)

    def test_plane_contacts(self):
        for angle in range(360):
            with self.subTest(angle=angle):
                plane, spring, hinge = self.convert('', f'<g transform="rotate({angle})">'
                    '<polyline points="0,0 50,0 0,-10 -50,0 0,0 0,20"/>'
                    '<line x1="24" y2="100"/><line x1="24" y1="1e-6" y2="100"/>'
                    '<circle cx="-24" r="1" marker-mid="url(#h)"/>'
                    '<circle cx="-24" cy="1e-6" r="1" marker-mid="url(#h)"/></g>')
                self.assertIsInstance(spring, phn_output.Spring)
                self.assertIsInstance(hinge, phn_output.Hinge)
                self.assertEqual(spring['geom0'], plane['geomID'])
                self.assertEqual(hinge['geom0'], plane['geomID'])

    def test_shallow_arc_has_area_and_supports_spring(self):
        for r in (1000, 25000, 55000):
            with self.subTest(r=r):
                p, spring = self.convert('', f'<path d="M0 0 A{r} {r} 0 0 1 960 0Z"/>'
                                         '<line x1="480" y1="-1" y2="96"/>')
                self.assertGreater(p._area, 0)
                self.assertEqual(spring['geom0'], p['geomID'])

    def test_slanted_semicircles(self):
        for degree in range(0, 360, 7):
            angle = radians(degree)
            x, y = 192*cos(angle), 192*sin(angle)
            for sweep in (0, 1):
                with self.subTest(angle=degree, sweep=sweep):
                    p, = self.convert('', f'<path d="M0 0 A96 96 0 0 {sweep} {x} {y}Z"/>')
                    self.assertAlmostEqual(p._area, pi/2, delta=0.01)

    def test_coincident_arc_endpoints(self):
        for cmd in ('A48 24 45 0 0 72 24', 'a48 24 0 1 1 0 0', 'A0 24 0 1 0 72 24'):
            with self.subTest(cmd=cmd):
                p, = self.convert('', f'<path d="M24 24H72 {cmd}V72H24Z"/>')
                self.assertEqual(len(p['surfaces'][0]), 5)
                self.assertAlmostEqual(p._area, 0.25)

    def test_compact_arc_flags(self):
        for command, end in (('A', '120 96'), ('a', '96 0'), ('a', '.5 -96'), ('A', '-120 0')):
            for flags in ('00', '01', '10', '11'):
                d = f'M24 96 {command}48 48 0 '
                expected = phn_output.SVG_Path(d + ' '.join(flags) + ' ' + end + 'Z')
                for sep in ('', ' '):
                    self.assertEqual(phn_output.SVG_Path(d + flags + sep + end + 'Z'), expected)
        self.assertFalse(phn_output.SVG_Path('M0 0 A1 1 0 2 1 2 2'))

    def test_self_intersecting_stars(self):
        for count, step in ((5, 2), (7, 3), (9, 4), (11, 5), (13, 6)):
            angles = [i * step * 2*pi/count for i in range(count)]
            d = 'M' + ' '.join(f'{96+84*cos(a):.3f} {96+84*sin(a):.3f}' for a in angles) + 'Z'
            for rule in ('evenodd', 'nonzero'):
                with self.subTest(count=count, rule=rule):
                    star, *spring = self.convert('', f'<path d="{d}" fill-rule="{rule}"/>'
                                                '<line x1="96" y1="96" x2="211"/>')
                    self.assertGreater(star._area, 0)
                    self.assertEqual(bool(spring), rule == 'nonzero' or step % 2 == 1)

    def test_rotated_nonuniform_boxes(self):
        for angle in range(360):
            with self.subTest(angle=angle):
                obj, = self.convert('', f'<g transform="rotate({angle}) scale(3 1)">{self.box}</g>')
                self.assertIsInstance(obj, phn_output.Box)
                self.assertAlmostEqual(obj['size'][0], 3)
                self.assertAlmostEqual(obj['size'][1], 1)
        obj, = self.convert('', f'<g transform="rotate(45) skewX(.0001)">{self.box}</g>')
        self.assertIsInstance(obj, phn_output.Polygon)

    def test_current_color_and_case(self):
        a, b, c, spring = self.convert('color="Red"', '<g fill="currentColor">'
            '<circle r="48"/><circle r="48" cx="96" color="Blue"/>'
            '<circle r="2" fill="LIME" cx="200"/>'
            '<line x2="96" style="color: Blue; stroke: CURRENTcolor"/></g>')
        self.assertEqual(a['color'], (1, 0, 0, 1))
        self.assertEqual(b['color'], (0, 0, 1, 1))
        self.assertEqual(c['color'], (0, 1, 0, 1))
        self.assertEqual(spring['color'], b['color'])

    def test_symbol_clones_have_independent_viewports(self):
        a, b = self.convert('width="384" height="192"',
            '<symbol id="tile" viewBox="0 0 8 8"><rect width="100%" height="100%"/></symbol>'
            '<use href="#tile" width="50%" height="50%" fill="red"/>'
            '<use href="#tile" width="192" height="192" x="192" fill="blue"/>')
        self.assertEqual(a['size'], (1, 1))
        self.assertEqual(a['pos'], (1, -0.5))
        self.assertEqual(b['size'], (2, 2))
        self.assertEqual(b['pos'], (3, -1))
        self.assertNotEqual(a['color'], b['color'])

    def test_cloned_svg_uses_target_dimensions_by_default(self):
        a, b = self.convert('', '<defs><svg id="tile" width="96" height="96" viewBox="0 0 2 2">'
            '<circle cx="1" cy="1" r="1"/></svg></defs><use href="#tile" x="96"/>'
            '<use href="#tile" width="192" height="192"/>')
        self.assertEqual(a['radius'], 0.5)
        self.assertEqual(a['pos'], (1.5, -0.5))
        self.assertEqual(b['radius'], 1)

    def test_bad_clone_is_local(self):
        p, = self.convert('', '<symbol id="a" viewBox="0 0 1 1"><circle r="1"/></symbol>'
                          '<use href="#a"/><use href="#a" width="0" height="4"/>' + self.box)
        self.assertIsInstance(p, phn_output.Box)

    def test_em_dimensions(self):
        for font_size, width in (('', '12em'), ('font-size="24px"', '8em'),
                                 ('style="font-size:12pt"', '12em')):
            with self.subTest(font_size=font_size):
                p, = self.convert(f'{font_size} width="{width}" height="{width}" viewBox="0 0 96 96"',
                                  self.box)
                self.assertEqual(p['size'], (2, 2))

    def test_em_shape_dimensions_and_inheritance(self):
        a, b, c = self.convert('font-size="16px"', '<rect width="3em" height="3em"/>'
            '<g font-size="150%"><g><circle r="2em" cx="4em"/></g>'
            '<rect width="2em" height="1em" style="font-size:2em"/></g>')
        self.assertEqual(a['size'], (0.5, 0.5))
        self.assertEqual(b['radius'], 0.5)
        self.assertEqual(b['pos'], (1, 0))
        self.assertEqual(c['size'], (1, 0.5))

    def test_unresolved_em(self):
        with self.assertRaisesRegex(phn_output.DocumentSizeError, 'px or mm'):
            self.convert('width="10em"', '<style>svg { font-size: 20px }</style>' + self.box)
        p, = self.convert('', '<g font-size="2ex"><circle r="2em"/>' + self.box + '</g>')
        self.assertIsInstance(p, phn_output.Box)

    def test_relative_font_size_cannot_fall_back_to_viewport_height(self):
        p, = self.convert('width="192" height="192"', '<style>svg { font-size: 12px }</style>'
                          '<g font-size="50%"><circle r="2em"/>' + self.box + '</g>')
        self.assertIsInstance(p, phn_output.Box)

    def test_invalid_document_dimensions(self):
        for width in ('0', '-1in', '100vw', '1e999'):
            with self.subTest(width=width), self.assertRaises(phn_output.DocumentSizeError):
                self.convert(f'width="{width}"', self.box)

    def test_hidden_branch_and_visible_override(self):
        with patch.object(phn_output, 'warning') as warning:
            p, = self.convert('', '<g display="none"><svg viewBox="bad"><circle/></svg></g>'
                '<g visibility="collapse"><circle/><circle visibility="visible" r="1" opacity="0"/></g>')
        warning.assert_not_called()
        self.assertEqual(p['color'][3], 0)

    def test_local_and_inherited_percent_opacity(self):
        a, b, spring = self.convert('opacity="50%"', '<g opacity="40%" fill-opacity="50%">'
            '<circle r="48" opacity="inherit"/><circle cx="96" r="48" fill-opacity="120%"/>'
            '<line x2="96" stroke="blue" style="stroke-opacity: 25%"/></g>')
        self.assertAlmostEqual(a['color'][3], 0.04)
        self.assertAlmostEqual(b['color'][3], 0.2)
        self.assertAlmostEqual(spring['color'][3], 0.05)

    def test_nested_viewbox(self):
        p, = self.convert('width="4in" height="2in" viewBox="0 0 192 96"',
            '<svg x="25%" y="25%" width="50%" height="50%" viewBox="0 0 8 8">'
            '<rect width="100%" height="100%"/></svg>')
        self.assertEqual(p['pos'], (2, -1))
        self.assertEqual(p['size'], (1, 1))

    def test_edges_and_outside(self):
        for markup in (self.box, '<circle cx="48" cy="48" r="48"/>',
                       '<polygon points="0,0 96,0 96,96 0,96"/>'):
            for angle in (0, 1, 90, 171, 359):
                with self.subTest(markup=markup, angle=angle):
                    p, edge, inside = self.convert('', f'<g transform="rotate({angle})">{markup}'
                        '<line x1="96" y1="48" x2="150"/>'
                        '<line x1="95.999999" y1="48" x2="150"/>'
                        '<line x1="96.000001" y1="48" x2="150"/></g>')
                    self.assertEqual(edge['geom0'], p['geomID'])
                    self.assertEqual(inside['geom0'], p['geomID'])

    def test_hole_rim(self):
        p, hinge = self.convert('', '<path d="M0 0H96V96H0Z M24 24V72H72V24Z"/>'
            '<circle cx="24" cy="48" r="1" marker-mid="url(#h)"/>'
            '<circle cx="25" cy="48" r="1" marker-mid="url(#h)"/>')
        self.assertEqual(hinge['geom0'], p['geomID'])

    def test_interior_precedes_edge_and_frontmost_breaks_ties(self):
        a, b, c, spring = self.convert('', self.box + self.box + '<circle r="48" cx="96" cy="48"/>'
                                     '<line x1="48" y1="48" x2="192"/>')
        self.assertEqual(spring['geom0'], b['geomID'])
        self.assertEqual(spring['geom1'], 0)


class testGroup(unittest.TestCase):#{{{
    def test_defs_and_hidden_branches(self):
        group = fromstring('<svg xmlns="http://www.w3.org/2000/svg">'
                           '<defs><circle r="5"/></defs><clipPath><circle r="5"/></clipPath>'
                           '<g style="display:none"><circle r="1"/></g>'
                           '<g visibility="hidden"><circle r="1"/><rect width="1" height="1" visibility="visible"/></g>'
                           '</svg>')
        objects = []
        phn_output.parse_svg(objects, group)
        self.assertEqual([type(o) for o in objects], [phn_output.Box])

    def test_use(self):
        group = fromstring('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
                           '<defs><g id="item" transform="translate(1,0)"><circle r="2"/></g></defs>'
                           '<use href="#item" x="4" y="2" transform="scale(2)" fill="red"/>'
                           '<use xlink:href="#item" fill="blue"/></svg>')
        objects = []
        phn_output.parse_svg(objects, group)
        self.assertEqual([o['pos'] for o in objects], [(10, 4), (1, 0)])
        self.assertEqual([o['color'] for o in objects], [(1, 0, 0, 1), (0, 0, 1, 1)])

    def test_bad_references(self):
        group = fromstring('<svg xmlns="http://www.w3.org/2000/svg">'
                           '<use id="a" href="#b"/><use id="b" href="#a"/>'
                           '<use href="other.svg#c"/><use href="#missing"/><circle r="1"/></svg>')
        objects = []
        phn_output.parse_svg(objects, group)
        self.assertEqual(len(objects), 1)
        self.assertIsInstance(objects[0], phn_output.Circle)

    def test_group_rotates(self):
        elements = ({"transform":"rotate(30)"}, 
                        Rect(**{"transform":"rotate(60)"}))
        p = parse_elements(elements)
        self.assertAlmostEqual(p[0]['angle'], pi/2)
        self.assertTrue(isinstance(p[0], phn_output.Box))

    def test_group_scales(self):
        elements = ({"transform":"scale(1,-3)"},
                        Rect(**{"width":100, "height":100, "transform":"scale(10,2)"}))
        p = parse_elements(elements)
        self.assertEqual(p[0]['size'], phn_output.Vector([1000, 600]))

    def test_group_scales_triple(self):
        elements = ({"transform":"scale(0.5,-3)"},
                        ({"transform":"scale(1,-3)"},
                            Rect(**{"width":100, "height":100, "transform":"scale(10,2)"})))
        p = parse_elements(elements)[0]
        self.assertEqual(p['size'], phn_output.Vector([500, 1800]))

    def test_group_opacity(self):
        elements = ({"style":"opacity:0.2"},
                        ({"opacity":"0.3"},
                            Rect(**{"style":"fill-opacity:0.7;fill:#00FFFF"})))
        p = parse_elements(elements)[0]
        self.assertAlmostEqual(p['color'][3], 0.042)

    def test_group_inherited_color(self):
        elements = ({"style":"fill:red"},
                        Rect(**{"style":""}))
        p = parse_elements(elements)[0]
        self.assertEqual(p['color'], phn_output.Color([1,0,0,1]))

#}}}
# ============================================
class testStyle(unittest.TestCase): #{{{
    def test_marker_attributes(self):
        for name, kind in [('marker-start', phn_output.Thruster), ('marker-end', phn_output.LaserPen)]:
            by_attr = Line(x2=2, **{name: 'url(#head)'}).parse()
            by_style = Line(x2=2, style=name + ':url(#head)').parse()
            self.assertIsInstance(by_attr, kind)
            self.assertEqual(by_attr, by_style)
        line = Line(x2=2, style='marker-start:none;marker-end:url(#end)', **{'marker-start': 'url(#head)'})
        self.assertIsInstance(line.parse(), phn_output.LaserPen)
        self.assertIsInstance(Circle(filter="url(#blur)").parse(), phn_output.Pen)

    def test_style_fill_red(self):
        p = Rect(style='fill:#FF0000').parse()
        self.assertEqual(p["color"], phn_output.Color([1, 0, 0, 1]))

    def test_style_fill_red2(self):
        p = Rect(style='fill:#F00').parse()
        self.assertEqual(p["color"], phn_output.Color([1, 0, 0, 1]))

    def test_style_fill_red3(self):
        p = Rect(style='fill:rgb(100%,0,0)').parse()
        self.assertEqual(p["color"], phn_output.Color([1, 0, 0, 1]))

    def test_style_fill_red4(self):
        p = Rect(style='fill:rgb(255,0,0)').parse()
        self.assertEqual(p["color"], phn_output.Color([1, 0, 0, 1]))

    def test_style_fill_010101(self):
        p = Rect(style="fill:#0180B9").parse()
        self.assertEqual(p["color"], phn_output.Color([1/255., 0x80/255., 1.0*0xB9/0xFF, 1.0]))

    def test_style_fill_lowercase(self):
        p = Rect(style="fill:#ff00ff").parse()
        self.assertEqual(p["color"], phn_output.Color([1, 0, 1, 1]))

    def test_style_notGiven(self):
        p = Rect(style="").parse()
        self.assertEqual(p["color"], phn_output.Color([0, 0, 0, 1]))

    def test_style_none(self):
        p = Rect(style="fill:none").parse()
        self.assertEqual(p["color"][3], 0)

    def test_style_fill_none_strokeFF00FF(self):
        p = Rect(style="fill:none;stroke:#FF00FF").parse()
        self.assertEqual(p["color"], phn_output.Color([1, 0, 1, 0]))

    def test_style_invalid(self):
        p = Rect(style="a").parse()
        self.assertEqual(p["color"], phn_output.Color([0, 0, 0, 1]))

    def test_style_invalid2(self):
        p = Rect(style="a; fill:#00FF00").parse()
        self.assertEqual(p["color"], phn_output.Color([0, 0, 0, 1]))

    def test_style_invalid3(self):
        p = Rect(style="fill:blackk").parse()
        self.assertEqual(p["color"], phn_output.Color([0, 0, 0, 1]))

    def test_style_invalid4(self):
        p = Rect(style="fill:rgb(1,2,3,4)").parse()
        self.assertEqual(p["color"], phn_output.Color([0, 0, 0, 1]))

    def test_style_fill_opacity(self):
        p = Rect(style="fill:#FF0000; opacity:0.5").parse()
        self.assertEqual(p["color"], phn_output.Color([1, 0, 0, 0.5]))

    def test_style_fill_string(self):
        p = Rect(style="fill:blue;").parse()
        self.assertEqual(p["color"], phn_output.Color([0, 0, 1, 1]))

    def test_style_fill_none_stroke_none(self):
        p = Rect(style="fill:none; stroke:none").parse()
        self.assertEqual(p["color"], phn_output.Color([0, 0, 0, 0]))
#}}}
# ============================================
class testMatrix(unittest.TestCase): #{{{
    def test_matrix(self):
        p = Rect(width=100, height=200, transform="scale(2, -1)").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["size"], (200,200))

    def test_matrix_invalid(self):
        p = Rect(width=100, height=200, transform="scale(2, -1").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["size"], (100,200))

    def test_matrix_invalid2(self):
        p = Rect(width=100, height=200, transform="scale(2, -1, 3)").parse()
        self.assertTrue(isinstance(p, phn_output.Box))
        self.assertEqual(p["size"], (100,200))
#}}}
class testVector(unittest.TestCase):#{{{
    def test_vector_add(self):
        a = phn_output.Vector([1,2])
        b = phn_output.Vector([3,4])
        self.assertEqual(a+b, phn_output.Vector([4, 6]))

    def test_vector_pos(self):
        a = phn_output.Vector([1,2])
        self.assertEqual(+a, phn_output.Vector([1, 2]))

    def test_vector_neg(self):
        a = phn_output.Vector([1,2])
        self.assertEqual(-a, phn_output.Vector([-1, -2]))

    def test_vector_norm(self):
        a = phn_output.Vector([3,4])
        self.assertEqual(abs(a), 5)
#}}}
# ============================================

def check_vecs(self, original, expected, received):#{{{1
    self.assertEqual(len(expected), len(received))
    for a, b in zip(expected, received):
        self.assertTrue(a[0] == b[0] and a[1] == b[1],
                "\nvecs:    " + str(original)+ "\nExpected:" + repr(expected) + "\nReceived:" +
                repr(received))
#}}}1
def check_surfaces(self, original, expected_surfaces, received_surfaces): #{{{1
    self.assertEqual(len(expected_surfaces), len(received_surfaces),
            "\nOriginal:    " + str(original)+ "\nExpected:" + repr(expected_surfaces) + "\nReceived:" + repr(received_surfaces))
    for i, (expected_vecs, my_answer_vecs) in enumerate(zip(expected_surfaces, received_surfaces)):
        self.assertEqual(len(expected_vecs), len(my_answer_vecs),
                "\nOriginal:    " + str(original)+ "\nExpected[" + str(i) + "]:" + repr(expected_vecs) + "\nReceived[" + str(i) + "]:" + repr(my_answer_vecs))
        for a, b in zip(expected_vecs, my_answer_vecs):
            self.assertTrue(a[0] == b[0] and a[1] == b[1],
                    "\nOriginal:    " + str(original)+ "\nExpected:" + repr(expected_surfaces) + "\nReceived:" + repr(received_surfaces))
#}}}1

# Self-intersection solver
class testSimple(unittest.TestCase): #{{{1
    def test_box(self): #{{{2
        vecs = Vecs([[0,0], [2,0], [2,2], [0,2], [0,0]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = vecs
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_box2(self): #{{{2
        vecs = Vecs([[0,0], [2,0], [2,2], [0,2]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = vecs
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_box3(self): #{{{2
        vecs = Vecs([[0,0], [0,2], [2,2], [2,0]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = vecs
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_triangle(self): #{{{2
        vecs = Vecs([[0,0], [0,2], [2,2]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = vecs
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
#}}}1
class testCross(unittest.TestCase): #{{{
    def test_cross1(self): #{{{2
        vecs = Vecs([[0,0], [2,0], [1,1], [1,-1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [1, 0], [1, 1], [2, 0], [1, 0], [1, -1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_cross2(self):#{{{2
        vecs = Vecs([[0,0], [2,0], [1,1], [1,0], [1,-1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [1, 0], [1, 1], [2, 0], [1, 0], [1, -1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_cross3(self): #{{{2
        vecs = Vecs([[0,0], [1,0], [2,0], [1,1], [1,-1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [1, 0], [1, 1], [2, 0], [1, 0], [1, -1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_cross4(self): #{{{2
        vecs = Vecs([[0,0], [1,0], [2,0], [1,1], [1,0], [1,-1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [1, 0], [1, 1], [2, 0], [1, 0], [1, -1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_non_cross(self): #{{{2
        vecs = Vecs([[0,0], [2,0], [1,1], [1,0], [0,1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [2, 0], [1, 1], [1, 0], [0, 1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_non_cross2(self): #{{{2
        vecs = Vecs([[0,0], [2,0], [1,1], [1,0], [0,1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [2, 0], [1, 1], [1, 0], [0, 1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
#}}}
class testDoubleCross(unittest.TestCase): #{{{1
    def test_double_cross1(self): #{{{2
        vecs = Vecs([[0,0], [0,2], [2,0], [2,1], [-1,1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [0, 1], [1, 1], [2, 0], [2, 1], [1, 1], [0, 2], [0, 1], [-1, 1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
#}}}1
class testTripleCross(unittest.TestCase): #{{{1
    def test_triplecross1(self): #{{{2
        vecs = Vecs([[0,0], [0,2], [2,0], [2,2], [3,1], [-1,1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [0, 1], [1, 1], [2, 0], [2, 1], [3, 1], [2, 2], [2, 1], [1, 1] , [0, 2], [0, 1], [-1, 1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
    def test_triplecross2(self): #{{{2
        vecs = Vecs([[0,0], [0,2], [2,0], [2,4], [-2,1], [3,1]])
        my_answer = phn_output.solve_self_intersection(vecs)
        expected = [[0, 0], [0, 1], [-2, 1], [2, 4], [2, 1], [1, 1], [0, 2], [0, 1], [1, 1], [2, 0], [2, 1], [3, 1]]
        check_vecs(self, vecs, expected, my_answer)
    #}}}2
#}}}1

def rectangle_path(xmin=0, ymin=0, width=None, height=None, xmax=None, ymax=None):
    if width  != None: xmax = xmin + width
    if height != None: ymax = ymin + height
    return "M%d %d %d %d %d %d %d %dz" % (xmin, ymin, xmax, ymin, xmax, ymax, xmin, ymax)

def rectangle_vecs(xmin=0, ymin=0, width=None, height=None, xmax=None, ymax=None):
    if width  != None: xmax = xmin + width
    if height != None: ymax = ymin + height
    return [[xmin, ymin], [xmax, ymin], [xmax, ymax], [xmin, ymax], [xmin, ymin]]

class testCompoundPaths(unittest.TestCase): #{{{
    def test_nonzero_and_evenodd(self):
        outside = rectangle_path(width=10, height=10)
        inside = rectangle_path(xmin=1, ymin=1, width=8, height=8)
        reverse = 'M1 1 1 9 9 9 9 1z'
        self.assertEqual(len(Path(d=outside + inside).parse()['surfaces']), 1)
        self.assertEqual(len(Path(d=outside + reverse).parse()['surfaces']), 2)
        self.assertEqual(len(Path(d=inside + outside, **{'fill-rule': 'evenodd'}).parse()['surfaces']), 2)
        self.assertEqual(len(Path(d=inside + outside, style='fill-rule:nonzero',
                                  **{'fill-rule': 'evenodd'}).parse()['surfaces']), 1)

    def test_nonzero_multiple_windings(self):
        path = 'M0 0 10 0 10 10 0 10z M1 1 9 1 9 9 1 9z M2 2 2 8 8 8 8 2z M3 3 3 7 7 7 7 3z'
        objects = parse_elements(Path(d=path, transform='scale(-1,1)'))
        self.assertEqual(len(objects), 1)
        self.assertTrue(objects[0].is_include(phn_output.Vector((-2.5, 2.5))))
        self.assertFalse(objects[0].is_include(phn_output.Vector((-5, 5))))

    def test_compoind_path_hollow(self): #{{{2
        path = rectangle_path(xmin=0, ymin=0, width=10, height=10) + rectangle_path(xmin=1, ymin=1, width=8, height=8)
        p = Path(d=path, style='fill-rule:evenodd').parse()
        expected = [rectangle_vecs(xmin=0, ymin=0, width=10, height=10), rectangle_vecs(xmin=1, ymin=1, width=8, height=8)]
        received_surfaces = p['surfaces']
        check_surfaces(self, path, expected, p['surfaces'])
    #}}}2
    def test_compoind_path_hollow2(self): #{{{2
        path = "M0,0 3,0 3,2 4,1 4,3 0,3z"  + rectangle_path(xmin=1, ymin=1, width=1, height=1)
        p = Path(d=path, style='fill-rule:evenodd').parse()
        expected = [[[0,0], [3,0], [3,2], [4,1], [4,3], [0,3], [0,0]], rectangle_vecs(xmin=1, ymin=1, width=1, height=1)]
        received_surfaces = p['surfaces']
        check_surfaces(self, path, expected, p['surfaces'])
    #}}}2
#    def test_compoind_path_compound1(self): #{{{2
#        path = "M0 0 2 0 2 2 0 2z M1 1 3 1 3 3 1 3"
#        phun_objects = parse_elements(Path(d=path))
#        expected = [[[0,0]]] #FIXME
#
#        self.assertEqual(len(phun_objects), 1)
#        check_surfaces(self, path, expected, phun_objects[0]['surfaces'])
#    #}}}2
    def test_compoind_path_2objects(self): #{{{2
        path = "M0 0 10 0 10 10 0 10z M11 0 21 0 21 10 11 10"
        phun_objects = parse_elements(Path(d=path))
        expected0 = [[[0,0], [10,0], [10,10], [0,10], [0, 0]]]
        expected1 = [[[11,0], [21,0], [21,10], [11,10], [11,0]]]

        check_surfaces(self, path, expected0, phun_objects[0]['surfaces'])
        check_surfaces(self, path, expected1, phun_objects[1]['surfaces'])
    #}}}2
#}}}
class testIsInclude(unittest.TestCase): #{{{1
    def test_include1(self): #{{{2
        vecs = phn_output.Vecs(rectangle_vecs(xmin=0, ymin=0, width=2, height=2))
        self.assertTrue(vecs.is_include([1,1]), vecs)
        self.assertTrue(vecs.is_include([2,2], include_on_edge=True), vecs)
        self.assertFalse(vecs.is_include([2,2], include_on_edge=False), vecs)
        self.assertFalse(vecs.is_include([3,3], include_on_edge=False), vecs)
    #}}}2
    def test_include2(self): #{{{2
        vecs = phn_output.Vecs([[0,0], [2,2], [4,0], [4,4], [0,4]])
        self.assertTrue(vecs.is_include([1,3]), vecs)
        self.assertTrue(vecs.is_include([1,2]), vecs)
        self.assertTrue(vecs.is_include([1,1], include_on_edge=True), vecs)
        self.assertFalse(vecs.is_include([1,1], include_on_edge=False), vecs)
        self.assertFalse(vecs.is_include([1,0]), vecs)
    #}}}2
    def test_include3(self): #{{{2
        vecs = phn_output.Vecs([[0,0], [4,0], [4,4], [2,2], [0,4]])
        self.assertFalse(vecs.is_include([1,4]), vecs)
        self.assertFalse(vecs.is_include([1,3], include_on_edge=False), vecs)
        self.assertTrue(vecs.is_include([1,3], include_on_edge=True), vecs)
        self.assertTrue(vecs.is_include([1,2]), vecs)
        self.assertTrue(vecs.is_include([1,1]), vecs)
    #}}}2
#}}}1
class testComplexCompoundPaths(unittest.TestCase): #{{{1
    #path0 = rectangle_path(xmin=-1, ymin=-1, width=7, height=7)
    path1 = rectangle_path(xmin=0, ymin=0, width=5, height=5)
    path2 = rectangle_path(xmin=1, ymin=1, width=3, height=3)
    path3 = rectangle_path(xmin=2, ymin=2, width=1, height=1)
    path4 = rectangle_path(xmin=1, ymin=1, width=1, height=1)
    path5 = rectangle_path(xmin=3, ymin=1, width=1, height=1)
    expected0 = [[[0, 0], [5, 0], [5, 5], [0, 5], [0, 0]], [[1, 1], [4, 1], [4, 4], [1, 4], [1, 1]]]
    expected1 = [[[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]]]
    expected2 = [rectangle_vecs(xmin=0, ymin=0, width=5, height=5), rectangle_vecs(xmin=1, ymin=1,
        width=1, height=1), rectangle_vecs(xmin=3, ymin=1, width=1, height=1)]

    def check_triplet(self, path):
        phun_objects = parse_elements(Path(d=path, style='fill-rule:evenodd'))
        check_surfaces(self, path, self.expected0, phun_objects[0]['surfaces'])
        self.assertTrue(len(phun_objects) != 1, len(phun_objects))
        check_surfaces(self, path, self.expected1, phun_objects[1]['surfaces'])
        self.assertEqual(len(phun_objects), 2, "Wasteful surfaces:" + repr(phun_objects[-1]['surfaces']))

    def test_compoind_path_triplet1(self): #{{{2
        self.check_triplet(self.path1 + self.path2 + self.path3)
    #}}}2
    def test_compoind_path_triplet2(self): #{{{2
        self.check_triplet(self.path1 + self.path3 + self.path2)
    #}}}2
    def test_compoind_path_triplet3(self): #{{{2
        self.check_triplet(self.path2 + self.path3 + self.path1)
    #}}}2
    def test_compoind_path_triplet4(self): #{{{2
        self.check_triplet(self.path2 + self.path1 + self.path3)
    #}}}2
    def test_compoind_path_triplet5(self): #{{{2
        self.check_triplet(self.path3 + self.path1 + self.path2)
    #}}}2
    def test_compoind_path_triplet6(self): #{{{2
        self.check_triplet(self.path3 + self.path2 + self.path1)
    #}}}2
    def test_compoind_path_triplet7(self): #{{{2
        path = self.path1 + self.path4 + self.path5
        phun_objects = parse_elements(Path(d=path, style='fill-rule:evenodd'))
        check_surfaces(self, path, self.expected2, phun_objects[0]['surfaces'])
        self.assertEqual(len(phun_objects), 1)
    #}}}2
    def test_compoind_path_triplet8(self): #{{{2
        path = self.path4 + self.path5 + self.path1
        phun_objects = parse_elements(Path(d=path, style='fill-rule:evenodd'))
        check_surfaces(self, path, self.expected2, phun_objects[0]['surfaces'])
        self.assertEqual(len(phun_objects), 1)
    #}}}2
#}}}1

# ============================================

class testSVG_Path(unittest.TestCase): #{{{1
    def test_empty_or_incomplete_path(self):
        for d in ('', '   ', 'M0 0 L', 'M0'):
            with self.subTest(d=d):
                objects = parse_elements([Path(d=d), Rect()])
                self.assertEqual(len(objects), 1)
                self.assertIsInstance(objects[0], phn_output.Box)

    def checkSVG(self, _path, _ans):
        str_path = str(_path)
        str_ans = str(_ans)
        self.assertEqual(str_path, str_ans, "\n       path = " + str_path + "\nIt should be: " + str_ans)
        
    def test_M_withImplicitL(self):
        path = phn_output.SVG_Path("M 0 5 10 20 30 40")
        ans = [['M', [0, 5]], ['L', [10, 20]], ['L', [30, 40]]]
        self.checkSVG(path, ans)
        
    def test_Z(self):
        path = phn_output.SVG_Path("M 0 5 10 20 z")
        ans = [['M', [0, 5]], ['L', [10, 20]], ['L', [0, 5]]]
        self.checkSVG(path, ans)

    def test_minus(self):
        path = phn_output.SVG_Path("M-1-2-3-4z")
        ans = [['M', [-1, -2]], ['L', [-3, -4]], ['L', [-1, -2]]]
        self.checkSVG(path, ans)

    def test_incorrectPath(self):
        path = phn_output.SVG_Path("Mu-0-5-10-20z")
        ans = []
        self.checkSVG(path, ans)

    def test_incorrectPath2(self):
        path = phn_output.SVG_Path("L-0-5-10-20z")
        ans = []
        self.checkSVG(path, ans)


#}}}1


class testDebug(unittest.TestCase): #{{{1
     def test_rect_ry(self):
        p = Rect(ry="0.1").parse()
        #print type(p)
        self.assertTrue(isinstance(p, phn_output.Polygon))

#}}}1

##############################################
def suite(): #{{{
    load = unittest.defaultTestLoader.loadTestsFromTestCase
    if options.debug:
        return load(testDebug)
    return unittest.TestSuite(load(case) for case in (
        testPath, testRect, testCircle, testInkscapeEllipse, testEllipse,
        testSpringGeom0Geom1, testGroup, testViewport, testRelease, testStyle, testMatrix, testVector,
        testSimple, testCross, testDoubleCross, testTripleCross, testCompoundPaths,
        testComplexCompoundPaths, testIsInclude, testSVG_Path,
    ))
#}}}

if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=1).run(suite())
    sys.exit(0 if result.wasSuccessful() else 1)

# vim: foldmethod=marker expandtab shiftwidth=4 tabstop=8 softtabstop=4 fileencoding=utf-8 textwidth=99
