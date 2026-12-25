# GMod 12 compared with GMod 13

The main trap: most tutorials and most AI knowledge describe GMod 13. Look here when you know the GMod 13 way and need the old one. Source tags are explained in [sources.md](sources.md). The checker knows all of these.

## Changed or renamed

| GMod 13 | GMod 10–12 | Source |
|---|---|---|
| `net.*`, `util.AddNetworkString` | `umsg`, `usermessage`, `datastream` | L13 |
| `ent:SetColor( Color( r, g, b, a ) )` | `ent:SetColor( r, g, b, a )`. v139 takes both | L13, W, GAME v139 |
| `local c = ent:GetColor()` | `local r, g, b, a = ent:GetColor()` | L13, W |
| `ent:SetModelScale( 2 )` | `ent:SetModelScale( Vector( 2, 2, 2 ) )`, client only, v26+ | W, CL |
| `surface.CreateFont( "New", { font = "Arial", size = 24 } )` | `surface.CreateFont( "Arial", 24, 700, true, false, "New" )` | L13, W |
| `file.Read( "x.txt", "DATA" )` | `file.Read( "x.txt" )` | N13, W |
| `file.Read( "lua/x.lua", "GAME" )` | `file.Read( "lua/x.lua", true )` | N13, W |
| `local files, folders = file.Find( "x/*", "DATA" )` | `local all = file.Find( "x/*" )`, one table | N13, W |
| `file.Find( "x/*", "LUA" )` | `file.FindInLua( "x/*" )` | N13 |
| `http.Fetch( url, ok, failed )` | `http.Get( url, "", function( contents, size ) end )` | L13, W |
| `timer.Exists` | `timer.IsTimer` | L13 |
| `game.SinglePlayer()` | `SinglePlayer()` | L13 |
| `game.MaxPlayers()` | `MaxPlayers()` | L13 |
| `game.IsDedicated()` | `isDedicatedServer()` | L13 |
| `game.GetWorld()` | `GetWorldEntity()` | L13 |
| `sound.Play( file, pos )` | `WorldSound( file, pos, level, pitch )` | L13, W |
| `IsValid( ent )` | `ent and ent:IsValid()`, or `ValidEntity( ent )` | L13, W |
| `render.MaterialOverride( m )` | `SetMaterialOverride( m )`, undo with `0` | W |
| `numpad.Activate( ply, key )` | `numpad.Activate( ply, nil, { key } )`, `Deactivate` too | GAME v139, WIRE |
| `sound:ChangeVolume( v, 0 )`, `sound:ChangePitch( p, 0 )` | `ChangeVolume( v )`, `ChangePitch( p )` | WIRE |
| `vehicle:GetPassenger( 0 )` | `vehicle:GetPassenger()` | WIRE |
| `material:SetFloat` ... | `material:SetMaterialFloat` ... | L13 |
| `Mesh()` | `NewMesh()` | L13 |
| `phys:SetAngles` | `phys:SetAngle` (the old wiki lists both `GetAngle` and `GetAngles`) | W |
| `effectdata:SetAngles` | `effectdata:SetAngle` | W |
| `weapon:SetHoldType` | `weapon:SetWeaponHoldType` | W |
| `self:NetworkVar( "Int", 0, "X" )`, `self:GetX()` | `self:DTVar( "Int", 0, "X" )`, `self.dt.X` (v72+) | W, CL |
| `GM:EntityTakeDamage( ent, dmginfo )` | `( ent, inflictor, attacker, amount, dmginfo )` | W, CODE12 |
| `ENT:SpawnFunction( ply, tr, ClassName )` | `ENT:SpawnFunction( ply, tr )` | W, CODE12 |
| `PANEL:Paint( w, h )` | `PANEL:Paint()` | W |
| `TOOL:DrawToolScreen( w, h )` | the same on v111 and v139. Older builds: not known | GAME v111, GAME v139 |
| `tool.<mode>.name` | `Tool_<mode>_name` | W, HMODS |
| `DComboBox` (drop-down) | `DMultiChoice` | W, N13 |
| `DHTML` | `HTML` | L13 |
| `AdminOnly = true` | `Spawnable = false`, `AdminSpawnable = true`. (GMod 12 knows `AdminOnly` for entities, at the latest from v111, but not for weapons) | EX10, GAME v111 |
| `bit.band( a, b )`, `bit.bor( a, b )` | `a & b`, <code>a &#124; b</code> (v28+) | CL v28 |
| `game.AddParticles` | `ParseParticleManifest` (v78+) | L13, CL |
| `ents.CreateClientProp` | `ClientsideModel( model )` | L13, W |

## Does not exist before GMod 13

- Libraries: `net`, `halo`, `bit`, `steamworks`, `properties`, `widgets`, `drive`, `matproxy`, `gameevent`, `engine`, `hammer`, `sound` [L13], and `system`, `baseclass`, `menubar`, `video`, `navmesh`, `utf8` [W].
- Functions: `MsgC`, `HTTP`, `util.TableToJSON`, `util.JSONToTable`, `util.Compress`, `string.StartWith`, `string.EndsWith`, `table.RemoveByValue`, `input.IsShiftDown` [L13], and `isstring`, `istable`, `isnumber` [W].
- Entity and player functions: `SteamID64`, `IsRagdoll`, `GetNoDraw`, `ManipulateBonePosition`, `EnableMatrix`, `IsTyping`, `Vector:DistToSqr` [L13], and `SetNW2Int`, `SetPlayerColor`, `SetupHands` [W].
- Hooks: `CanDrive`, `OnReloaded`, `NetworkEntityCreated` [L13], and `PlayerButtonDown`, `StartCommand`, `PreDrawHalos`, `PlayerSwitchWeapon` [W].
- Files: PNG materials, one-file entities and effects, `addon.json`, Workshop. [W, L13]
- `AddCSLuaFile()` without a name. [L13]
- `goto`. [unverified]

## Gone in GMod 13

These are fine on 10–12, so do not "fix" them: `datastream`, `ValidEntity`, `SinglePlayer`, `WorldSound`, `SetMaterialOverride`, `PhysObject`, `GetAddonList`, `GetGamemodes`, `GetMountedContent`, `Player:GetCursorAimVector`, `DSysButton`, `DMultiChoice`, client-side `ents.Create`, Toybox, the operators <code>&#124; & << >></code>. [L13, N13, CL]

Modern Lua linters such as glualint call `self.Entity`, `self.Weapon`, `self.Owner` and `SetNetworkedInt` outdated. On old versions they are correct. Ignore that advice here.
