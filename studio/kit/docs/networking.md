# Networking in GMod 10, 11 and 12

There is **no `net` library** and no `util.AddNetworkString`. Both came with GMod 13. [L13] Source tags are explained in [sources.md](sources.md).

| You want to | Use | Builds |
|---|---|---|
| Send a few values from server to client | user messages (`umsg`) | all |
| Send a click or command from client to server | `RunConsoleCommand` + `concommand.Add` | all (documented without a first build) |
| Keep a value on an entity up to date for everyone | `SetNetworkedInt` and family | all |
| The same, faster, inside your own SENT or SWEP | data table variables (`DTVar`) | v72+ |
| Send a whole table | `datastream` | v56+ |

## User messages (server to client)

```lua
-- server
umsg.Start( "MyMod.Hello", ply )	-- one player. Leave ply out to send to everyone
	umsg.String( "text" )
	umsg.Short( 700 )
umsg.End()

-- client
usermessage.Hook( "MyMod.Hello", function( um )
	local text = um:ReadString()	-- read in the same order as written
	local number = um:ReadShort()
end )
```

- One message holds at most 255 bytes. [W]
- Write and read: `Angle, Bool, Char, Entity, Float, Long, Short, String, Vector, VectorNormal`. `Angle` and `Char` from v15. [W, CL v15]
- For some players use `local rf = RecipientFilter()`, `rf:AddPlayer( ply )`, `umsg.Start( name, rf )`. [W]

## Console commands (client to server)

```lua
-- client
RunConsoleCommand( "mymod_buy", "5" )

-- server
concommand.Add( "mymod_buy", function( ply, command, args )
	local amount = tonumber( args[ 1 ] )
	if ( !amount ) then return end
	-- check everything here: a player can type this command with any value
end )
```

[W]

**Add a command that opens a menu inside `if ( CLIENT ) then`, never in the shared part of a file.** In single player and for the host of a game, server and client are one program, and a command belongs to the side that adds it first. If a shared file adds it on both sides, that is the server. The function then runs there and stops with "attempt to index global 'vgui' (a nil value)". [GAME v139]

## Networked variables

`ent:SetNetworkedInt( "Name", 1 )` on the server, `ent:GetNetworkedInt( "Name", 0 )` anywhere. The second value comes back as long as nothing was set, so always write it. Also `Float, Bool, String, Vector, Angle, Entity`. The short names `SetNWInt` and so on are documented too. `SetNW2Int` is GMod 13. [W]

**Ammo is private.** The game sends `Clip1()`, `Clip2()`, the next attack times and `GetAmmoCount()` only to the player who holds the weapon. On everybody else's computer these numbers are wrong or old. To show another player's ammo, for example above the head, copy it yourself on the server: `self.Weapon:SetNetworkedInt( "Clip", self.Weapon:Clip1() )`. [SDK; v139 has the same tables, GAME v139. Not tried in a game]

## Data table variables (v72+)

```lua
function ENT:SetupDataTables()			-- in shared.lua
	self:DTVar( "Int", 0, "Uses" )		-- type, slot 0 to 3, name
end

self.dt.Uses = 5					-- set on the server, read anywhere
```

Types: `Int, Float, Bool, Vector, Angle, Entity`, four slots each. No strings. [W, CODE12, CL v72] `NetworkVar` is GMod 13. [W]

## datastream (v56 – v142)

```lua
require( "datastream" )				-- on both sides

-- server to client
datastream.StreamToClients( ply, "MyMod.Data", { a = 1 } )
datastream.Hook( "MyMod.Data", function( handler, id, encoded, decoded ) end )		-- client: 4 values

-- client to server
datastream.StreamToServer( "MyMod.Save", { a = 1 } )
datastream.Hook( "MyMod.Save", function( ply, handler, id, encoded, decoded ) end )	-- server: player first

-- the server refuses client streams unless this hook returns true
hook.Add( "AcceptStream", "MyMod.Accept", function( ply, handler, id )
	return handler == "MyMod.Save"
end )
```

`decoded` is your table. It is slow, so use it for rare, larger data only. [W, CL v56]
