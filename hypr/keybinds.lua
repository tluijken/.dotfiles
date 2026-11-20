local M    = "SUPER"
local home = os.getenv("HOME")
local terminal    = "kitty"
local fileManager = "nautilus"
local menu        = "wofi --show drun"
local browser     = "zen-beta"

-- Apps
hl.bind(M .. " + Return",  hl.dsp.exec_cmd(terminal))
hl.bind(M .. " + Q",       hl.dsp.window.close())
hl.bind(M .. " + M",       hl.dsp.exec_cmd("wlogout --layout ~/.config/wlogout/layout --css ~/.config/wlogout/style.css --protocol layer-shell -b 5 -T 720 -B 720"))
hl.bind(M .. " + F",       hl.dsp.window.fullscreen())
hl.bind(M .. " + E",       hl.dsp.exec_cmd(fileManager))
hl.bind(M .. " + N",       hl.dsp.exec_cmd("swaync-client -t"))
hl.bind(M .. " + D",       hl.dsp.exec_cmd(menu))
hl.bind(M .. " + Z",       hl.dsp.exec_cmd(browser))
hl.bind(M .. " + P",       hl.dsp.exec_cmd('grim -g "$(slurp)" - | wl-copy'))
hl.bind(M .. " + W",       hl.dsp.exec_cmd("bash ~/.dotfiles/hypr/next-wallpaper.sh"))
-- pidof-guarded so a double-press can't spawn a 2nd instance that would
-- abort racing for the session lock (matches hypridle's lock_cmd).
hl.bind(M .. " + Escape",  hl.dsp.exec_cmd("pidof hyprlock || hyprlock"))

-- Floating — like sway's $mod+Shift+Space / $mod+Space
hl.bind(M .. " + SHIFT + Space", hl.dsp.window.float({ action = "toggle" }))
hl.bind(M .. " + Space",         hl.dsp.window.cycle_next())

-- Split direction toggle — like sway's $mod+b
hl.bind(M .. " + B", hl.dsp.layout("togglesplit"))

-- Swap focused window with master
hl.bind(M .. " + SHIFT + Return", hl.dsp.layout("swapwithmaster"))

-- Launch or toggle special workspaces
local scripts = home .. "/.dotfiles/hypr/scripts"
hl.bind(M .. " + T",         hl.dsp.exec_cmd(scripts .. "/toggle-mail.sh"))
hl.bind(M .. " + S",         hl.dsp.exec_cmd(scripts .. "/toggle-slack.sh"))
hl.bind(M .. " + SHIFT + R", hl.dsp.exec_cmd(scripts .. "/toggle-record.sh"))
hl.bind(M .. " + CTRL + R",  hl.dsp.exec_cmd(scripts .. "/toggle-record-region.sh"))

-- Move focus — vim keys
hl.bind(M .. " + H", hl.dsp.focus({ direction = "l" }))
hl.bind(M .. " + L", hl.dsp.focus({ direction = "r" }))
hl.bind(M .. " + K", hl.dsp.focus({ direction = "u" }))
hl.bind(M .. " + J", hl.dsp.focus({ direction = "d" }))

-- Move focus — arrow keys
hl.bind(M .. " + Left",  hl.dsp.focus({ direction = "l" }))
hl.bind(M .. " + Right", hl.dsp.focus({ direction = "r" }))
hl.bind(M .. " + Up",    hl.dsp.focus({ direction = "u" }))
hl.bind(M .. " + Down",  hl.dsp.focus({ direction = "d" }))

-- Move window — vim keys
hl.bind(M .. " + SHIFT + H", hl.dsp.window.move({ direction = "l" }))
hl.bind(M .. " + SHIFT + L", hl.dsp.window.move({ direction = "r" }))
hl.bind(M .. " + SHIFT + K", hl.dsp.window.move({ direction = "u" }))
hl.bind(M .. " + SHIFT + J", hl.dsp.window.move({ direction = "d" }))

-- Move window — arrow keys (like sway's $mod+Shift+arrow)
hl.bind(M .. " + SHIFT + Left",  hl.dsp.window.move({ direction = "l" }))
hl.bind(M .. " + SHIFT + Right", hl.dsp.window.move({ direction = "r" }))
hl.bind(M .. " + SHIFT + Up",    hl.dsp.window.move({ direction = "u" }))
hl.bind(M .. " + SHIFT + Down",  hl.dsp.window.move({ direction = "d" }))

-- Switch workspaces
for i = 1, 9 do
    hl.bind(M .. " + " .. i,         hl.dsp.focus({ workspace = i }))
    hl.bind(M .. " + SHIFT + " .. i, hl.dsp.window.move({ workspace = i }))
end
hl.bind(M .. " + 0",         hl.dsp.focus({ workspace = 10 }))
hl.bind(M .. " + SHIFT + 0", hl.dsp.window.move({ workspace = 10 }))

-- Scroll through workspaces
hl.bind(M .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }), { click = true })
hl.bind(M .. " + mouse_up",   hl.dsp.focus({ workspace = "e-1" }), { click = true })

-- Resize mode — like sway's $mod+r
hl.bind(M .. " + R", hl.dsp.submap("resize"))
hl.define_submap("resize", function()
    hl.bind("H",     hl.dsp.window.resize({ x = -20, y = 0   }), { repeating = true })
    hl.bind("L",     hl.dsp.window.resize({ x =  20, y = 0   }), { repeating = true })
    hl.bind("K",     hl.dsp.window.resize({ x =  0,  y = -20 }), { repeating = true })
    hl.bind("J",     hl.dsp.window.resize({ x =  0,  y =  20 }), { repeating = true })
    hl.bind("Left",  hl.dsp.window.resize({ x = -20, y = 0   }), { repeating = true })
    hl.bind("Right", hl.dsp.window.resize({ x =  20, y = 0   }), { repeating = true })
    hl.bind("Up",    hl.dsp.window.resize({ x =  0,  y = -20 }), { repeating = true })
    hl.bind("Down",  hl.dsp.window.resize({ x =  0,  y =  20 }), { repeating = true })
    hl.bind("Escape", hl.dsp.submap("reset"))
    hl.bind("Return", hl.dsp.submap("reset"))
end)

-- Volume keys
hl.bind("XF86AudioRaiseVolume",  hl.dsp.exec_cmd("swayosd-client --output-volume raise"))
hl.bind("XF86AudioLowerVolume",  hl.dsp.exec_cmd("swayosd-client --output-volume lower"))
hl.bind("XF86AudioMute",         hl.dsp.exec_cmd("swayosd-client --output-volume mute-toggle"))
hl.bind("XF86AudioMicMute",      hl.dsp.exec_cmd("swayosd-client --input-volume mute-toggle"))

-- Media keys
hl.bind("XF86AudioPlay",  hl.dsp.exec_cmd("playerctl play-pause"))
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"))
hl.bind("XF86AudioNext",  hl.dsp.exec_cmd("playerctl next"))
hl.bind("XF86AudioPrev",  hl.dsp.exec_cmd("playerctl previous"))
hl.bind("XF86AudioStop",  hl.dsp.exec_cmd("playerctl stop"))

-- Brightness keys
hl.bind("XF86MonBrightnessUp",   hl.dsp.exec_cmd("swayosd-client --brightness raise"))
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("swayosd-client --brightness lower"))

-- Mouse move/resize
hl.bind(M .. " + mouse:272", hl.dsp.window.drag(),   { drag = true })
hl.bind(M .. " + mouse:273", hl.dsp.window.resize(), { drag = true })

-- Suspend->resume leaves the internal panel disabled (black screen); the
-- primary fix is hypridle's after_sleep_cmd, which runs relight-display.sh.
-- But logind's resume signal (which drives after_sleep_cmd) can lag well
-- behind the physical wake, so also relight the moment the lid lifts by
-- running the same script from the lid-open switch. A lock in the script
-- keeps the two invocations from doubling up. locked so it fires while the
-- session is locked on resume.
hl.bind("switch:off:Lid Switch", hl.dsp.exec_cmd(scripts .. "/relight-display.sh"), { locked = true })
-- Lid shut: reload so hyprland.lua sees the closed lid and disables eDP-1.
hl.bind("switch:on:Lid Switch", hl.dsp.exec_cmd("hyprctl reload"), { locked = true })
