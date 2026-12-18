# Android Chrome release smoke for the fictional Gateway

The optional Android GitHub Actions job starts a disposable loopback server and a clean Android 15 AVD. The smoke rejects a desktop mobile viewport, a WebView, and any non-loopback target. It records the Android Chrome user agent and touch/browser dimensions, and exercises staff creation from the Menu, granting/removing case assignment, manager navigation, and denials for staff administration and finance. Screenshots contain test fixtures only. It does not certify TalkBack, human screen-reader output, pinch-zoom, or every Android device.

References: [GitHub-hosted Android acceleration](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [Android emulator command-line options](https://developer.android.com/studio/run/emulator-commandline), and [Chrome Android remote debugging](https://developer.chrome.com/docs/devtools/remote-debugging).

A pass requires actual Android Chrome and a successful CI result. Missing KVM, missing Chrome, startup or browser failures are not passes.
