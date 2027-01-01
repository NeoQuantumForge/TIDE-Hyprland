-- Move by numeric workspace, including empty desktops.
-- Positive and negative offsets are interpreted relative to the active desktop.
hl.bind("SUPER + LEFT",  hl.dsp.focus({workspace="-1"}))
hl.bind("SUPER + RIGHT", hl.dsp.focus({workspace="+1"}))
