"""Opens the window of GMod Studio Plus. With --browser it opens in the normal web browser instead."""

import argparse
import sys
import time
import traceback
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from studio import config, server  # noqa: E402


class WindowApi:
    """What a web page cannot do by itself: show the system's dialogs for files and folders, and ask before the window closes."""

    def __init__(self):
        self._window = None

    def choose_file(self):
        import webview
        chosen = self._window.create_file_dialog(webview.FileDialog.OPEN)
        return chosen[0] if chosen else ""

    def choose_folder(self):
        import webview
        chosen = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return chosen[0] if chosen else ""

    def unsaved(self, yes):
        """Somebody typed something into a file that is not saved yet, or it is saved now."""
        self._window.confirm_close = bool(yes)


ENOUGH_QUIET = 1800  # seconds


def has_webview2():
    """Is the part of Windows there that shows web pages in a window? Without it pywebview would take the engine of Internet Explorer, which cannot show this page."""
    import winreg
    for root, folder in ((winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft")):
        try:
            with winreg.OpenKey(root, folder + r"\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}") as key:
                if int(str(winreg.QueryValueEx(key, "pv")[0]).split(".")[0]) >= 86:  # what pywebview asks for
                    return True
        except (OSError, ValueError):
            continue
    return False


def wait(running, for_ever):
    """In the web browser nobody can close a window to end the program. So it ends by the button in the page, or when the page has been closed for a while:
    an open page asks for news every second, one in the background every minute."""
    quiet = 0
    while not running.stop.wait(1) and (for_ever or quiet < ENOUGH_QUIET):  # counts only the time in which the computer is awake
        quiet = 0 if running.asked else quiet + 1
        running.asked = False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="open in the web browser instead of an own window")
    parser.add_argument("--no-open", action="store_true", help="only print the address")
    parser.add_argument("--port", type=int, default=0)
    options = parser.parse_args()
    server.write_agent_file()
    running, address = server.start(options.port)
    if not options.browser and not options.no_open:
        try:
            if sys.platform == "win32" and not has_webview2():
                raise RuntimeError("The Microsoft Edge WebView2 Runtime is missing. You can get it from Microsoft: https://developer.microsoft.com/microsoft-edge/webview2/")
            import webview
            api = WindowApi()
            api._window = webview.create_window("GMod Studio Plus", address, js_api=api, width=1360, height=860, min_size=(900, 600), background_color="#4c5844",
                                                localization={"global.quitConfirmation": "Your changes in the open file are not saved yet. Close the program without saving them?"})
            webview.start(private_mode=False, storage_path=str(config.HOME / ".window"))
            time.sleep(0.5)  # the page sends what somebody typed last only while it closes, and that arrives a moment later
            return server.finish(running)
        except Exception:
            note("The window could not be opened, so the program uses the web browser.\n" + traceback.format_exc())
    address = address.replace("/#", "/?browser#")  # the page then has a button that ends the program
    print("GMod Studio Plus is open at", address, flush=True)
    print('To stop the program, press "Stop the program" in the page or close this text window.', flush=True)
    if not options.no_open:
        webbrowser.open(address)
    wait(running, options.no_open)
    server.finish(running)


def note(text):
    """Without a console nobody would see what went wrong, so write it down."""
    (config.HOME / "problems.txt").write_text(text, encoding="utf-8")
    if sys.stderr:
        print(text, file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        note(traceback.format_exc())
        raise
