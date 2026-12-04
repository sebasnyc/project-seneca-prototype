# Native graphics troubleshooting

The normal path uses Qt's platform graphics selection. Windows 11 is the target, but that hardware path has not been tested here.

On this Linux VM, the default path reported WebGL 2 blocklisting. ANGLE/SwiftShader made the avatar load but Qt's native compositor could not import its output texture and the view appeared blank. Setting only QSG_RHI_BACKEND=opengl and QQuickWindow's OpenGL API did not resolve that mismatch.

The explicit `--software-rendering` path adds software GPU composition, SwiftShader WebGL and an OpenGL Qt graphics API before QApplication construction. This produced a visible transparent avatar and passed the native smoke. It is a troubleshooting option rather than a hidden default; the app serves only packaged trusted assets and retains its sandbox and network restrictions.

For background on coordinating Qt and Chromium graphics APIs, see [Qt WebEngine graphics features and troubleshooting](https://doc.qt.io/qt-6.8/qtwebengine-features.html). The relevant texture-import branch can be inspected in [Qt 6.8's native OpenGL compositor source](https://github.com/qt/qtwebengine/blob/6.8/src/core/compositor/native_skia_output_device_opengl.cpp). These references informed diagnosis; the actual working result was checked in the shared native desktop.

On Windows, start with normal launch. Use scripts/windows/diagnose-windows.cmd to retain console errors; pass --software-rendering only when needed. Do not assume the Linux GPU workaround has been validated on every Windows graphics driver.
