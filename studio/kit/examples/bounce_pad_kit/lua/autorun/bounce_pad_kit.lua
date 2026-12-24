-- The game runs this file by itself on the server and on every client.
-- The server only sends it to the players. The clients draw the "Boing!" text.

if ( SERVER ) then
	AddCSLuaFile( "autorun/bounce_pad_kit.lua" )
	return
end

-- The server sends "BouncePadKit.Bounce" to a player who was thrown by a pad.
local bounces = 0
local hideTime = 0

usermessage.Hook( "BouncePadKit.Bounce", function( um )

	local power = um:ReadShort()

	-- Start counting again when the last bounce is long ago.
	if ( CurTime() > hideTime + 2 ) then bounces = 0 end

	bounces = bounces + 1
	hideTime = CurTime() + math.Clamp( power / 400, 1, 3 )

end )

hook.Add( "HUDPaint", "BouncePadKit.Message", function()

	local left = hideTime - CurTime()
	if ( left <= 0 ) then return end

	local alpha = math.Clamp( left * 255, 0, 255 )
	draw.SimpleText( "Boing! x" .. bounces, "ScoreboardText", ScrW() / 2, ScrH() * 0.65, Color( 255, 220, 80, alpha ), 1, 1 )

end )
