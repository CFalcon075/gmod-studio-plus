-- Stands in for the parts of the game that the generated files use. FILES holds the add-on's files as functions.
-- Every draw call is written down in OUT, one line each: what, name, position, angle, size.

local OUT = {}
local function Log( ... ) OUT[ #OUT + 1 ] = table.concat( { ... }, "\t" ) end

local V = {} V.__index = V
function Vector( x, y, z ) return setmetatable( { x = x or 0, y = y or 0, z = z or 0 }, V ) end
V.__add = function( a, b ) return Vector( a.x + b.x, a.y + b.y, a.z + b.z ) end
V.__mul = function( a, n ) return Vector( a.x * n, a.y * n, a.z * n ) end
V.__unm = function( a ) return a * -1 end
local function Dot( a, b ) return a.x * b.x + a.y * b.y + a.z * b.z end
local function Cross( a, b ) return Vector( a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x ) end
local function Around( v, axis, deg )		-- turn v around axis, right-handed
	local c, s = math.cos( math.rad( deg ) ), math.sin( math.rad( deg ) )
	return v * c + Cross( axis, v ) * s + axis * ( Dot( axis, v ) * ( 1 - c ) )
end

local A = {} A.__index = A
function Angle( p, y, r ) return setmetatable( { p = p or 0, y = y or 0, r = r or 0 }, A ) end
function A:Axes()
	local sp, cp = math.sin( math.rad( self.p ) ), math.cos( math.rad( self.p ) )
	local sy, cy = math.sin( math.rad( self.y ) ), math.cos( math.rad( self.y ) )
	local sr, cr = math.sin( math.rad( self.r ) ), math.cos( math.rad( self.r ) )
	return Vector( cp * cy, cp * sy, -sp ),
		Vector( -sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp ),
		Vector( cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp )
end
function A:Forward() local f = self:Axes() return f end
function A:Right() local _, r = self:Axes() return r end
function A:Up() local _, _, u = self:Axes() return u end
function A:RotateAroundAxis( axis, deg )
	local f, r, u = self:Axes()
	f, r, u = Around( f, axis, deg ), Around( r, axis, deg ), Around( u, axis, deg )
	local flat = math.sqrt( f.x * f.x + f.y * f.y )
	self.p, self.y = math.deg( math.atan2( -f.z, flat ) ), math.deg( math.atan2( f.y, f.x ) )
	self.r = math.deg( math.atan2( -r.z, u.z ) )
end

function Color( r, g, b, a ) return { r = r, g = g, b = b, a = a or 255 } end
function Sound( name ) return name end
function Material( name ) return name end
SERVER, CLIENT = false, true
RENDERGROUP_OPAQUE, TEXT_ALIGN_CENTER, ACT_VM_RELOAD = 7, 1, 180

local NextIndex = 0
local Ent = {}
Ent.__index = Ent
function MakeEnt( name, bones ) NextIndex = NextIndex + 1 return setmetatable( { name = name, bones = bones or {}, index = NextIndex, valid = true }, Ent ) end
function Ent:IsValid() return self.valid end
function Ent:IsPlayer() return self.name == "player" end
function Ent:EntIndex() return self.index end
function Ent:GetPos() return self.pos or Vector() end
function Ent:GetAngles() local a = self.ang or Angle() return Angle( a.p, a.y, a.r ) end
function Ent:SetPos( v ) self.pos = v end
function Ent:SetAngles( a ) self.ang = a end
function Ent:SetNoDraw() end
function Ent:SetModelScale( v ) self.size = v end
function Ent:SetMaterial( m ) self.material = m end
function Ent:SetSkin() end
function Ent:SetBodygroup() end
function Ent:SetColor( r, g, b, a ) self.strength = a end
function Ent:Remove() self.valid = false Log( "removed", self.name ) end
function Ent:LookupBone( name ) return self.bones[ string.lower( name ) ] and name or nil end
function Ent:GetBoneMatrix( name )
	local b = self.bones[ string.lower( name ) ]
	return { GetTranslation = function() return Vector( b[1], b[2], b[3] ) end, GetAngle = function() return Angle( b[4], b[5], b[6] ) end }
end
function Ent:DrawModel()
	local p, a, s = self:GetPos(), self:GetAngles(), self.size or Vector( 1, 1, 1 )
	Log( "model", self.name, p.x, p.y, p.z, a.p, a.y, a.r, s.x )
end
function Ent:GetViewModel() return self.vm end
function Ent:GetActiveWeapon() return self.wep end
function Ent:GetClass() return self.name end
function Ent:Clip1() return 7 end
function Ent:GetPrimaryAmmoType() return 1 end
function Ent:GetAmmoCount() return 33 end
function Ent:Health() return 88 end
function Ent:SetNetworkedInt( key, n ) self.sent = self.sent or {} self.sent[ key ] = n Log( "sent", key, n ) end
function Ent:GetNetworkedInt( key ) return self.sent and self.sent[ key ] or 0 end

function ClientsideModel( path ) return MakeEnt( path ) end
render = { SetColorModulation = function() end, SetBlend = function() end, SuppressEngineLighting = function() end, SetMaterial = function( m ) render.now = m end,
	DrawSprite = function( p, w, h ) Log( "sprite", render.now, p.x, p.y, p.z, 0, 0, 0, w ) end }
cam = { Start3D2D = function( p, a, s ) cam.now = { p, a, s } end, End3D2D = function() end }
draw = { SimpleText = function( text ) local p, a, s = unpack( cam.now ) Log( "text", text, p.x, p.y, p.z, a.p, a.y, a.r, s ) end }
surface = { CreateFont = function() end }
local Hooks = {}
hook = { Add = function( _, name, f ) Hooks[ name ] = f end }
function RunHooks() for _, f in pairs( Hooks ) do f() end end
function LocalPlayer() return PLAYER end
player = { GetAll = function() return { PLAYER, OTHER } end }
function AddCSLuaFile( name ) assert( FILES[ name ], "AddCSLuaFile: no file " .. name ) end
function include( name ) assert( FILES[ name ], "include: no file " .. name )() end

function Finish() return table.concat( OUT, "\n" ) end

-- For checks of more than drawing.
Write = Log
-- In GMod 13 a weapon or entity is one thing with its Lua table, not two.
function AsEntity( t, name, bones )
	for k, v in pairs( MakeEnt( name, bones ) ) do t[ k ] = v end
	return setmetatable( t, Ent )
end
-- Puts the player and the weapon together the way each game does it.
function Hold( swep, name, ply )
	local wep
	if ( GAME == "gmod13" ) then
		wep = getmetatable( swep ) and swep or AsEntity( swep, name )
		wep.owner = ply
	else
		wep = swep.Weapon or MakeEnt( name )
		swep.Owner, swep.Weapon = ply, wep
	end
	if ( ply ) then ply.wep = wep end
	return wep
end

if ( GAME == "gmod13" ) then

	NULL = setmetatable( { valid = false }, Ent )
	function IsValid( e ) return e and e.IsValid and e:IsValid() or false end
	function Matrix() return { size = Vector( 1, 1, 1 ), Scale = function( self, v ) self.size = Vector( self.size.x * v.x, self.size.y * v.y, self.size.z * v.z ) end } end
	function Ent:EnableMatrix( kind, m ) assert( kind == "RenderMultiply", "wrong matrix name" ) self.size = m.size end
	function Ent:SetModelScale( n ) assert( type( n ) == "number", "SetModelScale needs a number" ) end
	function Ent:SetColor( c ) assert( type( c ) == "table", "SetColor needs one colour" ) self.strength = c.a end
	function Ent:SetRenderMode() end
	function Ent:SetupBones() end
	function Ent:DisableMatrix( kind ) assert( kind == "RenderMultiply", "wrong matrix name" ) self.size = nil end
	function Ent:GetOwner() return self.owner or NULL end
	function Ent:IsWeapon() return self.name ~= "player" and self.LookParts == nil end
	Ent.SetNWInt, Ent.GetNWInt, Ent.SetNetworkedInt, Ent.GetNetworkedInt = Ent.SetNetworkedInt, Ent.GetNetworkedInt, nil, nil
	RENDERMODE_TRANSCOLOR = 1
	local old = Ent.GetBoneMatrix
	function Ent:GetBoneMatrix( name )
		local m = old( self, name )
		return { GetTranslation = m.GetTranslation, GetAngles = m.GetAngle }
	end
	surface.CreateFont = function( name, data ) assert( type( data ) == "table", "CreateFont needs a table" ) end

else

	surface.CreateFont = function( font, size, weight ) assert( type( size ) == "number", "CreateFont needs numbers" ) end

end
