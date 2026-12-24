# Recipes: magazines, explosions, menus, sounds, lights, saving (GMod 10, 11 and 12)

Short pieces of code for things that many add-ons need. Source tags are explained in [sources.md](sources.md).

## A weapon with a magazine

In `shared.lua`:

```lua
SWEP.Primary.ClipSize		= 12			-- bullets in the magazine
SWEP.Primary.DefaultClip	= 36			-- comes with a full magazine and 24 spare bullets
SWEP.Primary.Automatic		= false
SWEP.Primary.Ammo			= "Pistol"		-- the reserve it is filled from

function SWEP:PrimaryAttack()
	if ( !self:CanPrimaryAttack() ) then return end		-- empty: clicks and reloads by itself
	self.Weapon:SetNextPrimaryFire( CurTime() + 0.15 )
	self.Weapon:EmitSound( "Weapon_Pistol.Single" )
	self:ShootBullet( 12, 1, 0.01 )
	self:TakePrimaryAmmo( 1 )
end

function SWEP:Reload()
	if ( self.Weapon:DefaultReload( ACT_VM_RELOAD ) ) then
		self.Weapon:EmitSound( "Weapon_Pistol.Reload" )
	end
end
```

- You can leave `SWEP:Reload` out. The base weapon has one that only calls `DefaultReload( ACT_VM_RELOAD )`. Write your own for a sound, or to turn off a zoom. [GAME v111, GAME v139] An empty `function SWEP:Reload() end`, as in the templates, means: this weapon cannot reload.
- `DefaultReload` does the whole job: both animations, no shooting until the animation is over, and then it moves the bullets from the reserve to the magazine. So `Clip1()` is still the old number right after the call. [SDK]
- It returns true if the reload started, and false if the magazine is full or the reserve is empty. [W, SDK] The game calls `Reload` again and again while R is held, so play a sound only after a true.
- `DefaultClip` larger than `ClipSize`: the rest goes to the reserve. [SDK]
- `ACT_VM_RELOAD` is right for most view models. A model without that animation shows nothing.
- Other players' computers do not know how full your magazine is, see [networking.md](networking.md).

## An explosion (server)

```lua
function ENT:Explode()
	if ( self.Exploded ) then return end		-- the blast hits this entity too: without this line it never ends
	self.Exploded = true

	local pos = self.Entity:GetPos()
	local thrower = self.Thrower				-- the player, set by the weapon that made this entity
	if ( !thrower or !thrower:IsValid() ) then thrower = self.Entity end

	local fx = EffectData()
		fx:SetOrigin( pos )
	util.Effect( "Explosion", fx, true, true )				-- fire and sound, hurts nobody
	util.BlastDamage( self.Entity, thrower, pos, 200, 100 )	-- damage, shows nothing

	self.Entity:Remove()
end

function ENT:OnTakeDamage( dmginfo )
	self:Explode()
end
```

- An explosion has two halves. `util.BlastDamage( inflictor, attacker, pos, radius, damage )` hurts and pushes, less with distance. The attacker gets the kill. [W] `util.Effect( "Explosion", ... )` is the fire and the bang, and is built into the engine. [SDK]
- Do both on the server, with `true, true` at the end of `util.Effect`. The game's own dynamite does it like this. [GAME v139]
- `fx:SetScale( n )` does not make it bigger. 0 takes the fire away, any other number looks the same. [SDK]
- Other effects that scripts use: `HelicopterMegaBomb` (24 scripts), `cball_explode` (17), `WaterSurfaceExplosion` for water (3). [TOYBOX]
- Extras: `util.ScreenShake( pos, 5, 5, 1, 1000 )` = strength, speed, seconds, radius. [W] `util.Decal( "Scorch", tr.HitPos + tr.HitNormal, tr.HitPos - tr.HitNormal )` leaves a black mark, `tr` is a trace that hit a wall or the ground. [W, TOYBOX]

The other way is an entity of Half-Life 2 that does everything at once, black mark included (100 Toybox scripts):

```lua
local bang = ents.Create( "env_explosion" )
bang:SetPos( pos )
bang:SetOwner( ply )						-- gets the kill
bang:SetKeyValue( "iMagnitude", "100" )		-- damage, as text. Before Spawn
bang:Spawn()
bang:Fire( "Explode", "", 0 )
```

It removes itself. The radius is 2.5 times the damage, unless you also set `iRadiusOverride`. [SDK]

## A menu window (client)

```lua
local frame = vgui.Create( "DFrame" )
frame:SetSize( 300, 200 )
frame:Center()
frame:SetTitle( "My menu" )
frame:MakePopup()					-- shows the mouse

local list = vgui.Create( "DMultiChoice", frame )	-- the drop-down list
list:SetPos( 10, 35 )
list:SetSize( 280, 20 )
list:SetEditable( false )
list:AddChoice( "First" )
list:AddChoice( "Second" )
list.OnSelect = function( self, index, value )
	RunConsoleCommand( "mymod_pick", tostring( index ) )
end

local slider = vgui.Create( "DNumSlider", frame )
slider:SetPos( 10, 65 )
slider:SetWide( 280 )
slider:SetText( "Volume" )
slider:SetMinMax( 0, 100 )
slider:SetDecimals( 0 )
slider.OnValueChanged = function( self, value )
	Msg( value .. "\n" )
end

local button = vgui.Create( "DButton", frame )
button:SetPos( 10, 160 )
button:SetSize( 280, 25 )
button:SetText( "Close" )
button.DoClick = function() frame:Close() end
```

`OnSelect` gets `( self, index, value, data )`: `data` is the second value that you gave to `AddChoice`. `OnValueChanged` gets `( self, value )`. [GAME v139]

A slider can also change a console variable by itself: `slider:SetConVar( "mymod_volume" )`. [W]

To open a menu when somebody presses Use, send a user message from `ENT:Use` on the server and create the window in `usermessage.Hook`. See [networking.md](networking.md).

## Sounds

```lua
ent:EmitSound( "buttons/button14.wav", 75, 100 )				-- once: file, loudness, pitch
WorldSound( "buttons/button14.wav", Vector( 0, 0, 0 ), 75, 100 )	-- once, at a place

self.Hum = CreateSound( self, Sound( "ambient/machines/lab_loop1.wav" ) )	-- can be stopped and changed
self.Hum:Play()
self.Hum:ChangeVolume( 0.5 )
self.Hum:Stop()			-- always do this in ENT:OnRemove
```

[W] Keep the `CreateSound` object in `self.` or a global. From about build 86 a sound in a `local` is cleaned up and goes silent. [W]

Before you name a sound or model, make sure it exists in the game the person has. The example mod uses only Half-Life 2 files.

## A coloured light (client, v28+)

```lua
function ENT:Think()
	local light = DynamicLight( self:EntIndex() )
	if ( light ) then
		local r, g, b = self:GetColor()
		light.Pos = self:GetPos()
		light.r, light.g, light.b = r, g, b
		light.Brightness = 2
		light.Size = 256
		light.Decay = 1000
		light.DieTime = CurTime() + 1
	end
end
```

[W, CL v28]

## Saving data

```lua
local settings = { song = "3", volume = "80" }
file.Write( "mymod.txt", TableToKeyValues( settings ) )		-- lands in garrysmod/data/

if ( file.Exists( "mymod.txt" ) ) then
	settings = KeyValuesToTable( file.Read( "mymod.txt" ) )
	local volume = tonumber( settings.volume ) or 80
end
```

- Only `.txt` files. Small letters, no `:` and no `_` in the name. [W]
- After reading, all keys are lower case and values may be text. Use `tonumber`. [W]
- Save directly in the data folder, not in a sub-folder. The v56 changelog says `file.Write` can no longer write to sub-folders. [CL v56]
- Per player and small: `ply:SetPData( "key", value )` and `ply:GetPData( "key", default )` from v43. [CL v43]

## Admin only

`Spawnable = false` and `AdminSpawnable = true` control the spawn menu. [EX10] The server refuses the item to other players as well, also when they type the console command. [GAME v111, GAME v139] For something dangerous, also check it yourself in `SpawnFunction`: `if ( !ply:IsAdmin() ) then return end`.
