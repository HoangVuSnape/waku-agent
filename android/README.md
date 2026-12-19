# Iris Offline · Vivo Y19

[Ticket map](tickets/README.md) · [Verification](../logs/iris/android.md)

This standalone Java prototype tests one question. Can a locked Vivo greet
the user after hearing “Chúc Ly ơi” without a network? It has no Internet
permission. It does not answer questions or access calendars.

## Try it

1. Install the local test APK from `out/Iris-Offline.apk`. Open Iris Offline.
2. Set media volume, tap **Bật nghe** and allow the microphone and notifications.
3. In a quiet place say **Chúc Ly ơi** once per prompt, three times.
   Only say the name. Wait for **Đang chờ** before locking.
4. Enable airplane mode with Wi-Fi off. Lock the phone and call again
   after 1, 10 and 30 minutes. Check the counters after unlocking.
5. Try **Anh ơi** and **An An ơi**. Record any unexpected greeting.
6. Tap **Dừng** in the notification to release the mic and CPU wake lock.
   Stop before choosing **Xóa mẫu để học lại** if enrollment was noisy.

The app saves spectral templates in private preferences with backups disabled.
It discards the original recordings. Anyone with a similar sounding voice
could trigger it. Never use the result as authorization. Android may stop the
service. Do not swipe the task away. The CPU wake lock can drain the battery.

## Build on Windows

Use a JDK 17 folder named jdk-17* plus extracted Android build tools 35
(android-15) and platform 35 (android-35) under one directory. Supply a
short local PCM WAV at `res/raw/greeting.wav` (create the folders first).
Run `./android/build.ps1 -Tools <directory>` in PowerShell. The local debug
key stays in the tools directory. Do not publish personal audio or this
test build. Keep the key for in-place updates.

Run `python -m pytest evals/deterministic/test_android_offline.py` with
java and javac on PATH. The matcher compares sequences of normalized log
spectral energies using dynamic time warping. Two of three templates must
match. The threshold is provisional. No Android SDK is needed for the tests.
