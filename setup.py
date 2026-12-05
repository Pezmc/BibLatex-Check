import os
import re

from setuptools import setup

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "biblatex_check.py"), encoding="utf-8") as fh:
    VERSION = re.search(r'^__version__ = "([^"]+)"', fh.read(), re.M).group(1)

setup(
    name="biblatex-check",
    version=VERSION,
    description="BibLaTeX check on missing fields and consistent name conventions",
    author="Pez Cuckow",
    author_email="email@pezcuckow.com",
    url="https://github.com/Pezmc/BibLatex-Check",
    license="MIT",
    py_modules=["biblatex_check"],
    entry_points={
        "console_scripts": [
            "biblatex_check=biblatex_check:main",
        ],
    },
)
