# Sources

Every rule in this kit has a tag that says where it comes from. **Nothing was tried in a running old GMod.** All facts come from reading.

## How well each version is covered

| Version | Sources | How sure |
|---|---|---|
| GMod 9 | The game's own 104 Lua files and mod folders, two function references that agree, more than 100 other real scripts, the official wiki of 2005–2006 | **Good**, also for packing: six complete `ModInfo.txt` files were read, five of them from the game itself |
| GMod 10 | Dated changelogs, a function list from v15, tutorials by the game's authors, the old wiki | **Good from v15 on.** v4 to v14 is a guess from v15 and the changelogs |
| GMod 11 | Dated changelogs, function lists from v33, v37 and v54, the old wiki | **Good** |
| GMod 12 | The game's own files of v111 and v139, dated changelogs, a function list from v99, the old wiki, 1,210 Toybox scripts | **Best** |

## Tags for GMod 10 to 12

| Tag | Source | How far to trust it |
|---|---|---|
| CL vN | Changelogs of all builds at https://archive.flatgrass.net/ | Best source for "since when". Dated, written at the time |
| LIST vN | Function lists that a script wrote out inside the game, see below | Best source for "exists on this build" |
| W | The old GMod Wiki, archived: https://maurits.tv/data/garrysmod/wiki/wiki.garrysmod.com/ | Good, but pages have no build number. It was saved during the GMod 13 beta, so a few new names had to be sorted out. For "does not exist" the tag means: not in the old wiki's lists |
| W07 | Older copies of the same wiki, 2007 to 2011: https://web.archive.org/web/2007*/http://www.garrysmod.com/wiki/* | Each copy has a date, so it can prove "already in 2007" |
| EX10 | Tutorials from the first weeks of GMod 10 on that wiki: "Garry's Example SWEP" (29 Nov 2006), "Ricky's Example SENT" (1 Dec 2006), "Basic STOOL" (16 Jan 2007) | Very good for GMod 10 |
| GAME | The game's own `weapon_base`, Tool Gun and control panel scripts, shown on LuaBin in 2010: https://web.archive.org/web/20100724064320/http://luabin.foszor.com:80/code/gamemodes/base/entities/weapons/weapon_base/shared.lua | Very good for GMod 12. Only read, nothing copied |
| GAME v111, GAME v139 | The Lua files and function names of two GMod 12 builds: v111 (built 18 December 2010) and v139 (built 26 July 2012). Only read, never started, nothing copied | The best source for these two builds. For builds between them it is a good guess |
| SDK | Valve's published Source code, https://github.com/ValveSoftware/source-sdk-2013 (commit 20709ee, read on 23 December 2026) | Shows how the engine works that GMod is built on. It is newer than GMod 10 to 12, and Garry may have changed things. Not tried in a game |
| TOYBOX | Counts from 1,210 real GMod 12 Toybox scripts | Shows what authors wrote, not that it worked. No scripts are in this kit |
| CODE12 | 51 of these scripts, read one by one on cl0udb0x.com | Same |
| HMODS | Real 2012 add-ons: https://github.com/Hurricaaane/gmod-hmods-legacy | Same. No licence, so nothing was copied |
| WIRE | Wiremod, February 2007 to September 2012: https://github.com/drhax9908/wiremod-svn-archive and the tag `gm12-final` of https://github.com/wiremod/wire. Licence GPLv3 | Very good for what worked in an add-on that everybody used. Only read, nothing copied |
| L13 | "GMod 13 Complete Change List" (Oct 2012): https://german-hoeffner.net/archive/garrysmod/misc/GMod13CompleteChangeList.pdf and the beta news on gmod.facepunch.com | Very good for "new in 13" and "removed in 13" |
| N13 | "Updating Scripts From GMod 12 to GMod 13", official wiki, saved copy: https://web.archive.org/web/20240229095349/https://wiki.facepunch.com/gmod/Updating_Scripts_From_GMod_12_to_GMod_13 | Good, but many table cells are empty in the saved copy |
| F13 | Today's GMod 13 wiki, https://wiki.facepunch.com/gmod/, read through Context7 on 23 December 2026 | Good for the GMod 13 side only |
| unverified | No source found, or sources disagree | Avoid it, or test it in the game first |

### The function lists

| List | Where | Holds |
|---|---|---|
| v15 | Wiki pages "Server Function Dump" and "Client Function Dump", edited 18 January 2007, the day v15 came out: https://web.archive.org/web/20070303/http://www.garrysmod.com/wiki/?title=Server_Function_Dump | 1,025 library functions and object methods |
| v33 | The same pages, edited 16 January 2008, the day v33 came out: https://web.archive.org/web/20080801083749/http://wiki.garrysmod.com:80/wiki/?title=Server_Function_Dump | 1,396, and the menu controls |
| v37, v54, v72, v75, v99 | Keyword lists with dates from January 2008 to September 2010: https://github.com/kylefleming/npp-gmod-lua | Also global functions. Modules such as `datastream` can be missing. The builds were worked out from the dates |

**They agree with the changelogs.** Of about 500 names with a changelog entry, not one stands in a list that is older than its entry.

### Compared with the real game files

The lists and rules of this kit were compared with the files of v111 and v139:

- 429 names are dated v111 or earlier in the changelogs. All but one are in the files of v111. The one is a spelling mistake in the changelog of v73: `Entity:MarkShadowDirty` is really `MarkShadowAsDirty`.
- Every name dated v112 to v139 is in the files of v139.
- 19 names without a date are in v139, but not in v111. The checker warns about them below v139, see `game_lists` in `tools/data/old_api_names.json`.
- A few names from old lists or the wiki are in neither build, for example `game.GetTimeScale` and `render.ReadPixels`. The checker warns about them from v111 on.
- The checker read all 562 Lua files that belong to the game and its gamemodes on v139: no ERROR and 17 WARNINGs. One of them is a real mistake in the game: TTT uses `ACT_GMOD_CHEER`, which v139 does not have. Before this comparison it was 12 and 388. Those were false alarms and are corrected.

### The constants

`tools/data/old_constants.json` was put together from these sources:

- **12**: the table inside the server file of v139 from which the game sets up its constants for Lua, and the Lua files in `lua/includes`. [GAME v139]
- **10**: the wiki pages "Activity" (1,110 names) and "Enumeration", both last changed on 4 December 2006: https://web.archive.org/web/20070308193224/http://www.garrysmod.com:80/wiki/?title=Activity. Also a few other wiki pages from before v33, and the tutorials. [W07, EX10]
- **11**: wiki pages last changed between v33 and v83, for example `SetUseType` and `CreateConVar`. [W07]
- **9**: GMod 9's own list. [G9LUA]
- The client file of v139 is packed and could not be read. Names that only the client has come from the wiki and the changelogs, and some may be missing.

The checker found 24 unknown constants in 1,213 Toybox scripts. All of them are mistakes in those scripts.

## Tags for GMod 9

| Tag | Source | How far to trust it |
|---|---|---|
| G9DOC | https://gmod9.github.io/lua-docs (https://github.com/gmod9/lua-docs, licence WTFPL) | Good. All 262 functions that start with `_` are also in G9WIKI |
| G9WIKI | The official wiki of 2005–2006, gmwiki.garry.tv, for example https://web.archive.org/web/20061215201638/http://gmwiki.garry.tv/index.php/Lua. A newer copy: https://github.com/programmer1o1/GMod9-Lua-Docs | Good, written at the time by players and the author |
| G9LUA | GMod 9's own files. All Lua files of the 9.0.4b server and the mod folders that come with the game, read one by one through the file lists of https://archive.org/details/garrys-mod-9 and https://archive.org/details/half-life-2-mods_202205. The helper files also stand at https://github.com/razzle64/gmod9-includes | Very good. No licence, so only facts were taken |
| G9CODE | Real GMod 9 scripts: two versions of Zombie Survival (https://github.com/MOHAA2002/zombiesurvival-v4.5p-2007-fix and the v4.2 one next to it), https://github.com/Brainles5/Gmod9-Climbable-CSS-ladders, three scripts shown on https://gm9.frag-net.com, the roleplay gamemode UCRPM, a weapon pack, a content pack, and 82 files of a big server (NoXiousNet) | Shows what people really used. Nothing copied |
| GMDE | German forum of the time: https://gmod.de/archive. If it does not answer, there is a saved copy: https://web.archive.org/web/20100205042826/http://gmod.de:80/archive/index.php | Good for how things were installed |
| L50, L51 | The Lua manuals: https://www.lua.org/manual/5.0/ and https://www.lua.org/manual/5.1/ | Certain |

218 of the 267 GMod 9 functions were seen in real scripts. The "Seen" column in [gmod9-functions.md](gmod9-functions.md) shows which.

The checker read 212 real GMod 9 files: 104 of the game itself, 24 of UCRPM, 2 of the weapon pack and 82 of NoXiousNet. It knew every function that really exists. It gave 13 errors for the game's own files, all because an add-on must not replace them, none for UCRPM and the weapon pack, and 5 for NoXiousNet. Three of those 5 are mistakes in the scripts, such as `math.Clamp`, and two are replaced game files.

## Is the wiki on maurits.tv complete?

It has 2,270 pages. It was compared with the function lists above, with the changelogs, and with the Toybox scripts.

| Version | Named somewhere on the wiki | Has a page of its own | What is missing |
|---|---|---|---|
| GMod 9 | almost nothing | 2 of 297 | The whole version. Use the GMod 9 sources above |
| GMod 10 (v15) | 1,010 of 1,025 (98%) | 88% | Old things that later went away: `duplicator.MakeProp`, `vehicles.AddVehicle`, `Player:SetDeathTime` |
| GMod 11 (v33) | 1,393 of 1,396 (99%) | 85% | `constraint.ForgetConstraints`, `avi.GrabFrame`, `Player:SetClientsideVehicle` |
| GMod 12 (v99) | libraries 668 of 671, methods 1,306 of 1,337, global functions 229 of 259 | 85%, 58%, 82% | `RandomPairs`, `MatrixFromAngle`, `ParseParticleManifest`, the `Make...` functions of the Sandbox tools, some menu functions |
| GMod 12 (v100 – v142) | 87 of the 95 new names in the changelogs | | `string.Split`, `ents.GetMapCreatedEntity`, `GM:CalcViewModelView`, `Panel:SelectNone` and others |

So the wiki is nearly complete for **names** on GMod 10 to 12. It is weaker where it matters in daily work:

- Pages do not say since which build something exists.
- Real scripts often use things that it does not explain: `IsValid( ent )` (92 scripts), the fire settings for NPCs `SetNPCMinBurst`, `SetNPCMaxBurst` and `SetNPCFireRate` (105), `GetTracerShootPos` (19), `AngleRand` (8). All of them are in the game's files of v111.
- At least one hook has a name there that GMod 12 never calls: `TOOL:RenderToolScreen`. The game calls `DrawToolScreen`.
- About 60 function pages are on the Wayback Machine but not in this copy. Those that were opened hold nothing new, except the list of hold types from 2007.

All missing names that could be proven are in the lists in `tools/data/`.

## The best places with real old code

**No licence means: read it and learn from it, but do not copy it into your add-on.** GPLv3 code may be copied, but then the whole add-on must be GPLv3 too. "Files can be read one by one" means that archive.org shows the list of a zip file when you put a `/` after its address.

### GMod 9

| Place | Good for | Licence |
|---|---|---|
| The game's own Lua files, version 9.0.4b: https://archive.org/details/garrys-mod-9 (the zip of the server). Files can be read one by one | **Look here first.** `lua/weapons/base.lua`, the Counter-Strike weapons, ten gamemodes, and the list of events in `Lua_Help.html` | None stated |
| NoXiousNet, a big server of 2005 to 2007: https://archive.org/details/gmod-9-noxious. Files can be read one by one | 207 Lua files: large gamemodes, weapons, menus, saving. Some file names are rude, and its own helper classes contain mistakes | None stated |
| UCRPM 1.05, a roleplay gamemode of 2006: https://archive.org/details/gmod9-ucrpm | A gamemode in several files, with jobs, money and weapons | None stated |
| Doom 3 and Quake 4 shotguns: https://archive.org/details/d3_q4_weapons | Weapons with own models, reloading and the weapon menu | Ask the author first |
| Hidden content pack: https://archive.org/details/hidden-content-gmod-9 | A tidy content pack without Lua: `ModInfo.txt` and the prop menus | Belongs to its authors |
| PropProtector: https://web.archive.org/web/20250308075134/https://gm9.frag-net.com/Archive/lua/zzpropprotector.lua | A server script with chat commands and owners of props | May be used again when the authors are named |
| GMod 9.1 Gold Beta, December 2005: https://archive.org/details/Garrys_Mod_9_1_Gold_Beta | How GMod 9 turned into 10. It was never finished, so do not write add-ons for it | None stated |

### GMod 10 to 12

| Place | Good for | Licence |
|---|---|---|
| Wiremod from its first day, 4 February 2007, to 8 April 2009: https://github.com/drhax9908/wiremod-svn-archive | Entities and tools of GMod 10 and 11. The date of a change tells you which build it was written for | GPLv3 |
| Wiremod's own store up to 2012: https://svn.code.sf.net/p/wiremod/code/ | Also the time between April and October 2009, which GitHub does not have | GPLv3 |
| The last Wiremod for GMod 12: https://github.com/wiremod/wire/tree/gm12-final (1 September 2012) | 536 Lua files that ran on GMod 12. The commits after it show, one by one, what GMod 13 changed. Never look at the newest version: that is GMod 13 | GPLv3 |
| Advanced Duplicator, also with a tag `gm12-final`: https://github.com/wiremod/advduplicator | Copying, saving and pasting | GPLv3 |
| Stargate pack 1.9 of February 2008: https://archive.org/details/stargate-complete. Files can be read one by one | 159 Lua files with many comments: large entities, effects, sounds. For GMod 10 and 11 | GPLv3. The readme asks not to upload the pack again |
| PCMod Beta 13 of September 2008: https://archive.org/details/readme_20240314. Not packed, so files can be read one by one | 52 Lua files: computers with screens that players use | None stated |
| Garry Theft Auto: https://archive.org/details/gmod_gta_09_gamemode | A complete Fretta gamemode | None stated |
| T-Rex NPC: https://archive.org/details/t-rex-snpc-v-1.1 | A complete scripted NPC. It needs another add-on, SLVBase | None stated |
| ULX and ULib: https://web.archive.org/web/20070520121801/http://ulyssesmod.net:80/archive/ulx/. A single file to read: https://web.archive.org/web/20101223052324/http://ulyssesmod.net:80/ulx/trunk/lua/ulx/lib.lua | The same admin mod for GMod 9 and for GMod 10 to 12, so you see how its authors rewrote it. The zip files were not opened for this kit | Not clear |

### Places to browse by hand

- https://gmods.org – a read-only copy of garrysmod.org with old add-ons. It refuses automatic tools. **AI agents must not open it, its file host, or a way around the check.** People can.
- https://gm9.frag-net.com – files for GMod 9. No file package was downloaded from it.
- https://web.archive.org – look for `gmwiki.garry.tv` (GMod 9), `wiki.garrysmod.com` (10 to 12), `forums.facepunchstudios.com`.

Not used on purpose: lists made after January 2012, because they mix in names of the GMod 13 beta. The cloudbox13 project (AGPL-3.0) was read for facts about what changed in 13. No code was copied from it.

Context7 has the GMod 13 wiki and Lua itself. It has **no library for GMod 9, 10, 11 or 12**, so its normal answers are GMod 13 answers.

## Open questions

- Which lines of `ModInfo.txt` GMod 9 really needs. All six files that were read have `name`, `version`, `author_name` and `icon`.
- The 49 GMod 9 functions without a mark in the "Seen" column: no real script was found that uses them.
- In which build between v38 and v54 the global `IsValid` first appeared.
- Since which build `ENT.AdminOnly` and `TOOL:DrawToolScreen` work. They are in v111.
- What `file.CreateDir` can do after v56. The changelog calls it redundant, but v111 and v139 still have it.
- If one-file weapons (`lua/weapons/x.lua`) work before GMod 13.
- If files in `lua/autorun/client/` reach players without `AddCSLuaFile`.
- Which build the stand-alone GMod 12 from the archive is.

Got an answer by trying it in the game? Write it here with the build number, and change the rule in `tools/data/api_rules.json`.
