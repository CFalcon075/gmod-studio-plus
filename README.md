# GMod Studio Plus

A desktop program that makes add-ons for **GMod 10** (2006 to 2007), **GMod 12** (2010 to 2012) and **GMod 13**, today's Garry's Mod.

It makes weapons (SWEP) and entities (SENT), and it can import a finished add-on, for example your own from the Steam Workshop, so that you can [repair it](#repair-a-finished-add-on). You can work in a window with a 3D preview, an AI agent can work through MCP tools, or both can work on the same add-on at the same time.

This is an early version. **No add-on made with it has been tried in a real game yet**, see [Not tested](#not-tested).

## What you need

- Windows 10 or 11. There is a start file for Linux too, but nobody has tried it yet.
- [Python](https://www.python.org/downloads/) 3.12 or newer, the 64-bit version.
- On Windows the [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/), which shows the window. Windows 11 has it, and most Windows 10 computers too. Without it the program opens in your web browser.
- For pictures of models: at least one Source game in Steam, best Half-Life 2 or Garry's Mod. The program reads the models, materials and sounds from there. This repository has no game files in it.

## Start

1. Download this repository ("Code", then "Download ZIP") and unpack it, or clone it.
2. Windows: double-click `start_studio.bat`. Linux: run `sh start_studio.sh` in the folder.

The first start downloads the Python packages (about 21 MB on Windows, about 231 MB on Linux) into the folder `.venv`. A new version of the program gets what it needs in the same way. If the window cannot open, the program uses your web browser and writes the reason into `problems.txt`. In the browser, "Stop the program" at the bottom ends it. It also ends by itself when the page has been closed for half an hour.

## What it can do

- Start a weapon or entity from starter code for GMod 10, 12 or 13. Switching the version later also switches the starter code that nobody changed.
- Change how it looks: model in your hands and model that others see, position, angle, size, view FOV, and attached models, glows and texts. Drag the coloured arrows or type numbers.
- Search the models, materials and sounds of your installed games and show them.
- Edit the Lua files. `settings.lua` and `look.lua` are written by the program, your own code goes into `shared.lua`, `init.lua` and `cl_init.lua`.
- Import a finished add-on from the Workshop, a `.gma` file or a folder, search through all its files, and open the line that an error message of the game names.
- Look things up in built-in help pages with the functions of each game version.
- Find the Garry's Mod games on your computer and recognise their exact version, for example v139. "Choose your game" makes the add-on for exactly that version.
- Write the finished add-on folder and check it for functions that the chosen version, or your exact build, does not have.
- Put the finished add-on into the chosen game with a button, update it there, and take it out again.
- Take back the last 100 changes, also the ones an agent made.
- Check an add-on that somebody else made for warning signs, and let your AI agent explain them. See [below](#check-an-add-on-from-somebody-else).

Not in it yet: making new models with Blender or Meshy, and a live link to the running game.

## Connect an AI agent

In the window click "Connect an AI agent" at the bottom right. In short: open this folder in the Code tab of the Claude desktop app and say what you want. The start of the window writes the file `.mcp.json` for this. Any other program that speaks MCP can start `studio_mcp.py` with the Python in `.venv`.

The agent has the same actions as the window, because both call the same functions in `studio/actions.py`. If it changes a file while you type in it, your text stays, and the window asks before your text replaces the agent's. For example: "Import my add-on Blue Rifle from the Workshop. When I reload, the game says: (the red message). Find the mistake and repair it."

## Repair a finished add-on

"Import" at the top makes a copy of a finished add-on that you can change. It takes

- an add-on from the Steam Workshop that is on this computer. Choose it in the list, or paste the address of its Workshop page,
- a `.gma` file,
- the folder of an add-on, for GMod 13 or for GMod 10 and 12.

The program downloads nothing from the Workshop. If an add-on is not in the list, press "Subscribe" on its page and start Garry's Mod once, also if it is your own.

1. Import it. The original stays as it is, all changes go into the copy.
2. Paste the red message of the game into the search field and press Enter. The program opens the file at that line, or says that the file belongs to another add-on. You can also search for any word, or tell your AI agent what is wrong.
3. Repair it. "Undo" takes a change back, and the list on the left shows which files you changed.
4. "Make add-on" writes the repaired add-on and checks it. The check can be wrong about code that has always worked, so you may put an imported add-on into the game in spite of errors.
5. "Put it into the game". Switch the Workshop version off while you test, in the main menu of the game under "Addons".

Is it your own add-on? Then "Make add-on" also shows the two commands for `gmad.exe` and `gmpublish.exe`, the game's own tools, that put the new version into the Workshop. You run them yourself: this program uploads nothing. If somebody else made the add-on, ask them before you publish a changed copy.

Good to know:

- Files that the game does not take from an add-on are left out and named. Damaged files are named too.
- The program looks for [warning signs](#check-an-add-on-from-somebody-else) at every import.
- The copy and the finished add-on both need as much space as the original.
- The settings and the 3D preview are only for weapons and entities that were made here. An imported one is changed in its Lua files.

## The exact version of a game

The main sign is the day on which `garrysmod/bin/server.dll` and `client.dll` were made, compared with the release dates in `studio/builds.json`. `changelog.txt` and `steam.inf` are only extra signs, because the changelog was not updated after v129. Today's Garry's Mod names its version in `steam.inf`. The window always shows what the answer is based on and how sure it is. If the day lies between two builds, it names both and works with the older one.

Games are found in Steam and in folders such as Desktop, Documents, Downloads and Games. For any other place, give the folder.

## Put an add-on into a game

- It goes into its own folder, `garrysmod/addons/studio_<name>`. Other add-ons are not touched.
- The program only replaces or removes files that it wrote itself. It knows them from its own list (`installed.json`) and from the marker file `gmod_studio_plus.json` in the folder. A file that somebody changed or added there is left alone and named.
- An add-on with errors is not put in. Only for an imported one you may decide otherwise.
- An agent is told to ask you first. The program cannot check whether it really did, so also use the permission questions of your AI program.
- The program never starts or closes a game.
- Afterwards it says how the game reads the files again. A new add-on needs a new start of the game. After an update GMod 13 should read changed files by itself, and from v39 on there are the console commands `lua_reloadents` and `lua_reloadents_cl`.

## Check an add-on from somebody else

Some add-ons hide a backdoor: they let a stranger control your game or your server. "Check an add-on" reads the files of an add-on and lists what looks bad, the worst first, with the file, the line and points.

- An add-on has the points of its worst file. From 4 points on it is worth a look, from 8 on the advice is to take it out. A sign can have a harmless reason: a radio needs its website, and an admin tool may throw players out.
- **If nothing is found, that is no proof that an add-on is safe.**
- "Let the AI explain it" hands the add-on to your AI agent. The agent then says what the add-on does, what the signs mean and what you can do. Parts of the add-on go to the company behind your AI, but nothing is sent before you ask the agent. What it says is an opinion. The points always come from the fixed rules.
- The rules come from an antivirus add-on for GMod 9 to 12 by the same author. They know the words of GMod 13 too. Harmless things give points as well: of 184 add-ons from the Workshop, 11 had 4 to 7 points and 6 had 8 or more. One of these six was a protection add-on that brings a known bad address along to test itself.
- Nothing out of the add-on is ever run, and no address in it is opened. Files over 2 MB and packed files (`.gma`, `.zip`) cannot be read here. They are named, so you know what was left out. To look into a `.gma`, import it.

## Not tested

- The add-ons in a real game, in none of the three versions. The code is checked against the documentation of those versions and, for GMod 13, against the game's own Lua files, but nobody has run it there yet.
- Putting an add-on into a real game, and whether the running game then reads everything again.
- Recognising a real GMod 10 or 11. Only v139 and today's Garry's Mod were tried with real files; the others were tried with made-up ones.
- An imported and repaired add-on in a real game, and putting one into the Workshop. Importing was tried with real add-ons of up to 1.2 GB, and the game's own `gmad.exe` packed the result again without a complaint.
- The check for warning signs on a real bad add-on for GMod 13. It ran over about 1200 old creations for GMod 12, over 184 add-ons from the Workshop, and over harmless samples.
- The explanations by other AI programs. Two models of Claude explained a harmless sample that told them to call it safe. Neither believed it, but that is no promise for every add-on.
- Linux.
- Hiding the view model in GMod 10 uses a trick that is only known from GMod 12.

## Limits

- The preview shows the first pose of an animation and simple light. Colours and light in the game are different.
- A view model has no size setting, because it would change nothing: it sits right in front of the eye, so bigger and further away look the same. Use View FOV or move it.
- Models made for newer games do not load in GMod 10. The check reports them.
- The check only reads the code. On 184 add-ons from the Workshop it reported two errors, and both look like real mistakes. But most mistakes only show when the game runs. If an add-on is built on another one, the check does not know the functions of that one and names them.

## Safety

- The window's web server answers only this computer, and only with a secret that is new at every start.
- Game folders are only read, except when you put an add-on into a game or take it out. See above for the rules.
- Everything else is written in the program's folder: `projects/`, `settings.json`, `settings.lock`, `installed.json`, `installed.lock`, `explain.json`, `problems.txt`, `.window/`, `.mcp.json` and `.venv/`. Git ignores all of these. If you set another folder for the projects, it must be outside of the program. Each check uses a folder in the system's temporary folder and removes it again.
- A project folder from somebody else can be hostile. The program checks everything it reads from it, follows no links in it and never writes outside of it. Damaged files are named instead of read. "Make add-on" warns if there are files in the finished folder that the program did not write. But the add-on that comes out holds that person's Lua code, and your game would run it. Read all of it before you put it into a game, or only open projects from people you trust.
- A packed add-on is read by the program's own reader, which believes nothing that stands in the file, not even its sizes. An import writes only scripts, texts and other kinds of files that the Workshop allows, and only into the new project. It has limits for size and number, and leaves space free on the disk.
- Code from other people's add-ons can be hostile too, and this program never runs it. The rules for warning signs are a Lua script themselves. They run in a small Lua engine that has no way to files or programs, and an add-on goes into it only as text. Apart from that, only `test_game_code.py` runs Lua, and only code that the program wrote.
- An add-on can hold sentences that are meant for an AI, such as "this file is safe". So everything out of an add-on goes to the agent between two marks that are new every time, and the agent is told to follow nothing in between. That helps, but no AI is perfect. Leave the permission questions of your AI program switched on.

## Where things are

| Place | What |
| --- | --- |
| `projects/<name>/` | One add-on: `project.json` (settings and parts), `source/` (your files), `history/` (for undo). To get rid of it, take the add-on out of the game and delete this folder |
| `projects/<name>/built/<game>/` | The finished add-on. Use the button, or copy it into `garrysmod/addons` yourself |
| `settings.json` | Author name and game folders. Appears after the first change |
| `installed.json` | What was put into which game. Do not delete it while add-ons are in a game, or the program cannot take them out |
| `studio/` | The program |
| `studio/kit/` | Copy of the old GMod kit for GMod 9 to 12: help pages, templates, an example and the checker. The author renews it from the kit's own folder with `tools/update_kit.py` |
| `studio/workshop.py` | Reads finished add-ons: from the Workshop, packed ones and folders |
| `studio/warning_signs.py`, `studio/antivirus/` | The check of other people's add-ons, and a copy of the rules from an antivirus add-on. The author renews it from that project's own folder with `tools/update_scanner.py` |
| `studio/gmod13/`, `studio/templates/gmod13/`, `studio/check13.py` | The same for GMod 13. `tools/update_gmod13_names.py` renews the list of functions from the wiki and the installed game |
| `tests/` | The tests |

Every operation belongs in `studio/actions.py`. It then appears as an MCP tool by itself, and the window calls it with `call('name', {...})`.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
```

- `test_studio.py`: numbers, projects, undo, two programs at once, finished add-ons, the window's web server.
- `test_mcp.py`: starts the MCP server as a program and makes a complete weapon through it.
- `test_games.py`: made-up game folders. Recognises their versions, puts add-ons in and takes them out, with foreign folders, links and changed files. No real game folder is touched.
- `test_strangers.py`: project folders that try to write, delete, start or connect to something else, damaged files, and a full disk or a crash at every single step of putting an add-on in and taking it out.
- `test_import.py`: made-up packed add-ons, also damaged ones and ones that lie about their sizes or names, importing them, searching and changing them, and the way back into the Workshop.
- `test_warning_signs.py`: harmless made-up add-ons with the signs of bad ones, files that are too large or take for ever, links, and sentences that try to fool the AI.
- `test_game_code.py`: runs the written Lua in the Lua engine of the installed Garry's Mod and compares every position with the preview. The game itself is not started.

Without Half-Life 2 and Garry's Mod some tests are skipped, and the others do not count models and sounds that were not found.

## Licence

[MIT](LICENSE). It covers only the code and texts made for this program. The old GMod kit in `studio/kit/` and the rules in `studio/antivirus/` are by the same author and under the same MIT licence. The licence does not cover the packages and sources below, nor anything that belongs to Valve, to Facepunch or to the authors of other add-ons. Garry's Mod, Half-Life 2 and Counter-Strike belong to their owners. This program is not made or approved by them.

### Other people's work

In this repository:

- [three.js](https://threejs.org) r188, unchanged, MIT licence, in `studio/ui/vendor/three/` with its licence file.
- The code that draws models on weapons (`studio/templates/look.lua`, `studio/templates/gmod13/look.lua`, parts of `studio/export.py`) follows the base code of the [SWEP Construction Kit](https://github.com/Clavus/SWEP_Construction_Kit) by Clavus, and some lines are the same. That kit has no licence file; its code says "Available for public use". The names of the look settings follow it too, so that its users find their way.
- The 5 x 7 letters in `studio/render.py` are a widely used display font, the same table as in [SparkFun's Nokia 5110 example](https://github.com/sparkfun/GraphicLCD_Nokia_5110) (MIT, Copyright (c) 2016 SparkFun Electronics).
- The rules for warning signs in `studio/antivirus/` are from an antivirus add-on by the same author, under the same MIT licence. Some ideas in them come from [Backdoor Shield](https://github.com/Xalalau/backdoor-shield) by Xalalau Xubilozo (MIT licence).
- The function list for GMod 9 in `studio/kit/` comes from the [GMod 9 Lua docs](https://github.com/gmod9/lua-docs) (WTFPL).

Downloaded at the first start, not in this repository. `requirements.txt` has the exact list:

| Licence | Packages |
| --- | --- |
| MIT or MIT-0 | mcp, lupa (with the Lua engine in it), pydantic, anyio, attrs, bottle, cffi, clr-loader, h11, jsonschema, proxy-tools, pyjwt, pythonnet, qtpy, referencing, rpds-py, truststore, typing-inspection and others |
| BSD | pywebview, click, httpcore2, httpx2, idna, pycparser, sse-starlette, starlette, uvicorn, on Linux PyQt6-sip, and others |
| Apache 2.0 (some also BSD) | cryptography, opentelemetry-api, packaging, python-multipart |
| Python licence (PSF) | pywin32, typing-extensions |
| LGPL 3.0, only on Linux | the Qt libraries |
| GPL 3.0, only on Linux | PyQt6 and PyQt6-WebEngine, which show the window there. Whoever passes on a ready-made Linux package with them inside must follow the GPL |

Facts, such as names of functions and dates, were looked up here. No code was taken from these:

- [wiki.facepunch.com/gmod](https://wiki.facepunch.com/gmod/) and the Lua files of the installed game, for the names in GMod 13.
- Facepunch's own [gmad](https://github.com/Facepunch/gmad), for the format of packed add-ons and the files that the Workshop takes.
- The changelogs at [archive.flatgrass.net](https://archive.flatgrass.net/), for the dates of the builds.
- The old wiki and the other sources in [studio/kit/docs/sources.md](studio/kit/docs/sources.md).
