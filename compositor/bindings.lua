hl.on("hyprland.start",function() hl.exec_cmd('"$HOME/.local/bin/tide" start') end)
for i=1,10 do
 hl.bind("SUPER + "..(i%10),hl.dsp.focus({workspace=i}))
 hl.bind("SUPER + SHIFT + "..(i%10),hl.dsp.window.move({workspace=i}))
end
