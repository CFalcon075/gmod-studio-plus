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
- The muzzle: `local vm = self.Owner:GetViewModel()`, then `vm:GetAttachment( vm:LookupAttachment( "muzzle" ) ).Pos`. The game has already moved this place to where the normal camera sees the muzzle, because the weapon in the hands is drawn with a field of view of its own. So it is right for beams and effects in the world. Inside `SWEP:ViewModelDrawn()` it is wrong: a sprite there sits beside the gun. Take a bone there instead: `vm:GetBonePosition( vm:LookupBone( "name" ) )`. Names of attachments and bones are different in every model. [SDK, not tried in a game]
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
- A player who stands inside the box of something solid cannot move at all, except with noclip. So do not give an NPC a wider box with `SetCollisionBounds` to make it easier to hit, and do not make a thing solid while a player stands in it. [SDK, not tried in a game]
- Text over an entity: `AddWorldTip( ent:EntIndex(), text, 0.5, ent:GetPos(), ent )` in `ENT:Draw()`. [W]

## Scripted NPC (SNPC)

The same three files, with another type. Without anything else it walks around by itself. [GAME v139]

```lua
-- shared.lua
ENT.Base = "base_ai"
ENT.Type = "ai"

-- init.lua, after AddCSLuaFile and include
local look = ai_schedule.New( "MyMod look" )			-- a list of tasks, done one after the other
look:EngTask( "TASK_GET_PATH_TO_RANDOM_NODE", 256 )		-- a task of the game
look:EngTask( "TASK_WALK_PATH", 0 )
look:EngTask( "TASK_WAIT_FOR_MOVEMENT", 0 )
look:AddTask( "Greet", 200 )							-- a task of your own: TaskStart_Greet, Task_Greet

function ENT:Initialize()
	self.Entity:SetModel( "models/Kleiner.mdl" )
	self.Entity:SetHullType( HULL_HUMAN )
	self.Entity:SetHullSizeNormal()
	self.Entity:SetSolid( SOLID_BBOX )
	self.Entity:SetMoveType( MOVETYPE_STEP )
	self.Entity:CapabilitiesAdd( CAP_MOVE_GROUND | CAP_OPEN_DOORS | CAP_ANIMATEDFACE )
	self.Entity:SetHealth( 50 )
end

function ENT:SelectSchedule()							-- called when there is nothing to do
	self:StartSchedule( look )
end

function ENT:TaskStart_Greet( distance )				-- once
	self:TaskComplete()
end

function ENT:Task_Greet( distance )						-- again and again until TaskComplete
end
```

- `self:SetSchedule( SCHED_IDLE_WANDER )` starts a schedule of the game instead of your own. The names begin with `SCHED_`, see `tools/data/old_constants.json`. [GAME v139]
- The base does nothing with damage, so the NPC does not die by itself. In `ENT:OnTakeDamage( dmginfo )` take `dmginfo:GetDamage()` off its health, and remove it at 0. [GAME v139]
- The functions for NPCs came with v28. [CL] `ai_schedule` is in the list of v15, but the names of its tasks were only seen in files of v139 and in real NPCs from 2010. [LIST, GAME v139]
- The map needs an AI node graph for walking. Without one the NPC stands still. [unverified, from general knowledge]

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

A tool that only **changes** things (colour, size, weight) stores its change on the entity, and the duplicator does it again on the copy: [GAME v139, WIRE; not in the list of v15]

```lua
local function SetPower( ply, ent, data )
	ent.MyModPower = data.power
	duplicator.StoreEntityModifier( ent, "mymod_power", data )
end
duplicator.RegisterEntityModifier( "mymod_power", SetPower )

SetPower( ply, trace.Entity, { power = 5 } )			-- in TOOL:LeftClick, on the server
```

An entity can also do it itself: `ENT:PreEntityCopy()` runs before it is copied, `ENT:PostEntityPaste( ply, ent, created )` on the copy. `created` is a table from old entity numbers to new entities. [GAME v139, WIRE]

## Keys for things that players build (Sandbox only)

With the `Numpad` control the player picks a key. The server then ties it to your thing: [GAME v139, WIRE]

```lua
numpad.Register( "MyMod_On", function( ply, ent )
	if ( !ent:IsValid() ) then return false end			-- false = forget this key
	ent:TurnOn()										-- a function of your entity
end )

numpad.OnDown( ply, self:GetClientNumber( "key" ), "MyMod_On", ent )
numpad.OnUp( ply, self:GetClientNumber( "key" ), "MyMod_Off", ent )
```

Everything after the name is handed to the function. To press a key from a script: `numpad.Activate( ply, nil, { key } )`, and `numpad.Deactivate` with the same values. GMod 13 has `numpad.Activate( ply, key )`. [GAME v139, WIRE]

## Entries in the spawn menu without a new entity

Put these into a file in `lua/autorun/` that also sends itself with `AddCSLuaFile`: both sides need them. [GAME v139]

```lua
list.Set( "NPC", "mymod_guard", {
	Name = "Guard", Class = "npc_combine_s", Category = "My Mod",
	Model = "models/Combine_Super_Soldier.mdl", KeyValues = { SquadName = "guards" },
} )
list.Set( "Vehicles", "mymod_jeep", {
	Name = "My Jeep", Class = "prop_vehicle_jeep_old", Category = "My Mod", Author = "Me", Information = "A jeep",
	Model = "models/buggy.mdl", KeyValues = { vehiclescript = "scripts/vehicles/jeep_test.txt" },
} )
list.Set( "NPCWeapons", "weapon_mymod", "My Gun" )
list.Set( "ThrusterModels", "models/props_c17/oildrum001.mdl", {} )
list.Set( "WheelModels", "models/props_vehicles/tire001c_car.mdl", { wheel_rx = 0, wheel_ry = 0, wheel_rz = 0 } )
```

An NPC can also have `SpawnFlags`, `Skin`, `Offset`, `OnFloor` and `OnCeiling`. A scripted NPC gets into the menu the same way, with its class name as `Class`.

## Wiremod as an extra

Wiremod is an add-on, not part of the game. Ask for its functions first, then your entity works with and without it. These names stayed the same from 2007 to September 2012. [WIRE]

```lua
-- in ENT:Initialize(), on the server
if ( Wire_CreateInputs ) then
	self.Inputs = Wire_CreateInputs( self.Entity, { "On" } )
	self.Outputs = Wire_CreateOutputs( self.Entity, { "Speed" } )
end

function ENT:TriggerInput( name, value )				-- Wiremod calls this. value is a number
	if ( name == "On" ) then self:SetOn( value != 0 ) end		-- a function of your entity
end

-- when a value changes
if ( Wire_TriggerOutput ) then Wire_TriggerOutput( self.Entity, "Speed", 5 ) end

-- in ENT:OnRemove()
if ( Wire_Remove ) then Wire_Remove( self.Entity ) end
```
