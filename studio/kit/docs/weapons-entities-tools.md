# Weapons, entities and tools (GMod 10, 11 and 12)

Working versions of everything on this page are in `templates/`. Copy from there. What the single calls do is in [common-calls.md](common-calls.md), GMod 9 is in [gmod9.md](gmod9.md). Source tags are explained in [sources.md](sources.md).

## Weapon (SWEP)

`lua/weapons/<class name>/` with `init.lua`, `cl_init.lua` and `shared.lua`, or only `shared.lua`. [EX10]

- Spawn menu: `SWEP.Spawnable` (everyone) and `SWEP.AdminSpawnable` (admins). `Spawnable = true` is enough to show it to everyone, admins too. Admin-only weapon: `Spawnable = false`, `AdminSpawnable = true`. The server refuses it to everyone else. `AdminOnly` does nothing on a weapon. [EX10, GAME v111, GAME v139]
- Ammo tables: `SWEP.Primary` and `SWEP.Secondary` with `ClipSize`, `DefaultClip`, `Automatic`, `Ammo`. Always set all four. [EX10]
- View models are `v_...mdl`, world models are `w_...mdl`. [EX10] No `UseHands` and no `c_...mdl`. [unverified, from general knowledge of GMod 13]
- `self.Owner` is the player and `self.Weapon` is the weapon entity. Both work on every build. [EX10]
- Hold type: `self:SetWeaponHoldType( "pistol" )` in `SWEP:Initialize()`. From about v76 it must run on server **and** client. [W] Before that it may exist on the server only [unverified], so write `if ( self.SetWeaponHoldType ) then`. The name `SetHoldType` is GMod 13. [W]
- From the base weapon: `self:ShootBullet( damage, number, spread )`, `self:ShootEffects()`, `self:TakePrimaryAmmo( n )`, `self:CanPrimaryAttack()`. [W]
- Magazine and reloading: set `Primary.ClipSize`, `DefaultClip` and `Ammo`, and the base weapon reloads by itself. Delete the empty `SWEP:Reload` of the template. Example in [recipes.md](recipes.md).
- Create entities only inside `if ( SERVER ) then`. [EX10]
- Draw on the screen: `function SWEP:DrawHUD()` in `cl_init.lua`. It runs every frame while the player holds the weapon, so make fonts and colours outside of it. [W]

Hooks by build: `Equip`, `OnDrop`, `DrawWorldModel` v28, `GetTracerOrigin` v59, `FireAnimationEvent` v73, `DoImpactEffect` v96. [CL]

## Entity (SENT)

`lua/entities/<class name>/` with `init.lua` (server), `cl_init.lua` (client) and `shared.lua`. [EX10]

- `ENT.Type = "anim"` and `ENT.Base = "base_gmodentity"` for something you can touch. [EX10]
- **SpawnFunction is required** for the spawn menu. It gets `( ply, tr )` only. There is no third `ClassName` value, so write the class name yourself. (While the function runs, GMod 12 has a **global** variable `ClassName`. Older builds: not known.) Return the entity. [W, CODE12, GAME v111]
- For admins only: `ENT.Spawnable = false`, `ENT.AdminSpawnable = true`. This works on every build. GMod 12 entities also know `ENT.AdminOnly = true`, seen in the files of v111 and v139, but nobody knows since when. [EX10, GAME v111]

```lua
function ENT:SpawnFunction( ply, tr )
	if ( !tr.Hit ) then return end
	local ent = ents.Create( "my_entity" )
	ent:SetPos( tr.HitPos + tr.HitNormal * 16 )
	ent:Spawn()
	ent:Activate()
	return ent
end
```

- Physics in `ENT:Initialize()`: `SetModel`, `PhysicsInit( SOLID_VPHYSICS )`, `SetMoveType( MOVETYPE_VPHYSICS )`, `SetSolid( SOLID_VPHYSICS )`, then `phys:Wake()`. [EX10]
- Before v15 write `self.Entity:SetModel(...)`. From v15 `self:SetModel(...)` works too. `self.Entity` works on every build. [CL v15]
- Before v15 other scripts reach your functions with `ent:GetTable():MyFunction()`. From v15 `ent:MyFunction()` works. [CL v15]
- `ENT:Use( activator, caller )` repeats while the key is down, unless you call `SetUseType( SIMPLE_USE )`. [W]
- Colour: `ent:SetColor( r, g, b, a )`, and `local r, g, b, a = ent:GetColor()`. [W, L13]
- `ENT:PhysicsCollide( data, physobj )`: do as little as possible inside it. Move the work to `timer.Simple( 0, ... )`. [W]
- On a physics object the names are `phys:SetAngle( ang )` and `phys:GetAngle()`. [W]
- Text over an entity: `AddWorldTip( ent:EntIndex(), text, 0.5, ent:GetPos(), ent )` in `ENT:Draw()`. [W]

## Moving and turning things that exist already

- Position and angle: `ent:SetPos( pos )`, `ent:SetAngles( ang )`. Then wake it: `ent:GetPhysicsObject():Wake()`. [W]
- Turn around an axis: `ang:RotateAroundAxis( ent:GetForward(), 180 )` changes `ang` itself. Get `ang` first with `ent:GetAngles()`. [W]
- Freeze: `phys:EnableMotion( false )` and, in Sandbox, `ply:AddFrozenPhysicsObject( ent, phys )`. [W]
- Push: `phys:ApplyForceCenter( vector )`, or `phys:SetVelocity( vector )`. For players `ply:SetVelocity( vector )` **adds** to the speed they have. [W]

## Tool (STool)

One file: `lua/weapons/gmod_tool/stools/<mode>.lua`. The file name is the tool mode. [EX10]

```lua
TOOL.Category	= "Construction"
TOOL.Name		= "My Tool"
TOOL.Command	= nil
TOOL.ConfigName	= ""			-- empty = use BuildCPanel

TOOL.ClientConVar[ "force" ] = "500"	-- becomes the console variable <mode>_force
```

- `TOOL:LeftClick( trace )`, `RightClick`, `Reload`: return `true` to show the beam. They run on both sides, so do the work on the server. [EX10, HMODS]
- Settings: `self:GetClientNumber( "force" )` and `self:GetClientInfo( "name" )`. Player: `self:GetOwner()`. [EX10, HMODS]
- Panel: `function TOOL.BuildCPanel( panel )` (a dot, not a colon) with `panel:AddControl( "Slider", { ... } )`. The types are in the table below. [EX10, W]
- Text on the client: `language.Add( "Tool_<mode>_name", "..." )`, `Tool_<mode>_desc` and `Tool_<mode>_0`. The GMod 13 form is `tool.<mode>.name`. [W, HMODS]
- Tool screen: `function TOOL:DrawToolScreen( width, height )`, 256 x 256. Draw at once with `surface` and `draw`; the game has called `cam.Start2D()` for you. The game's files of v111 and v139 use it, earlier builds are not known. The old wiki calls it `RenderToolScreen`, but the game never calls that name on v111 or v139. Without it, the screen shows the name of the tool, which is fine for most tools. [GAME v111, GAME v139, W]
- `stools/<mode>.lua` goes to the players by itself: the Tool Gun calls `AddCSLuaFile` for each file. [GAME v139]

What `panel:AddControl( type, data )` understands on v139. Big or small letters do not matter. [GAME v139]

| Type | Data |
|---|---|
| `Slider` | `Label`, `Command`, `Min`, `Max`, `Type = "Float"` for 2 decimals, otherwise whole numbers |
| `CheckBox` | `Label`, `Command` |
| `TextBox` | `Label`, `Command` |
| `Label` | `Text` |
| `Button` | `Label`, `Command` |
| `Color` | `Red`, `Green`, `Blue`, `Alpha`: names of console variables |
| `Numpad` | `Label`, `Command`, and for a second key `Label2`, `Command2` |
| `ListBox` | `Label`, `Height`, `Options = { [ "text" ] = { mymode_size = "2" } }`. The game turns the texts into small letters |
| `ComboBox` | the same as `ListBox`. With `MenuButton = "1"` it becomes the list of presets: `Folder`, `Options`, `CVars` |
| `PropSelect`, `MatSelect`, `RopeMaterial` | pictures to choose a model or material from |
| `Header` | nothing. It is ignored on v139, so do not put important text only there |

`Command` is the full name of the console variable, `<mode>_<name>`.

## Undo, clean-up, limits (Sandbox only)

```lua
undo.Create( "My Thing" )
	undo.AddEntity( ent )
	undo.SetPlayer( ply )
undo.Finish()

ply:AddCleanup( "my_things", ent )		-- cleanup.Register( "my_things" ) first
ply:CheckLimit( "my_things" )			-- reads the server variable sbox_maxmy_things
ply:AddCount( "my_things", ent )
```

Text: `Undone_<name>`, `Cleanup_<name>`, `Cleaned_<name>`. [W, HMODS] Text for a reached limit: `SBoxLimit_<name>`. [GAME v139]

`CheckLimit` always says yes in single player, and when the variable is below 0. If the server has no variable `sbox_max<name>`, the limit is 0 and nobody can place anything, so create it with `CreateConVar`. [GAME v139]

Duplicator support: `duplicator.RegisterEntityClass( class, function, "Pos", "Ang", "field1", ... )`. [W] The Bounce Pad tool in `examples/` shows it.
