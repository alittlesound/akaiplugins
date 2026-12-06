# Eurorack-style plugins for MPC (Gen2)

By alittlesound. Five native plugins for 64-bit (Gen2) standalone MPC on MPC OS 3.x.

| Plugin | Kind | Version | What it is |
|---|---|---|---|
| [Halo](halo/) | instrument | 1.0.0 | Resonator instrument in the style of the Rings module: six resonator models played from MIDI notes, one, two or four voices, and eight LFOs with tempo sync and audio-rate modes. |
| [Mist](mist/) | effect | 1.0.1 | Texture effect in the style of the Clouds module: granular, stretch, looping delay and spectral modes with freeze, and twelve LFOs with tempo sync and audio-rate modes. |
| [Alloy](alloy/) | instrument | 1.0.0 | Modal synthesis voice in the style of the Elements module: bow, blow and strike exciters into a resonator, with sixteen LFOs with tempo sync and audio-rate modes. |
| [Knots](knots/) | instrument | 1.0.1 | Digital oscillator voice in the style of the Braids module: 48 models on a segment display, up to four notes at once, and eight LFOs with tempo sync and audio-rate modes. |
| [Droplets](droplets/) | effect | 1.0.0 | Granular processor and multi-tap delay effect in the style of the Beads module, with freeze, seed modes and twelve LFOs. |

Not affiliated with or endorsed by the makers of the original modules, Akai Professional or inMusic.

## Install
Download the plugin's zip from [Releases](https://github.com/alittlesound/akaiplugins/releases) and unzip it. Copy the folder inside `portable` into
the MPC's `VST2 Plugins` folder and restart the MPC (MPC OS 3.10.1 or later). `INSTALL.md` in the zip has the other ways to install.

## Build
Needs Python 3 with `pillow` (12.3.0), `playwright` (1.63.0, with its Chromium) and `ziglang` (0.17.1).
Clone the toolkit **beside** this repository (or set `MPCVST` to it):

    git clone https://github.com/open-mpc/mpc-vst-plugins ../mpc-vst-plugins
    git -C ../mpc-vst-plugins checkout 186718df51cddce58b607988171bd2dce3bb2ae5

Then, inside a plugin's folder:

    python3 tools/gen_params.py
    python3 "${MPCVST:-../../mpc-vst-plugins}/tools/gen_vst.py" vst.json
    ./build.sh aarch64
    python3 tools/package.py        # writes the release zip to build/dist

Parameter order is saved in MPC projects: only ever add parameters at the end (`params.lock`).

## Checked against the original code
Each plugin's `tests/compare.py` plays the same input through its engine and through Emilie Gillet's unchanged
code, and requires identical output, sample for sample. Clone that code **beside** this repository at the commits
below (or set `EURORACK` to it), then, inside a plugin's folder:

    git clone https://github.com/pichenettes/eurorack ../../eurorack
    git -C ../../eurorack checkout f4cfa7697095a28d292bff758beb51deb49b5a86
    git clone https://github.com/pichenettes/stmlib ../../eurorack/stmlib
    git -C ../../eurorack/stmlib checkout e3bd7c9cc00e4364166f9905c0509b6ffd0535ec
    python3 tests/compare.py

Knots and Droplets drive the original the way its firmware's main loop does (they need `numpy`). Halo, Mist and
Alloy record every call their engine makes on the DSP and replay it through the original. Where a PC would run a
line of the original differently from the module's processor, the comparison builds it the module's way; each
case is explained in that `compare.py`.

## Credits and licence
The sound engines are Emilie Gillet's open-source code from https://github.com/pichenettes/eurorack
(commit `f4cfa7697095a28d292bff758beb51deb49b5a86`, `stmlib` at `e3bd7c9cc00e4364166f9905c0509b6ffd0535ec`), MIT licence. Each plugin folder holds the copy used and
`engine-changes.diff`, the changes made to it. The plugin wrapper and screen tools are from
https://github.com/open-mpc/mpc-vst-plugins (MIT). Font: Titillium Web (SIL Open Font License).
Code written for these plugins: MIT, see `LICENSE`.
