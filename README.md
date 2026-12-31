<div align="center">

<img src="docs/images/hero.webp" width="100%" alt="Snow falls over a desktop and settles on the windows. A penguin builds a snowman next to a lit tree, then the mouse picks it up and sets it on top of a window.">

# Snow Penguin

Quiet snowfall over your Windows desktop, and a little penguin who builds a snowman in the corner.

<a href="https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SnowPenguin.msi"><img src="docs/images/en/download.svg" height="64" alt="Download for Windows"></a>

Free · 21 MB · 64-bit Windows 11, or Windows 10 version 1809 and newer

**English** · [O'zbekcha](README.uz.md) · [Русский](README.ru.md)

</div>

Snow drifts over your wallpaper and your open windows, settles on top of them and gathers along the bottom of the screen. In the corner stands a small lit tree. Next to it a penguin rolls the fallen snow into balls, stacks them and dresses a snowman.

It is made to be looked at now and then. The flakes are few, small and slow, and your clicks go straight through them.

## Play with the mouse

<p align="center">
<img src="docs/images/en/lift.webp" width="49%" alt="The penguin is carried by the mouse above a snowy window">
<img src="docs/images/en/build.webp" width="49%" alt="A snowball is placed on the snowman with the mouse">
</p>

- **Pick up the penguin** and carry it anywhere. Let go and it plops into the snow. Set it on top of a window and it sits there swinging its feet.
- **Build the snowman yourself.** Press the snow near the tree and drag to roll a ball, then stack the balls. The hat, the scarf, the carrot and the twigs are in the small purple box under the tree.
- **Move a window** and some of the snow on it falls off.

## Install

1. Download [SnowPenguin.msi](https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SnowPenguin.msi) and open it. It needs no administrator rights, and it starts to snow as soon as it is done.
2. Windows may say "Windows protected your PC". It does so for new apps without a paid signing certificate, and this one has none. Choose **More info**, then **Run anyway**. Your browser may also ask whether to keep the file.

If Smart App Control is on, Windows blocks unsigned apps completely. Please don't switch it off just for this one.

**Without installing:** download [SnowPenguin-portable.zip](https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SnowPenguin-portable.zip), unzip the whole folder and open `SnowPenguin.exe`.

To check that a file arrived intact, compare the result of `certutil -hashfile SnowPenguin.msi SHA256` with [SHA256SUMS.txt](https://github.com/Shaxriyor16/snow-penguin/releases/latest/download/SHA256SUMS.txt).

## Settings

<p align="center"><img src="docs/images/en/menu.webp" width="80%" alt="The menu next to the clock, with four amounts of snow to choose from"></p>

Snow Penguin has no window of its own. Click the penguin icon next to the clock and its menu opens. If you can't see the icon, click the small arrow there, or open Snow Penguin again from Start.

In the menu you choose how much it snows and where the tree stands. You can switch off the tree, the penguin, the snow on windows and the mouse play, or pause the snow. The app starts with Windows only if you turn that on. The menu is in English, Russian and Uzbek.

## Light and private

- On the laptop it was made on, the app takes about 30 MB of memory and well under 1% of the processor. Windows itself does a little extra work to draw the moving snow.
- The snow slows down on battery power and hides during full-screen videos and games. While it is hidden or paused, or the screen is locked, it stops completely.
- It never goes online. There are no ads, no accounts and no data collection. To place the snow it looks at where your windows are, never at what is in them. More in [PRIVACY.md](PRIVACY.md).

## Remove it

Open Settings > Apps > Installed apps, find Snow Penguin and choose **Uninstall**. The app closes by itself and nothing is left behind. If you use the portable copy, choose **Exit** in the menu, then delete its folder and `%LOCALAPPDATA%\SnowPenguin`.

## Build it yourself

You need Windows and Python 3.12.

```
pip install -r release/requirements.txt
python release/build.py
```

The installer and the ZIP appear in `release/out`. To run the app straight from the source, open `snowy/snowy.pyw`.

It is written in Python with Qt (PySide6). Every flake, needle and feather is drawn by code: the app's source has no image files. So far it has been tested on Windows 11 only, so reports from Windows 10 are welcome.

## Licence

Snow Penguin is free to use, at home and at work. You can read the source and build your own copy, but it is not an open-source project: all rights are reserved, see [LICENSE](LICENSE). Qt is used under the LGPLv3, and its texts are in [snowy/licences](snowy/licences).

Found a problem, or have an idea? [Open an issue](https://github.com/Shaxriyor16/snow-penguin/issues).
