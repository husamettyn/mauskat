# Privacy

Mauskat has no account, no analytics and no network code. Nothing leaves your computer and nothing about your input is stored.

| It reads | Why |
|---|---|
| Cursor position | The cat has to know where the toy is |
| Mouse button state | Swatting, rolling and hanging on |
| That the wheel or touchpad scrolled | The cat does a forward roll. Only the fact is passed on, at most ten times a second; not the direction, amount or window. The scroll is never held back or taken away |
| Whether Ctrl+Alt+H was pressed | Sends the cat home and calls it back. The system reports this one shortcut; other keys are never seen |
| Whether the busy cursor is showing (Windows, X11) | The cat waits with you |
| Size of the usable screen area | The cat sits on top of the taskbar |

How scrolling is seen: Windows sends a copy through Raw Input; macOS through an NSEvent global monitor (no accessibility permission); X11 through XInput2 raw events; on GNOME the Shell extension sees scrolling over the desktop and the top bar only. KWin on KDE Plasma Wayland shows scrolling to no script or effect, so there Mauskat opens mice and touchpads in `/dev/input` read-only, and only if your account may read them (`./install.sh wheel` allows that for mice and touchpads, never for keyboards); of a mouse it looks only at wheel turns, of a touchpad only at whether two fingers slide together (a scroll). On Windows precision touchpads show scrolling to Raw Input only as finger positions, so there too only whether two fingers slide together is worked out; nothing is kept.

The dot cursor reads nothing extra. Mauskat writes its cursor files next to its settings or in your icon folder, switches your cursor setting to them, and notes the previous setting so that it can put it back.

Your settings are kept in one small file: `~/.config/mauskat` on Linux, `%APPDATA%\mauskat` on Windows, `~/Library/Application Support/mauskat` on macOS. Cats you make yourself are saved in the `characters` folder next to it. **Share on GitHub** opens your browser with that one cat filled in; nothing is sent before you submit it there.

The website has no cookies and no trackers. It is hosted by GitHub Pages, which logs visits under [GitHub's privacy statement](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement).
