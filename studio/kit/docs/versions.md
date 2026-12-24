# Versions and builds

"GMod 12" is not one game. Garry's Mod got a new build every few weeks, and Lua functions were added all the time. The archive at archive.flatgrass.net numbers the builds v0, v1, v2 and so on. This kit uses the same numbers. Source for this whole page: [CL], see [sources.md](sources.md).

| Version | Builds | Dates | Engine |
|---|---|---|---|
| GMod 9 | no build numbers | 9.0 with the first Lua: 28 Oct 2005, 9.0.2: 6 Nov 2005, last public version 9.0.4 [G9WIKI] | a free mod for the first Source engine, Lua 5.0 |
| GMod 10 | v0 – v32 | 27 Nov 2006 – 6 Aug 2007 (v0–v5 are betas, v6 is the release of 30 Nov 2006) | older Source |
| GMod 11 | v33 – v82 | 16 Jan 2008 – 2 Jun 2010 | Source 2007 |
| GMod 12 | v83 – v142 | 21 Jun 2010 – Sep 2012 | Source 2009, Source MP from v108 |
| GMod 13 | v143 and later | 24 Oct 2012 | not covered by this kit |

`--target 10`, `11` and `12` in the checker mean the **last** build of that version (v32, v82, v142). If the person knows their exact build, use it: `--target v93`.

If nobody knows the build, write code that works on the **first** build of the version. Check it with `--target v4`, `v33` or `v83`. (Builds v0 to v3 cannot load Lua from add-ons.)

GMod 9 is a different world and has its own page: [gmod9.md](gmod9.md), `--target 9`. The rest of this page is about 10 to 12.

The changelogs do not date every function. For the others there are four function lists made inside the game, on v15, v33, v37 and v54. If a name is missing there, the checker gives a WARNING with the tag `LIST`. It does the same with the tag `GAME` for names that the files of v139 have, but those of v111 do not. For builds between two lists nobody can be sure.

## What arrived when

Use this table to see if a feature exists on a build. The full list with about 500 dated names is in `tools/data/old_api_names.json` under `since`, and names that a list does not have under `game_lists`. Search that file before you use a function you are not sure about.

| Build | Added |
|---|---|
| v4 | Add-ons may contain Lua |
| v9 | `loadstring` **removed** |
| v14 | `resource.AddFile`, `file.FindDir` |
| v15 | In entity scripts `self` is the entity itself. Before that it is a plain table and you must write `self.Entity`. Also `vgui.Register`, `umsg.Angle`, SQLite, `ScalePlayerDamage` |
| v17 | `CreateClientConVar` returns the ConVar |
| v18 | `hook.GetTable` |
| v25 | `surface.SetMaterial` |
| v26 | `ents.GetAll`, `SetModelScale( Vector )`, folder `lua/vgui/` runs by itself on clients |
| v28 | Lua 5.1.2, operators <code>&#124; & << >></code>, `LerpVector`, `LerpAngle`, `DynamicLight`, `util.SpriteTrail`, `IsFirstTimePredicted`, `SWEP:Equip`, `SWEP:OnDrop`, `SWEP:DrawWorldModel`, NPC functions, `SetRunSpeed`, `SetWalkSpeed` |
| v31 | `Panel:SetTooltip` |
| v39 | `table.Empty`, `PlayerFootstep`, `FlashlightIsOn`; `lua_reloadents` replaces `sent_reload` and `swep_reload` |
| v43 | `ents.FindInCone`, `SetPData` / `GetPData` |
| v50 | `PrecacheParticleSystem` |
| v55 | `IsBot`, `GetHostName` |
| v56 | `datastream` module, `util.TraceHull` |
| v59 | `table.Random`, `player.GetBots`, `player.GetHumans`, `game.CleanUpMap`, `Kick`, `Ban`, `GetFallDamage` |
| v65 | `ShouldDrawLocalPlayer`, `ShouldCollide` |
| v66 | `TakeDamageInfo`, damage type setters |
| v72 | Data table variables (`SetupDataTables`, `DTVar`), stencils, `mesh` and `physenv` libraries, `GetNextPrimaryFire`, `PostDrawOpaqueRenderables` |
| v76 | LuaJIT |
| v78 | `ParseParticleManifest`; `file.Read` reads only txt, lua and cfg files |
| v79 | Panel docking (`Dock`, `DockMargin`), `draw.RoundedBoxEx` |
| v81 | `gui.OpenURL`, `Weapon:GetHoldType` |
| v87 | `HTML:RunJavascript` |
| v89 | Linux dedicated server (file names become case sensitive there) |
| v90 | `surface.DrawCircle`, `surface.DrawTexturedRectUV` |
| v92 | Toybox |
| v100 | `string.NiceSize`, `math.Round` with decimals |
| v102 | keyword `continue`, `GetSaveTable` |
| v112 | `string.Split`, `PreDrawViewModel`, `PostDrawViewModel`; `file.Rename` **removed** |
| v112–v139 | without an exact build: `Entity:GetCollisionBounds`, `PhysObj:GetStress`, `table.KeysFromValue`, hold type `duel` [GAME v139] |
| v113 | hint messages move to the `notification` library |
| v117 | `PickupObject`, `PreDrawEffects`, `RenderOverride` |
| v123 | `file.Append`, `DropObject` |

## Other facts

- A script can ask for the version with the global number `VERSION`. It is Garry's own number, **not** the build number of this kit. What is known: add-ons for GMod 11 and 12 ask for at least 31, 34, 126, 129 or 131, and GMod 13 starts at 150. So `if ( VERSION >= 150 ) then` means GMod 13. It is better to ask for the thing itself: `if ( ent.SetWeaponHoldType ) then`. [WIRE]
- `utilx` is an old name of `util`. Both work up to GMod 12: `utilx.GetPlayerTrace( ply, ply:GetCursorAimVector() )`. [GAME v139, WIRE]
- v119 (18 Apr 2011) added extra copy protection. The archive says builds from v119 on do not start with today's Steam, and v118 is the last one before it.
- The archive also offers a stand-alone GMod 12. Its page does not say which build that is.
