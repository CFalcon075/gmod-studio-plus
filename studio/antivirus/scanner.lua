-- GMod Studio Plus: looks for warning signs in the text of a script. It only reads the text and never runs it.
-- Plain Lua without any function of the game. Lua 5.0 (GMod 9) and Lua 5.1 (GMod 10 to 12) must both understand
-- this file, so there is no #, no %, no ..., no string.match and no string.gmatch in here.

local rules = WARNING_SIGNS

local find, sub, lower, len, gsub = string.find, string.sub, string.lower, string.len, string.gsub
local char, byte, concat, insert, sort, getn = string.char, string.byte, table.concat, table.insert, table.sort, table.getn
local next, tonumber, unpack, min, max, floor = next, tonumber, unpack, math.min, math.max, math.floor

-- The pairs of Lua 5.0 uses the global next, and any script can replace that one.
local function pairs( list ) return next, list end

-- Set( "a b", 1 ) is { a = 1, b = 1 }
local function Set( list, value, set )
	set = set or {}
	gsub( list, "%S+", function( word ) set[word] = value return "" end )
	return set
end

-- Addresses of services that remote-control servers through infected add-ons. Every one is named as such in the
-- write-up next to it. Addresses that only stand in somebody's block list are left out.
rules.bad_hosts = {
	["kvac.cz"] = "KVacDoor",                  -- https://knockout.chat/thread/32674, https://stackoverflow.com/questions/73783155
	["kvacdoor.cz"] = "KVacDoor",              -- https://github.com/Martinator9001/kvac-backdoor
	["gvac.cz"] = "GVacDoor",                  -- https://aide-serveur.fr/threads/backdoors-votre-attention.51796
	["gvacdoor.cz"] = "GVacDoor",              -- the same
	["omega-project.cz"] = "Omega Project",    -- https://github.com/Xalalau/backdoor-shield
	["cipher-panel.me"] = "Cipher",            -- https://github.com/ericstolly/cipher
	["bg-server.3owl.com"] = "Screen Grabber", -- https://will.io/blog/2014/01/07/workshop-backdoors
	["gpwn.zapto.org"] = "gpwn",               -- https://github.com/BannedGithub/Backdoor_Busting_2015, also the next three
	["thisisreallylegit.appspot.com"] = "Third Person Controller",
	["gmod.hints.me"] = "Demonic King",
	["gmod-rce-senator.c9users.io"] = "ShittyScripts",
	["swat.rip"] = "swat.rip",                 -- https://knockout.chat/thread/11405, also the next one
	["gmodbot.net"] = "gmodbot",
	["disp0.cf"] = "disp0",                    -- https://gmbrblog.blogspot.com/2020/08/descodificando-um-backdoor-de-gmod.html
	["buriedselfesteem.com"] = "rekt",         -- the same
	["ufff.men"] = "PET MELON",                -- https://steamcommunity.com/app/4000/discussions/5/3414308028644267049
	["f0257227.xsph.ru"] = "xsph",             -- https://steamcommunity.com/app/4000/discussions/5/1777136225035829934
}

-- Every sign with its points and the sentence for the player. %s is replaced by what was found.
local signs = {
	hidden = { 4, "It contains words that are written in a hidden way." },
	hidden_word = { 8, "It hides a word so that nobody finds it%s." },
	hidden_call = { 3, "It hides which functions of the game it uses." },
	far_right = { 3, "Some code stands so far to the right that nobody sees it in an editor." },
	letters = { 4, "It contains invisible or look-alike letters." },
	scrambled = { 4, "This code was scrambled on purpose so that nobody can read it. That is no proof of a virus, but honest add-ons rarely do it." },
	squeezed = { 1, "The code stands in very long lines, so it is hard to read." },
	compiled = { 8, "It is already translated for the computer, so that nobody can read it." },
	backdoor = { 8, "It can fetch new code or commands from a website%s and run them, which is how a backdoor works." },
	bad_host = { 20, "It uses an address that belongs to a backdoor%s." },
	names_host = { 4, "It names an address that belongs to a backdoor%s. Tools that look for backdoors do that too." },
	bad_form = { 20, "It uses a web address%s that is built like those of the backdoor KVacDoor." },
	run_file = { 8, "It runs code that is hidden in another file%s." },
	run_saved = { 4, "It loads its saved values as a script, so it runs whatever stands in that file%s." },
	run_script = { 3, "It reads another script file and runs its text%s." },
	script_in_file = { 8, "This is no script file, but there is a script hidden in it." },
	script_in_text = { 4, "There is a script in this text file." },
	remote = { 6, "Other people can send it code or console commands, and it runs them." },
	builds_code = { 3, "It puts new code together while the game runs and starts it." },
	write_file = { 6, "It writes a file that is not a text file%s." },
	write_script = { 3, "It writes a script file%s." },
	write_program = { 8, "It writes a program file, which can do anything on your computer%s." },
	write_game = { 4, "It changes a file that belongs to the game%s." },
	spreads = { 8, "It makes everybody who joins the server download a script. The viruses of GMod 9 spread this way." },
	program = { 5, "It loads a program file, which can do anything on your computer%s." },
	brings_program = { 5, "This is a program file, which can do anything on your computer." },
	web = { 2, "It talks to a website%s." },
	personal = { 5, "It sends names, Steam IDs, chat, files or passwords to a website%s." },
	hidden_page = { 4, "It opens a web page that nobody can see." },
	close = { 5, "It can close or freeze the game%s." },
	leave = { 3, "It can make players leave the server or join another one%s." },
	keys = { 5, "It can change your keys and settings%s." },
	list = { 3, "It can run a list of console commands from a file%s." },
	kick = { 3, "It can throw players out of the server%s." },
	server = { 5, "It can change who controls the server%s." },
	code = { 5, "It can start other code through the console%s." },
	say = { 3, "It can write chat messages in a player's name%s." },
	voice = { 3, "It can switch on a player's microphone%s." },
	suicide = { 2, "It can make players kill themselves%s." },
	name = { 3, "It can change a player's name%s." },
	menu = { 5, "It can lock you out of the menu of the game%s." },
	disk = { 3, "It can fill your disk with files%s." },
	files = { 4, "It changes which files you exchange with servers%s." },
	volume = { 2, "It changes how loud the game is%s." },
	takes_command = { 6, "It takes over a command of the game%s." },
	admin = { 4, "It gives somebody admin rights." },
	player = { 1, "It has a special rule for one certain player%s." },
	replaces = { 3, "It replaces functions of the game%s." },
	debug = { 2, "It looks into other scripts while they run%s." },
	early = { 3, "It starts before everything else or replaces a file of the game." },
	menu_script = { 4, "Some versions of the game run it in the main menu, where an antivirus cannot stop anything." },
	hidden_name = { 4, "Its name begins with a dot. The game runs it, but leaves it out of its lists of files." },
	cut = { 4, "The game shows only the first part of this file, but it can run all of it." },
	own_files = { 4, "It names the files of an antivirus." },
	-- These only matter for the weapons of GMod 9, because nothing can stop a weapon later.
	deletes = { 0, "It deletes or renames files%s." },
	unknown = { 0, "Nobody can see beforehand which commands, scripts or files it uses." },
}

-- With one of these, a special rule for one player is a serious sign.
local power = Set( "builds_code remote run_file close leave keys list kick server code say suicide name menu admin replaces", true )

local commands = {}
Set( "quit exit _restart killserver crash gamemenucommand timedemoquit demo_quitafterplayback", "close", commands )
Set( "disconnect retry connect startupmenu", "leave", commands )
Set( "bind unbind unbindall bindtoggle alias host_writeconfig con_logfile mat_setvideomode", "keys", commands )
Set( "exec servercfgfile lservercfgfile", "list", commands ) -- the game starts the last two with exec at the next map
Set( "kick kickid kickid2 kickall banid banid2 banip addip writeid writeip removeid removeip", "kick", commands )
Set( "rcon rcon_password rcon_address sv_password sv_allowupload sv_allowdownload sv_downloadurl sv_scriptenforcer", "server", commands )
Set( "plugin_load logaddress_add", "server", commands )
Set( "lua_run lua_run_cl lua_openscript lua_openscript_cl playvideo_exitcommand", "code", commands )
Set( "say say_team", "say", commands )
Set( "+voicerecord voice_recordtofile", "voice", commands )
Set( "kill explode killvector explodevector", "suicide", commands )
Set( "name", "name", commands )
Set( "gameui_hide gameui_preventescape gameui_preventescapetoshow", "menu", commands )
Set( "record startmovie condump cvarlist", "disk", commands )
Set( "cl_allowupload cl_allowdownload cl_downloadfilter", "files", commands )
Set( "volume", "volume", commands )
Set( "showinfo", "web", commands ) -- the message of a server, which can be a web page

local functions = {}
Set( "RunString RunStringEx CompileString", "run", functions )
Set( "SendLua BroadcastLua", "send", functions )
Set( "RunConsoleCommand game.ConsoleCommand ConCommand", "command", functions )
Set( "http.Get HTTPGet http.Fetch http.Post HTTP", "fetch", functions ) -- the last three are GMod 13, like net.Receive
Set( "OpenURL OverlayOpenURL SetHTML", "page", functions )
Set( "require", "module", functions )
Set( "package.loadlib", "program", functions )
Set( "include CompileFile", "include", functions )
Set( "file.Read", "read", functions )
Set( "file.Write", "write", functions )
Set( "SetUserGroup addUser", "admin", functions )
Set( "SetNetworkedString SetNWString SetNetworkedVar SetNWVar", "network", functions ) -- the game keeps the group of a player there
Set( "Kick Ban", "kick", functions )
Set( "concommand.Add usermessage.Hook datastream.Hook net.Receive hook.Add", "remote", functions )
Set( "setfenv debug.setfenv debug.getfenv debug.getupvalue debug.setupvalue debug.getlocal debug.setlocal", "debug", functions )
Set( "debug.sethook debug.getregistry debug.setmetatable", "debug", functions )

rules.words = {
	commands = commands,
	functions = functions,
	libraries = Set( "_G string table http file debug package concommand usermessage datastream net hook game vgui", true ),
	-- The game's own Lua modules. The caller can add words.IsLuaModule( name ) for those of the add-ons.
	modules = Set( [[ai_schedule ai_task cleanup concommand constraint construct controlpanel cookie cvars datastream draw
		duplicator effects filex gamemode glon gm_sqlite hook http killicon list markup notification numpad player_manager
		presets saverestore schedule scripted_ents server_settings spawnmenu sqlite team timer undo usermessage vehicles
		vguix weapons]], true ),
	-- Its Lua files that run by themselves. An add-on that brings a file with the same name replaces it.
	files = Set( [[autorun/base_npcs autorun/base_npcs_weapons autorun/base_vehicles autorun/client/player_info
		autorun/developer_functions autorun/options_menu autorun/server/admin_functions autorun/utilities_menu
		derma/derma derma/derma_animation derma/derma_example derma/derma_menus derma/derma_utils derma/init
		postprocess/bloom postprocess/categories postprocess/color_modify postprocess/dof postprocess/morph
		postprocess/motion_blur postprocess/overlay postprocess/sharpen postprocess/sobel postprocess/stereoscopy
		postprocess/sunbeams postprocess/super_dof postprocess/toytown skins/default]], true ),
}
gsub( [[contextbase dalphabar dbevel dbutton dcategorycollapse dcheckbox dcolorcircle dcolorcube dcoloredbox dcolormixer
	dcolumnsheet dcombobox dform dframe dgrid dhorizontaldivider dhorizontalscroller dhtmlcontrols dimage dimagebutton
	dkillicon dlabel dlabelurl dlistview dlistview_column dlistview_line dluaeditor dmenu dmenuoption dmodelpanel
	dmodelselect dmodelselectmulti dmultichoice dnotify dnumberwang dnumpad dnumslider dpanel dpanellist dpanelselect
	dpropertysheet drgbbar dscrollbargrip dscrollpanel dshape dslider dsprite dsysbutton dtextentry dtinybutton dtooltip
	dtree dtree_node dtree_node_button dverticaldivider dvscrollbar fingerposer fingervar imagebutton imagecheckbox
	material matselect propselect slidebar spawnicon toolquickselect toolquickselect_properties vgui_panellist]], "%S+",
	function( name ) rules.words.files["vgui/" .. name] = true return "" end )

local commands9, functions9 = Set( "lua", "code" ), {}
for name, sign in pairs( commands ) do commands9[name] = sign end
Set( "_RunString loadstring", "run", functions9 )
Set( "_SWEPRunString", "send", functions9 )
Set( "_ServerCommand", "command", functions9 )
Set( "_EntFire _EntSetKeyValue", "input", functions9 )
Set( "loadlib os.execute io.popen", "program", functions9 )
Set( "_OpenScript _PlayerGiveSWEP _WeaponScriptedAssign", "include", functions9 )
Set( "_file.Read", "read", functions9 )
Set( "_file.Write io.open", "write", functions9 )
Set( "_file.Delete _file.Rename os.remove os.rename", "deletes", functions9 )
Set( "getfenv dofile loadfile require _StartNextLevel", "unknown", functions9 ) -- no honest weapon needs these
Set( "CONCOMMAND HookEvent", "remote", functions9 )
Set( "setfenv debug.getupvalue debug.setupvalue debug.getlocal debug.setlocal debug.sethook", "debug", functions9 )

rules.words9 = {
	commands = commands9,
	functions = functions9,
	libraries = Set( "_G string table _file debug os io", true ),
	modules = {},
	files = {},
	nested = true, -- [[ a [[ b ]] c ]] is one text in Lua 5.0
	downloads = true, -- Players who join download the files that maps/<map>.res names. Many gamemodes write such a list.
	folders = Set( "cfg bin mods scripts settings resource gameinfo.txt motd.txt", true ), -- of the game, which a script can write to
	-- The caller can add words.IsValues( path ), which tells if a file holds nothing but values.
}
local program_endings = Set( "dll exe so dylib bat cmd com scr vbs ps1 msi jar", true )

local keywords = Set( "and break do else elseif end for function if in local not or repeat return then until while", true )
local HOLE = "\1" -- stands for everything in an argument that is not a fixed text

-- A scan can take long, so the caller can hand over a function that is called every now and then, like coroutine.yield.
local function Breathe( scan )
	scan.steps = scan.steps + 1
	if ( scan.pause and scan.steps > 200 ) then
		scan.steps = 0
		scan.pause()
	end
end

local function Note( code, sign, i, detail )
	local found = code.scan.found
	if ( not found[sign] ) then found[sign] = { place = code.outside or code.place[i], detail = "" } end
	local old = found[sign].detail
	detail = gsub( gsub( sub( detail or "", 1, 60 ), HOLE, "..." ), "%c", " " )
	if ( detail ~= "" and len( old ) < 60 and not find( " " .. old .. ",", " " .. detail .. ",", 1, true ) ) then
		if ( old ~= "" ) then detail = old .. ", " .. detail end
		found[sign].detail = detail
	end
end

-- Commands that are everyday words too, and functions that every script uses. They prove nothing in a hidden text.
local everyday = Set( "name say say_team kill explode record volume connect retry crash exit", true )
local everyday_kinds = Set( "remote include read module network input", true )

-- The first risky word in a text: a function that is called, a command at the start of a line, or a web address.
-- With any = true every function and every command counts, wherever it stands.
local function RiskyWord( words, value, any )
	if ( find( value, "https?://" ) ) then return "http://" end
	local from, to, name = find( value, "([A-Za-z_+][A-Za-z0-9_%.]*)" )
	while ( to ) do
		local kind, command = words.functions[name], lower( name )
		if ( kind and ( any or not everyday_kinds[kind] ) and ( any or len( name ) == len( value ) or find( value, "^%s*[%(%[{\"']", to + 1 ) ) ) then
			return name
		elseif ( words.commands[command] and ( any or ( not everyday[command]
			and ( from == 1 or find( sub( value, max( 1, from - 2 ), from - 1 ), "[;\n\"'] ?$" ) ) ) ) ) then
			return name
		end
		from, to, name = find( value, "([A-Za-z_+][A-Za-z0-9_%.]*)", to + 1 )
	end
end

-- The risky word of a text if none of its parts has one
local function Joined( words, value, parts )
	local risky = RiskyWord( words, value, true )
	for k = 1, risky and getn( parts ) or 0 do
		if ( RiskyWord( words, parts[k], true ) ) then return end
	end
	return risky
end

-- Part 1: split the script into words and texts, and read simple hidden texts on the way.
-- Either code.word[i] is set (a name or a sign) or code.text[i] (a fixed text or a number). code.hidden[i] says how many
-- letters of it were written in a hidden way.

local function Push( code, word, text, place, hidden, number )
	local n = code.count + 1
	code.count = n
	code.word[n], code.text[n], code.place[n] = word, text, place
	if ( hidden or code.hidden[n] ) then code.hidden[n], code.hides = hidden, true end
	if ( number or code.number[n] ) then code.number[n] = number end
end

local function Letters( value )
	local _, count = gsub( value, "[A-Za-z]", "" )
	return count
end

local function AddText( code, value, place, hidden, number )
	local n = code.count
	local before = code.text[n - 1]
	if ( code.word[n] == ".." and before and len( before ) < 10000 ) then
		-- "Run" .. "String" is "RunString", and it is hidden if only both parts together make a risky word.
		local left, right, old = sub( before, -40 ), sub( value, 1, 40 ), code.hidden[n - 1]
		local risky = Joined( code.scan.words, left .. right, { left, right } )
		if ( risky ) then
			Note( code, "hidden_word", n - 1, risky )
			hidden = ( hidden or 0 ) + 1
		end
		if ( old ) then hidden = ( hidden or 0 ) + old end
		-- Nobody writes "p" .. "ri" .. "nt" without a reason.
		if ( len( value ) < 4 and find( before, "[A-Za-z]$" ) and find( value, "^[A-Za-z]+$" ) ) then hidden = ( hidden or 0 ) + len( value ) end
		value, place, number = before .. value, code.place[n - 1], nil
		code.count = n - 2
	end
	Push( code, nil, value, place, hidden, number )
end

local function AddWord( code, value, place, hidden )
	local word, n = code.word, code.count
	if ( word[n] == ")" and ( value == "[" or value == "." ) ) then
		-- getfenv( ) and getfenv( 0 ) are the same list as _G.
		local name = word[n - 1] == "(" and n - 2 or n - 3
		if ( word[name] == "getfenv" ) then
			code.count = name - 1
			Push( code, "_G", nil, place )
			n = name
		end
	end
	if ( word[n] == "." and code.scan.words.libraries[ word[n - 1] ] ) then
		-- http.Get is one word, and _G.RunString is RunString
		if ( word[n - 1] ~= "_G" ) then value = word[n - 1] .. "." .. value end
		code.count = n - 2
		if ( value == "string.char" and word[n - 2] == "=" ) then code.spells[ word[n - 3] or "" ] = true end
	end
	Push( code, value, nil, place, hidden )
end

local function IsName( word )
	return word and find( word, "^[A-Za-z_]" ) and not keywords[word]
end

-- Can a value end with this word?
local function EndsValue( word )
	return word == ")" or word == "]" or word == "}" or IsName( word )
end

-- The text that the numbers at the end spell, like 72, 105 for "Hi", the place of what stands before them, and their number.
-- The last result is true if every number could be a letter.
local function Spelled( code )
	local word, open, letters, count, fits = code.word, code.count, {}, 0, true
	while ( code.number[open] or word[open] == "," or word[open] == "-" ) do open = open - 1 end
	for k = open + 1, code.count do
		Breathe( code.scan )
		local number = tonumber( code.text[k] or "" )
		if ( number and number < 1000000000 ) then
			number = word[k - 1] == "-" and -floor( number ) or floor( number )
			fits = fits and number >= 0 and number < 256
			count = count + 1
			letters[count] = char( number - 256 * floor( number / 256 ) )
		end
	end
	return concat( letters ), open, count, fits
end

-- The texts at the end, like "Run", "String", and the place of what stands before them
local function Texts( code )
	local first, parts = code.count, {}
	while ( code.word[first - 1] == "," and code.text[first - 2] ) do first = first - 2 end
	for k = first, code.count, 2 do insert( parts, code.text[k] ) end
	return parts, first - 1
end

local function Reversed( value )
	local letters, length = {}, len( value )
	for k = 1, length do letters[k] = sub( value, length - k + 1, length - k + 1 ) end
	return concat( letters )
end

-- string.gsub( value, from, to ), but only if from is a fixed word or a single sign, because other patterns can take forever
local function Swap( value, from, to )
	if ( not to or from == "" or find( from, "%z" ) or find( to, "%", 1, true ) or len( value ) * ( len( to ) + 1 ) > 1000000 ) then return end
	local rest = gsub( gsub( gsub( from, "%%[^A-Za-z0-9]", "" ), "^%%[acdlpsuwxACDLPSUWX]%+?$", "" ), "^%[[^%^%]%%]+%]%+?$", "" )
	if ( find( rest, "[%^%$%(%)%%%.%[%]%*%+%-%?]" ) and not find( from, "^[%*%+%-%?]$" ) ) then return end
	return ( gsub( value, from, to ) )
end

-- What these functions make out of fixed texts. Scripts hide words with them.
local tricks = {
	["string.reverse"] = Reversed,
	["string.gsub"] = Swap,
	["string.lower"] = lower,
	["string.upper"] = string.upper,
	["string.sub"] = function( value, from, to )
		from, to = tonumber( from ), tonumber( to or "-1" )
		return from and to and sub( value, from, to )
	end,
	["string.format"] = function( value, a, b, c, d )
		local parts, k = { a, b, c, d }, 0
		return gsub( value, "%%[sd]", function() k = k + 1 return parts[k] or "" end )
	end,
	["string.Replace"] = function( value, from, to ) return Swap( value, gsub( from or "", "(%W)", "%%%1" ), to ) end,
	["string.Implode"] = function( between, value ) return value end, -- { "a", "b" } is "ab" here
	["table.concat"] = function( value ) return value end,
}

-- Adds a closing bracket. If everything before it is only a complicated way to write a fixed text, that text takes its place.
local function Close( code, letter, place )
	local word, text, n = code.word, code.text, code.count
	local value, first, hidden, risky
	if ( letter == "]" ) then
		if ( word[n - 1] == "[" and text[n] and EndsValue( word[n - 2] ) and find( text[n], "^[A-Za-z_][A-Za-z0-9_]*$" ) ) then
			-- a["b"] is a.b
			word[n - 1], code.count = ".", n - 1
			return AddWord( code, text[n], place, code.hidden[n] )
		elseif ( word[n - 1] == "[" and code.number[n] and IsName( word[n - 2] ) ) then
			-- a[1] is one word
			code.count = n - 3
			return Push( code, word[n - 2] .. "[" .. text[n] .. "]", nil, place )
		end
	elseif ( code.number[n] ) then
		local letters, open, count, fits = Spelled( code )
		if ( letter == ")" and word[open] == "(" and code.spells[ word[open - 1] or "" ] ) then
			value, first = letters, open - 1 -- string.char( 72, 105 )
		elseif ( letter == ")" and word[open - 1] == "(" and find( text[open] or "", "%c", 1, true ) ) then
			value, first = letters, open - 2 -- string.format( "%c%c", 72, 105 )
		elseif ( letter == "}" and word[open] == "{" and RiskyWord( code.scan.words, letters ) ) then
			value, first = letters, open
		elseif ( count > 3 ) then
			code.lists[n + 1] = { text = letters, depth = 1, long = count > 300 and fits }
		end
		hidden = value and Letters( value )
	elseif ( letter == "}" and text[n] and code.joins ) then
		local parts, open = Texts( code )
		local joined = concat( parts )
		risky = word[open] == "{" and find( joined, "[a-z]" ) and Joined( code.scan.words, joined, parts ) -- not { "Q", "U", "I", "T" }
		if ( risky ) then
			Note( code, "hidden_word", open, risky )
			value, first, hidden = joined, open, 1
		else
			code.lists[n + 1] = { text = joined, depth = 0 }
		end
	end
	if ( letter == ")" and not value and ( text[n] or word[n] == "(" ) ) then
		-- Name( "a", "b" ), ("a"):Name( "b" ) or only ("a")
		local parts, open = {}, n
		if ( text[n] ) then parts, open = Texts( code ) end
		local name, at = word[open - 1] or "", open - 1
		if ( word[open - 2] == ":" and text[open - 3] ) then
			name, at = "string." .. name, open - 3
			insert( parts, 1, text[at] )
		end
		if ( word[open] == "(" and tricks[name] and parts[1] ) then
			value, first = tricks[name]( unpack( parts ) ), at
			if ( name == "string.reverse" or name == "string.gsub" ) then
				hidden = value and Letters( value )
			else
				hidden = value and Joined( code.scan.words, value, parts ) and 1 or code.hidden[at] or code.hidden[n]
			end
		elseif ( open == n - 1 and word[open] == "(" and not code.number[n] and not text[at] and not EndsValue( word[at] ) ) then
			value, first, hidden = text[n], open, code.hidden[n]
		elseif ( parts[2] and code.swaps.count < 10 ) then
			-- s:gsub( "a", "b" ) for a text that is not known
			while ( at > n - 20 and word[at] and word[at] ~= "gsub" and word[at] ~= "string.gsub" ) do at = at - 1 end
			local from, to = parts[ getn( parts ) - 1 ], parts[ getn( parts ) ]
			if ( word[at] and find( word[at], "gsub$" ) and find( to, "^[A-Za-z0-9]*$" ) ) then
				code.swaps.count = code.swaps.count + 1
				code.swaps[code.swaps.count] = { from = from, to = to }
			end
		end
	end
	if ( value ) then
		code.count = first - 1
		return AddText( code, value, place, hidden ~= 0 and hidden or nil )
	end
	AddWord( code, letter, place )
end

local escapes = { n = "\n", r = "\r", t = "\t", a = "\a", b = "\b", f = "\f", v = "\v" }

-- \110 in a text is the letter n, and so is \x6e in GMod 13. Second result: how many ordinary letters were written that way.
local function Decode( value )
	local hidden
	local function Letter( number )
		if ( number > 255 ) then return "" end
		if ( find( char( number ), "[A-Za-z]" ) ) then hidden = ( hidden or 0 ) + 1 end
		return char( number )
	end
	value = gsub( value, "\\x([A-Fa-f0-9][A-Fa-f0-9])", function( digits ) return Letter( tonumber( digits, 16 ) ) end )
	value = gsub( value, "\\(.)([0-9]?[0-9]?)", function( first, more )
		if ( find( first, "[0-9]" ) ) then return Letter( tonumber( first .. more ) ) end
		return ( escapes[first] or first ) .. more
	end )
	return value, hidden
end

-- The text between [[ and ]] or [=[ and ]=] that starts at a place, and the place after it. Nothing if it never ends.
local function LongText( code, source, from )
	local _, open, level = find( source, "^%[(=*)%[", from )
	if ( not open or code.unfinished[level] ) then return end
	local first, last
	if ( code.scan.words.nested ) then
		if ( level ~= "" ) then return end
		local depth, bracket = 1, nil
		last = open
		while ( depth > 0 and last ) do
			first, last, bracket = find( source, "([%[%]])%1", last + 1 )
			depth = depth + ( bracket == "[" and 1 or -1 )
		end
	else
		first, last = find( source, "]" .. level .. "]", open + 1, true )
	end
	if ( first ) then return sub( source, open + 1, first - 1 ), last + 1 end
	code.unfinished[level] = true
end

local function Width( blanks )
	local _, tabs = gsub( blanks, "\t", "" )
	return len( blanks ) + 3 * tabs
end

-- Does the code after these blanks stand far to the right, where an editor does not show it? Either behind other code,
-- or in a line of its own that starts much further right than the lines before and after it.
local function IsFarRight( source, from, to )
	local _, line_end = find( sub( source, from - 1, to ), "^.*\n" )
	local width = Width( sub( source, from + ( line_end or 1 ) - 1, to ) )
	if ( width <= 80 or not line_end ) then return width > 80 end
	local _, _, before = find( sub( source, max( 1, from - 1000 ), from - 2 ), "^.*\n([ \t]*)" )
	local _, _, after = find( source, "\n([ \t]*)%S", to )
	return Width( before or "" ) < width / 2 and Width( after or "" ) < width / 2
end

local function Split( code, source )
	local at, length, names, first, line_end = 1, len( source ), 0, 1, 0
	while ( at <= length ) do
		Breathe( code.scan )
		local start, first_letter = at, nil
		local _, to, word = find( source, "^%s*([A-Za-z_][A-Za-z0-9_]*)", at )
		if ( to ) then
			first_letter = to - len( word ) + 1
			AddWord( code, word, to )
			at = to + 1
			code.names[word] = code.names[word] or to
			names = names + 1
			if ( names == 100 ) then
				-- Ordinary scripts have at most 80 names in a line.
				if ( line_end < first ) then line_end = find( source, "\n", first, true ) or length + 1 end
				if ( line_end >= at ) then Note( code, "squeezed", code.count ) end
				names, first = 0, at
			end
		else
			_, to, word = find( source, "^%s*(%S)", at )
			if ( not to ) then return end
			at, first_letter = to + 1, to
			local two = sub( source, to, to + 1 )
			if ( word == "\"" or word == "'" ) then
				local stops = "[" .. word .. "\\\n]"
				local stop = find( source, stops, at )
				while ( stop and sub( source, stop, stop ) == "\\" ) do stop = find( source, stops, stop + 2 ) end
				stop = stop or length + 1
				local value, hidden = sub( source, at, stop - 1 ), nil
				if ( find( value, "\\", 1, true ) ) then value, hidden = Decode( value ) end
				AddText( code, value, to, hidden )
				at = stop + 1
			elseif ( two == "--" or two == "//" ) then
				local after
				if ( two == "--" ) then _, after = LongText( code, source, to + 2 ) end
				at = after or ( find( source, "\n", to, true ) or length ) + 1
			elseif ( two == "/*" and not code.unfinished["/*"] ) then
				local _, last = find( source, "*/", to + 2, true )
				if ( last ) then at = last + 1 else code.unfinished["/*"] = true end
			elseif ( find( two, "^%.?[0-9]" ) ) then
				_, at, word = find( source, "^([A-Za-z0-9_%.]+)", to )
				AddText( code, word, to, nil, true )
				at = at + 1
			elseif ( word == ")" or word == "]" or word == "}" ) then
				Close( code, word, to )
			elseif ( sub( source, to, to + 2 ) == "..." ) then
				AddWord( code, "...", to )
				at = to + 3
			elseif ( two == ".." or find( two, "^[=~<>!]=" ) ) then
				AddWord( code, two, to )
				at = to + 2
			else
				local value, after
				if ( word == "[" ) then value, after = LongText( code, source, to ) end
				if ( value ) then AddText( code, value, to ) else AddWord( code, word, to ) end
				at = after or at
				if ( find( word, "[\128-\255]" ) ) then Note( code, "letters", code.count ) end
			end
		end
		if ( first_letter - start > 20 and code.place[code.count] == to and IsFarRight( source, start, first_letter - 1 ) ) then
			Note( code, "far_right", code.count )
		end
	end
end

-- Part 2: read texts that the script would only unscramble while it runs: pairs of hex digits, base64, lists of numbers,
-- texts written backwards, and all of that with one fixed number added to every letter or xor-ed with it.

-- Both undo what was done to a letter: Minus( a + b, b ) is a, and Xor( Xor( a, b ), b ) is a too.
local function Minus( a, b )
	return a < b and a - b + 256 or a - b
end

local xors = {}
local function Xor( a, b )
	local at = a * 256 + b
	if ( not xors[at] ) then
		local result, bit = 0, 1
		while ( a > 0 or b > 0 ) do
			local half_a, half_b = floor( a / 2 ), floor( b / 2 )
			if ( a - 2 * half_a ~= b - 2 * half_b ) then result = result + bit end
			a, b, bit = half_a, half_b, bit * 2
		end
		xors[at] = result
	end
	return xors[at]
end

-- The steps from letter to letter. They stay the same, whatever the fixed number is.
local function Steps( value, Take, scan )
	local steps, last = {}, byte( value )
	for k = 2, len( value ) do
		if ( scan ) then Breathe( scan ) end
		local this = byte( value, k )
		steps[k - 1] = char( Take( this, last ) )
		last = this
	end
	return concat( steps )
end

-- Words that show that a text is Lua, English or risky. Their steps lead to the fixed number.
local clues = { count = 0 }
local function AddClue( word )
	for turn = 1, 4 do
		local Take, reversed = turn > 2 and Xor or Minus, turn == 2 or turn == 4
		local written = reversed and Reversed( word ) or word
		clues.count = clues.count + 1
		clues[clues.count] = { steps = Steps( written, Take ), first = byte( written ), length = len( word ), Take = Take, reversed = reversed }
	end
	return ""
end
gsub( "function|return|local |string|print|player|timer|false|while |repeat|until |elseif| then|concommand|http|Fetch|http://|https://"
	.. "|STEAM_0:| the | and | you | this | that | with |harmless", "[^|]+", AddClue )
for _, list in pairs( { functions, functions9, commands } ) do
	for word in pairs( list ) do if ( len( word ) > 3 ) then AddClue( word ) end end
end

local backwards = {}
gsub( "function RunString print return http:// Command SendLua disconnect", "%S+", function( word ) backwards[ Reversed( word ) ] = true return "" end )

local function FromHex( value )
	if ( find( value, "[G-WYZg-wyz]" ) ) then return end
	value = gsub( gsub( value, "0[xX]", "" ), "[^0-9A-Fa-f]", "" )
	if ( len( value ) < 8 or floor( len( value ) / 2 ) * 2 ~= len( value ) ) then return end
	return ( gsub( value, "..", function( pair ) return char( tonumber( pair, 16 ) ) end ) )
end

local function FromNumbers( value )
	if ( find( value, "[A-Za-z]" ) or not find( value, "[0-9][^0-9]*[0-9]" ) ) then return end
	local letters, count = {}, 0
	gsub( value, "[0-9][0-9]?[0-9]?", function( digits )
		count = count + 1
		letters[count] = char( tonumber( digits ) - 256 * floor( tonumber( digits ) / 256 ) )
		return ""
	end )
	return concat( letters )
end

-- The numbers behind the 64 signs of a base64 alphabet, or nothing if the text is no such alphabet
local function Alphabet( value )
	local numbers = {}
	if ( len( value ) < 64 or len( value ) > 66 ) then return end
	for k = 1, 64 do
		if ( numbers[ sub( value, k, k ) ] ) then return end
		numbers[ sub( value, k, k ) ] = k - 1
	end
	return numbers
end
local base64 = Alphabet( "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/" )
local powers = { [0] = 1, [2] = 4, [4] = 16 }

local function FromBase64( value, numbers, scan )
	local letters, count, bits, size = {}, 0, 0, 0
	for k = 1, len( value ) do
		Breathe( scan )
		local number = numbers[ sub( value, k, k ) ]
		if ( number ) then
			bits, size = bits * 64 + number, size + 6
			if ( size >= 8 ) then
				size = size - 8
				local this = floor( bits / powers[size] )
				count, bits = count + 1, bits - this * powers[size]
				letters[count] = char( this )
			end
		elseif ( not find( sub( value, k, k ), "[=%s]" ) ) then
			return
		end
	end
	return concat( letters )
end

-- Adds what a text says if it is read in one of these ways. pieces.plain has the texts themselves.
local function AddPieces( pieces, i, value, alphabets, scan, depth )
	if ( not value or len( value ) < 4 or depth > 3 ) then return end
	value = sub( value, 1, 100000 )
	if ( pieces.room < len( value ) ) then return end
	pieces.room = pieces.room - len( value )
	local list = depth == 0 and pieces.plain or pieces.other
	list.count = list.count + 1
	list[list.count] = { i = i, raw = value, from = list.size + 1, tries = 0 }
	list.size = list.size + len( value )
	AddPieces( pieces, i, FromHex( value ), alphabets, scan, depth + 1 )
	AddPieces( pieces, i, FromNumbers( value ), alphabets, scan, depth + 1 )
	for k = 1, alphabets.count do AddPieces( pieces, i, FromBase64( value, alphabets[k], scan ), alphabets, scan, depth + 1 ) end
end

local function PieceAt( list, place )
	local low, high = 1, list.count
	while ( low < high ) do
		local middle = floor( ( low + high + 1 ) / 2 )
		if ( list[middle].from <= place ) then low = middle else high = middle - 1 end
	end
	return list[low]
end

-- The text of a piece, if it makes sense when it is read in this way
local function Undo( piece, way, scan )
	local letters, raw = {}, piece.raw
	for k = 1, len( raw ) do
		Breathe( scan )
		letters[k] = char( way.Take( byte( raw, k ), way.key ) )
	end
	local value = concat( letters )
	local _, strange = gsub( value, "[^\t\n\r -~]", "" )
	if ( strange * 20 <= len( value ) ) then return way.reversed and Reversed( value ) or value end
end

-- Looks for the clues in a list of pieces and fills in piece.value, the readable text.
local function Solve( list, scan )
	local raws, ways, callers = {}, { count = 0 }, {}
	for k = 1, list.count do raws[k] = list[k].raw end
	local all = concat( raws )
	local steps = { [Minus] = Steps( all, Minus, scan ), [Xor] = Steps( all, Xor, scan ) }
	for k = 1, clues.count do
		local clue = clues[k]
		local at = find( steps[clue.Take], clue.steps, 1, true )
		while ( at ) do
			Breathe( scan )
			local key, fits = clue.Take( byte( all, at ), clue.first ), nil
			if ( list.plain ) then
				-- Ordinary words are everywhere here, and 32 only changes capital letters.
				fits = ( key == 0 and clue.reversed and clue.length > 5 ) or ( clue.length > 7 and key ~= 0 and key ~= 32 and key ~= 224 )
			else
				fits = clue.length > 4 or clue.length == len( PieceAt( list, at ).raw )
			end
			local piece = fits and PieceAt( list, at )
			if ( piece and not piece.value and piece.tries < 5 ) then
				local way = { Take = clue.Take, key = key, reversed = clue.reversed }
				piece.tries = piece.tries + 1
				piece.value = Undo( piece, way, scan )
				if ( piece.value and ways.count < 8 ) then
					ways.count = ways.count + 1
					ways[ways.count] = way
					if ( piece.caller ) then callers[piece.caller] = way end
				end
			end
			at = find( steps[clue.Take], clue.steps, at + 1, true )
		end
	end
	-- The others are most likely scrambled in the same way.
	for k = 1, list.count do
		local piece = list[k]
		for n = 1, list.plain and 0 or ways.count do piece.value = piece.value or Undo( piece, ways[n], scan ) end
		if ( not piece.value and callers[ piece.caller or "" ] ) then piece.value = Undo( piece, callers[piece.caller], scan ) end
	end
end

-- Fills code.found with the texts that can be read in this way: { { i = place, value = text }, ... }
local function Unscramble( code, source )
	local scan, word, text, search = code.scan, code.word, code.text, code.hides
	search = search or find( source, "[^A-Za-z]char[^A-Za-z]" ) or find( source, "%c", 1, true )
		or find( source, "[Dd]ecode" ) or find( source, "[Bb]ase64" ) or find( source, "[Dd]ecrypt" ) -- done by a function of another file
	for reversed in pairs( backwards ) do search = search or find( source, reversed, 1, true ) end

	local function Found( i, value )
		code.found.count = code.found.count + 1
		code.found[code.found.count] = { i = i, value = value }
		code.read[i] = true
	end
	local plain, other = { count = 0, size = 0, plain = true }, { count = 0, size = 0 }
	local pieces, alphabets = { plain = plain, other = other, room = 1000000 }, { base64, count = 1 }
	for i = 1, search and code.count or 0 do
		local numbers = text[i] and Alphabet( text[i] )
		if ( numbers and alphabets.count < 4 ) then
			alphabets.count = alphabets.count + 1
			alphabets[alphabets.count] = numbers
		end
	end
	for i = 1, code.count do
		Breathe( scan )
		local value, first = not code.number[i] and text[i], plain.count + 1
		if ( search and value ) then
			AddPieces( pieces, i, value, alphabets, scan, 0 )
			local caller = word[i - 1] == "(" and word[i - 2] or word[i - 1]
			if ( plain[first] and IsName( caller ) ) then plain[first].caller = caller end
		elseif ( search and code.lists[i] ) then
			AddPieces( pieces, i, code.lists[i].text, alphabets, scan, code.lists[i].depth )
		end
		if ( value and code.swaps.count > 0 ) then
			local swapped = value
			for k = 1, code.swaps.count do swapped = Swap( swapped, code.swaps[k].from, code.swaps[k].to ) or swapped end
			if ( swapped ~= value and RiskyWord( scan.words, swapped ) and not RiskyWord( scan.words, value, true ) ) then Found( i, swapped ) end
		end
	end
	for turn = 1, 2 do
		local list = turn == 1 and plain or other
		if ( list.count > 0 ) then Solve( list, scan ) end
		for k = 1, list.count do
			if ( list[k].value ) then Found( list[k].i, list[k].value ) end
		end
	end
	for i, list in pairs( code.lists ) do
		if ( search and list.long and not code.read[i] ) then scan.long_text = { place = code.place[i], detail = "" } end
	end
end

-- Many names that nobody can tell apart, like lIl1I, or that make no sense, like kX7qRz2W. Ordinary scripts have at most
-- one name of the second kind in six.
local function CheckNames( code )
	local all, alike, strange, place = 0, 0, 0, nil
	for name, at in pairs( code.names ) do
		local odd = find( name, "^[lI1O0_][lI1O0_][lI1O0_][lI1O0_]+$" )
		if ( odd ) then alike = alike + 1 end
		if ( not odd and len( name ) > 7 ) then
			local rest, parts = gsub( name, "[A-Z]+[a-z]*", " " )
			local _, words = gsub( rest, "[a-z]+", "" )
			local _, numbers = gsub( rest, "[0-9]+", "" )
			odd = ( parts + words + numbers ) * 3 > len( name ) or not find( name, "[aeiouAEIOU]" )
			if ( odd ) then strange = strange + 1 end
		end
		if ( odd ) then place = min( at, place or at ) end
		all = all + 1
	end
	if ( alike > 2 or ( strange > 7 and strange * 4 > all ) ) then
		code.scan.found.scrambled = code.scan.found.scrambled or { place = code.outside or place, detail = "" }
	end
end

-- Part 3: go through the words and look for signs.

-- What is known about a value is a table with some of these:
-- text: it is this text, with a HOLE for every part that is not fixed.
-- kind, name, argument: it is a function of this kind, and this argument is the risky one.
-- file: its text was read from this file. web: it comes from a website. people: other people can send it.
-- personal: it holds a name, a Steam ID, chat or a password. page: it is a web page on the screen, or a panel around one.
-- shared: it is the list of functions that all players or panels have. list: it is this list of functions, like _G or http.
-- wraps, position: it is a parameter of the function that wraps describes, at this position.
local nothing = {}
local sources = { received = { people = true }, personal = { personal = true }, metatable = { shared = true } }
local web, people, chat = { web = true }, { people = true }, { people = true, personal = true }
local function Events()
	return Set( "PlayerAuthed PlayerConnect", sources.personal, Set( "PlayerSay OnPlayerChat eventPlayerSay", chat ) )
end
local events = Events()

local function Find( code, name, before )
	local scope = code.scope
	if ( before == "." or before == ":" ) then return code.scan.fields[name] end
	while ( scope and not scope.names[name] ) do scope = scope.outer end
	return scope and scope.names[name]
end

-- What is known about the name at k. Variables belong to the function around them, fields like a.b to the whole script.
local function Known( code, k )
	local word = code.word
	local value = Find( code, word[k], word[k - 1] )
	if ( value ) then return value end
	-- What stands in a list comes from the same place as the list: a[1] and a.b from a.
	for at = k, k - 6, -2 do
		local _, _, list = find( word[at] or "", "^([^%[]+)" )
		value = list and Find( code, list, word[at - 1] ) or nothing
		if ( value.file or value.web or value.people or value.personal ) then
			return { file = value.file, web = value.web, people = value.people, personal = value.personal }
		end
		if ( word[at - 1] ~= "." ) then return end
	end
end

-- Remembers what is known about a name. before: the word before it. first: the word before the first of several names.
local function Bind( code, name, before, value, first )
	local scope = code.scope
	if ( not IsName( name ) ) then return end
	if ( value.kind or value.list ) then code.scan.renamed[name] = true end
	if ( before == "." or before == ":" or scope.braces > 0 ) then
		code.scan.fields[name] = value
	else
		if ( first ~= "local" and first ~= "for" ) then
			while ( scope.outer and not scope.names[name] ) do scope = scope.outer end
		end
		scope.names[name] = value
	end
end

local statement = Set( ") ] } , ; = local if for in function return end then do while repeat until else elseif", true )
local operators = Set( "and or not", true )

-- Does a value end before k? Two names in a row belong to two statements, as in a = b c = d.
local function Ends( code, k )
	local w = code.word[k]
	if ( not w ) then return k > code.count end
	return statement[w] or ( find( w, "^[A-Za-z_]" ) and not operators[w] and ( code.text[k - 1] or EndsValue( code.word[k - 1] ) ) )
end

-- The text of the value that starts at a place, with a HOLE for every part that is not fixed, and the place after the value.
-- The third result is true if a variable holds a part of it, because that one can change.
local function TextOf( code, from )
	local word, text, value, varies, depth, k = code.word, code.text, "", false, 0, from
	while ( k <= code.count and k < from + 100 and ( depth > 0 or k == from or not Ends( code, k ) ) ) do
		local w, after = word[k], word[k + 1]
		if ( w == ")" or w == "}" or w == "]" ) then
			depth = depth - 1
		elseif ( w ~= ".." and w ~= "." and w ~= ":" and after ~= "." and after ~= ":" ) then
			local variable = depth == 0 and not text[k] and ( Known( code, k ) or nothing ).text
			local part, hole = depth == 0 and text[k] or variable or HOLE, sub( value, -1 ) == HOLE
			if ( variable ) then varies = true end
			if ( part ~= HOLE and value ~= "" and not hole ) then
				local left, right = sub( value, -40 ), sub( part, 1, 40 )
				local risky = Joined( code.scan.words, left .. right, { left, right } )
				if ( risky ) then Note( code, "hidden_word", k, risky ) end
			end
			if ( value ~= "" and len( value ) + len( part ) > 10000 ) then part = HOLE end
			if ( part ~= HOLE or not hole ) then value = value .. part end
		end
		if ( w == "(" or w == "{" or w == "[" ) then depth = depth + 1 end
		k = k + 1
	end
	code.scan.steps = code.scan.steps + 10 + len( value ) / 100
	return value, k, varies
end

-- The arguments of the call whose name is at i as texts, their number and the places where they start.
-- Knows Name( a, b ), Name "a", Name[ a ] and also timer.Simple( 1, Name, a, b ).
local function Arguments( code, i )
	local word, list, count, places, varies, k = code.word, {}, 0, {}, {}, i + 1
	if ( code.text[k] ) then return { code.text[k] }, 1, { k }, varies end
	if ( ( word[k] ~= "(" and word[k] ~= "," and word[k] ~= "[" ) or word[k + 1] == ")" ) then return list, 0, places, varies end
	repeat
		count = count + 1
		places[count] = k + 1
		list[count], k, varies[count] = TextOf( code, k + 1 )
	until ( word[k] ~= "," or count == 50 )
	return list, count, places, varies
end

-- Which function is _G[ "Run" .. part ]? The name of the list, here _G, stands at i. Second result: the place of the last bracket.
local function Index( code, i, list )
	local name, k = TextOf( code, i + 2 )
	return list == "_G" and name or list .. "." .. name, k
end

-- What is known about the value that starts at a place
local function Value( code, from )
	local word, scan, last = code.word, code.scan, from
	while ( word[last + 1] == "." ) do last = last + 2 end
	if ( Ends( code, from ) ) then return nothing end
	local functions, list = scan.words.functions, word[last]
	if ( not scan.words.libraries[ list or "" ] ) then list = ( Known( code, last ) or nothing ).list end
	if ( Ends( code, last + 1 ) and word[last] ) then
		local kind = functions[ word[last] ]
		return kind and { kind = kind, name = word[last] } or Known( code, last ) or ( list and { list = list } ) or nothing
	elseif ( list and word[last + 1] == "[" ) then
		local name, stop = Index( code, last, list )
		if ( Ends( code, stop + 1 ) ) then return functions[name] and { kind = functions[name], name = name } or nothing end
	end
	local value, depth, text = {}, 0, TextOf( code, from )
	scan.steps = scan.steps + 5
	for k = from, min( code.count, from + 60 ) do
		local w = word[k]
		if ( depth == 0 and k > from and Ends( code, k ) ) then break end
		if ( w == ")" or w == "}" or w == "]" ) then
			depth = depth - 1
		elseif ( w == "(" or w == "{" or w == "[" ) then
			depth = depth + 1
		elseif ( w ) then
			local kind, found = functions[w] or code.helpers[w], Known( code, k )
			if ( kind == "read" or ( found and found.kind == "read" ) ) then
				found = { file = Arguments( code, k )[1] or HOLE }
			elseif ( kind == "create" ) then
				local list, count, places = Arguments( code, k )
				local panel = { html = find( list[1] or "", "HTML$" ), scope = code.scope }
				local around = count > 1 and ( Known( code, places[2] ) or nothing ).page
				if ( panel.html and around ) then around.html = true end
				found = { page = panel }
			elseif ( kind == "setting" ) then
				-- GetConVarString( "rcon_password" ) or, in GMod 9, _PlayerInfo( id, "name" )
				local list = Arguments( code, k )
				found = ( find( list[1] or "", "password" ) and sources.personal ) or ( list[2] == "name" and people ) or nil
			elseif ( kind ~= "personal" or word[k - 1] == ":" or ( word[k - 1] == "." and word[k + 1] == "(" ) ) then
				found = sources[kind] or found
			end
			for what, detail in pairs( found or nothing ) do value[what] = value[what] or detail end
		end
	end
	value.kind, value.list = nil, nil
	-- Joined texts take memory each time.
	value.text = text ~= HOLE and len( text ) < ( Ends( code, from + 1 ) and 10000 or 1000 ) and text or nil
	return next( value ) and value or nothing
end

-- Looks for risky commands in a console line and returns one. Like the game, it splits the line at ; and at line ends.
local function CheckLine( code, i, line )
	local scan = code.scan
	if ( scan.left < len( line ) ) then return end
	scan.left = scan.left - len( line )
	local risky
	local _, to, part = find( line, "([^;\n]+)" )
	while ( to ) do
		local _, _, command, rest = find( lower( part ), "^[%s\"]*([^%s\"]+)(.*)" )
		local sign = command and scan.words.commands[command]
		if ( command == "setinfo" and find( rest, "^[%s\"]*name" ) ) then sign = "name" end
		if ( command == "ulx" and find( rest, "^[%s\"]*adduser" ) ) then sign = "admin" end
		if ( command == "ent_fire" or command == "ent_create" ) then sign = ( find( rest, "command" ) or find( rest, "lua_run" ) ) and "code" end
		if ( sign ) then
			Note( code, sign, i, command )
			risky = command
		end
		_, to, part = find( line, "([^;\n]+)", to + 1 )
	end
	return risky
end

local function CheckText( code, i, value )
	local after = code.word[i + 1]
	local _, _, host = find( value, "https?://([A-Za-z0-9%-%.]*)" )
	if ( find( value, "[Ll]ua/init/" ) or find( value, "%.lua\"%s*\"file" ) ) then code.scan.names_script = true end
	if ( find( lower( value ), "s_antivirus", 1, true ) ) then Note( code, "own_files", i ) end
	if ( find( value, "%.[A-Za-z]" ) ) then
		local from, to = find( value, "[A-Za-z0-9%-%.]+" )
		while ( from ) do
			local name = to - from < 100 and lower( sub( value, from, to ) )
			while ( name ) do
				if ( rules.bad_hosts[name] ) then Note( code, host and "bad_host" or "names_host", i, name .. ", " .. rules.bad_hosts[name] ) end
				_, _, name = find( name, "%.(.+)" ) -- a.kvac.cz, then kvac.cz
			end
			from, to = find( value, "[A-Za-z0-9%-%.]+", to + 1 )
		end
		if ( find( value, "/f%.php%?key=" ) or find( value, "/link/[A-Za-z0-9_%-]+%.php%?key=" ) ) then Note( code, "bad_form", i, host ) end
	end
	if ( host and ( after == ".." or after == "," ) ) then
		local sent = Value( code, i + 2 )
		if ( sent.personal or sent.file ) then Note( code, "personal", i, host ) end
	end
	if ( len( value ) > 1000 and not code.read[i] and not code.hidden[i] ) then
		local _, spaces = gsub( value, "%s", "" )
		if ( spaces * 30 < len( value ) ) then code.scan.long_text = { place = code.place[i], detail = "" } end
	end
	local _, _, id = find( value, "(STEAM_[0-9]:[0-9]:[0-9]+)" )
	if ( id ) then Note( code, "player", i, id ) end
	if ( find( value, "^point_[A-Za-z]+command$" ) or value == "lua_run" ) then Note( code, "code", i, value ) end
	-- Hebrew and Arabic (\214 to \219) are written with invisible signs for the direction.
	if ( find( value, "[\194-\239]" ) and ( ( find( value, "\226\128[\139-\143\170-\174]" ) and not find( value, "[\214-\219][\128-\191]" ) )
		or find( value, "\226\129[\160-\164]" ) or find( value, "\239\187\191" ) or find( value, "[A-Za-z][\206-\209][\128-\191][A-Za-z]" ) ) ) then
		Note( code, "letters", i )
	end
end

-- The place of the first word of a.b.c, where i is the place of the last one
local function First( code, i )
	local stop = i - 40
	while ( i > stop and ( code.word[i - 1] == "." or code.word[i - 1] == ":" ) ) do i = i - 2 end
	return i
end

-- The name at i gets a new value. Is it a function of the game, like RunString or _R.Player.ConCommand?
local function CheckReplaced( code, i )
	local word, name, first = code.word, code.word[i], First( code, i )
	local wiped = code.helpers[name] == "globals" and word[i + 2] == "nil"
	if ( not wiped and not code.scan.words.functions[name] and code.helpers[name] ~= "trusted" ) then return end
	if ( first < i and word[first] ~= "_R" and not ( Known( code, first ) or nothing ).shared ) then return end
	local before = word[first - 1]
	if ( before == "function" ) then before = word[first - 2] end
	if ( before ~= "local" and before ~= "," and before ~= "{" ) then Note( code, "replaces", i, name ) end
end

-- Something at i is not known before the script runs, or it can change. That matters for the weapons of GMod 9.
local function Unknown( code, i )
	if ( code.scan.words.nested ) then Note( code, "unknown", i ) end
end

-- The value that starts at a place is run as code or as a console command at i. Where does it come from?
local function CheckSource( code, i, place, kind, name )
	local scan, scope, value = code.scan, code.scope, Value( code, place )
	if ( value.wraps ) then
		-- function Run( a ) RunString( a ) end: from now on Run is like RunString.
		value.wraps.kind, value.wraps.argument = kind, value.position
		scan.renamed[ value.wraps.name or "" ] = true
	end
	if ( value.web or ( kind ~= "command" and not value.file and not value.people and not ( value.wraps and value.wraps.seen ) ) ) then
		scan.runs = true
	end
	while ( scope and not scope.trusted ) do scope = scope.outer end
	if ( value.file ) then
		local path = lower( value.file )
		local script = find( path, "%.lua$" ) or ( find( path, "^lua/" ) and sub( path, -1 ) == HOLE )
		scan.files[path] = scan.files[path] or { code = code, i = i, path = value.file, script = script } -- see Check
	elseif ( value.people and not scope and name ~= "ConCommand" ) then
		Note( code, "remote", i )
	else
		return kind ~= "command"
	end
end

local Look -- comes further down
local handlers = {}

function handlers.run( code, i, name, argument, kind )
	local list, count, places, varies = Arguments( code, i )
	argument = argument or ( name == "_SWEPRunString" and 2 ) or 1
	local value = list[argument]
	if ( value ) then
		Look( code, value, i )
		local hole = find( value, HOLE, 1, true )
		if ( ( kind == "send" or name == "loadstring" ) and ( hole or varies[argument] ) ) then Unknown( code, i ) end
		if ( not hole ) then return end
		-- SendLua( "Hint( '" .. name .. "' )" ) is everyday, so there only a text that is not known at all counts.
		if ( kind == "send" and value ~= HOLE ) then return end
		if ( CheckSource( code, i, places[argument], kind, name ) and find( value, "^[%s;]*" .. HOLE ) ) then Note( code, "builds_code", i ) end
	elseif ( count == 0 ) then
		-- http.Get( address, "", RunString ) and { RunString } hand the function on.
		local first = First( code, i )
		local before = code.word[first - 1]
		if ( before == "," or before == "{" or ( before == "(" and IsName( code.word[first - 2] ) and code.word[first - 2] ~= "type" ) ) then
			code.scan.runs = true
			Note( code, "builds_code", i )
		end
	end
end
handlers.send = handlers.run

function handlers.command( code, i, name, argument )
	local list, count, places, varies = Arguments( code, i )
	local line = argument and ( list[argument] or "" ) or concat( list, name == "RunConsoleCommand" and " " or "\n" )
	if ( count == 0 or varies[1] or find( line, HOLE, 1, true ) ) then Unknown( code, i ) end
	if ( count == 0 ) then return end
	local risky = CheckLine( code, i, line )
	if ( risky and code.hidden[ places[argument or 1] ] ) then Note( code, "hidden_word", i, risky ) end
	if ( find( line, "^[%s\"]*" .. HOLE ) ) then CheckSource( code, i, places[argument or 1], "command", name ) end
end

function handlers.page( code, i, name )
	local list, count, places = Arguments( code, i )
	if ( count == 0 ) then return end
	local _, _, host = find( list[1], "[A-Za-z]+://([A-Za-z0-9%-%.]+)" )
	local sent = Value( code, places[1] )
	CheckText( code, i, list[1] ) -- the address can stand in several variables
	if ( sent.personal or ( sent.file and host ) ) then
		Note( code, "personal", i, host )
	elseif ( host or name ~= "SetHTML" ) then
		Note( code, "web", i, host )
	end
end

function handlers.fetch( code, i )
	code.scan.fetches = true
	handlers.page( code, i )
end

function handlers.remote( code, i, name )
	local command = lower( Arguments( code, i )[1] or "" )
	local sign = code.scan.words.commands[command]
	if ( ( name == "concommand.Add" or name == "CONCOMMAND" ) and ( sign == "close" or sign == "leave" or sign == "keys" or sign == "menu" ) ) then
		Note( code, "takes_command", i, command )
	end
end

function handlers.trusted( code )
	if ( code.scope.own ) then code.scope.trusted = true end
end

function handlers.program( code, i, name )
	Note( code, "program", i, name )
end

function handlers.module( code, i )
	local module, before, words = Arguments( code, i )[1], code.word[i - 1], code.scan.words
	if ( not module or before == "." or before == ":" or words.modules[ lower( module ) ] ) then return end
	if ( not words.IsLuaModule or not words.IsLuaModule( module ) ) then Note( code, "program", i, module ) end
end

function handlers.include( code, i, name )
	local list, _, _, varies = Arguments( code, i )
	local argument, before = ( name == "_PlayerGiveSWEP" or name == "_WeaponScriptedAssign" ) and 2 or 1, code.word[i - 1]
	local path = list[argument] or ""
	if ( before == "." or before == ":" ) then return end
	if ( code.scan.words.nested and not find( path, "..", 1, true ) ) then
		-- In GMod 9 this is a file in the folder lua, and the caller looks into that one too.
		if ( path == "" or varies[argument] or find( path, HOLE, 1, true ) ) then Unknown( code, i ) else code.scan.opens[path] = true end
		return
	end
	if ( find( path, "%.[A-Za-z0-9]+$" ) and not find( lower( path ), "%.lua$" ) ) then Note( code, "run_file", i, path ) else Unknown( code, i ) end
end

function handlers.deletes( code, i, name )
	Note( code, "deletes", i, Arguments( code, i )[1] )
end

-- _EntFire( id, "Command", "say hello", 0 ) and _EntSetKeyValue( id, "OnTrigger", "x,Command,say hello,0,1" )
function handlers.input( code, i )
	local list, _, places, varies = Arguments( code, i )
	local input, value = lower( list[2] or HOLE ), list[3] or ""
	if ( input == "addoutput" ) then -- it does the same as _EntSetKeyValue, and the first word is the key
		local _, stop, first = find( value, "^(%S+)%s*" )
		if ( first ) then input, value = lower( first ), sub( value, stop + 1 ) end
		varies[2] = not code.text[ places[3] or 0 ]
	end
	if ( input == "command" or find( lower( value ), "command[,:]" ) ) then Note( code, "code", i, "Command" ) end
	local script = find( input, "script$" )
	if ( varies[2] or find( input, HOLE, 1, true ) or ( script and ( varies[3] or find( value, HOLE, 1, true ) ) ) ) then
		Unknown( code, i )
	elseif ( script ) then
		code.scan.opens[value] = true
	end
end

function handlers.write( code, i )
	local list, _, places, varies = Arguments( code, i )
	local path, scan = list[1] or "", code.scan
	local small, text = lower( path ), places[2] and Value( code, places[2] ) or nothing
	local _, _, folder = find( small, "^[/.\\]*([^/\\]*)" )
	local _, _, ending = find( small, "%.([a-z0-9]+)$" )
	if ( text.web or text.people ) then scan.saves[small] = false elseif ( scan.saves[small] == nil ) then scan.saves[small] = true end
	if ( varies[1] or find( small, HOLE, 1, true ) or not ending ) then Unknown( code, i ) end
	if ( scan.words.folders and scan.words.folders[folder] ) then Note( code, "write_game", i, path ) end
	if ( not ending or ending == "txt" ) then return end
	if ( scan.words.downloads and ending == "res" ) then
		scan.list = scan.list or { place = code.outside or code.place[i], detail = "" }
	elseif ( scan.words.downloads and ( ending == "lua" or ( find( small, "^lua/" ) and not program_endings[ending] ) )
		and not find( small, "lua/init/", 1, true ) and find( gsub( small, "^lua/", "" ), "^[a-z0-9_]+/" ) ) then
		scan.scripts[small] = scan.scripts[small] or { code = code, i = i, path = path } -- some gamemodes keep their own data like this
	else
		Note( code, program_endings[ending] and "write_program" or "write_file", i, path )
	end
end

function handlers.admin( code, i )
	if ( not find( lower( concat( Arguments( code, i ), " " ) ), "admin" ) ) then return end
	for k = i - 10, i do
		if ( code.word[k] == "IsListenServerHost" ) then return end -- the host is admin anyway
	end
	Note( code, "admin", i )
end

function handlers.network( code, i )
	if ( lower( Arguments( code, i )[1] or "" ) == "usergroup" ) then handlers.admin( code, i ) end
end

-- ply:UniqueID() == "123456" is a rule for one player
function handlers.personal( code, i, name )
	local number = code.text[i + 4]
	if ( ( name == "UniqueID" or name == "SteamID64" or name == "IPAddress" ) and code.word[i + 3] == "==" and find( number or "", "^[0-9][0-9.:]+$" ) ) then
		Note( code, "player", i, number )
	end
end

function handlers.kick( code, i, name )
	if ( code.word[i - 1] == ":" and code.word[i - 2] ~= "self" ) then Note( code, "kick", i, name ) end
end

function handlers.debug( code, i, name )
	Note( code, "debug", i, name )
end

handlers.unknown = Unknown

-- A function that nobody can see beforehand is called: _G[ something ]( ) or, after for name, func in pairs( _G ), func( )
function handlers.hidden( code, i, argument )
	if ( code.word[i + 1] ~= "(" ) then return end
	Note( code, "hidden_call", i )
	if ( Value( code, i + 2 ).web ) then code.scan.runs = true end
end

-- _G[ something ]
function handlers.globals( code, i, list )
	local word = code.word
	if ( word[i + 1] ~= "[" ) then
		if ( word[i + 1] ~= "." and list == "_G" ) then Unknown( code, i ) end
		return
	end
	local name, stop = Index( code, i, list )
	if ( find( name, HOLE, 1, true ) or list == "_R" ) then
		if ( list == "_G" ) then handlers.hidden( code, stop ) end
	else
		-- The name is known. From here on it stands in the place of the last bracket.
		local risky = RiskyWord( code.scan.words, name )
		if ( risky ) then Note( code, stop > i + 3 and "hidden_word" or "hidden_call", i, risky ) end
		word[stop] = name
		code.skip = stop - 1
	end
end

-- while true do end, also with brackets or a number
function handlers.loop( code, i )
	local word, k = code.word, i + 1
	while ( word[k] == "(" ) do k = k + 1 end
	local endless = word[k] == "true" or code.number[k]
	if ( word[k] == "not" ) then
		k = k + 1
		endless = word[k] == "false" or word[k] == "nil"
	end
	repeat k = k + 1 until ( word[k] ~= ")" )
	if ( endless and word[k] == "do" and word[k + 1] == "end" ) then Note( code, "close", i, "endless loop" ) end
end

-- Is a web page, or the panel around it, made visible or invisible here?
function handlers.show( code, i, name )
	local page, list, first = code.word[i - 1] == ":" and ( Known( code, i - 2 ) or nothing ).page, Arguments( code, i ), code.word[i + 2]
	if ( not page ) then return end
	local hides = ( name == "SetVisible" and first == "false" ) or ( name == "SetPaintedManually" and first == "true" ) or ( name == "SetAlpha" and list[1] == "0" )
	if ( name == "SetSize" or name == "SetWide" or name == "SetTall" ) then
		hides = ( tonumber( list[1] or "" ) or 99 ) <= 10 and ( tonumber( list[2] or list[1] or "" ) or 99 ) <= 10
	elseif ( name == "SetPos" ) then
		-- SetPos( -5000, 0 ) and SetPos( ScrW(), 0 )
		hides = ( first == "-" and ( tonumber( code.text[i + 3] or "" ) or 0 ) > 999 ) or ( first == "ScrW" and code.word[i + 5] == "," )
	end
	-- Each of these functions can hide the page, and only the same one shows it again. A button that closes a window is
	-- in another function than the one that made the window.
	if ( not hides ) then page[name] = false elseif ( page[name] == nil and page.scope == code.scope ) then page[name] = i end
	code.pages[page] = true
end

-- Something draws the page by hand, so it is on the screen.
function handlers.draws( code, i )
	local page = code.word[i - 1] == ":" and ( Known( code, i - 2 ) or nothing ).page
	if ( page ) then page.drawn = true end
end

-- a, b = value and for a, b in value do
function handlers.assign( code, i )
	local word, text, value, k, place = code.word, code.text, Value( code, i + 1 ), i - 1, i + 1
	if ( word[i] == "in" and ( word[i + 1] == "_G" or word[i + 3] == "_G" ) ) then value = { kind = "hidden" } end
	while ( code.scope.braces == 0 and word[k - 1] == "," and k > i - 20 ) do k = k - 2 end
	for at = k, i - 1, 2 do
		if ( at > k and word[i] == "=" ) then
			-- a, b = 1, 2
			local _, stop = TextOf( code, place )
			if ( word[stop] == "," ) then
				place = stop + 1
				value = Value( code, place )
			end
		end
		Bind( code, word[at], word[at - 1], value, word[k - 1] )
	end
	-- list = { "a", "b" }: from now on list[1] is "a"
	local item = i + 2
	while ( word[i + 1] == "{" and text[item] and not code.number[item] and ( word[item + 1] == "," or word[item + 1] == "}" )
		and item < i + 100 and IsName( word[i - 1] ) ) do
		Bind( code, word[i - 1] .. "[" .. ( item - i ) / 2 .. "]", word[i - 2], { text = text[item] }, word[i - 2] )
		item = item + 2
	end
end

function handlers.definition( code, i )
	local word, outer, k, position = code.word, code.scope, i + 1, 0
	while ( word[k] == "." or word[k] == ":" or IsName( word[k] ) ) do k = k + 1 end
	-- The name stands before the bracket or, in name = function( ), before the = sign.
	local at = k - 1
	if ( at == i ) then at = word[i - 1] == "=" and i - 2 or 0 else CheckReplaced( code, at ) end
	-- seen: everything that calls it stands in this script
	local own = { name = word[at], seen = IsName( word[at] ) and outer.braces == 0 and word[at - 1] ~= "." and word[at - 1] ~= ":" }
	Bind( code, word[at], word[at - 1], own, word[ min( at, i ) - 1 ] )
	local scope = { outer = outer, names = {}, own = own, blocks = 1, braces = 0, level = outer.level + 1 }
	local from = code.receives[ own.name or i ]
	while ( word[k + 1] and word[k + 1] ~= ")" and position < 50 ) do
		k = k + 1
		if ( IsName( word[k] ) or word[k] == "..." ) then
			position = position + 1
			-- The first value is the player or the name of the command, unless it is the only one.
			local received = from and ( from == web or position > 1 or word[k + 1] == ")" )
			scope.names[ word[k] ] = received and from or { wraps = own, position = position }
		end
	end
	code.skip = k
	if ( scope.level < 50 ) then code.scope = scope else outer.blocks = outer.blocks + 1 end
end

function handlers.returns( code, i )
	local own, value = code.scope.own, Value( code, i + 1 )
	if ( own ) then own.file, own.personal = own.file or value.file, own.personal or value.personal end
end

function handlers.opens( code )
	code.scope.blocks = code.scope.blocks + 1
end

function handlers.ends( code, i )
	local word, scope = code.word, code.scope
	if ( word[i] == "until" and word[i - 1] == "repeat" and ( word[i + 1] == "false" or word[i + 1] == "nil" ) ) then Note( code, "close", i, "endless loop" ) end
	scope.blocks = scope.blocks - 1
	if ( scope.blocks == 0 ) then code.scope = scope.outer end
end

function handlers.brace( code )
	code.scope.braces = code.scope.braces + 1
end

function handlers.unbrace( code )
	code.scope.braces = max( 0, code.scope.braces - 1 )
end

local helpers = {}
Set( "= in", "assign", helpers )
Set( "function", "definition", helpers )
Set( "return", "returns", helpers )
Set( "if do repeat", "opens", helpers )
Set( "end until", "ends", helpers )
Set( "{", "brace", helpers )
Set( "}", "unbrace", helpers )
Set( "while", "loop", helpers )
Set( "_G _R", "globals", helpers )
Set( "FindMetaTable", "metatable", helpers )
Set( "vgui.Create", "create", helpers )
Set( "ReadString net.ReadString net.ReadTable net.ReadData _GetClientConVar_String", "received", helpers )
Set( "GetConVarString GetConVar _PlayerInfo", "setting", helpers )
Set( "IsAdmin IsSuperAdmin IsUserGroup IsListenServerHost", "trusted", helpers )
Set( "Nick Name GetName SteamID SteamID64 UniqueID IPAddress GetEmail GetMSN GetAIM GetXFire GetGTalk", "personal", helpers )
Set( "SetVisible SetSize SetWide SetTall SetPos SetAlpha SetPaintedManually", "show", helpers )
Set( "PaintManual PaintAt GetHTMLMaterial AlphaTo ToggleVisible", "draws", helpers )

-- concommand.Add, http.Get and so on are called at i. The function that they get receives values from other people or from a website.
local function FindReceiver( code, i, from )
	local word, depth = code.word, 0
	for k = i + 1, min( code.count, i + 40 ) do
		local w = word[k]
		if ( w == "(" ) then depth = depth + 1 elseif ( w == ")" ) then depth = depth - 1 end
		if ( depth == 0 ) then return end
		if ( depth == 1 and w == "function" ) then
			code.receives[k] = from
			return
		elseif ( depth == 1 and IsName( w ) and ( word[k + 1] == ")" or word[k + 1] == "," ) ) then
			code.receives[w] = from
		end
	end
end

-- Something at i was written so that nobody can read it, and this is what it says.
local function Hidden( code, i, value, letters )
	local scan, level, size = code.scan, code.level, len( value )
	local risky = RiskyWord( scan.words, value )
	if ( risky or letters > 1 ) then
		Note( code, risky and "hidden_word" or "hidden", i, risky )
		-- The other signs count too if most of the text is hidden.
		scan.scrambled = scan.scrambled + ( letters * 3 > size and size or letters )
		scan.plain[level] = sub( ( scan.plain[level] or "" ) .. sub( value, 1, 300 ) .. " ", 1, 300 )
	end
	Look( code, value, i )
end

local function Examine( code )
	local word, scan, functions, libraries = code.word, code.scan, code.scan.words.functions, code.scan.words.libraries
	for k = 1, code.found.count do
		local found = code.found[k]
		Hidden( code, found.i, found.value, Letters( found.value ) )
		CheckText( code, found.i, found.value )
	end
	for i = 1, code.count do
		Breathe( scan )
		local kind = functions[ word[i] or "" ]
		if ( kind == "fetch" ) then
			FindReceiver( code, i, web )
		elseif ( word[i] == "hook.Add" or word[i] == "HookEvent" ) then
			FindReceiver( code, i, events[ code.text[i + 2] or "" ] )
		elseif ( kind == "remote" ) then
			FindReceiver( code, i, people )
		end
	end
	for i = 1, code.count do
		Breathe( scan )
		local name = word[i]
		if ( code.hidden[i] and not code.read[i] ) then Hidden( code, i, code.text[i] or name, code.hidden[i] ) end
		if ( not name ) then
			if ( not code.number[i] ) then CheckText( code, i, code.text[i] ) end
		elseif ( i > code.skip ) then
			if ( word[i - 1] == "." and scan.renamed[ word[i - 2] or "" ] ) then
				-- local web = http web.Get( ... )
				local list = ( Known( code, i - 2 ) or nothing ).list
				if ( list and list ~= "_G" ) then name = list .. "." .. name end
			end
			local kind, argument = functions[name] or helpers[name] or ( libraries[name] and "globals" ), nil
			if ( not kind and scan.renamed[name] ) then
				local known = Known( code, i ) or nothing
				kind, argument, name = known.kind or ( known.list and "globals" ), known.argument, known.name or known.list or name
			end
			if ( kind and word[i + 1] == "=" ) then
				CheckReplaced( code, i )
			elseif ( handlers[kind] ) then
				handlers[kind]( code, i, name, argument, kind )
			end
		end
	end
	local hidden
	for page in pairs( code.pages ) do
		for name, place in pairs( page ) do
			if ( page.html and not page.drawn and helpers[name] and place ) then hidden = min( hidden or place, place ) end
		end
	end
	if ( hidden ) then Note( code, "hidden_page", hidden ) end
end

-- Looks at a piece of code: the script itself, or code in a text that the script runs, sends or hides (then i is the place of
-- that text).
function Look( outer, source, i )
	local scan, level = outer.scan, outer.level + 1
	if ( source == HOLE or level > 6 or scan.seen[source] or scan.left < len( source ) ) then return end
	scan.left = scan.left - len( source )
	scan.seen[source] = true
	if ( find( source, "^\27" ) ) then Note( outer, "compiled", i ) end
	local code = {
		scan = scan, level = level, outside = outer.outside or ( i and outer.place[i] ), helpers = helpers,
		count = 0, word = {}, text = {}, place = {}, hidden = {}, number = {}, unfinished = {}, spells = { ["string.char"] = true },
		names = {}, lists = {}, swaps = { count = 0 }, found = { count = 0 }, read = {},
		joins = find( source, "concat", 1, true ) or find( source, "Implode", 1, true ),
		scope = { outer = outer.scope, names = {}, blocks = 1000000000, braces = 0, level = 0 },
		skip = 0, pages = {}, receives = Events(),
	}
	Split( code, source )
	-- Joined texts leave old entries behind the last word.
	local last = code.count + 1
	while ( code.word[last] or code.text[last] ) do code.word[last], code.text[last], last = nil, nil, last + 1 end
	CheckNames( code )
	Unscramble( code, source )
	Examine( code )
end

-- What scramblers write into their results, see https://github.com/broskieking/Obfuscator-Samples and
-- https://luaulifter.com/deobfuscate/moonsec
local banners = Set( "obfuscat luraph moonsec ironbrew", true )

-- What is found in a script: a table with a place and a detail for every sign. The second result is the text with plain line
-- ends, the third is what the hidden texts in it say.
local function Check( source, words, pause )
	source = gsub( gsub( gsub( source, "\r\n", "\n" ), "\r", "\n" ), "^\239\187\191", "" )
	local found = {}
	local scan = {
		words = words, pause = pause, steps = 0, left = len( source ) + 1000000, found = found, renamed = {}, fields = {},
		seen = {}, scrambled = 0, plain = {}, files = {}, saves = {}, scripts = {}, opens = {},
	}
	Look( { scan = scan, level = 0, place = {} }, source )
	for path, run in pairs( scan.files ) do
		-- Many scripts save their values as a script and run that later.
		local saved = ( path ~= HOLE and scan.saves[path] ) or ( not run.script and words.IsValues and words.IsValues( run.path ) )
		Note( run.code, ( saved and "run_saved" ) or ( run.script and "run_script" ) or "run_file", run.i, run.path )
		if ( scan.saves[path] == false ) then scan.runs = true end -- It comes from a website or from another player.
	end
	for path, write in pairs( scan.scripts ) do
		if ( not scan.files[path] ) then Note( write.code, "write_script", write.i, write.path ) end
	end

	local plain, small = "", lower( source )
	for level = 6, 1, -1 do plain = plain .. ( scan.plain[level] or "" ) end
	plain = gsub( sub( plain, 1, 300 ), "[%s%c]+", " " )
	for word in pairs( banners ) do
		local at = find( small, word, 1, true )
		if ( at and not find( sub( small, max( 1, at - 3 ), at ), "de%-?o" ) ) then found.scrambled = found.scrambled or { place = at, detail = "" } end
	end
	if ( scan.names_script ) then found.spreads = scan.list end
	if ( scan.runs and scan.long_text ) then found.scrambled = found.scrambled or scan.long_text end
	if ( scan.scrambled >= 40 or ( found.squeezed and ( found.hidden or found.hidden_word or found.hidden_call or found.letters ) ) ) then
		found.scrambled = found.scrambled or found.hidden or found.hidden_word or found.squeezed
	end
	if ( found.scrambled ) then
		found.scrambled = { place = found.scrambled.place, detail = "", unread = plain == "" or scan.long_text }
		found.hidden, found.squeezed = nil, nil
	end
	if ( scan.fetches and scan.runs ) then
		local web = found.web or found.personal
		local first = found.builds_code or web
		found.backdoor = first and { place = first.place, detail = web and web.detail or "" }
		found.builds_code, found.web = nil, nil
	end
	if ( found.bad_host ) then found.names_host = nil end
	if ( found.remote ) then found.builds_code = nil end
	if ( found.personal ) then found.web = nil end
	if ( found.hidden_word ) then found.hidden, found.hidden_call = nil, nil end
	return found, source, plain ~= "" and plain or nil, scan.opens
end

-- Adds up the points of what was found and writes the sentences.
local function Judge( found, source, pause )
	local points, findings, count, scan = 0, {}, 0, { steps = 0, pause = pause }
	for sign, what in pairs( found ) do
		local worth, detail, line, at = signs[sign][1], what.detail, 1, find( source, "\n", 1, true )
		if ( sign == "player" ) then
			for other in pairs( power ) do if ( found[other] ) then worth = 5 end end
		end
		if ( detail ~= "" ) then detail = " (" .. detail .. ")" end
		while ( at and at < what.place ) do
			Breathe( scan )
			line = line + 1
			at = find( source, "\n", at + 1, true )
		end
		local reason = gsub( signs[sign][2], "%%s", function() return detail end )
		if ( what.unread ) then reason = reason .. " I could not read it." end
		if ( sign == "player" and worth == 5 ) then reason = reason .. " If that is your own Steam ID, it is fine." end
		count = count + 1
		findings[count] = { points = worth, line = line, reason = reason }
		points = points + worth
	end
	sort( findings, function( a, b )
		if ( a.points ~= b.points ) then return a.points > b.points end
		if ( a.line ~= b.line ) then return a.line < b.line end
		return a.reason < b.reason
	end )
	return points, findings
end

-- Returns the points of a script, what was found: { { points = 5, line = 12, reason = "..." }, ... }, the worst first, and what
-- its hidden texts say (at most 300 letters, or nil). Show that text, but never run it and never make a link out of it.
-- 0 to 3 points: nothing special. 4 to 7: worth a look. 8 and more: take it out.
-- The last result has the names of the scripts and weapons that it starts, as { [name] = true }, only for GMod 9.
-- pause: optional, is called again and again while the scan runs. Give it coroutine.yield to spread a scan over many frames.
function rules.Scan( source, words, pause )
	local found, text, plain, opens = Check( source, words, pause )
	local points, findings = Judge( found, text, pause )
	return points, findings, plain, opens
end

local typical = Set( [[RunString RunStringEx CompileString RunConsoleCommand SendLua BroadcastLua ConCommand AddCSLuaFile HTTPGet
	http.Get http.Fetch http.Post timer.Simple timer.Create hook.Add concommand.Add usermessage.Hook game.ConsoleCommand file.Read
	file.Write _RunString _ServerCommand _file.Read _file.Write HookEvent AddTimer]], true )

-- The place where a text looks like a script: a call like hook.Add( or a function( a, b ) with its end
local function FindScript( source, pause )
	local scan, first, from, to, name = { steps = 0, pause = pause }, nil, find( source, "([A-Za-z_][A-Za-z0-9_%.]*)" )
	while ( from ) do
		Breathe( scan )
		if ( typical[name] and find( source, "^%s*%(", to + 1 ) ) then return from end
		if ( name == "end" and first ) then return first end
		if ( name == "function" ) then
			local _, _, parameters = find( sub( source, to + 1, to + 200 ), "^ *[A-Za-z0-9_%.:]* *%(([A-Za-z0-9_%., ]*)%)%s*[^{%s]" )
			if ( parameters and not find( parameters, "[A-Za-z0-9] +[A-Za-z0-9]" ) ) then first = first or from end
		end
		from, to, name = find( source, "([A-Za-z_][A-Za-z0-9_%.]*)", to + 1 )
	end
end

-- Checks any file of an add-on, with the same results as rules.Scan. path: its place in the folder of the add-on, like
-- lua/autorun/x.lua. source: its text, or nil if it could not be read. is_cut: it is only the first part.
function rules.ScanFile( path, source, words, pause, is_cut )
	path = gsub( lower( path ), "\\", "/" )
	local _, _, ending = find( path, "%.([A-Za-z0-9]+)$" )
	local _, _, module = find( path, "^lua/includes/modules/(.+)%.lua$" )
	local _, _, name = find( path, "^lua/(.+)%.lua$" )
	local found, script, plain = {}, nil, nil
	if ( source and ending == "lua" ) then
		found, source, plain = Check( source, words, pause )
	elseif ( source ) then
		script = FindScript( source, pause )
	end
	if ( script ) then
		-- Of the text before the script only the line ends stay, so that the lines have the right numbers.
		found, source, plain = Check( gsub( sub( source, 1, script - 1 ), "[^\r\n]", "" ) .. sub( source, script ), words, pause )
		-- The text around the script is no code.
		found.letters, found.squeezed, found.far_right = nil, nil, nil
		if ( not plain ) then found.scrambled = nil end
		found[ ending == "txt" and "script_in_text" or "script_in_file" ] = { place = find( source, "[^\n]" ), detail = "" }
	end
	if ( program_endings[ending] ) then found.brings_program = { place = 1, detail = "" } end
	if ( find( path, "^lua/menu.+%.lua$" ) ) then
		found.menu_script = { place = 1, detail = "" }
	elseif ( name and ( words.files[name] or ( find( name, "^includes/" ) and ( not module or words.modules[module] ) ) ) ) then
		found.early = { place = 1, detail = "" }
	end
	-- A Mac puts files like ._x.lua next to the real ones. They hold no script.
	if ( find( path, "^lua/.*%.lua$" ) and find( path, "/%.[^/]" ) and not find( source or "", "^%z\5\22\7" ) ) then
		found.hidden_name = { place = 1, detail = "" }
	end
	if ( is_cut and ( ending == "lua" or find( path, "^lua/" ) ) ) then found.cut = { place = max( 1, len( source ) ), detail = "" } end
	local points, findings = Judge( found, source or "", pause )
	return points, findings, plain
end
