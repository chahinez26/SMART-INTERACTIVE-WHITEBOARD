# Home tests: camera + TV

Install:
```bash
pip install opencv-python numpy
```

## Test 1 — Camera preview
1. For the iPhone: install Camo Camera on iPhone and Camo Studio on Windows.
2. Connect iPhone to PC by USB (recommended) or pair over Wi-Fi in Camo.
3. Open both Camo apps and confirm the iPhone video appears in Camo Studio.
4. Run `python find_cameras.py` to find which camera indexes OpenCV can open.
5. Set that index in `camera_preview.py`, then run `python camera_preview.py`.
6. You should see the live image. Press Q to close.

For the built-in laptop webcam, try index 0.

## Test 2 — Display a simulated board on TV
1. Connect PC to TV using HDMI and select the matching HDMI input.
2. Press Win+P and choose Extend.
3. Run `python display_canvas.py`.
4. Drag the whiteboard window onto the TV.
5. Press F for full screen. Press Q to close.

The black rectangle is the simulated application canvas.

## Test 3 — Position the camera
1. Keep the white canvas on the TV.
2. Place the iPhone on a stable support facing the TV so its rear camera sees the entire black rectangle.
3. Keep the iPhone connected to the PC if using Camo USB.
4. Run camera_preview.py and check the whole rectangle is visible.
5. Avoid glare and do not move the camera after calibration.

## Test 4 — Four-point calibration
After the first three tests work, run `calibrate_four_points.py` from the calibration package.
Set `camera_index` in its config.json to the same index found above.
Use the actual canvas dimensions. Freeze the image, click the four corners in
this order: top-left, top-right, bottom-right, bottom-left, then press ENTER.

Note: the USB cable connects iPhone to PC, not iPhone to TV.
Wireless TV display requires Miracast support on both the PC and TV.
