#!/usr/bin/env python3
"""Builds the release zip (the plugin folder, installer and notices) in build/dist.
Run after ./build.sh aarch64 and gen_vst.py (skin and pluginlist-entry.xml):  python3 tools/package.py"""
import os
import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.environ.get("MPCVST", os.path.join(ROOT, "..", "..", "mpc-vst-plugins"))
OUT = os.environ.get("OUT", os.path.join(ROOT, "build", "dist"))
VERSION = "1.0.1"
FOLDER = "alittlesound - VST - Knots"


def licence_text():
    part = open(os.path.join(ROOT, "third_party", "braids", "macro_oscillator.cc")).read()
    mit = part[part.index("// Permission is hereby granted"):part.index("// See http://creativecommons.org")]
    mit = "\n".join(line[3:].rstrip() for line in mit.splitlines()).strip()
    toolkit = open(os.path.join(KIT, "LICENSE")).read()
    toolkit = toolkit[:toolkit.index("Third-party files")].strip()
    return ("Knots\nCopyright (c) 2026 alittlesound. MIT licence, on the same terms as printed below.\n\n"
            "Knots includes the following open-source work.\n\n"
            "1. Digital oscillator code, its sound data and support library (with a few small safety fixes)\n"
            "Copyright 2012-2020 Emilie Gillet\n\n" + mit + "\n\n"
            "2. MPC plugin wrapper, sample-rate converter and screen tools (mpc-vst-plugins)\n\n" + toolkit + "\n")


os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
work = tempfile.mkdtemp(prefix="package-", dir=os.path.join(ROOT, "build"))
skin = os.path.join(work, "skin", FOLDER)
shutil.copytree(os.path.join(ROOT, "build", "skin", FOLDER), skin)
notices = os.path.join(work, "LICENSE.txt")
with open(notices, "w") as f:
    f.write(licence_text())
subprocess.run(["python3", os.path.join(KIT, "tools", "release.py"),
                "--so", os.path.join(ROOT, "build", "aarch64", "knots.so"), "--skin", skin,
                "--entry", os.path.join(ROOT, "build", "pluginlist-entry.xml"), "--version", VERSION,
                "--id", "knots", "--repo", "alittlesound/akaiplugins", "--license", "MIT",
                "--extra", notices + ":LICENSE.txt",
                "--about", "Digital oscillator voice with 48 models, four voices and eight LFOs",
                "-o", OUT], check=True)
