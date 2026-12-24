# GMod Studio Plus

This folder holds a program that makes add-ons for GMod 10, GMod 12 and GMod 13.

- To make or change an add-on, use the tools of the MCP server `gmod-studio-plus` and nothing else. Do not edit files in `projects/` by hand and do not change the program.
- Ask the user before `put_into_game` and `take_out_of_game`. Never copy files into a game folder yourself, and never start or close a game.
- If those tools are missing, tell the user to start the window once (`start_studio.bat` or `start_studio.sh`); it writes `.mcp.json`. Then a new session is needed.
- To work on the program itself, read `README.md` first. Every operation belongs in `studio/actions.py`, so that the window and the MCP server can both do it. Run all tests afterwards.
- `studio/kit/` is a copy of another project. Do not edit it; `tools/update_kit.py` renews it. Everything about GMod 13 is our own and belongs outside of it.
- Tests must never use a real game folder. `tests/test_games.py` shows how to make a pretend one.
