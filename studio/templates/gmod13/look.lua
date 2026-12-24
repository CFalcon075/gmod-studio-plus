-- ---------------------------------------------------------------- drawing

StudioDrawn = StudioDrawn or {}		-- stays when the game reads this file again after a change
local Drawn = StudioDrawn			-- number of the weapon or entity -> { ent, models, paths }

local function GetModel( ent, key, path )

	local index = ent:EntIndex()
	local entry = Drawn[ index ]
	if ( !entry or entry.ent != ent ) then
		entry = { ent = ent, models = {}, paths = {} }
		Drawn[ index ] = entry
	end

	local mdl = entry.models[ key ]
	if ( IsValid( mdl ) ) then
		if ( entry.paths[ key ] == path ) then return mdl end
		mdl:Remove()		-- the part got another model while the game runs
	end

	mdl = ClientsideModel( path, RENDERGROUP_OPAQUE )
	if ( !IsValid( mdl ) ) then return end
	mdl:SetNoDraw( true )
	entry.models[ key ], entry.paths[ key ] = mdl, path
	return mdl

end

-- Move forward, right and up, then turn around Up, Right and Forward.
local function Place( pos, ang, part )

	pos = pos + ang:Forward() * part.pos.x + ang:Right() * part.pos.y + ang:Up() * part.pos.z
	ang:RotateAroundAxis( ang:Up(), part.angle.y )
	ang:RotateAroundAxis( ang:Right(), part.angle.p )
	ang:RotateAroundAxis( ang:Forward(), part.angle.r )
	return pos, ang

end

local function BonePlace( ent, name )

	local bone = ent:LookupBone( name )
	if ( !bone ) then return end

	local matrix = ent:GetBoneMatrix( bone )
	if ( !matrix ) then return end
	return matrix:GetTranslation(), matrix:GetAngles()

end

-- ent carries the bones: the view model, the player or the entity.
local function PartPlace( parts, part, ent, flip )

	local pos, ang
	if ( part.rel != "" ) then
		pos, ang = PartPlace( parts, parts[ part.rel ], ent, flip )
	elseif ( part.bone != "" ) then
		pos, ang = BonePlace( ent, part.bone )
		if ( pos and flip ) then ang.r = -ang.r end		-- a mirrored view model turns its bones the other way
	else
		pos, ang = ent:GetPos(), ent:GetAngles()
	end

	if ( !pos ) then return end
	return Place( pos, ang, part )

end

local function SetSize( ent, size )

	local matrix = Matrix()
	matrix:Scale( size )
	ent:EnableMatrix( "RenderMultiply", matrix )

end

local function PartText( owner, self_ent, name, part )

	if ( owner.LookText and owner.LookText[ name ] ) then return tostring( owner.LookText[ name ] ) end

	if ( !self_ent:IsWeapon() ) then return part.text end

	-- The game tells only the player who holds the weapon how many shots are left.
	-- Everybody else gets the numbers that settings.lua sends.
	local clip, ammo, health = self_ent:GetNWInt( "StudioClip" ), self_ent:GetNWInt( "StudioAmmo" ), 0
	local ply = owner:GetOwner()
	if ( IsValid( ply ) and ply:IsPlayer() ) then
		health = ply:Health()
		if ( ply == LocalPlayer() ) then
			clip, ammo = self_ent:Clip1(), ply:GetAmmoCount( self_ent:GetPrimaryAmmoType() )
		end
	end

	local text = string.gsub( part.text, "{clip}", tostring( math.max( clip, 0 ) ) )
	text = string.gsub( text, "{ammo}", tostring( ammo ) )
	text = string.gsub( text, "{health}", tostring( health ) )
	return text

end

local function DrawPart( owner, self_ent, key, parts, name, ent, flip )

	local part = parts[ name ]
	if ( part.hide ) then return end

	local pos, ang = PartPlace( parts, part, ent, flip )
	if ( !pos ) then return end
	local color = part.color

	if ( part.type == "Model" ) then

		local mdl = GetModel( self_ent, key .. name, part.model )
		if ( !mdl ) then return end
		mdl:SetPos( pos )
		mdl:SetAngles( ang )
		SetSize( mdl, part.size )
		mdl:SetMaterial( part.material )
		mdl:SetSkin( part.skin )
		for group, choice in pairs( part.bodygroup ) do mdl:SetBodygroup( group, choice ) end

		if ( part.surpresslightning ) then render.SuppressEngineLighting( true ) end
		render.SetColorModulation( color.r / 255, color.g / 255, color.b / 255 )
		render.SetBlend( color.a / 255 )
		mdl:DrawModel()
		render.SetBlend( 1 )
		render.SetColorModulation( 1, 1, 1 )
		if ( part.surpresslightning ) then render.SuppressEngineLighting( false ) end

	elseif ( part.type == "Sprite" ) then

		part.picture = part.picture or Material( part.sprite )
		render.SetMaterial( part.picture )
		render.DrawSprite( pos, part.size.x, part.size.y, color )

	else

		cam.Start3D2D( pos, ang, part.size )
			draw.SimpleText( PartText( owner, self_ent, name, part ), "StudioText", 0, 0, color, TEXT_ALIGN_CENTER, TEXT_ALIGN_CENTER )
		cam.End3D2D()

	end

end

local function DrawParts( owner, self_ent, key, parts, order, ent, flip )
	for _, name in ipairs( order ) do
		DrawPart( owner, self_ent, key, parts, name, ent, flip )
	end
end
