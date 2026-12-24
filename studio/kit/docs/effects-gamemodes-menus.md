# Effects, gamemodes and menus (GMod 10, 11 and 12)

Source tags are explained in [sources.md](sources.md).

## Effects

`lua/effects/<name>/init.lua`, always a folder. [W]

```lua
function EFFECT:Init( data )	-- data:GetOrigin(), GetNormal(), GetStart(), GetScale(), GetEntity() ...
end
function EFFECT:Think()		-- return false when it is finished
	return false
end
function EFFECT:Render()
end
```

Start it with `local fx = EffectData()`, `fx:SetOrigin( pos )`, `util.Effect( "name", fx )`. [EX10]

- On effect data the names are `SetAngle` and `GetAngle`, without the s. [W] `SetColor`, `SetFlags` and similar came in v123. [CL]
- Particles: `local e = ParticleEmitter( pos )`, `e:Add( material, pos )`, `e:Finish()`. [W] `SetGravity`, `SetCollideCallback` and similar came in v26. [CL]
- Particle files (`.pcf`): `PrecacheParticleSystem` from v50, `ParseParticleManifest` from v78. [CL] `game.AddParticles` is GMod 13. [L13]

## Gamemodes

```
gamemodes/<name>/
  info.txt                 required, starts with "Gamemode"
  gamemode/init.lua        server: AddCSLuaFile + include
  gamemode/cl_init.lua     client: include( "shared.lua" )
  gamemode/shared.lua      GM.Name, GM.Author, DeriveGamemode( "sandbox" ), teams
  entities/weapons/  entities/entities/  entities/effects/
  content/                 models, materials, sound
```

[W] GMod 13 uses `<name>.txt` instead of `info.txt`. [N13]

```
"Gamemode"
{
	"name"			"My Gamemode"
	"version"		"1.0"
	"author_name"	"Me"
	"info"			"One line about it."
	"hide"			"0"
}
```

Damage hook: `GM:EntityTakeDamage( ent, inflictor, attacker, amount, dmginfo )`. GMod 13 has only `( ent, dmginfo )`. [W, CODE12]

## Menus (Derma / VGUI)

- Fonts: `surface.CreateFont( "Arial", 24, 700, true, false, "MyFont" )` = font, size, weight, smooth edges, additive, new name. Then optional: shadow, outline, blur. [W]
- Text on the screen, in a `HUDPaint` hook: `draw.SimpleText( text, font, x, y, color, 1, 1 )`. The last two are the alignment. Across: 0 left, 1 centre, 2 right. Down: 3 top, 1 centre, 4 bottom. The names are `TEXT_ALIGN_LEFT`, `TEXT_ALIGN_CENTER` and so on, but an early changelog fixes wrong values in them, so the numbers are safer on GMod 10. [W, CL]
- Fonts that already exist in 10–12: `Default`, `DefaultSmall`, `ScoreboardText`, `MenuLarge`, `TargetID`, `ChatFont`. [W]
- `PANEL:Paint()` gets no size. Use `self:GetWide()` and `self:GetTall()`. [W]
- Drop-down menu: `DMultiChoice`. The old `DComboBox` is a **list box**. [W, N13]
- `Dock`, `DockMargin`, `DockPadding` only from v79. Before that use `SetPos` and `SetSize`. [CL v79]
- Pictures: no PNG. Use `.vmt`/`.vtf`: `surface.SetTexture( surface.GetTextureID( "path" ) )`, or `surface.SetMaterial` from v25. [W, CL v25]
- Web page panel: `vgui.Create( "HTML" )`, not `DHTML`. [L13]
- `Show()`, `Hide()` and `GetChildren()` do not exist for panels. Use `SetVisible( true )` and keep your own list of children. [L13]

Panels documented for old versions [W]: DAlphaBar, DBevel, DButton, DCheckBox, DCheckBoxLabel, DCollapsibleCategory, DColorCircle, DColorCube, DColorMixer, DColumnSheet, DComboBox, DForm, DFrame, DGrid, DHorizontalDivider, DHorizontalScroller, DImage, DImageButton, DLabel, DListView, DMenu, DModelPanel, DModelSelect, DMultiChoice, DNumberWang, DNumSlider, DPanel, DPanelList, DProgressBar, DPropertySheet, DScrollPanel, DSlider, DSysButton, DTextEntry, DTinyButton, DTooltip, DTree, DVerticalDivider, HTML, RichText, SpawnIcon.
