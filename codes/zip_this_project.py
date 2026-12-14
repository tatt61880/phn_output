#!/usr/bin/env python
# vim: fileencoding=utf-8

"""
Copyright (C) 2011 Tatt61880 (tatt61880@gmail.com, @tatt61880)
Last Modified: 2012/04/19 08:51:33.
"""

import re
import sys
import time
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory


FILES = (
    'MAKEFILE',
    'phn_output.py',
    'phn_output.inx',
    'phn_output.test.py',
    'README.txt',
    'example.phn',
    'example.svg',
    'zip_this_project.py',
)


def build_zip():
    root = Path(__file__).resolve().parent
    missing = [name for name in FILES if not (root / name).is_file()]
    if missing:
        raise FileNotFoundError('Missing files: ' + ', '.join(missing))

    source = (root / 'phn_output.py').read_text(encoding='utf-8')
    match = re.search(r"""^__version__\s*=\s*['"]([\w.-]+)['"]""", source, re.MULTILINE)
    if not match:
        raise ValueError('Missing or invalid __version__ in phn_output.py')

    timestamp = time.strftime('_%Y_%m_%d_%H_%M')
    name = 'phn_output_v' + match.group(1) + timestamp + '.zip'
    with TemporaryDirectory(dir=root) as directory:
        archive = Path(directory) / name
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
            for filename in FILES:
                output.write(root / filename, filename)
        archive.replace(root / name)


if __name__ == '__main__':
    try:
        build_zip()
    except (OSError, ValueError) as error:
        sys.exit(str(error))

# vim: expandtab shiftwidth=4 tabstop=8 softtabstop=4 encoding=utf-8 textwidth=99
