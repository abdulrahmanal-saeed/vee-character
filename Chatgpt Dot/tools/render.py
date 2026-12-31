#!/usr/bin/env python3
"""Editable Vee vector rig. Generate SVG concepts, preview variants and GIF loops.
Dependencies: Python 3 + Pillow, Node + sharp installed in its module resolution path.
No Android code. All shape geometry is authored here; main repo art is reference only.
"""
from pathlib import Path
import math, json, subprocess, tempfile
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
REF=ROOT.parent/'Main Character'
THEMES={'lavender':('#614FAF','#dcd2ff','#38296e'),'mint':('#08786F','#c1fff2','#06443e'),'pink':('#A53D66','#ffd0e6','#60213d'),'blue':('#315BB0','#cdeaff','#1b326c'),'copper':('#9B531B','#ffe4b9','#5b2e0c')}
OUTFITS={'classic':'Glass 2.0','studio':'Studio','cozy':'Cozy'}
GESTURES={'Charging':('شحن','طاقة تدور حول القشرة وبطارية خارج الوجه'), 'TaskProgress':('تنفيذ مهمة','ثلاث نقاط تقدم؛ لا تعني إنجازًا فعليًا'), 'MicMuted':('الميكروفون مغلق','شارة ميكروفون مغلق واضحة، لا تومض بلطف فقط')}

def svg(theme='lavender', outfit='classic', state='Idle', phase=0, bg=True):
    primary, light, dark=THEMES[theme]
    # Each frame shares this body anchor. Only expressive and status layers animate.
    p=phase*2*math.pi
    # Back and front arcs are separate for proper depth, not a flat crossed overlay.
    defs=f'''<defs>
    <radialGradient id="bg" cx="50%" cy="38%" r="75%"><stop stop-color="#ffffff"/><stop offset="1" stop-color="#eeeaf5"/></radialGradient>
    <radialGradient id="shell" cx="35%" cy="22%" r="83%"><stop stop-color="{light}"/><stop offset=".31" stop-color="{primary}" stop-opacity=".88"/><stop offset=".72" stop-color="{dark}"/><stop offset="1" stop-color="{primary}"/></radialGradient>
    <linearGradient id="glass" x1="0" x2=".65" y1="0" y2="1"><stop stop-color="#ffffff" stop-opacity=".60"/><stop offset=".32" stop-color="#fff" stop-opacity=".035"/><stop offset=".75" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="{light}" stop-opacity=".4"/></linearGradient>
    <linearGradient id="rim" x1="0" x2=".9" y1="0" y2="1"><stop stop-color="#f7f4ff"/><stop offset=".2" stop-color="{light}"/><stop offset=".55" stop-color="{dark}"/><stop offset="1" stop-color="#f8f4ff"/></linearGradient>
    <linearGradient id="metal" x1="0" x2="1" y1="0" y2="0"><stop stop-color="#6e7392"/><stop offset=".24" stop-color="#fefefe"/><stop offset=".51" stop-color="#b7b9c9"/><stop offset=".8" stop-color="#f2f2fd"/><stop offset="1" stop-color="#757b94"/></linearGradient>
    <radialGradient id="screen" cx=".44" cy=".26" r=".8"><stop stop-color="#34304c"/><stop offset=".65" stop-color="#201E36"/><stop offset="1" stop-color="#10101e"/></radialGradient>
    <radialGradient id="eye"><stop stop-color="#ffffff"/><stop offset=".72" stop-color="#E6E4FF"/><stop offset="1" stop-color="#cfc6ff"/></radialGradient>
    <linearGradient id="orbit" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#a890f2" stop-opacity=".65"/><stop offset=".52" stop-color="#fff" stop-opacity=".96"/><stop offset="1" stop-color="{light}" stop-opacity=".8"/></linearGradient>
    <linearGradient id="fabric" x1="0" x2=".8" y1="0" y2="1"><stop stop-color="#806ab6"/><stop offset="1" stop-color="#372658"/></linearGradient>
    <filter id="glow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="4"/></filter>
    <filter id="soft" x="-50%" y="-100%" width="200%" height="300%"><feGaussianBlur stdDeviation="8"/></filter>
    <clipPath id="faceClip"><path d="M244 141 Q250 124 280 118 Q320 109 360 118 Q390 124 396 141 Q409 174 390 207 Q369 231 320 235 Q271 231 250 207 Q231 174 244 141Z"/></clipPath></defs>'''
    scene='<rect width="640" height="360" fill="url(#bg)"/><ellipse cx="320" cy="302" rx="83" ry="11" fill="#332658" opacity=".20" filter="url(#soft)"/>' if bg else ''
    # back arcs; subtle rear hemisphere
    orbit_back='''<g id="orbit-back" fill="none" stroke="url(#orbit)" stroke-width="1.7" opacity=".62">
    <path d="M175 126 C186 84 387 116 454 218 C479 257 435 268 387 260"/><path d="M185 231 C151 215 211 144 303 119 C393 94 475 105 467 148"/></g>'''
    ears='''<g id="ears"><g id="ear-left"><ellipse cx="222" cy="180" rx="19" ry="53" fill="url(#metal)" stroke="#77758d" stroke-width="1.3"/><ellipse cx="211" cy="180" rx="6.5" ry="39" fill="#f7f4ff" opacity=".65"/><path d="M221 134 V226" stroke="#69647d" stroke-width="1.2" opacity=".7"/></g><g id="ear-right"><ellipse cx="418" cy="180" rx="19" ry="53" fill="url(#metal)" stroke="#77758d" stroke-width="1.3"/><ellipse cx="429" cy="180" rx="6.5" ry="39" fill="#f7f4ff" opacity=".65"/><path d="M419 134 V226" stroke="#69647d" stroke-width="1.2" opacity=".7"/></g></g>'''
    shell='''<g id="shell-layer"><circle cx="320" cy="180" r="104" fill="url(#shell)" stroke="url(#rim)" stroke-width="2.7"/><circle cx="320" cy="180" r="97.5" fill="none" stroke="#fff" stroke-opacity=".27" stroke-width="1.2"/><circle cx="320" cy="180" r="103" fill="url(#glass)"/><path d="M245 126 Q272 86 324 88 Q357 88 378 105" fill="none" stroke="#fff" stroke-width="4" opacity=".43" stroke-linecap="round"/><path d="M282 261 Q321 276 360 259" fill="none" stroke="#f3eaff" stroke-width="2" opacity=".45" stroke-linecap="round"/><rect x="294" y="98" width="52" height="7" rx="3.5" fill="#ddd7f1" opacity=".7"/><g fill="#c6bafd" opacity=".54"><circle cx="263" cy="126" r="2"/><circle cx="272" cy="118" r="1.7"/><circle cx="378" cy="126" r="2"/><circle cx="369" cy="118" r="1.7"/><circle cx="313" cy="253" r="1.5"/><circle cx="320" cy="255" r="1.5"/><circle cx="327" cy="253" r="1.5"/></g></g>'''
    face='''<g id="face-layer"><path d="M244 141 Q250 124 280 118 Q320 109 360 118 Q390 124 396 141 Q409 174 390 207 Q369 231 320 235 Q271 231 250 207 Q231 174 244 141Z" fill="url(#screen)" stroke="#363149" stroke-width="7"/><path d="M244 141 Q250 124 280 118 Q320 109 360 118 Q390 124 396 141 Q409 174 390 207 Q369 231 320 235 Q271 231 250 207 Q231 174 244 141Z" fill="none" stroke="#d8d2eb" stroke-opacity=".65" stroke-width="1.5"/><g clip-path="url(#faceClip)"><path d="M225 140 Q321 100 411 143 L391 158 Q320 135 239 164Z" fill="#ffffff" opacity=".1"/><path d="M252 133 Q310 111 371 126" stroke="#fff" stroke-width="2" fill="none" opacity=".28" stroke-linecap="round"/></g></g>'''
    # face rigs use shape paths rather than deformation of a raster.
    if outfit=='cozy':
      eye_path='M277 174 Q288 164 299 174 M341 174 Q352 164 363 174'
      eyes=f'<g id="eyes" fill="none" stroke="#E6E4FF" stroke-width="5" stroke-linecap="round"><path d="{eye_path}" stroke-width="9" opacity=".38" filter="url(#glow)"/><path d="{eye_path}"/></g>'
    elif state=='MicMuted':
      eyes='<g id="eyes" fill="#E6E4FF"><rect x="279" y="171" width="23" height="6" rx="3"/><rect x="338" y="171" width="23" height="6" rx="3"/></g>'
    else:
      h=1 if state!='TaskProgress' else 1-.15*math.sin(p)**2
      shape='M0 -15 C-9 -15 -13 -5 -13 3 Q-13 13 -8 13 Q0 8 8 13 Q13 13 13 3 C13 -5 9 -15 0 -15Z'
      eyes=f'<g id="eyes">{ "".join(f"""<g transform="translate({x} 170) scale(1 {h:.3f})"><path d="{shape}" fill="#ded4ff" filter="url(#glow)" opacity=".85"/><path d="{shape}" fill="url(#eye)"/></g>""" for x in [287,353])}</g>'
    mouth='<g id="mouth"><path d="M308 195 Q320 207 332 195" fill="none" stroke="#e6e4ff" stroke-width="7" stroke-linecap="round" filter="url(#glow)" opacity=".75"/><path d="M308 195 Q320 207 332 195" fill="none" stroke="#f4efff" stroke-width="4.8" stroke-linecap="round"/></g>'
    if state=='MicMuted':
      mouth='<g id="mouth"><path d="M313 196 H327" stroke="#e6e4ff" stroke-width="4" stroke-linecap="round"/></g>'
    orbit_front='''<g id="orbit-front" fill="none" stroke="url(#orbit)" stroke-width="2" stroke-linecap="round"><path d="M175 126 C166 156 229 215 303 243 C377 271 463 267 467 238"/><path d="M185 231 C213 268 353 225 425 181 Q476 150 467 148"/></g>'''
    clothes=''
    if outfit=='studio':
      clothes='''<g id="accessories"><path d="M264 117 L276 103 Q320 77 364 103 L376 117 Q320 104 264 117" fill="#30294c" stroke="#9e94c5" stroke-width="1.4"/><path d="M275 108 Q320 93 365 108" fill="none" stroke="#cec5ec" opacity=".62" stroke-width="2"/><g fill="none" stroke="#bfc0d3" stroke-width="2.5"><rect x="268" y="151" width="40" height="39" rx="15"/><rect x="332" y="151" width="40" height="39" rx="15"/><path d="M308 169 Q320 160 332 169 M268 169 H250 M372 169 H390"/></g><path d="M277 157 L296 157 M341 157 L360 157" stroke="#fff" stroke-width="1.5" opacity=".6"/><path d="M280 247 Q320 258 360 247 L355 257 Q320 273 285 257Z" fill="#221d36" stroke="#b9b0d4" stroke-width="1.5"/><rect x="315" y="250" width="10" height="9" rx="2.5" fill="#e4dcff"/></g>'''
    elif outfit=='cozy':
      clothes='''<g id="accessories"><path d="M251 132 Q245 100 273 77 Q304 48 350 63 Q380 64 397 93 Q407 107 421 108 Q397 124 378 106 Q365 90 360 115Z" fill="url(#fabric)" stroke="#4d396f" stroke-width="2"/><path d="M249 120 Q319 97 383 117 L386 133 Q321 114 253 137Z" fill="#b4a1d9" stroke="#8068b0" stroke-width="1.2"/><path d="M265 126 Q321 109 371 125" stroke="#eee9ff" stroke-width="1.5" stroke-dasharray="3 3" fill="none"/><circle cx="421" cy="108" r="12" fill="#e9e2f8" stroke="#bcb0dc"/><path d="M268 250 Q316 268 374 244 L377 258 Q319 285 269 265Z" fill="url(#fabric)" stroke="#a893cd" stroke-width="1.5"/><path d="M371 249 L393 276 L374 285 L351 262" fill="url(#fabric)" stroke="#a893cd" stroke-width="1.4"/><path d="M377 278 L382 285 M383 274 L389 281" stroke="#d8c9f2" stroke-width="2"/></g>'''
    overlay=''
    if state=='Charging':
      # indicator intentionally outside the face crop; shell remains in same position.
      a=phase*360
      overlay=f'''<g id="status"><circle cx="320" cy="180" r="121" fill="none" stroke="#bce7da" stroke-width="2" opacity=".35"/><circle cx="320" cy="180" r="121" fill="none" stroke="#38b794" stroke-width="4" stroke-dasharray="92 668" stroke-linecap="round" transform="rotate({a:.2f} 320 180)"/><g transform="translate(320 297)"><rect x="-42" y="-10" width="78" height="23" rx="9" fill="#f0fffa" stroke="#66bfa6"/><rect x="36" y="-3" width="5" height="9" rx="2" fill="#66bfa6"/><rect x="-37" y="-5" width="{23+42*(.5+.5*math.sin(p)):.2f}" height="13" rx="5" fill="#166D55"/><path d="M-2 -5 L-10 3H-3L-6 11L7 1H0Z" fill="#fff"/></g></g>'''
    elif state=='TaskProgress':
      dots=''.join(f'<circle cx="{300+i*20}" cy="300" r="{5+2*(.5+.5*math.sin(p-i*2.1)):.2f}" fill="#614FAF" opacity="{.35+.65*(.5+.5*math.sin(p-i*2.1)):.2f}"/>' for i in range(3))
      overlay=f'<g id="status"><rect x="280" y="286" width="80" height="28" rx="14" fill="#f4efff" stroke="#b3a5dd"/>{dots}<path d="M253 283 A105 105 0 0 0 387 283" fill="none" stroke="#8b78d2" stroke-width="2" stroke-dasharray="8 9" stroke-dashoffset="{phase*60:.1f}"/></g>'
    elif state=='MicMuted':
      # stable no-red-flashing status; low amplitude breathing halo varies between frames.
      overlay=f'''<g id="status"><circle cx="406" cy="110" r="{24+1.5*math.sin(p):.2f}" fill="#fbf2ee" stroke="#a76b58" stroke-width="1.6"/><circle cx="{406+27*math.cos(p):.2f}" cy="{110+27*math.sin(p):.2f}" r="2.4" fill="#99533e" opacity=".65"/><g transform="translate(406 110)" fill="none" stroke="#99533e" stroke-width="2.5" stroke-linecap="round"><rect x="-5" y="-11" width="10" height="17" rx="5"/><path d="M-11 0 Q-11 12 0 12 Q11 12 11 0 M0 12 V17 M-5 17 H5 M-13 -13 L13 13" stroke-linecap="round"/></g></g>'''
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360" role="img"><title>Vee · {outfit} · {state}</title>{defs}{scene}<g id="vee-rig">{orbit_back}{ears}{shell}{face}{eyes}{mouth}{clothes}{orbit_front}{overlay}</g></svg>'

def main():
    for folder in ['concepts','assets/gestures','assets/posters','assets/themes']:
        (ROOT/folder).mkdir(parents=True, exist_ok=True)
    for outfit in OUTFITS:
        (ROOT/'concepts'/f'{outfit}.svg').write_text(svg(outfit=outfit),encoding='utf8')
    for theme in THEMES:
        (ROOT/'assets/themes'/f'{theme}.svg').write_text(svg(theme=theme,bg=False),encoding='utf8')
    # Independent replacement of defective original alpha mask using the reference geometry.
    base=Image.open(REF/'assets/base/vee.png').convert('RGBA')
    mask=Image.new('L',base.size); d=ImageDraw.Draw(mask)
    d.ellipse((373,373,1227,1227),fill=255)
    d.ellipse((338,606,492,994),fill=255); d.ellipse((1108,606,1262,994),fill=255)
    base.putalpha(mask); base.crop((304,304,1296,1296)).resize((512,512),Image.Resampling.LANCZOS).save(ROOT/'assets/orb-reference-fixed.png')
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td); src=tmp/'svg'; out=tmp/'png'; src.mkdir();out.mkdir()
        for state in GESTURES:
            for frame in range(30):
                (src/f'{state}-{frame:02}.svg').write_text(svg(state=state,phase=frame/30),encoding='utf8')
        subprocess.run(['node',str(ROOT/'tools/rasterize.cjs'),str(src),str(out)],check=True)
        for state in GESTURES:
            frames=[Image.open(out/f'{state}-{i:02}.png').convert('RGB') for i in range(30)]
            frames[0].save(ROOT/'assets/posters'/f'{state}.png')
            # fixed palette sampled from all frames reduces visible color pumping between frames
            sheet=Image.new('RGB',(640,360*30))
            for i,f in enumerate(frames): sheet.paste(f,(0,i*360))
            pal=sheet.quantize(colors=256,method=Image.Quantize.MEDIANCUT)
            frames=[f.quantize(palette=pal,dither=Image.Dither.NONE) for f in frames]
            frames[0].save(ROOT/'assets/gestures'/f'{state}.gif',save_all=True,append_images=frames[1:],duration=100,loop=0,disposal=1,optimize=True)
    manifest={'character':'Vee','variant':'ChatGPT Dot / Glass 2.0','canvas':{'width':640,'height':360},'pose':{'cx':320,'cy':180,'diameter':208,'source_height':360},'themes':{k:v[0] for k,v in THEMES.items()},'gestures':[{'id':k,'title_ar':v[0],'description_ar':v[1],'file':f'assets/gestures/{k}.gif','frames':30,'duration_ms':100,'loop':True,'pose':{'cx':320,'cy':180,'diameter':208,'source_height':360}} for k,v in GESTURES.items()]}
    (ROOT/'concept-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
