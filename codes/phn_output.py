#!/usr/bin/env python
# vim: fileencoding=utf-8

"""
phn_output.py (Inkscape extension)
https://github.com/tatt61880/phn_output

Copyright (C) 2011-2020 tatt61880 (たっと)
Last Modified: 2020/05/12 03:32:16.
"""

#TODO Solve intersection of compound path
#TODO Scene.Camera support
#TODO Texture support

__version__ = '0.1.0'

import sys
import re
from math import *
from random import random
import inspect # for __LINE__ info
from xml.etree.ElementTree import ElementTree, Element

XMLNS = '{http://www.w3.org/2000/svg}'
SODIPODI = '{http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd}'

# Accuracy for svg path to polygon.
ALLOWED_ANGLE = 1.0 * pi/180  # Unit: radians
# Number of points per Bézier curve.
# NOTE: More points improve accuracy.
NODES_PER_BEZIER = 16  # Should be input as int type
# Accuracy for elliptical-arc: Central angle division frequency (radians)
# NOTE: Smaller angular steps improve accuracy.
ARC_NODES_FREQUENCY = 3.0 * pi/180

# Original data (SVG data) output
ORIGINAL_SVG_DATA_OUTPUT = True

# If MINIMUM_MODE == False, default params (eg. density = 2.0; etc.)
# NOTE: 'MINIMUM_MODE == False' is not tested at all.
MINIMUM_MODE = True

def warning(description): #{{{
    frame = inspect.currentframe()
    try:
        caller = frame.f_back if frame is not None else None
        where = ''
        if caller is not None:
            where = ' - %s, line %d, in %s' % (__name__, caller.f_lineno, caller.f_code.co_name)
        sys.stderr.write("\n## Warning%s\n%s\n" % (where, description))
    finally:
        del frame
#}}}

# ========================================
# Classes
# ========================================
class Matrix(tuple): #{{{
    def preserves_right_angles(self):
        a, b, c, d = self[:4]
        length_product = hypot(a, b) * hypot(c, d)
        return length_product > 0 and abs(a*c + b*d) <= 1e-12 * length_product

    def preserves_circles(self):
        a, b, c, d = self[:4]
        x, y = hypot(a, b), hypot(c, d)
        return isclose(x, y, rel_tol=1e-12) and self.preserves_right_angles()

    def combine(self, other):
        if isinstance(other, self.__class__):
            return Matrix([
                self[0]*other[0] + self[2]*other[1],
                self[1]*other[0] + self[3]*other[1],
                self[0]*other[2] + self[2]*other[3],
                self[1]*other[2] + self[3]*other[3],
                self[0]*other[4] + self[2]*other[5] + self[4],
                self[1]*other[4] + self[3]*other[5] + self[5],
                ])
        else:
            raise ValueError('Argument should belongs to %s class' %
                             self.__class__.__name__)
    def __init__(self, data):
        if len(data) != 6:
            raise ValueError('%s must be 6 element array.' %
                             self.__class__.__name__)
#}}}
class Transforms(list):#{{{
    def _transform_to_matrix(self, transform):#{{{
        '''
        Convert one transform into matrix
        transform: matrix | translate | scale | rotate | skewX | skewY
        '''
        label = transform[0]
        params = transform[1]

        if label == 'matrix':
            if len(params) == 6: matrix = params
        elif label == 'translate':
            if   len(params) == 1: matrix = (1, 0, 0, 1, params[0], 0)
            elif len(params) == 2: matrix = (1, 0, 0, 1, params[0], params[1])
        elif label == 'scale':
            if   len(params) == 1: matrix = (params[0], 0, 0, params[0], 0, 0)
            elif len(params) == 2: matrix = (params[0], 0, 0, params[1], 0, 0)
        elif label == 'rotate':
            if len(params) == 1:
                theta = params[0]*pi/180.
                matrix = (cos(theta), sin(theta), -sin(theta), cos(theta), 0, 0)
            elif len(params) == 3:
                # rotate(<rotate-angle> <cx> <cy>) equals following process:
                #  translate( <cx>,  <cy>) 
                #  rotate(<rotate-angle>)
                #  translate(-<cx>, -<cy>)
                transforms = Transforms([
                        ['translate', [ params[1],  params[2]]],
                        ['rotate', [params[0]]],
                        ['translate', [-params[1], -params[2]]]
                        ])
                matrix = transforms.to_matrix()
        elif label == 'skewX':
            if len(params) == 1:
                theta = params[0]*pi/180.
                matrix = (1, 0, tan(theta), 1, 0, 0)
        elif label == 'skewY':
            if len(params) == 1:
                theta = params[0]*pi/180.
                matrix = (1, tan(theta), 0, 1, 0, 0)
        else:
            warning("Unknown label for transform ('%s')." % label)
            matrix = (1,0,0,1,0,0)

        try:
            return Matrix(matrix)
        except:
            warning("ValueError for transform <%s%s>." % (label, tuple(params)))
            return Matrix((1,0,0,1,0,0))
#}}}

    def to_matrix(self):
        matrix = Matrix((1,0,0,1,0,0))
        for transform in self:
            matrix = matrix.combine(self._transform_to_matrix(transform))
        return Matrix(matrix)

    def __init__(self, transforms_notation):
        if isinstance(transforms_notation, list):
            super().__init__(transforms_notation)
            return
        if not transforms_notation:
            return
        for match in re.finditer(r'(\w+)\s*\(([^()]*)\)', transforms_notation):
            try:
                params = [float(x) for x in re.split(r'\s*,\s*|\s+', match[2].strip())]
                if not all(map(isfinite, params)):
                    raise ValueError
            except ValueError:
                warning("Invalid transform: " + match[0])
                break
            self.append([match[1], params])
        if not self:
            warning("Invalid transform list: " + transforms_notation)
#}}}
class NumTuple(tuple): #{{{
    def __repr__(self):
        ret = '['
        for item in self:
            ret += "%g" % item + ', '
        return ret[:-2] + ']'

#}}}
class Color(NumTuple): #{{{
    @staticmethod
    def string_to_rgb(color_description): #{{{
        color_description = color_description.strip().lower()
        def color_value(value):
            match_=re.search(r'^(.*)%\s*$', value)
            if match_: # "100%", " 100 % " or "0.5%" etc.
                ret = float(match_.group(1))/100.
            else:
                try:
                    ret = float(value)/255.
                except:
                    ret = 0
                    warning("ValueError for rgb color value (%s)." % value)
            return ret

        colorkeywords = { # ColorKeywords {{{
            'aliceblue'           :'#F0F8FF',
            'antiquewhite'        :'#FAEBD7',
            'aqua'                :'#00FFFF',
            'aquamarine'          :'#7FFFD4',
            'azure'               :'#F0FFFF',
            'beige'               :'#F5F5DC',
            'bisque'              :'#FFE4C4',
            'black'               :'#000000',
            'blanchedalmond'      :'#FFEBCD',
            'blue'                :'#0000FF',
            'blueviolet'          :'#8A2BE2',
            'brown'               :'#A52A2A',
            'burlywood'           :'#DEB887',
            'cadetblue'           :'#5F9EA0',
            'chartreuse'          :'#7FFF00',
            'chocolate'           :'#D2691E',
            'coral'               :'#FF7F50',
            'cornflowerblue'      :'#6495ED',
            'cornsilk'            :'#FFF8DC',
            'crimson'             :'#DC143C',
            'cyan'                :'#00FFFF',
            'darkblue'            :'#00008B',
            'darkcyan'            :'#008B8B',
            'darkgoldenrod'       :'#B8860B',
            'darkgray'            :'#A9A9A9',
            'darkgreen'           :'#006400',
            'darkgrey'            :'#A9A9A9',
            'darkkhaki'           :'#BDB76B',
            'darkmagenta'         :'#8B008B',
            'darkolivegreen'      :'#556B2F',
            'darkorange'          :'#FF8C00',
            'darkorchid'          :'#9932CC',
            'darkred'             :'#8B0000',
            'darksalmon'          :'#E9967A',
            'darkseagreen'        :'#8FBC8F',
            'darkslateblue'       :'#483D8B',
            'darkslategray'       :'#2F4F4F',
            'darkslategrey'       :'#2F4F4F',
            'darkturquoise'       :'#00CED1',
            'darkviolet'          :'#9400D3',
            'deeppink'            :'#FF1493',
            'deepskyblue'         :'#00BFFF',
            'dimgray'             :'#696969',
            'dimgrey'             :'#696969',
            'dodgerblue'          :'#1E90FF',
            'firebrick'           :'#B22222',
            'floralwhite'         :'#FFFAF0',
            'forestgreen'         :'#228B22',
            'fuchsia'             :'#FF00FF',
            'gainsboro'           :'#DCDCDC',
            'ghostwhite'          :'#F8F8FF',
            'gold'                :'#FFD700',
            'goldenrod'           :'#DAA520',
            'gray'                :'#808080',
            'grey'                :'#808080',
            'green'               :'#008000',
            'greenyellow'         :'#ADFF2F',
            'honeydew'            :'#F0FFF0',
            'hotpink'             :'#FF69B4',
            'indianred'           :'#CD5C5C',
            'indigo'              :'#4B0082',
            'ivory'               :'#FFFFF0',
            'khaki'               :'#F0E68C',
            'lavender'            :'#E6E6FA',
            'lavenderblush'       :'#FFF0F5',
            'lawngreen'           :'#7CFC00',
            'lemonchiffon'        :'#FFFACD',
            'lightblue'           :'#ADD8E6',
            'lightcoral'          :'#F08080',
            'lightcyan'           :'#E0FFFF',
            'lightgoldenrodyellow':'#FAFAD2',
            'lightgray'           :'#D3D3D3',
            'lightgreen'          :'#90EE90',
            'lightgrey'           :'#D3D3D3',
            'lightpink'           :'#FFB6C1',
            'lightsalmon'         :'#FFA07A',
            'lightseagreen'       :'#20B2AA',
            'lightskyblue'        :'#87CEFA',
            'lightslategray'      :'#778899',
            'lightslategrey'      :'#778899',
            'lightsteelblue'      :'#B0C4DE',
            'lightyellow'         :'#FFFFE0',
            'lime'                :'#00FF00',
            'limegreen'           :'#32CD32',
            'linen'               :'#FAF0E6',
            'magenta'             :'#FF00FF',
            'maroon'              :'#800000',
            'mediumaquamarine'    :'#66CDAA',
            'mediumblue'          :'#0000CD',
            'mediumorchid'        :'#BA55D3',
            'mediumpurple'        :'#9370DB',
            'mediumseagreen'      :'#3CB371',
            'mediumslateblue'     :'#7B68EE',
            'mediumspringgreen'   :'#00FA9A',
            'mediumturquoise'     :'#48D1CC',
            'mediumvioletred'     :'#C71585',
            'midnightblue'        :'#191970',
            'mintcream'           :'#F5FFFA',
            'mistyrose'           :'#FFE4E1',
            'moccasin'            :'#FFE4B5',
            'navajowhite'         :'#FFDEAD',
            'navy'                :'#000080',
            'oldlace'             :'#FDF5E6',
            'olive'               :'#808000',
            'olivedrab'           :'#6B8E23',
            'orange'              :'#FFA500',
            'orangered'           :'#FF4500',
            'orchid'              :'#DA70D6',
            'palegoldenrod'       :'#EEE8AA',
            'palegreen'           :'#98FB98',
            'paleturquoise'       :'#AFEEEE',
            'palevioletred'       :'#DB7093',
            'papayawhip'          :'#FFEFD5',
            'peachpuff'           :'#FFDAB9',
            'peru'                :'#CD853F',
            'pink'                :'#FFC0CB',
            'plum'                :'#DDA0DD',
            'powderblue'          :'#B0E0E6',
            'purple'              :'#800080',
            'red'                 :'#FF0000',
            'rosybrown'           :'#BC8F8F',
            'royalblue'           :'#4169E1',
            'saddlebrown'         :'#8B4513',
            'salmon'              :'#FA8072',
            'sandybrown'          :'#F4A460',
            'seagreen'            :'#2E8B57',
            'seashell'            :'#FFF5EE',
            'sienna'              :'#A0522D',
            'silver'              :'#C0C0C0',
            'skyblue'             :'#87CEEB',
            'slateblue'           :'#6A5ACD',
            'slategray'           :'#708090',
            'slategrey'           :'#708090',
            'snow'                :'#FFFAFA',
            'springgreen'         :'#00FF7F',
            'steelblue'           :'#4682B4',
            'tan'                 :'#D2B48C',
            'teal'                :'#008080',
            'thistle'             :'#D8BFD8',
            'tomato'              :'#FF6347',
            'turquoise'           :'#40E0D0',
            'violet'              :'#EE82EE',
            'wheat'               :'#F5DEB3',
            'white'               :'#FFFFFF',
            'whitesmoke'          :'#F5F5F5',
            'yellow'              :'#FFFF00',
            'yellowgreen'         :'#9ACD32',
        }
        # }}}

        match_=re.search(r'rgb\(([^,]*),([^,]*),([^,]*)\)', color_description)
        if match_:
            '''
            rgb(,,) notation:
             e.g. rgb(255,255,255), rgb(100%,255,255) etc.
            '''
            r = color_value(match_.group(1))
            g = color_value(match_.group(2))
            b = color_value(match_.group(3))
        else:
            if re.search(r'^#[0-9a-fA-F]{6}$', color_description):
                '''#FFFFFF notation'''
                pass
            elif re.search(r'^#[0-9a-fA-F]{3}$', color_description):
                '''#FFF notation'''
                temp = ''
                for s in color_description:
                    temp += s + s
                color_description = temp[1:]
            else:
                '''string notation (ex. red, blue, black ...)'''
                try:
                    color_description = colorkeywords[color_description]
                except:
                    warning("Color name <%s> cannot be handled." % color_description)
                    color_description = '#000000'

            r = int(color_description[1:3], 16) / 255.
            g = int(color_description[3:5], 16) / 255.
            b = int(color_description[5:7], 16) / 255.
        return (r,g,b)
    #}}}
    def __init__(self, data):
        if len(data) != 4:
            raise ValueError('Color must be 4 element array ([r,g,b,a]).')
#}}}
class Vector(NumTuple):#{{{
    def en_matrix(self, matrix):
        '''The vector is transformed by matrix'''
        return Vector([matrix[0]*self[0] + matrix[2]*self[1] + matrix[4],
                       matrix[1]*self[0] + matrix[3]*self[1] + matrix[5]])

    def rotate(self, theta):
        return Vector([cos(theta)*self[0] + sin(theta)*self[1],
                      -sin(theta)*self[0] + cos(theta)*self[1]])

    def angle_between(self, other):
        '''returns angle between two Vectors. Unit: radians'''
        if not isinstance(other, Vector):
            raise ValueError('Strange instance')
        lengths = abs(self) * abs(other)
        if lengths == 0:
            return 0
        # For opposite vectors, rounding can push the cosine slightly below -1.
        cosine = (self[0]*other[0] + self[1]*other[1]) / lengths
        angle = acos(max(-1, min(1, cosine)))
        return -angle if self[0]*other[1] < self[1]*other[0] else angle

    def __pos__(self):
        return self
    def __neg__(self):
        return Vector([-a for a in self])

    def __add__(self, other):
        if len(self) == len(other):
            return Vector([a + b for a, b in zip(self, other)])
        else:
            raise ValueError('Vector dimension error.')
    def __sub__(self, other):
        return self.__add__(-other)
    def __mul__(self, other):
        try:
            return Vector([other*a for a in self])
        except:
            raise ValueError('Strange value.')
    def __div__(self, other):
        try:
            return Vector([a/other for a in self])
        except:
            raise ValueError('Strange value.')

    def __truediv__(self, other):
        return self.__div__(other)

    def __abs__(self):
        return sqrt(sum([a*a for a in self]))
#}}}
class Vecs(list):#{{{1
    _bb_x_min = None
    _bb_x_max = None
    _bb_y_min = None
    _bb_y_max = None
    def _set_bb(self):#{{{2
        if self._bb_x_min is not None:
            return
        self._bb_x_min = self._bb_x_max = self[0][0]
        self._bb_y_min = self._bb_y_max = self[0][1]

        for x, y in self:
            if   x < self._bb_x_min:
                self._bb_x_min = x
            elif x > self._bb_x_max:
                self._bb_x_max = x
            if   y < self._bb_y_min:
                self._bb_y_min = y
            elif y > self._bb_y_max:
                self._bb_y_max = y
#}}}2
    def _current_next_pos(self, vecs): #{{{2
        point_num = len(vecs)
        for i in range(point_num):
            yield vecs[i], vecs[(i+1) % point_num]
#}}}2
    def touches_edge(self, point, tolerance):
        x, y = point
        for (x0, y0), (x1, y1) in self._current_next_pos(self):
            if not (min(x0, x1) - tolerance <= x <= max(x0, x1) + tolerance
                    and min(y0, y1) - tolerance <= y <= max(y0, y1) + tolerance):
                continue
            # Project onto the segment, including its endpoints.
            dx, dy = x1 - x0, y1 - y0
            px, py = x - x0, y - y0
            length2 = dx*dx + dy*dy
            t = min(1, max(0, (px*dx + py*dy) / length2)) if length2 else 0
            if hypot(px - t*dx, py - t*dy) <= tolerance:
                return True
        return False

    def is_include(self, point, include_on_edge=False): #{{{2
        '''
        Return True when point inside of vecs.
        When include_on_edge is True: Return True when point is on edge.
        @params point -- a survey point
        '''
        point_num = len(self)
        if point_num == 0: return False;
        if point_num == 1: return point == self[0]

        p_x, p_y = point[0], point[1]

        # On edge
        if include_on_edge:
            for (cur_x, cur_y), (next_x, next_y) in self._current_next_pos(self):
                if (
                        (   # Segment(cur-next) is horizontal
                            # and survey point exist on same height.
                            cur_y == next_y == p_y
                        and(# Survey point exists on the segment.
                                 cur_x <= p_x <= next_x
                             or next_x <= p_x <= cur_x
                            )
                        )
                     or (   # Not horizontal
                            cur_y != next_y
                        and(# y-coordinate check
                                cur_y <= p_y <= next_y
                             or next_y <= p_y <= cur_y
                            )
                            # Survey point exists on the segment.
                        and p_x == cur_x + (next_x-cur_x)*(p_y-cur_y)/(next_y-cur_y)
                        )
                    ):
                    return True;

        # Inside/outside of polygon check:
        # How many times the point intersects with segments,
        #  when a survey point continuously moves to right.
        # Odd -> Inside (True)
        # Even -> Outside (False)
        result = False;
        for (cur_x, cur_y), (next_x, next_y) in self._current_next_pos(self):
            # Every time intersect, convert result (True <-> False)
            if (
                    (cur_y <= p_y < next_y or next_y <= p_y < cur_y) # y-coordinate check
                and (
                        (   cur_y == next_y # Segment(cur-next) is horizontal
                        and p_x < cur_x
                        )
                     or (   cur_y != next_y # Not horizontal
                        and p_x < cur_x + (p_y-cur_y)*(next_x-cur_x)/(next_y-cur_y)
                        )
                    )
                ):
                result = not result
        return result;
#}}}2
    def is_include_vecs(self, vecs): #{{{2
        self._set_bb()
        vecs._set_bb()
        if (    vecs._bb_x_min < self._bb_x_min
             or vecs._bb_x_max > self._bb_x_max
             or vecs._bb_y_min < self._bb_y_min
             or vecs._bb_y_max > self._bb_y_max
            ):
            return False
        for point in vecs:
            if not self.is_include(point):
                return False
        return True
#}}}2
#}}}1
class Surfaces(list):#{{{1
    _bb_x_min = None
    _bb_x_max = None
    _bb_y_min = None
    _bb_y_max = None
    def _set_bb(self):#{{{
        if self._bb_x_min is not None:
            return
        outside_vecs = self[0]
        outside_vecs._set_bb()
        self._bb_x_min = outside_vecs._bb_x_min
        self._bb_x_max = outside_vecs._bb_x_max
        self._bb_y_min = outside_vecs._bb_y_min
        self._bb_y_max = outside_vecs._bb_y_max
#}}}
    def is_include(self, point): #{{{2
        self._set_bb()
        # Out of BoundingBox => return False
        if (    point[0] < self._bb_x_min
             or point[0] > self._bb_x_max
             or point[1] < self._bb_y_min
             or point[1] > self._bb_y_max
            ):
            return False

        for i, vecs in enumerate(self):
            if i == 0:
                if not vecs.is_include(point, True): # outside of polygon
                    return False
            else:
                if vecs.is_include(point, False): # in hole
                    return False
        return True
#}}}2
    def is_include_vecs(self, vecs): #{{{2
        self._set_bb()
        vecs._set_bb()
        if (    vecs._bb_x_min < self._bb_x_min
             or vecs._bb_x_max > self._bb_x_max
             or vecs._bb_y_min < self._bb_y_min
             or vecs._bb_y_max > self._bb_y_max):
            return False
        for point in vecs:
            if not self.is_include(point):
                return False
        return True
#}}}2
#}}}1

class SVG_Style(dict):#{{{
    @staticmethod
    def opacity(value):
        value = str(value).strip()
        if value in ('initial', 'unset'):
            return 1
        try:
            alpha = float(value[:-1])/100 if value.endswith('%') else float(value)
            if isfinite(alpha):
                return max(0, min(1, alpha))
        except ValueError:
            pass
        warning('Unsupported opacity: ' + value)
        return 1

    def paint(self, value):
        if value.lower() == 'currentcolor':
            value = self.get('color', 'black')
        return Color.string_to_rgb(value)

    def getstroke_color(self):
        stroke = self['stroke']
        r,g,b = self.paint('black' if stroke == 'none' else stroke)
        o = self.opacity(self['stroke-opacity'])
        o *= float(self['opacity'])
        return Color([r,g,b,o])

    def getcolor_and_drawborder(self):
        drawBorder = False
        fill = self['fill']
        if fill == 'none':
            if self['stroke'] == 'none':
                stroke = '#000000'
            else:
                stroke = self['stroke']
                drawBorder = True
            r, g, b = self.paint(stroke)
            o = 0
        else:
            r, g, b = self.paint(fill)
            o = self.opacity(self['fill-opacity'])

        o *= float(self['opacity'])

        return Color([r, g, b, o]), drawBorder

    def inherit(self, inherited_style):
        parent = inherited_style or {}
        result = SVG_Style(parent)
        # A filter operates on the composited group, not each of its children.
        if self.get('filter') != 'inherit':
            result.pop('filter', None)
        for key, value in self.items():
            if value in ('inherit', 'unset') or (key == 'color' and value.lower() == 'currentcolor'):
                continue
            if value == 'initial':
                defaults = {'fill': 'black', 'stroke': 'none', 'color': 'black',
                            'fill-opacity': '1', 'stroke-opacity': '1'}
                if key in defaults:
                    result[key] = defaults[key]
                else:
                    result.pop(key, None)
            else:
                result[key] = value
        # Only explicit 'inherit' repeats the parent's own opacity. Ancestors
        # already contribute to its effective opacity and must not count twice.
        value = self.get('opacity', '1')
        if value == 'inherit':
            value = getattr(parent, 'local_opacity', parent.get('opacity', '1'))
        result.local_opacity = self.opacity(value)
        result['opacity'] = self.opacity(parent.get('opacity', '1')) * result.local_opacity
        return result

    def __init__(self, arg={}):
        attributes = {}
        if isinstance(arg, dict):
            attributes.update(arg)
        elif isinstance(arg, Element):
            for attribute in ('fill', 'fill-opacity', 'fill-rule', 'stroke', 'stroke-opacity',
                              'opacity', 'filter', 'marker-start', 'marker-mid', 'marker-end',
                              'display', 'visibility', 'font-size', 'color'):
                if arg.get(attribute):
                    attributes[attribute] = arg.get(attribute).strip()
            style = arg.get('style')
            if style:
                style = re.sub(r'\s*', '', style)
                styles = {}
                important = set()
                for property_ in style.split(';'):
                    if not property_: continue
                    try:
                        property_name, value = property_.split(':', 1)
                    except ValueError: # style="a" etc. (invalid style)
                        warning("ValueError for style <%s>." % style)
                        styles = {}
                        break
                    property_name = property_name.lower()
                    if value.lower().endswith('!important'):
                        important.add(property_name)
                        value = value[:-len('!important')]
                    elif property_name in important:
                        continue
                    styles[property_name] = value
                attributes.update(styles)
            for name in ('display', 'visibility', 'fill-rule'):
                if name in attributes:
                    attributes[name] = attributes[name].lower()
        else:
            raise ValueError('Argument\'s instance should be dict or instance')
        self.update(attributes)
#}}}
class _D_TOKEN(object): #{{{
    NUMBER_REGEX, COMMAND_REGEX = range(2)
#}}}
#{{{
patterns = [
    (_D_TOKEN.NUMBER_REGEX, re.compile(r'[+-]?(\d*\.\d+|\d+\.|\d+)([eE][+-]?\d+)?')),
    (_D_TOKEN.COMMAND_REGEX, re.compile(r'[MmZzLlHhVvCcSsQqTtAa]')),
]
whitespace = re.compile(r'\s+')
#}}}
class SVG_Path(list): #{{{
    ###################################################
    # http://www.w3.org/TR/SVG/paths.html#PathElement #
    ###################################################
    #horizontal_lineto:               ( "H" | "h" ) wsp* coordinate
    #vertical_lineto:                 ( "V" | "v" ) wsp* coordinate

    #closepath:                       ( "Z" | "z" )

    #moveto:                          ( "M" | "m" ) wsp* coordinate_pair
    #lineto:                          ( "L" | "l" ) wsp* coordinate_pair

    #curveto:                         ( "C" | "c" ) wsp* coordinate_pair_x3
    #smooth_curveto:                  ( "S" | "s" ) wsp* coordinate_pair_x2

    #quadratic_bezier_curveto:        ( "Q" | "q" ) wsp* coordinate_pair_x2
    #smooth_quadratic_bezier_curveto: ( "T" | "t" ) wsp* coordinate_pair_x2

    #elliptical_arc:                  ( "A" | "a" ) wsp* elliptical_arc_argument
    
    def _simplify(self, list_): #{{{2
        '''
        Convert h-command to L-command
        Convert H-command to L-command
        Convert v-command to L-command
        Convert V-command to L-command
        Convert z-command to L-command
        Convert Z-command to L-command
        
        Convert lower-case-command to UPPER-case-command
        '''
        if list_ == []:
            return []
        ret = []

        current_point = Vector([0, 0])
        initial_point = current_point
        while list_:
            parameters = list_.pop(0)
            command = parameters.pop(0)

            if   command == 'H':
                command = 'L'
                parameters = [parameters[0],
                                 current_point[1]]
            elif command == 'h':
                command = 'L'
                parameters = [current_point[0]+parameters[0],
                                 current_point[1]]
            elif command == 'V':
                command = 'L'
                parameters = [current_point[0],
                                 parameters[0]]
            elif command == 'v':
                command = 'L'
                parameters = [current_point[0],
                                 current_point[1]+parameters[0]]
            elif re.match(r'[Zz]', command):
                command = 'L'
                parameters = [initial_point[0],
                                 initial_point[1]]
            ##########

            if re.match(r'[ML]', command):
                current_point = Vector((parameters[0], parameters[1]))
                ret.append([command, current_point])
                if command == 'M':
                    initial_point = current_point
            elif re.match(r'[ml]', command):
                current_point += Vector((parameters[0], parameters[1]))
                ret.append([command.upper(), current_point])
                if command == 'm':
                    initial_point = current_point

            # The cubic Bezier curve commands
            elif command == 'C':
                p1 = Vector((parameters[0], parameters[1]))
                p2 = Vector((parameters[2], parameters[3]))
                current_point = Vector((parameters[4], parameters[5]))
                ret.append(['C', p1, p2, current_point])
            elif command == 'c':
                p1 = current_point + Vector((parameters[0], parameters[1]))
                p2 = current_point + Vector((parameters[2], parameters[3]))
                current_point += Vector((parameters[4], parameters[5]))
                ret.append(['C', p1, p2, current_point])
            elif re.match(r'[Ss]', command):
                if ret[-1][0] == 'C':
                    p1 = current_point * 2 - ret[-1][2]
                else:
                    p1 = current_point
                if command == 'S':
                    p2 = Vector((parameters[0], parameters[1]))
                    current_point = Vector((parameters[2], parameters[3]))
                else:
                    p2 = current_point + Vector((parameters[0], parameters[1]))
                    current_point += Vector((parameters[2], parameters[3]))
                ret.append(['C', p1, p2, current_point])

            # The quadratic Bezier curve commands
            elif re.match(r'[Q]', command):
                p1 = Vector((parameters[0], parameters[1]))
                current_point = Vector((parameters[2], parameters[3]))
                ret.append([command, p1, current_point])
            elif re.match(r'[q]', command):
                p1 = current_point + Vector((parameters[0], parameters[1]))
                current_point += Vector((parameters[2], parameters[3]))
                ret.append([command.upper(), p1, current_point])
            elif re.match(r'[Tt]', command):
                if ret[-1][0] == 'Q':
                    p1 = current_point * 2 - ret[-1][1]
                else:
                    p1 = current_point
                if command == 'T':
                    current_point = Vector((parameters[0], parameters[1]))
                else:
                    current_point += Vector((parameters[0], parameters[1]))
                ret.append(['Q', p1, current_point])

            #The elliptical arc curve commands
            elif re.match(r'[Aa]', command):
                rx = abs(parameters[0])
                ry = abs(parameters[1])
                x_axis_rotation = parameters[2]
                large_arc_flag = parameters[3]
                sweep_flag = parameters[4]
                if command == 'A':
                    current_point = Vector((parameters[5], parameters[6]))
                else:
                    current_point += Vector((parameters[5], parameters[6]))
                ret.append(['A', rx, ry, x_axis_rotation,
                            large_arc_flag, sweep_flag, current_point])
            else:
                assert False

        return ret
#}}}2
    def _tokens_to_list(self, tokens): #{{{2
        '''
        NOTE: This function makes implicit commands explicit.
              e.g "M 0 5 10 20 30 40" 
                  -> [['M', [0, 5]], ['L', [10, 20]], ['L', [30, 40]]]
        '''
        last_command = ''
        command_require_num = {
                'M':2,
                'm':2,
                'Z':0,
                'z':0,
                'L':2,
                'l':2,
                'H':1,
                'h':1,
                'V':1,
                'v':1,
                'C':6,
                'c':6,
                'S':4,
                's':4,
                'Q':4,
                'q':4,
                'T':2,
                't':2,
                'A':7,
                'a':7,
                }
        ret = []
        if 'm' != tokens[0][1] != 'M':
            warning("Strange path.")
            return []
        while tokens:
            sequence = []
            if tokens[0][0] == _D_TOKEN.COMMAND_REGEX:
                command = tokens[0][1]
                del tokens[0]
            else:
                if   last_command == 'M':
                    last_command = 'L'
                elif last_command == 'm':
                    last_command = 'l'
                elif (    last_command == 'z'
                       or last_command == 'Z'
                      ):
                    # e.g. "M 1 0 z 1 0" is not correct path.
                    warning("Strange path.")
                    break
                elif last_command == '':
                    warning("Strange path.")
                    return []
                command = last_command
            sequence.append(command)
            for i in range(command_require_num[command]):
                if not tokens or tokens[0][0] != _D_TOKEN.NUMBER_REGEX:
                    warning("Strange path.")
                    return []
                value = tokens[0][1]
                if command in ('A', 'a') and i in (3, 4):
                    if value[0] not in '01':
                        warning('Invalid arc flag')
                        return []
                    sequence.append(int(value[0]))
                    if len(value) > 1:
                        tokens[0][1] = value[1:]
                        continue
                else:
                    try:
                        number = float(value)
                        if not isfinite(number):
                            raise ValueError
                    except ValueError:
                        warning('Invalid path coordinate: ' + value)
                        return []
                    sequence.append(number)
                del tokens[0]
            last_command=command
            
            ret.append(sequence)
        return ret
#}}}2
    def _tokenize(self, string_): #{{{2
        string_ = string_.replace(',', ' ')
        ret = []
        while string_:
            match_ = whitespace.match(string_)
            if match_:
                # Remove ^\s+ in strings_
                #  e.g. "  M 0 1" -> "M 0 1"
                string_ = string_[match_.end():]
                if not string_:
                    break

            hasMatched = False
            for tokentype, pattern in patterns:
                match_ = pattern.match(string_)
                if match_:
                    hasMatched = True
                    ret.append([tokentype, match_.group(0)])
                    string_ = string_[match_.end():]
                    break
            if not hasMatched:
                warning("Strange path! %s" % string_)
                return None
        return ret
#}}}2

    def __init__(self, string_):
        tokens = self._tokenize(string_)
        if not tokens:
            return
        list_ = self._tokens_to_list(tokens)
        if list_ == []:
            return None
        self.extend(self._simplify(list_))
#}}}

class _PhunObject(dict):#{{{
    default = {}
    _default = {
            'color':[random(), random(), random(), 1], #FIXME
            #'entityID':1, #FIXME
            #'zDepth':1.0, #FIXME
            }
    def __str__(self):
        temp = "Scene.add%s {\n" % self.__class__.__name__
        for key, value in self.items():
            if isinstance(value, str):
                if(value != '+inf'):
                    value = '''"%s"''' % value
            elif isinstance(value, bool):
                if value:
                    value = 'true'
                else:
                    value = 'false'
            elif isinstance(value, float):
                value = "%g" % value
            temp += "    %s := %s;\n" % (key, value)
        temp += '};'
        return temp

    def __repr__(self):
        return "<%s at %x>" % (self.__class__.__name__, id(self))

    def __init__(self, attrib):
        if not MINIMUM_MODE:
            self.update(self.default)
        self.update(attrib)
#}}}

class _PhunGeometry(_PhunObject): #{{{
    default = _PhunObject._default.copy()
    default.update({ #{{{2
            'airFrictionMult':1.0,
            'angle':0.0,
            'attraction':0.0,
            'collideSet':1,
            'collideWater':True,
            'controllerAcc':11.0,
            'controllerInvertX':False,
            'controllerInvertY':False,
            'controllerReverseXY':False,
            'density':2.0,
            'drawBorder':True,
            'friction':0.5,
            #'geomID':1, #FIXME
            'heteroCollide':False,
            'immortal':False,
            'inertiaMultiplier':1.0,
            'killer':False,
            'materialVelocity':0.0,
            'onCollide':'(elem)=>{}',
            'onHitByLaser':'(elem)=>{}',
            'opaqueBorders':True,
            'pos':[0.0, 0.0],
            'vel':[0.0, 0.0],
            'reflectiveness':1.0,
            'refractiveIndex':1.5,
            'restitution':0.5,
            'showForceArrows':False,
            'showVelocity':False,
            'textColor':[1.0, 1.0, 1.0, 1.0],
            'textConstrained':True,
            'textFont':'Verdana',
            'textFontSize':32.0,
            'textScale':0.5,
            'texture':'',
            'textureMatrix':[1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0],
            })
    #}}}2
    def attachment_hit(self, point):
        return 'inside' if self.is_include(point) else None

    def _edge_tolerance(self, point, extent):
        # Only compensate for rounding in transforms and the conversion to metres.
        return 16 * sys.float_info.epsilon * max(abs(point), abs(self['pos']), extent)

    def _classify_clearance(self, point, extent, clearance):
        tolerance = self._edge_tolerance(point, extent)
        if abs(clearance) <= tolerance:
            return 'edge'
        return 'inside' if clearance > 0 else None

    def getrelpos(self, point): #{{{
        return (point-self['pos']).rotate(self['angle'])
#}}}
#}}}
class Polygon(_PhunGeometry): #{{{1
    _area = None
    _bb_x_min = None
    _bb_x_max = None
    _bb_y_min = None
    _bb_y_max = None

    default = _PhunGeometry._default.copy()
    default.update({
            })

    def _set_bb(self):#{{{
        if self._bb_x_min is not None:
            return
        outside_vecs = self['surfaces'][0]
        outside_vecs._set_bb()
        self._bb_x_min = outside_vecs._bb_x_min
        self._bb_x_max = outside_vecs._bb_x_max
        self._bb_y_min = outside_vecs._bb_y_min
        self._bb_y_max = outside_vecs._bb_y_max

#}}}
    def _getcenterpos_and_area_of_vecs(self, vecs): #{{{
        #@return barycentric coordinates and area
        partial_area, area_sum = 0, 0;
        center_pos = Vector((0, 0));

        for i in range(1, len(vecs)-1):
            # Exterior product of (vecs[0]-vecs[i]) and (vecs[0]-vecs[i+1]) equals
            # signed area of triangle (vec[0], vec[i], vec[i+1]) * 2
            partial_area = (
                    (vecs[i][0] - vecs[0][0]) * (vecs[i+1][1] - vecs[0][1]) -
                    (vecs[i][1] - vecs[0][1]) * (vecs[i+1][0] - vecs[0][0])
                    )/2.
            partial_center = (vecs[0] + vecs[i] + vecs[i+1]) / 3.;
            area_sum += partial_area;

            center_pos += partial_center * partial_area;
        if area_sum != 0:
            center_pos /= area_sum;
        return (center_pos, abs(area_sum));
        #}}}
    def _set_pos_and_area(self):#{{{
        surfaces = self['surfaces']
        each_pos = []
        each_area = []
        area = 0
        for i, vecs in enumerate(surfaces):
            temp_pos, temp_area = self._getcenterpos_and_area_of_vecs(vecs)
            if i != 0:
                temp_area = -temp_area
            each_pos.append(temp_pos)
            each_area.append(temp_area)
            area += temp_area

        pos = Vector((0, 0))
        if area != 0:
            for temp_pos, temp_area in zip(each_pos, each_area):
                pos += temp_pos * temp_area
            pos /= area

        self.update({'pos':pos})
        self._area = area
#}}}
    def is_include(self, point): #{{{2
        pos = self['pos']
        point_rotated = pos + (point-pos).rotate(self['angle'])
        self._set_bb()
        if (   point_rotated[0] < self._bb_x_min
            or point_rotated[0] > self._bb_x_max
            or point_rotated[1] < self._bb_y_min
            or point_rotated[1] > self._bb_y_max
            ):
            return False

        for i, vecs in enumerate(self['surfaces']):
            if i == 0:
                if not vecs.is_include(point_rotated, True):
                    # outside of polygon
                    return False
            else:
                if vecs.is_include(point_rotated, False):
                    # in hole
                    return False
        return True
#}}}2
    def attachment_hit(self, point):
        if self._area <= 0:
            return None
        self._set_bb()
        width = self._bb_x_max - self._bb_x_min
        height = self._bb_y_max - self._bb_y_min
        tolerance = self._edge_tolerance(point, max(width, height))
        local = self['pos'] + self.getrelpos(point)
        if not (self._bb_x_min - tolerance <= local[0] <= self._bb_x_max + tolerance
                and self._bb_y_min - tolerance <= local[1] <= self._bb_y_max + tolerance):
            return None
        # The rim of a hole is an edge too, but its interior is empty.
        if any(ring.touches_edge(local, tolerance) for ring in self['surfaces']):
            return 'edge'
        return super().attachment_hit(point)

    def is_include_polygon(self, polygon): #{{{2
        self._set_bb()
        polygon._set_bb()
        if (    polygon._bb_x_max < self._bb_x_min
             or polygon._bb_x_min > self._bb_x_max
             or polygon._bb_y_max < self._bb_y_min
             or polygon._bb_y_min > self._bb_y_max
            ):
            return False
        for vecs in polygon['surfaces']:
            for point in vecs:
                if not self.is_include(point):
                    return False
        return True
#}}}2

    def __init__(self, attrib):
        _PhunGeometry.__init__(self, attrib)
        self._set_pos_and_area()
#}}}1
class Box(_PhunGeometry): #{{{1
    def attachment_hit(self, point):
        w, h = self['size']
        if min(w, h) <= 0:
            return None
        x, y = self.getrelpos(point)
        return self._classify_clearance(point, max(w, h), min(w/2 - abs(x), h/2 - abs(y)))

    default = _PhunGeometry._default.copy()
    default.update({
            'size':[1,0, 1,0],
            'text':'',
            'ruler':False,
            })

    def is_include(self, point): #{{{
        pos = self['pos']
        size = self['size']
        min_ = pos - size/2.
        max_ = pos + size/2.
        point_rotated = pos + (point-pos).rotate(self['angle'])
        if (    min_[0] < point_rotated[0] < max_[0] 
            and min_[1] < point_rotated[1] < max_[1]
            ):
            return True
#}}}
    def __init__(self, attrib):
        _PhunGeometry.__init__(self, attrib)
#}}}1
class Circle(_PhunGeometry): #{{{1
    def attachment_hit(self, point):
        radius = self['radius']
        if radius <= 0:
            return None
        return self._classify_clearance(point, radius, radius - abs(self['pos'] - point))

    def is_include(self, point): #{{{
        return self['radius'] > abs(self['pos']-point)
#}}}
    default = _PhunGeometry._default.copy()
    default.update({
            'drawCake':True,
            'radius':1.0,
            })
    def __init__(self, attrib):
        _PhunGeometry.__init__(self, attrib)
#}}}1
class Plane(_PhunGeometry): #{{{1
    default = _PhunGeometry._default.copy()
    default.update({
            })

    def attachment_hit(self, point):
        # Negative local X is the solid half-plane. Its rim is an edge too.
        x, y = self.getrelpos(point)
        return self._classify_clearance(point, hypot(x, y), -x)

    def is_include(self, point): #{{{
        pos = self['pos']
        point_rotated = pos + (point-pos).rotate(self['angle'])
        return point_rotated[0] < pos[0]
#}}}

    def __init__(self, attrib):
        _PhunGeometry.__init__(self, attrib)
#}}}1

class _PhunAttachment(_PhunObject):#{{{
    default = _PhunObject._default.copy()
    default.update({
            'size':0.1,
            #'opaqueBorders':True,
            })
    def _try_attach_between2geom(self, phun_objects): #{{{2
        # Only objects behind the spring or hinge can be attached.
        end = next(i for i, obj in enumerate(phun_objects) if obj is self)

        def find_geometry(point, exclude=None):
            # Prefer an interior hit to a coincident edge. Otherwise keep drawing order.
            edge = None
            for i in range(end - 1, -1, -1):
                geom = phun_objects[i]
                if geom is exclude or not isinstance(geom, _PhunGeometry):
                    continue
                hit = geom.attachment_hit(point)
                if hit == 'inside':
                    return geom
                if hit == 'edge' and edge is None:
                    edge = geom
            return edge

        p0, p1 = self.pop('geom0pos'), self.pop('geom1pos')
        g0 = find_geometry(p0)
        g1 = find_geometry(p1, exclude=g0)
        if g0 is None and g1 is None:
            return False
        for key, geom, point in (('geom0', g0, p0), ('geom1', g1, p1)):
            self[key] = geom['geomID'] if geom is not None else 0
            self[key + 'pos'] = geom.getrelpos(point) if geom is not None else point
        return True
#}}}2
#}}}
class Spring(_PhunAttachment):#{{{
    default = _PhunAttachment._default.copy()
    default.update({
            'geom0':0,
            'geom0pos':[0.0, 0.0],
            'geom1':0,
            'geom1pos':[0.0, 0.0],
            'dampingFactor':0.1,
            'legacyMode':2,
            'length':0.0,
            'constant':0.1,
            })
    def try_attach(self, phun_objects):
        return self._try_attach_between2geom(phun_objects)
#}}}
class Fixjoint(_PhunAttachment):#{{{
    default = _PhunAttachment._default.copy()
    default.update({
            'geom0':-1,
            'world0pos':[0, 0],
            'geom1':0,
            'geom1ps':[0, 0],
            })
#}}}
class Hinge(_PhunAttachment):#{{{
    default = _PhunAttachment._default.copy()
    default.update({
            'geom0':-1,
            'world0pos':[0, 0],
            'geom1':-1,
            'world1pos':[0, 0],
            'ccw':False,
            'motorTorque':100.0,
            'impulseLimit':"+inf",
            'autoBrake':False,
            'motor':False,
            'motorSpeed':1.5707964,
            'distanceLimit':"+inf",
            'buttonForward' : "",
            'buttonBack' : "",
            'buttonBrake' : "",
            })
    def try_attach(self, phun_objects): #{{{2
        return self._try_attach_between2geom(phun_objects)
#}}}2
#}}}
class Pen(_PhunAttachment): #{{{
    default = _PhunAttachment._default.copy()
    default.update({
            'fadeTime':1.5,
            'geom':1,
            'relPoint':Vector([0, 0]),
            'rotation':0
            })

    def try_attach(self, phun_objects):
        return True #FIXME
#}}}
class LaserPen(_PhunAttachment): #{{{
    default = _PhunAttachment._default.copy()
    default.update({
            'geom':0,
            'cutter':False,
            'collideSet':127,
            'collideWater':True,
            'onLaserHit':"(elem)=>{}",
            'pos':Vector([0, 0]),
            'velocity':"+inf",
            'fadeDist':25.0,
            'maxRays':1000,
            'showLaserBodyAttrib':True,
            'rotation':0.0
            })
    def try_attach(self, phun_objects):
        return True #FIXME
#}}}
class Thruster(_PhunAttachment): #{{{
    default = _PhunAttachment._default.copy()
    default.update({
            'geom':0,
            'pos':Vector([0, 0]),
            'maxRays':1000,
            'opaqueBorders':True,
            'followGeometry':True,
            'rotation':0.0
            })
    def try_attach(self, phun_objects):
        return True #FIXME
#}}}

def reduce_nodes(path, allowed_angle=ALLOWED_ANGLE): #{{{
    ret = [path[0], path[1]]
    temp = ret[-1] - ret[-2]
    for i in range(2, len(path)):
        if abs(temp.angle_between(path[i] - ret[-1])) < allowed_angle:
            del ret[-1]
            ret.append(path[i]);
        else:
            ret.append(path[i]);
            temp = ret[-1] - ret[-2]
    return ret

# ========================================
def quadratic_bezier_to_path(p1, p2, p3, nodes=NODES_PER_BEZIER): #{{{
    '''
    Convert quadratic bezier curve into path
    @params p1: Start point (Vector class)
    @params p2: Control point (Vector class)
    @params p3: End point (Vector class)
    @params nodes (int type): More nodes improve accuracy
    '''
    ret = []
    for i in range(0, nodes + 1):
        t = float(i) / nodes
        temp  = p1 * ((1-t)**2)
        temp += p2 * (2 * t * (1-t))
        temp += p3 * (t**2)
        ret.append(Vector(temp))
    return reduce_nodes(ret)
#}}}
def cubic_bezier_to_path(p1, p2, p3, p4, nodes=NODES_PER_BEZIER): #{{{
    '''
    Convert cubic bezier curve into path
    @params p1: Start point (Vector class)
    @params p2: First control point (Vector class)
    @params p3: Second control point (Vector class)
    @params p4: End point (Vector class)
    @params nodes (int type): More nodes improve accuracy
    '''
    ret = []
    for i in range(0, nodes + 1):
        t = float(i) / nodes
        temp  = p1 * ((1-t)**3)
        temp += p2 * (3 * t * (1-t)**2)
        temp += p3 * (3 * t**2 * (1-t))
        temp += p4 * (t**3)
        ret.append(Vector(temp))
    return reduce_nodes(ret)
#}}}
def elliptical_arc_to_path(p1, rx, ry, x_axis_rotation, large_arc_flag, sweep_flag, p2, arc_nodes_frequency=ARC_NODES_FREQUENCY): #{{{
    if p1 == p2:
        return [p1]
    if rx == 0 or ry == 0:
        return [p1, p2]
    if rx < 0: rx *= -1
    if ry < 0: ry *= -1

    x_axis_rotation *= -pi/180.
    if large_arc_flag != 0:
        large_arc_flag = 1
    if sweep_flag != 0:
        sweep_flag = 1

    p_ = ((p1-p2)/2).rotate(-x_axis_rotation)
    scale = hypot(p_[0]/rx, p_[1]/ry)
    if scale >= 1:
        rx *= scale
        ry *= scale
        c_ = Vector((0, 0))
    else:
        c_ = Vector((rx*p_[1]/ry, -ry*p_[0]/rx)) * (sqrt(1 - scale*scale) / scale)
    if large_arc_flag == sweep_flag: c_ *= -1

    c = c_.rotate(x_axis_rotation) + (p1 + p2)/2

    temp1 = Vector((( p_[0] - c_[0])/rx, ( p_[1] - c_[1])/ry))
    temp2 = Vector(((-p_[0] - c_[0])/rx, (-p_[1] - c_[1])/ry))
    theta1 = atan2(temp1[1], temp1[0])
    delta_theta = atan2(temp1[0]*temp2[1] - temp1[1]*temp2[0],
                        temp1[0]*temp2[0] + temp1[1]*temp2[1])
    if sweep_flag == 0 and delta_theta > 0:
        delta_theta -= 2*pi
    elif sweep_flag == 1 and delta_theta < 0:
        delta_theta += 2*pi

    # A shallow arc still encloses a region with its chord. Retain intermediate
    # points even if every successive pair turns by less than ALLOWED_ANGLE.
    nodes = max(4, int(abs(delta_theta) / arc_nodes_frequency))
    ret = [p1]
    for i in range(1, nodes):
        theta = theta1 + (i/nodes) * delta_theta
        ret.append(Vector((rx*cos(theta), ry*sin(theta))).rotate(x_axis_rotation) + c)
    ret.append(p2)
    return ret
#}}}

def intersection(p1, p2, p3, p4): #{{{
    '''
    Calculate the intersect point of two segments (p1-p2 and p3-p4)
    @return intersection coordinate (Vector class)
            If intersection is none or countless -> return None
    '''

    # Clearly doesn't cross (need not to solve simultaneous equations)
    if p3[0] < p4[0]: # x coordinate order: 1234, 2134, etc. -> clearly doesn't intersect
        if (    (p3[0] > p1[0] and p3[0] > p2[0])
             or (p4[0] < p1[0] and p4[0] < p2[0])):
            return None
    else:
        if (    (p4[0] > p1[0] and p4[0] > p2[0])
             or (p3[0] < p1[0] and p3[0] < p2[0])):
            return None
    if p3[1] < p4[1]: # Same for y coordinate
        if (    (p3[1] > p1[1] and p3[1] > p2[1])
             or (p4[1] < p1[1] and p4[1] < p2[1])):
            return None
    else:
        if (    (p4[1] > p1[1] and p4[1] > p2[1])
             or (p3[1] < p1[1] and p3[1] < p2[1])):
            return None

    if p1 == p3 or p1 == p4: return p1
    if p2 == p3 or p2 == p4: return p2

    # Calculate intersection
    a = p2[1] - p1[1]
    b = p1[0] - p2[0]
    c = p4[1] - p3[1]
    d = p3[0] - p4[0]
    delta = a*d - b*c
    if delta == 0: return None # Parallel

    p = p1[0]*p2[1] - p1[1]*p2[0]
    q = p3[0]*p4[1] - p3[1]*p4[0]

    x = float( d*p - b*q) / delta
    y = float(-c*p + a*q) / delta

    # Intersection doesn't exist on segment p1-p2
    if p1[0] != p2[0]:
        if (    (x < p1[0] and x < p2[0])
             or (x > p1[0] and x > p2[0])):
            return None
    else:
        if (    (y < p1[1] and y < p2[1])
             or (y > p1[1] and y > p2[1])):
            return None
    # Intersection doesn't exist on segment p3-p4
    if p3[0] != p4[0]:
        if (    (x < p3[0] and x < p4[0])
             or (x > p3[0] and x > p4[0])):
            return None
    else:
        if (    (y < p3[1] and y < p4[1])
             or (y > p3[1] and y > p4[1])):
            return None

    # Intersection exists on both segments (p1-p2 and p3-p4)
    return Vector((x, y))
#}}}
def opposite_side(p1, p2, p3, p4, p5):#{{{
    """
    As half lines(p2-p1 and p2-p3) boundary,
    p4 and p5 exist opposite side -> return True
    p4 and p5 exist same side -> return False
    p4 and/or p5 exists on half line(p2-p1 or p2-p3) -> return False
    """
    p21 = p1 - p2
    p23 = p3 - p2
    p24 = p4 - p2
    p25 = p5 - p2
    angle123 = p21.angle_between(p23)
    if angle123 < 0: angle123 += 2 * pi
    angle124 = p21.angle_between(p24)
    if angle124 < 0: angle124 += 2 * pi
    angle125 = p21.angle_between(p25)
    if angle125 < 0: angle125 += 2 * pi

    if (    (0 < angle124 < angle123 < angle125
          or 0 < angle125 < angle123 < angle124)):
        return True
    else:
        return False
#}}}
def solve_self_intersection(received_vecs): #{{{
    if len(received_vecs) < 4: return received_vecs
    vecs = received_vecs[:]

    ret = [vecs.pop(0), vecs.pop(0), vecs.pop(0)]
    while vecs:
        p_last = ret[-1]
        p_next = vecs.pop(0)
        i = len(ret)-3
        # Calculate all cross points #{{{2
        cross_points = {}
        while i >= 0:
            p_i = ret[i]
            p_j = ret[i+1]
            p_cross = intersection(p_i, p_j, p_last, p_next)

            if (    (p_cross and p_cross != p_next)
                and (
                        (    p_cross != p_i
                        and (
                                # Simple intersection: 1 segment(i-j) & 1 segment (last-next)
                                p_cross != p_last
                                # p_last == p_cross: 1 segment(i-j) & 2 segment(ret[-2]-last-next)
                             or opposite_side(p_i, p_cross, p_j, ret[-2], p_next)
                            )
                        )
                     or (    p_cross == p_i
                        and (
                                # 2 segment(ret[i-1]-i-j) & 1 segment(last-next) intersect
                                (p_cross != p_last and opposite_side(ret[i-1], p_i, p_j, p_last, p_next))
                                # 2 segment(ret[i-1]-i-j) & 1 segment(ret[-2]-last-next) intersect
                             or (p_cross == p_last and opposite_side(ret[i-1], p_i, p_j, ret[-2], p_next))
                            )
                        )
                    )
                ):
                cross_points[i] = p_cross
                if p_cross == p_i:
                    i -= 1
            i -= 1
        #}}}2
        if cross_points == {}:
            ret.append(p_next)
            continue
        sorted_cross_points = list(cross_points.items())
        sorted_cross_points.sort(key=lambda x:abs(x[1]-p_next), reverse=True)
        indexed_points = [(i, vec) for i, vec in enumerate(ret)]
        while sorted_cross_points:
            index, p_cross = sorted_cross_points.pop(0)
            k=0
            for i in range(len(indexed_points)-1):
                if (    
                        (    indexed_points[i  ][0] == index
                         and indexed_points[i+1][0] == index + 1)
                     or (    indexed_points[i  ][0] == index + 1
                         and indexed_points[i+1][0] == index)
                    ):
                    k = i
                    break
            temp = indexed_points[:k+1]
            temp.append((-1, p_cross))
            rest = indexed_points[k+1:]
            rest.reverse()
            temp.extend(rest)
            temp.append((-1, p_cross))
            indexed_points = temp
        ret = [indexed_point[1] for indexed_point in indexed_points]
        for i in range(len(ret)-2, -1, -1):
            if (ret[i] == ret[i+1]):
                del ret[i]

        ret.append(p_next)
    return ret
#}}}

# ========================================
# Parsers
# ========================================
def parse_text(elem, matrix, style): # {{{
    #attributes = {}
    #return Box(attributes)
    return None
# }}}

def _left_winding(edges, index, point):
    # At the midpoint of a split edge, the winding number increases by
    # one from right to left. Ignore the edge itself when casting the ray.
    a, b = edges[index]
    horizontal = abs(a[1]-b[1]) < abs(a[0]-b[0])

    def coordinates(p):
        return (-p[1], p[0]) if horizontal else p

    x, y = coordinates(point)
    winding = 1 if coordinates(a)[1] < coordinates(b)[1] else 0
    for i, (start, end) in enumerate(edges):
        if i == index:
            continue
        x0, y0 = coordinates(start)
        x1, y1 = coordinates(end)
        if (y0 <= y < y1 or y1 <= y < y0) and x0 + (y-y0)*(x1-x0)/(y1-y0) > x:
            winding += 1 if y1 > y0 else -1
    return winding


def filled_contours(points, fill_rule):
    # Split the outline at proper intersections. Edges between two filled
    # regions are not boundaries, even when their winding numbers differ.
    edges = list(zip(points, points[1:]))
    cuts = {}
    for i, (a, b) in enumerate(edges):
        for j in range(i+2, len(edges)):
            if i == 0 and j == len(edges)-1:
                continue
            c, d = edges[j]
            p = intersection(a, b, c, d)
            if p is None:
                continue
            if p in (a, b, c, d):
                # Retain the existing solver for shared vertices.
                return [solve_self_intersection(points)]
            cuts.setdefault(i, []).append(p)
            cuts.setdefault(j, []).append(p)
    if not cuts:
        return [points]

    # Orient the resulting borders with the filled side on the left.
    outgoing = {}
    for i, (a, b) in enumerate(edges):
        split = [a] + sorted(cuts.get(i, ()), key=lambda p: abs(p-a)) + [b]
        for start, end in zip(split, split[1:]):
            if start == end:
                continue
            left = _left_winding(edges, i, (start+end)/2)
            if fill_rule == 'evenodd':
                left %= 2
            if left == 0:
                start, end = end, start
            elif left != 1:
                continue
            outgoing.setdefault(start, []).append(end)

    # Walk each connected boundary as one Euler circuit. A star with
    # touching points must remain one body, not separate movable triangles.
    contours = []
    while outgoing:
        stack = [next(iter(outgoing))]
        ring = []
        while stack:
            vertex = stack[-1]
            choices = outgoing.get(vertex)
            if choices:
                stack.append(choices.pop())
                if not choices:
                    del outgoing[vertex]
            else:
                ring.append(stack.pop())
        if ring[-1] != ring[0]:
            warning('Ambiguous path intersection. Using the evenodd rule.')
            return [solve_self_intersection(points)]
        contours.append(ring[::-1])
    return contours


def compound_surfaces(rings, fill_rule):
    # For non-intersecting rings the depth is the number of enclosing contours.
    # Keep the input order at equal depth, even if a hole was drawn before its outline.
    containers = [[j for j, other in enumerate(rings)
                   if i != j and other.is_include_vecs(ring)]
                  for i, ring in enumerate(rings)]
    winding = [0] * len(rings)
    owner = [None] * len(rings)
    regions = []
    for i in sorted(range(len(rings)), key=lambda j: len(containers[j])):
        ring = rings[i]
        parent = max(containers[i], key=lambda j: len(containers[j]), default=None)
        outside = 0 if parent is None else winding[parent]
        if fill_rule == 'evenodd':
            inside = 1 - outside
        else:
            twice_area = sum(x*y1 - x1*y for (x, y), (x1, y1) in zip(ring, ring[1:]))
            inside = outside + (1 if twice_area > 0 else -1)
        winding[i] = inside
        if not outside:
            owner[i] = Surfaces([ring])
            regions.append(owner[i])
        elif not inside:
            owner[parent].append(ring)
        else:
            # Both sides are filled. A deeper ring can still create a hole.
            owner[i] = owner[parent]
    return regions


def parse_path(elem, matrix, style): #{{{
    '''Convert path into Polygon or Circle'''
    # If perfect circle -> parse as circle. {{{2
    type_ = elem.get(SODIPODI + 'type')
    if(type_ == 'arc'):
        rx = elem.get(SODIPODI + 'rx')
        ry = elem.get(SODIPODI + 'ry')

        start = elem.get(SODIPODI + 'start')
        end = elem.get(SODIPODI + 'end')
        if rx is not None and rx == ry and not start and not end:
            circle = Element(XMLNS + 'circle', {
                'cx': elem.get(SODIPODI + 'cx', 0),
                'cy': elem.get(SODIPODI + 'cy', 0),
                'r': rx,
            })
            return [parse_circle(circle, matrix, style)]
    #}}}2

    d__ = SVG_Path(elem.get('d', ''))
    if d__ == []:
        return []

    ret = []
    vecs_list = []

    # Convert (smooth)SVG path into vecs {{{2
    while d__:
        current_command_sequence = d__.pop(0)
        if current_command_sequence[0] == 'M':
            vecs = [current_command_sequence[1]]
        elif current_command_sequence[0] == 'Z':
            # FIXME
            pass
        else:
            assert False

        if not d__: break
        if 'M' != d__[0][0] != 'Z':
            while d__ and 'M' != d__[0][0] != 'Z':
                current_command_sequence = d__.pop(0)
                if current_command_sequence[0] == 'L':
                    vecs.append(current_command_sequence[1])
                elif current_command_sequence[0] == 'C':
                    vecs.extend(cubic_bezier_to_path(vecs[-1], *current_command_sequence[1:]))
                elif current_command_sequence[0] == 'Q':
                    vecs.extend(quadratic_bezier_to_path(vecs[-1], *current_command_sequence[1:]))
                elif current_command_sequence[0] == 'A':
                    vecs.extend(elliptical_arc_to_path(vecs[-1], *current_command_sequence[1:]))
                else:
                    assert False
            # Remove overlapping points
            for i in range(len(vecs)-2, -1, -1):
                if vecs[i] == vecs[i+1]:
                    del vecs[i]
            if   len(vecs) <= 1:
                pass
            elif len(vecs) == 2:
                elem.set('x1', vecs[0][0])
                elem.set('y1', vecs[0][1])
                elem.set('x2', vecs[1][0])
                elem.set('y2', vecs[1][1])
                ret.append(parse_line(elem, matrix, style))
            else:
                # A relative path can return to the start a few ulps away
                # just before Z. Do not let the tiny closing edge flip a ring.
                if vecs[-1] != vecs[0]:
                    vecs.append(vecs[0])
                tolerance = 8 * sys.float_info.epsilon * max(map(abs, vecs))
                if len(vecs) > 4 and abs(vecs[-2] - vecs[0]) <= tolerance:
                    del vecs[-2]
                for ring in filled_contours(vecs, style.get('fill-rule', 'nonzero')):
                    vecs_list.append(Vecs(point.en_matrix(matrix) for point in ring))
#}}}2

    color, drawBorder = style.getcolor_and_drawborder()
    if len(vecs_list) == 0:
        return ret
    elif len(vecs_list) == 1: # Simple path {{{2
        attributes = {
                'angle':0,
                'color':color,
                'drawBorder':drawBorder,
                'surfaces':vecs_list,
                }
        ret.append(Polygon(attributes))
        return ret
    #}}}2
    else: # Compound path {{{2
        for surfaces in compound_surfaces(vecs_list, style.get('fill-rule', 'nonzero')):
            ret.append(Polygon({'angle':0, 'color':color, 'drawBorder':drawBorder, 'surfaces':surfaces}))
        return ret
    #}}}2
#}}}1
def points_attribute(elem, minimum):
    values = re.split(r'[\s,]+', elem.get('points', '').strip())
    points = [float(i) for i in values if i]
    if (len(points) % 2 or not all(map(isfinite, points))
            or len(set(zip(points[::2], points[1::2]))) < minimum):
        raise ValueError('Insufficient or invalid points')
    return points


def polygon_from_path(d, matrix, style):
    shapes = parse_path(Element(XMLNS + 'path', {'d': d}), matrix, style)
    if not shapes or not isinstance(shapes[0], Polygon):
        raise ValueError('Degenerate outline')
    return shapes[0]


def parse_polygon(elem, matrix, style): #{{{
    '''Convert polygon into Polygon'''
    points = points_attribute(elem, 3)
    return polygon_from_path('M' + ' '.join(map(str, points)) + 'Z', matrix, style)
#}}}
def parse_rect(elem, matrix, style): #{{{
    x = float(elem.get('x', 0))
    y = float(elem.get('y', 0))
    width  = float(elem.get('width', 0))
    height = float(elem.get('height', 0))

    # Copy a missing radius before applying the independent width and height limits.
    rx = float(elem.get('rx', elem.get('ry', 0)))
    ry = float(elem.get('ry', elem.get('rx', 0)))
    rx = min(rx, width / 2)
    ry = min(ry, height / 2)
    if rx > 0 and ry > 0:
        width2 = width - 2*rx
        height2 = height - 2*ry
        d  = "m %.17g,%.17g " % ((x+rx), y);
        d += "l %.17g,0 " %  width2;
        d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry,  rx, ry);
        d += "l 0,%.17g " %  height2;
        d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry, -rx, ry);
        d += "l %.17g,0 " % -width2;
        d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry, -rx,-ry);
        d += "l 0,%.17g " % -height2;
        d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry,  rx,-ry);
        return polygon_from_path(d, matrix, style)

    if not matrix.preserves_right_angles():
        # Parallelogram -> parse as path
        p0x, p0y = x,       y
        p1x, p1y = x+width, y
        p2x, p2y = x+width, y+height
        p3x, p3y = x,       y+height
        d = "M %.17g,%.17g %.17g,%.17g %.17g,%.17g %.17g,%.17g z" % (p0x, p0y, p1x, p1y, p2x, p2y, p3x, p3y)
        return polygon_from_path(d, matrix, style)

    pos = Vector([x+width/2., y+height/2.]).en_matrix(matrix)
    size = Vector([abs(Vector([x+width, y]).en_matrix(matrix) - Vector([x,y]).en_matrix(matrix)),
                   abs(Vector([x,y+height]).en_matrix(matrix) - Vector([x,y]).en_matrix(matrix)) ])
    angle = atan2(matrix[1], matrix[0])

    color, drawBorder = style.getcolor_and_drawborder()
    attributes = {
            'angle':angle,
            'color':color,
            'drawBorder':drawBorder,
            'pos':pos,
            'size':size,
            }
    return Box(attributes)
#}}}
def parse_ellipse(elem, matrix, style):#{{{
    cx = float(elem.get('cx', 0))
    cy = float(elem.get('cy', 0))
    rx = float(elem.get('rx'))
    ry = float(elem.get('ry'))

    # Transform a unit circle by the ellipse's radii before classifying it.
    transform = matrix.combine(Matrix((rx, 0, 0, ry, cx, cy)))
    if transform.preserves_circles():
        return parse_circle(Element(XMLNS + 'circle', {'r': '1'}), transform, style)

    return ellipse_polygon(cx, cy, rx, ry, matrix, style)


def ellipse_polygon(cx, cy, rx, ry, matrix, style):
    d  = "m %.17g,%.17g" % (cx,cy-ry);
    d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry,  rx, ry);
    d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry, -rx, ry);
    d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry, -rx,-ry);
    d += "a %.17g,%.17g 0, 0,1 %.17g,%.17g"  % (rx,ry,  rx,-ry);
    return polygon_from_path(d, matrix, style)
#}}}
def parse_circle(elem, matrix, style): #{{{
    cx = float(elem.get('cx', 0))
    cy = float(elem.get('cy', 0))
    r = float(elem.get('r'))
    if r <= 0 or not all(map(isfinite, (cx, cy, r))):
        raise ValueError('Invalid circle')

    if not matrix.preserves_circles():
        return ellipse_polygon(cx, cy, r, r, matrix, style)

    pos = Vector([cx, cy]).en_matrix(matrix)
    radius = r * abs(sqrt(matrix[0]**2 + matrix[1]**2))
    angle = atan2(matrix[1], matrix[0])
    color, drawBorder = style.getcolor_and_drawborder()

    if('filter' in style and style['filter'] != 'none'):
        # Convert circle with filter into Pen (tracer)
        attributes = {
                'pos':pos,
                'size':radius*2,
                'color':color,
                }
        return Pen(attributes)

    if (    ('marker-mid'   in style and style['marker-mid']   != 'none')
         or ('marker-start' in style and style['marker-start'] != 'none')
        ):
        # Convert circle with marker-mid or marker-start into Hinge
        if 'marker-start' in style and style['marker-start'] != 'none':
            motor = True
        else:
            motor = False
        # A reflection reverses the motor, a rotation keeps its direction.
        ccw = matrix[0] * matrix[3] - matrix[1] * matrix[2] < 0

        color = style.getstroke_color()
        attributes = {
                'motor':motor,
                'ccw':ccw,
                'geom0pos':pos,
                'geom1pos':pos,
                'color':color,
                'size':radius*2,
                }
        return Hinge(attributes)

    attributes = {
            'angle':angle,
            'color':color,
            'drawBorder':drawBorder,
            'drawCake':False,
            'pos':pos,
            'radius':radius,
            }
    return Circle(attributes)
#}}}

def parse_line(elem, matrix, style): #{{{
    '''Convert line into Spring or LaserPen'''
    color = style.getstroke_color()

    x1 = float(elem.get('x1', 0))
    y1 = float(elem.get('y1', 0))
    x2 = float(elem.get('x2', 0))
    y2 = float(elem.get('y2', 0))
    pos1 = Vector([x1,y1]).en_matrix(matrix)
    pos2 = Vector([x2,y2]).en_matrix(matrix)
    if pos1 == pos2:
        raise ValueError('Zero-length line')

    if 'marker-end' in style and style['marker-end'] != 'none':
        direction = pos2-pos1
        attributes = {
                'color':color,
                'pos':(pos1+pos2)/2.0,
                'size':abs(pos1-pos2),
                'rotation':atan2(direction[1], direction[0]),
                }
        return LaserPen(attributes)
    elif 'marker-start' in style and style['marker-start'] != 'none':
        direction = pos2-pos1
        attributes = {
                'color':color,
                'pos':(pos1+pos2)/2.0,
                'size':abs(pos1-pos2),
                'rotation':atan2(direction[1], direction[0]),
                }
        return Thruster(attributes)
    else:
        attributes = {
                'color':color,
                'strengthFactor':0.25,
                'geom0pos':pos1,
                'geom1pos':pos2,
                }
        return Spring(attributes)

#}}}
def parse_polyline(elem, matrix, style): #{{{
    '''Convert polyline into Plane'''
    color, drawBorder = style.getcolor_and_drawborder()

    x0, y0, x1, y1 = points_attribute(elem, 2)[-4:]
    if x0 == x1 and y0 == y1:
        raise ValueError('Missing plane direction')
    pos = Vector([x0,y0]).en_matrix(matrix)
    pos_end = Vector([x1,y1]).en_matrix(matrix)
    direction = pos_end - pos

    attributes = {
            'drawBorder':drawBorder,
            'color':color,
            'pos':pos,
            'angle':atan2(direction[1], direction[0]),
            }
    return Plane(attributes)
#}}}

# ========================================
class DocumentSizeError(ValueError):
    pass


class SVGViewport:
    # CSS absolute lengths are resolved in user units before the viewBox transform.
    units = {'in': 1, 'cm': 2.54, 'mm': 25.4, 'q': 101.6, 'pt': 72, 'pc': 6}
    length_pattern = re.compile(r'([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)\s*([A-Za-z%]*)')

    def __init__(self, root, parent=None, em=None, instance=None):
        self.width = self.height = None
        sx = sy = 1
        tx = ty = 0
        if parent is None:
            # Inkscape up to 0.91 used 90 px/in, including the bundled example.svg.
            version = root.get('{http://www.inkscape.org/namespaces/inkscape}version', '')
            legacy = re.match(r'^0\.(\d+)', version)
            self.dpi = 90 if legacy and int(legacy.group(1)) < 92 else 96
            has_css = any(el.tag in (XMLNS + 'style', XMLNS + 'link') for el in root.iter())
            self.em = self.font_size(SVG_Style(root), None if has_css else 16)
            width = self.dimension(root, 'width')
            height = self.dimension(root, 'height')
        else:
            self.dpi = parent.dpi
            self.em = em
            tx = parent.length(root.get('x', '0'), 'x', em)
            ty = parent.length(root.get('y', '0'), 'y', em)
            width = parent.child_dimension(root, 'width', parent.width, em, instance)
            height = parent.child_dimension(root, 'height', parent.height, em, instance)
            if root.get('viewBox') and (width is None or height is None):
                raise ValueError('Missing parent dimensions for nested viewBox')
        self.width, self.height = width, height
        if root.get('viewBox'):
            x, y, w, h = map(float, re.split(r'[\s,]+', root.get('viewBox').strip()))
            if not all(map(isfinite, (x, y, w, h))) or w <= 0 or h <= 0:
                raise ValueError('Invalid viewBox dimensions')
            # Percentages refer to the viewBox, without the alignment margins.
            self.width, self.height = w, h
            width = width or (height * w/h if height else w)
            height = height or width * h/w
            sx, sy = width/w, height/h
            ratio = root.get('preserveAspectRatio', '').split()
            align = ratio[0] if ratio else 'xMidYMid'
            if align != 'none':
                sx = sy = max(sx, sy) if 'slice' in ratio else min(sx, sy)
                tx += (width - w*sx) * (0.5 if 'xMid' in align else 1 if 'xMax' in align else 0)
                ty += (height - h*sy) * (0.5 if 'YMid' in align else 1 if 'YMax' in align else 0)
            tx -= x*sx
            ty -= y*sy
        if parent is None:
            # Convert to metres and flip Y just once, at the document root.
            self.matrix = Matrix((sx/self.dpi, 0, 0, -sy/self.dpi, tx/self.dpi, -ty/self.dpi))
        else:
            self.matrix = Matrix((sx, 0, 0, sy, tx, ty))

    def child_dimension(self, elem, name, default, em, instance):
        if instance and name in instance:
            return instance[name]
        value = elem.get(name, 'auto').strip()
        if value == 'auto':
            return default
        length = self.length(value, name, em)
        if length <= 0:
            raise ValueError('Invalid nested svg %s: %s' % (name, value))
        return length

    def font_size(self, style, inherited):
        # Resolve relative font sizes only where specified, not again for each child.
        if 'font' in style and 'font-size' not in style:
            return None
        value = style.get('font-size', 'inherit').lower()
        if value in ('inherit', 'unset'):
            return inherited
        if value in ('medium', 'initial'):
            return 16
        try:
            if value.endswith('%'):
                if inherited is None:
                    return None
                size = float(value[:-1]) * inherited / 100
            else:
                size = self.length(value, 'font-size', inherited)
            if isfinite(size) and size >= 0:
                return size
        except ValueError:
            pass
        return None

    def dimension(self, root, name):
        value = root.get(name, 'auto').strip()
        if value == 'auto' or value.endswith('%'):
            return None
        try:
            length = self.length(value, name, self.em)
        except ValueError as error:
            raise DocumentSizeError(str(error)) from error
        if length <= 0:
            raise DocumentSizeError('Invalid document %s: %s' % (name, value))
        return length

    def length(self, value, name='', em=None):
        match = self.length_pattern.fullmatch(value.strip())
        if match:
            n, unit = float(match.group(1)), match.group(2).lower()
            if unit in self.units:
                n = n * self.dpi / self.units[unit]
            elif unit == 'em':
                if em is None:
                    raise ValueError('Cannot resolve em. Use px or mm, or specify an absolute font-size.')
                n *= em
            elif unit == '%':
                if name == 'r':
                    axis = hypot(self.width, self.height) / sqrt(2) if self.width and self.height else None
                else:
                    axis = self.width if name in ('x', 'x1', 'x2', 'cx', 'rx', 'width') else self.height
                if axis is None:
                    raise ValueError('Unknown percentage reference for ' + name)
                n = n * axis / 100
            elif unit not in ('', 'px'):
                raise ValueError('Unsupported SVG length: ' + value)
            if isfinite(n):
                return n
        raise ValueError('Unsupported SVG length: ' + value)

    def shape(self, elem, em):
        shape = Element(elem.tag, elem.attrib)
        tag = shape.tag[len(XMLNS):]
        for name in ('x', 'y', 'width', 'height', 'x1', 'x2', 'y1', 'y2', 'cx', 'cy', 'r', 'rx', 'ry'):
            if name in shape.attrib:
                if name in ('rx', 'ry') and shape.get(name) == 'auto':
                    del shape.attrib[name]
                else:
                    shape.set(name, self.length(shape.get(name), name, em))

        # These shapes require strictly positive dimensions to render.
        required = {'rect': ('width', 'height'), 'circle': ('r',), 'ellipse': ('rx', 'ry')}
        for name in required.get(tag, ()):
            if shape.get(name, 0) <= 0:
                raise ValueError('Missing or nonpositive %s' % name)
        return shape


SHAPES = {
    XMLNS + 'rect': parse_rect,
    XMLNS + 'circle': parse_circle,
    XMLNS + 'ellipse': parse_ellipse,
    XMLNS + 'polyline': parse_polyline,
    XMLNS + 'line': parse_line,
    XMLNS + 'polygon': parse_polygon,
}


def _parse_svg(objects, elem, matrix, inherited, ids, viewport, references=(),
               is_root=False, instance=None):
    own_style = SVG_Style(elem)
    if own_style.get('display') == 'none':
        return
    style = own_style.inherit(inherited)
    style.em = viewport.em if is_root else viewport.font_size(own_style, inherited.em)
    # A symbol is a template and only establishes a viewport when referenced.
    nested = elem.tag == XMLNS + 'svg' and not is_root
    symbol = elem.tag == XMLNS + 'symbol' and instance is not None
    if nested or symbol:
        # Inkscape 1.4 ignores transform on nested svg elements. Transforms on
        # the surrounding group and on use still apply to the entire viewport.
        try:
            viewport = SVGViewport(elem, viewport, style.em, instance)
        except ValueError as error:
            warning('Skipping nested viewport: %s' % error)
            return
        matrix = matrix.combine(viewport.matrix)
    else:
        matrix = matrix.combine(Transforms(elem.get('transform')).to_matrix())

    # Definitions, clipping paths and markers do not draw their children directly.
    if symbol or elem.tag in (XMLNS + 'svg', XMLNS + 'g', XMLNS + 'a'):
        for child in elem:
            _parse_svg(objects, child, matrix, style, ids, viewport, references)
    elif elem.tag == XMLNS + 'use':
        href = elem.get('href', elem.get('{http://www.w3.org/1999/xlink}href', ''))
        target = ids.get(href[1:]) if href.startswith('#') else None
        sized = (XMLNS + 'symbol', XMLNS + 'svg')
        if (target is None or href in references
                or target.tag not in SHAPES and target.tag not in
                (XMLNS + 'g', XMLNS + 'path', XMLNS + 'use') + sized):
            warning('Missing, circular or unsupported use reference: %s' % href)
            return
        dimensions = {}
        try:
            dx = viewport.length(elem.get('x', '0'), 'x', style.em)
            dy = viewport.length(elem.get('y', '0'), 'y', style.em)
            if target.tag in sized:
                for name in ('width', 'height'):
                    value = viewport.child_dimension(elem, name, None, style.em, None)
                    if value is not None:
                        dimensions[name] = value
        except ValueError as error:
            warning(error)
            return
        offset = Matrix((1, 0, 0, 1, dx, dy))
        _parse_svg(objects, target, matrix.combine(offset), style, ids, viewport,
                   references + (href,), instance=dimensions)
    elif style.get('visibility') not in ('hidden', 'collapse'):
        # The shape parsers can set temporary attributes. Keep clone sources untouched.
        if elem.tag not in SHAPES and elem.tag != XMLNS + 'path':
            return
        try:
            shape = viewport.shape(elem, style.em)
            if elem.tag == XMLNS + 'path':
                shapes = parse_path(shape, matrix, style)
            else:
                shapes = [SHAPES[elem.tag](shape, matrix, style)]
            if not shapes and not shape.get('d', '').strip():
                raise ValueError('Empty path')
            if any(isinstance(o, Polygon) and (not isfinite(o._area) or o._area <= 0)
                   for o in shapes):
                raise ValueError('Invalid polygon area')
        except (ValueError, OverflowError, ZeroDivisionError) as error:
            warning('Skipping %s: %s' % (elem.get('id', elem.tag[len(XMLNS):]), error))
            return
        objects.extend(shapes)


def parse_svg(phun_objects, element, #{{{
              matrix=Matrix([1,0,0,1,0,0]),
              style=SVG_Style({'fill'          :'black', 
                               'fill-opacity'  :'1',
                               'stroke'        :'none',
                               'stroke-opacity':'1',
                               'opacity'       :'1'      })):
    ids = {child.get('id'): child for child in element.iter() if child.get('id')}
    viewport = SVGViewport(element)
    # With the default identity matrix callers get unscaled SVG coordinates.
    if matrix is None:
        matrix = viewport.matrix
    _parse_svg(phun_objects, element, matrix, style, ids, viewport, is_root=True)
    for (i, o) in enumerate(phun_objects):
        if isinstance(o, _PhunGeometry):
            o['geomID'] = i+1
    # Keep the ordering stable until every attachment has located its geometry.
    phun_objects[:] = [o for o in phun_objects
                       if not isinstance(o, _PhunAttachment) or o.try_attach(phun_objects)]
#}}}
# ========================================
if __name__ == '__main__': #{{{
    et = ElementTree(file=sys.argv[1])
    phun_objects = []
    try:
        parse_svg(phun_objects, et.getroot(), matrix=None)
    except ValueError as error:
        sys.exit(str(error))

    # Print converted data
    print ("// Phun scene created by %s v%s" % (sys.argv[0], __version__))
    
    # Print geometries
    for o in phun_objects:
        if isinstance(o, _PhunGeometry):
            print (str(o))

    # Print attachments
    for o in phun_objects:
        if isinstance(o, _PhunAttachment):
            print (str(o))

    if ORIGINAL_SVG_DATA_OUTPUT:
        # Print original data
        print ('/** Original SVG data')
        with open(sys.argv[1], 'r', encoding='utf-8') as source:
            for line in source:
                print(line.rstrip('\r\n'))
        print ('*/')
#}}}

# vim: foldmethod=marker expandtab shiftwidth=4 tabstop=8 softtabstop=4 fileencoding=utf-8 textwidth=99
