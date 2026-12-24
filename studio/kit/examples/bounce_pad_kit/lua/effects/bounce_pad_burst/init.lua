-- A short burst of sparks above a bounce pad. Effects run on the client only.

function EFFECT:Init( data )

	local pos = data:GetOrigin()
	local up = data:GetNormal()
	local color = data:GetStart()

	local emitter = ParticleEmitter( pos )

	for i = 1, 24 do

		local particle = emitter:Add( "effects/spark", pos )
		if ( particle ) then
			particle:SetVelocity( ( VectorRand() + up * 1.5 ) * 120 )
			particle:SetDieTime( 0.6 )
			particle:SetStartAlpha( 255 )
			particle:SetEndAlpha( 0 )
			particle:SetStartSize( 6 )
			particle:SetEndSize( 0 )
			particle:SetColor( color.x, color.y, color.z )
		end

	end

	emitter:Finish()

end

-- false = the effect is finished. The particles live on by themselves.
function EFFECT:Think()
	return false
end

function EFFECT:Render()
end
