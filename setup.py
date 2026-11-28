from setuptools import setup

setup(
    name="biblatex-check",
    version="1.0.0",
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
