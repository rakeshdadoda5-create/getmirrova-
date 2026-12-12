<p align="center">
  <img src="assets/getmirrova_poster.png" alt="Getmirrova poster" width="380">
</p>

# Getmirrova

**Your phone screen. On your PC. Instantly.**

Getmirrova is a simple desktop launcher that shows your Android phone screen on your computer. You can control the phone with your mouse and keyboard. No root needed.

Website: [getmirrova.com](https://getmirrova.com)

## Features

- Low latency video, up to 60 FPS or more
- Audio forward to your PC speakers
- Screen recording to an MP4 file
- Wi-Fi connect (switch from USB to Wi-Fi in one click)
- Mouse and keyboard control
- No root needed

## Requirements

- Python 3.10 or newer (Tkinter is included with the normal Python installer)
- An Android phone with USB debugging turned on
- The core files: `scrcpy.exe` and `adb.exe` (Windows) from the [scrcpy releases page](https://github.com/Genymobile/scrcpy/releases)

## Install

1. Download this project (`git clone` or the ZIP button on GitHub).
2. Download the scrcpy release zip for your system and extract it.
3. Put the extracted files in the same folder as `app.py`, or in a folder named `core`.
   You can also set `GETMIRROVA_FOLDER` at the top of `app.py` to the folder that has them.

```
getmirrova/
├── app.py
└── core/
    ├── scrcpy.exe
    ├── adb.exe
    └── (other scrcpy files)
```

## Use

1. On your phone, turn on USB debugging: Settings, About phone, tap Build number 7 times, then open Developer options.
2. Connect the phone with a USB cable and allow debugging.
3. Run:

```
python app.py
```

4. Click **Refresh**, choose your device, then click **Start mirroring**.

### Wi-Fi

Connect by USB once, click **USB → Wi-Fi**, then unplug the cable.

## Make a Windows .exe

Run `build_exe.bat` (it uses PyInstaller). Your file will be at `dist\Getmirrova.exe`. Copy the scrcpy files next to it.

## Author

Rakesh Dadoda

## License and credits

Getmirrova is built on [scrcpy](https://github.com/Genymobile/scrcpy) by Genymobile, which is licensed under the Apache License 2.0. Keep the `LICENSE` file with this project and with anything you share.