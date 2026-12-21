# Third-party notices and distribution review

This inventory covers the Windows x64 [dependency lock](pylock.toml) and the two local v0.2.0 folders. The [MIT License](LICENSE) covers the project's own source code and associated code documentation. Standalone media assets, including PNGs, screenshots and audio, are outside that grant. Dependencies and third-party components retain their own terms. Public distribution of Windows binaries is deferred. The lock identifies exact versions, wheels and SHA-256 digests. Some entries are development tools only.

## Assets in the source tree

| Resource | Evidence and disposition |
| --- | --- |
| Icons, gradients, default portraits and password controls | Drawn in [artwork.py](client/artwork.py), [password_field.py](client/password_field.py) and [theme.qss](client/theme.qss). Project implementation. No separate icon or font files identified. System fonts remain on the user's machine. |
| MSN LAN Anime Retro | [Manifest](client/resources/emoticons.json) and 16 designs at 19, 32 and 128 px. [Import record](docs/sprints/R1/UX-004_Report.md), commit `d7142c2`. The project owner confirms that the 16 designs were generated specifically for this project with ChatGPT ImageGen. The 48 PNGs are three sizes of the same 16 designs. The ZIP was an import format. The earlier third-party provenance concern is resolved. See [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/) for output terms. No separate reuse license is granted here. |
| [Message effect](client/resources/bubble.wav) | [Processing record](docs/sprints/R1/UX-001_Report.md), commit `6411230`. Excerpt from a supplied MP3. Origin and public redistribution permission unverified. Hold public distribution, including Git history. |
| Other notifications | [Windows sound aliases](client/windows.py) resolved at runtime. No Windows sound files bundled in the repository. |

## Python distributions

The following groups use the installed license metadata and license files. Preserve the exact notices, terms and disclaimers of the files actually shipped. A package license alone does not account for embedded libraries.

| License | Distributions |
| --- | --- |
| MIT | altgraph, annotated-doc, annotated-types, anyio, argon2-cffi, argon2-cffi-bindings, fastapi, h11, iniconfig, pefile, pluggy, pydantic, pydantic-core, pytest, pytest-qt, ruff, setuptools, typing-inspection |
| MIT-0 | cffi |
| MIT-CMU | pillow |
| BSD-2-Clause | pygments |
| BSD-3-Clause | click, colorama, httpcore, httpx, idna, pycparser, pywin32-ctypes, starlette, uvicorn, websockets |
| Apache-2.0 | opentelemetry-api |
| Apache-2.0 OR BSD-2-Clause | packaging |
| MPL-2.0 | certifi |
| PSF-2.0 | typing-extensions |
| LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only in wheel metadata | pyside6-addons, pyside6-essentials, shiboken6. Check each Qt module separately. |
| GPL-2.0-or-later with bootloader exception, Apache-2.0 for runtime hooks | pyinstaller |
| GPL-2.0-or-later for standard hooks, Apache-2.0 for runtime hooks | pyinstaller-hooks-contrib |

## Windows binary distribution gates

These checks apply before shipping executables. The source checkout references packages through the lockfile and contains no bundled Qt DLLs.

- **Both packages** contain `Qt6VirtualKeyboard.dll` and `plugins/platforminputcontexts/qtvirtualkeyboardplugin.dll`. [Qt Virtual Keyboard](https://doc.qt.io/qt-6/qtvirtualkeyboard-index.html) is commercial or GPLv3. Before shipping, exclude unused components in a new build and retest input, or document a compatible licensing route. Do not assume an LGPL option for every plugin.
- For eligible modules including [WebSockets](https://doc.qt.io/qt-6/qtwebsockets-index.html) and [Multimedia](https://doc.qt.io/qt-6/qtmultimedia-index.html), verify the [Qt terms](https://doc.qt.io/qt-6/licensing.html). Under [LGPLv3](https://www.qt.io/development/open-source-lgpl-obligations), provide required notices and license texts, arrange access to corresponding library sources including changes, allow replacement and debugging of modified libraries and supply required installation information. Test DLL replacement. A directory build alone proves none of these steps.
- **Client** includes `ffmpegmediaplugin.dll` and FFmpeg shared libraries. Check the exact build flags, codecs and external components against [FFmpeg's guidance](https://ffmpeg.org/legal.html). Preserve notices and provide corresponding sources as required. The local `avcodec-63.dll` identifies LGPL 2.1 or later. That string does not establish the terms of every component.
- The [PyInstaller exception](https://pyinstaller.org/en/stable/license.html) covers its embedded bootloader. Audit bundled code separately. Retain applicable runtime hook notices. Check the installed `COPYING.txt` and Community Hooks `LICENSE`.
- Inventory CPython and its bundled notices, SQLite, OpenSSL, Microsoft runtimes, Pillow codecs, Argon2, Qt plugins and other native code in **each** final folder. Check redistribution rights, include required copyright and license files, preserve any required NOTICE files and fulfill applicable source obligations. The current folders have incomplete license materials. This summary cannot replace those files.
