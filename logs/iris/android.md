# Android offline trial · A01–A04

[Tracker](../../android/tickets/README.md)

The fork had Issues disabled. The local tracker keeps device checks open.
The first slice uses native Android APIs, three local enrollment examples
and a prerecorded Trúc Ly greeting. There are no Waku runtime changes.

- Windows build.ps1 compiled against API 35. apksigner verified v2 and v3.
  aapt2 reported microphone, foreground service, notification and wake lock
  permissions and no Internet permission.
- Synthetic trial used three Nano readings of Chúc Ly ơi as templates.
  At 0.32, Anh ơi, An An ơi and Chúc mừng anh incorrectly triggered.
  At 0.135, those three and a calendar question did not trigger.
  Trúc Ly ơi and a fourth Chúc Ly ơi triggered. This set was used to
  tune the threshold. It is not an independent estimate of accuracy.
- adb devices returned no device. Installation, recording, locked screen,
  playback, battery and user voice acceptance remain pending on Vivo.

- pytest evals/deterministic/test_android_offline.py passed both tests with JDK 17. Ruff passed.
