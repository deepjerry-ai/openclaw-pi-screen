#!/usr/bin/env python3
import os

svg = []
svg.append('<svg width="1000" height="600" xmlns="http://www.w3.org/2000/svg">')
svg.append('<rect width="100%" height="100%" fill="#1a1c23" />')

styles = """
<defs>
  <style>
    .bg { fill: #1a1c23; }
    .header-box { fill: #2a2d37; stroke: #4a4e59; stroke-width: 2; rx: 6; }
    .pin { fill: #555; stroke: #333; stroke-width: 1; }
    .pin.used { fill: #ffd54f; stroke: #ffb300; stroke-width: 2; }
    .pin-text { font-family: 'Courier New', monospace; font-size: 11px; fill: #666; text-anchor: middle; alignment-baseline: middle; }
    .pin-text.used { fill: #fff; font-weight: bold; font-size: 13px; }
    .pin-label { font-family: sans-serif; font-size: 14px; font-weight: bold; text-anchor: middle; }
    .wire { stroke-width: 4; stroke-linejoin: round; stroke-linecap: round; fill: none; opacity: 0.9; }
    .wire-glow { stroke-width: 8; stroke-linejoin: round; stroke-linecap: round; fill: none; opacity: 0.2; }
    .title { font-family: sans-serif; font-size: 18px; fill: #eceff1; font-weight: bold; }
    .subtitle { font-family: sans-serif; font-size: 13px; fill: #90a4ae; }
    .nokia { fill: #0d47a1; stroke: #1976d2; stroke-width: 3; rx: 8; }
    .screen { fill: #dcedc8; stroke: #8bc34a; stroke-width: 3; rx: 4; }
  </style>
</defs>
"""
svg.append(styles)

# ----- PINS AND COLORS -----
used_pins = {
    1: ("VCC", "#f44336", "3V3"),
    6: ("GND", "#4caf50", "GND"),
    19: ("DIN", "#ab47bc", "MOSI"),
    23: ("CLK", "#ff9800", "SCLK"),
    24: ("CE", "#29b6f6", "CE0"),
    13: ("D/C", "#00bcd4", "GPIO27"),
    16: ("RST", "#cddc39", "GPIO23"),
    7: ("BL", "#8d6e63", "GPIO4")
}

# --- Coordinate dictionaries ---
pi_coords = {}
nokia_coords = {}

# ---------------- RASPBERRY PI ----------------
svg.append('<g transform="translate(30, 100)">')
svg.append('  <rect x="-15" y="0" width="460" height="110" class="header-box" />')
svg.append('  <text x="215" y="65" font-family="sans-serif" font-size="28" fill="#ffffff" opacity="0.15" font-weight="bold" text-anchor="middle">Raspberry Pi 4</text>')

for i in range(20):
    x = 10 + i * 22
    y_even = 30
    y_odd = 80
    p_even = i * 2 + 2
    p_odd = i * 2 + 1
    
    pi_coords[p_even] = (30 + x, 100 + y_even)
    pi_coords[p_odd] = (30 + x, 100 + y_odd)
    
    cls_even = "pin used" if p_even in used_pins else "pin"
    cls_odd = "pin used" if p_odd in used_pins else "pin"
    txt_even = "pin-text used" if p_even in used_pins else "pin-text"
    txt_odd = "pin-text used" if p_odd in used_pins else "pin-text"
    
    svg.append(f'  <circle cx="{x}" cy="{y_even}" r="7" class="{cls_even}" />')
    svg.append(f'  <text x="{x}" y="{y_even-20}" class="{txt_even}">{p_even}</text>')
    
    svg.append(f'  <circle cx="{x}" cy="{y_odd}" r="7" class="{cls_odd}" />')
    svg.append(f'  <text x="{x}" y="{y_odd+20}" class="{txt_odd}">{p_odd}</text>')

svg.append('</g>')

# ---------------- NOKIA SCREEN ----------------
nokia_x = 650
nokia_y = 60
svg.append(f'<g transform="translate({nokia_x}, {nokia_y})">')
svg.append('  <text x="0" y="-10" class="title">Nokia 5110 Screen Header</text>')
svg.append('  <rect x="-20" y="5" width="240" height="235" class="nokia" />')
svg.append('  <rect x="10" y="25" width="180" height="130" class="screen" />')
svg.append('  <text x="100" y="95" font-family="monospace" font-size="16" fill="#33691e" font-weight="bold" text-anchor="middle">OpenClaw</text>')

nokia_pins_order = ["RST", "CE", "D/C", "DIN", "CLK", "VCC", "BL", "GND"]

svg.append('  <rect x="0" y="200" width="200" height="25" fill="#111" rx="4" />') 

for i, name in enumerate(nokia_pins_order):
    x = 12 + i * 25
    y = 212
    nokia_coords[name] = (nokia_x + x, nokia_y + y)
    svg.append(f'  <circle cx="{x}" cy="{y}" r="6" class="pin used" />')
    svg.append(f'  <text x="{x}" y="{y-20}" class="pin-text used">{name}</text>')

svg.append('</g>')

# ---------------- WIRING ROUTES ----------------

# Draw lines behind pins (in DOM order) - Actually just draw them in <g id="wires"> at the top.
# But it's easier to append them to a separate list then assemble. 
wire_paths = []

# Allocate lanes so they don't overlap
# Even pins route UP to these lanes
lanes_even_y1 = {
    6: 65,
    16: 45,
    24: 25
}

# Then they travel across to x_mid, down to y_mid, and across to nx.
mid_y = {
    6: 360,
    16: 380,
    24: 400
}

# Odd pins route DOWN to these lanes
lanes_odd_y1 = {
    1: 530,
    7: 510,
    13: 490,
    19: 470,
    23: 450
}

for p_pin, (n_name, color, label) in used_pins.items():
    px, py = pi_coords[p_pin]
    nx, ny = nokia_coords[n_name]
    
    pts = [(px, py)]
    
    if p_pin % 2 == 0:
        # Route UP, then RIGHT, DOWN into gap, RIGHT, UP
        pts.append((px, lanes_even_y1[p_pin]))
        
        # Horizontal to the gap between Pi and Nokia
        gap_x = 520 + (list(lanes_even_y1.keys()).index(p_pin) * 15)
        pts.append((gap_x, lanes_even_y1[p_pin]))
        
        # Down into the lower routing area
        curr_mid_y = mid_y[p_pin]
        pts.append((gap_x, curr_mid_y))
        
        # Across to Nokia pin X
        pts.append((nx, curr_mid_y))
        
        # Up to Nokia pin
        pts.append((nx, ny))
    else:
        # Route DOWN, then RIGHT, then UP
        curr_lane_y = lanes_odd_y1[p_pin]
        pts.append((px, curr_lane_y))
        
        # Across to Nokia pin X
        pts.append((nx, curr_lane_y))
        
        # Up to Nokia pin
        pts.append((nx, ny))
        
    path_d = f"M {pts[0][0]} {pts[0][1]}"
    for x, y in pts[1:]:
        path_d += f" L {x} {y}"
        
    wire_paths.append(f'<path d="{path_d}" class="wire-glow" stroke="{color}" />')
    wire_paths.append(f'<path d="{path_d}" class="wire" stroke="{color}" />')
    
    # Add label bubble on wire
    if p_pin % 2 == 0:
        # label on the horizontal line in the upper area
        lx = px + 40
        ly = lanes_even_y1[p_pin]
    else:
        # label on the horizontal line in the lower area
        lx = px + 40
        ly = lanes_odd_y1[p_pin]
        
    wire_paths.append(f'<rect x="{lx-25}" y="{ly-10}" width="50" height="20" fill="{color}" rx="3"/>')
    wire_paths.append(f'<text x="{lx}" y="{ly+4}" class="pin-label" fill="#222">{label}</text>')


# Insert wires right after the defs
final_svg = svg[:2] + ['\n'.join(wire_paths)] + svg[2:]
final_svg.append('</svg>')

with open("/Users/jerry/Research/AI/03-Coding/MyOpenClaw/openclaw-pi-screen/tools/generate_wiring_svg.py.tmp", "w", encoding="utf-8") as f:
    f.write("\n".join(final_svg))

# Overwrite original output
out_path = os.path.join(os.path.dirname(__file__), "..", "assets", "wiring_diagram.svg")
with open(os.path.abspath(out_path), "w", encoding="utf-8") as f:
    f.write("\n".join(final_svg))

print("Regenerated absolutely clear orthogonal schematic.")